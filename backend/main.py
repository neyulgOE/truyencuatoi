import os
import asyncio
from typing import Dict, Optional, List
from fastapi import FastAPI, HTTPException, Header, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.scrapers.manager import scraper_manager
from backend.services.translator import translator_service
from backend.services.rankings import rankings_service
from backend.services.search import search_service
from backend.utils.cache import chapter_cache


app = FastAPI(title="TruyenCuaToi Reader API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NovelRequest(BaseModel):
    url: str


class ChapterRequest(BaseModel):
    url: str
    gemini_key: Optional[str] = None
    glossary: Optional[Dict[str, str]] = None
    model: Optional[str] = "gemini-2.0-flash"


class PrefetchRequest(BaseModel):
    url: str
    novel_id: str
    gemini_key: Optional[str] = None
    glossary: Optional[Dict[str, str]] = None


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "service": "TruyenCuaToi Reader"}


@app.post("/api/novel/info")
async def get_novel_info(req: NovelRequest):
    if not req.url or not req.url.startswith("http"):
        raise HTTPException(status_code=400, detail="URL không hợp lệ")
    try:
        novel = scraper_manager.get_novel_info(req.url)
        return novel
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi cào thông tin truyện: {str(e)}")


@app.get("/api/rankings")
async def get_rankings(
    source: str = "69shu",
    type: str = "hot",
    category: int = 0,
    status: int = 0,
    page: int = 1,
    refresh: bool = False
):
    try:
        data = rankings_service.get_rankings(
            source=source,
            ranking_type=type,
            category=category,
            status=status,
            page=page,
            force_refresh=refresh
        )
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi tải bảng xếp hạng: {str(e)}")


@app.get("/api/rankings/meta")
async def get_rankings_meta():
    return rankings_service.get_meta()


@app.get("/api/novels/search")
async def search_novels(q: str = "", limit: int = 25):
    try:
        return search_service.search(q, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi tìm kiếm truyện: {str(e)}")


async def _fetch_and_process_chapter(
    url: str,
    gemini_key: Optional[str] = None,
    glossary: Optional[Dict[str, str]] = None,
    model: str = "gemini-2.0-flash"
):
    # 1. Scrape chapter content
    raw_chapter = scraper_manager.get_chapter_content(url)
    
    # 2. Check if translation is needed
    provider = "original"
    notice = None
    final_title = raw_chapter.title
    final_paragraphs = raw_chapter.paragraphs

    if raw_chapter.original_language == "zh":
        trans_result = await translator_service.translate_chapter(
            title=raw_chapter.title,
            paragraphs=raw_chapter.paragraphs,
            glossary=glossary,
            gemini_key=gemini_key,
            model_name=model
        )
        final_title = trans_result["translated_title"]
        final_paragraphs = trans_result["translated_paragraphs"]
        provider = trans_result["provider"]
        notice = trans_result.get("notice")

    data = {
        "novel_id": raw_chapter.novel_id,
        "chapter_id": raw_chapter.chapter_id,
        "title": final_title,
        "original_title": raw_chapter.title,
        "url": raw_chapter.url,
        "paragraphs": final_paragraphs,
        "original_language": raw_chapter.original_language,
        "is_translated": raw_chapter.original_language == "zh",
        "provider": provider,
        "notice": notice,
        "prev_chapter_url": raw_chapter.prev_chapter_url,
        "next_chapter_url": raw_chapter.next_chapter_url,
    }

    # Store in Rolling Cache
    chapter_cache.put(raw_chapter.novel_id, url, data)
    return data


@app.post("/api/chapter/read")
async def read_chapter(req: ChapterRequest, background_tasks: BackgroundTasks, x_gemini_key: Optional[str] = Header(None)):
    if not req.url or not req.url.startswith("http"):
        raise HTTPException(status_code=400, detail="URL chương không hợp lệ")

    key = req.gemini_key or x_gemini_key

    # Check rolling cache first
    # Novel ID can be deduced from URL or generic
    for novel_id in list(chapter_cache._cache.keys()):
        cached = chapter_cache.get(novel_id, req.url)
        if cached:
            # If the cached chapter is an old 'vietphrase_fallback', re-process with Neural AI
            if cached.get("provider") == "vietphrase_fallback":
                break
            # Trigger prefetch for next chapter if available
            if cached.get("next_chapter_url"):
                background_tasks.add_task(
                    _prefetch_chapter,
                    cached["next_chapter_url"],
                    novel_id,
                    key,
                    req.glossary,
                    req.model or "gemini-2.0-flash"
                )
            return {**cached, "from_cache": True}

    try:
        data = await _fetch_and_process_chapter(
            url=req.url,
            gemini_key=key,
            glossary=req.glossary,
            model=req.model or "gemini-2.0-flash"
        )
        
        # Trigger prefetch of next chapter in background
        if data.get("next_chapter_url"):
            background_tasks.add_task(
                _prefetch_chapter,
                data["next_chapter_url"],
                data["novel_id"],
                key,
                req.glossary,
                req.model or "gemini-2.0-flash"
            )

        return {**data, "from_cache": False}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi tải hoặc dịch chương: {str(e)}")


async def _prefetch_chapter(url: str, novel_id: str, key: Optional[str], glossary: Optional[Dict[str, str]], model: str):
    try:
        if not chapter_cache.get(novel_id, url):
            await _fetch_and_process_chapter(url, gemini_key=key, glossary=glossary, model=model)
    except Exception:
        pass


@app.post("/api/chapter/prefetch")
async def prefetch_chapter(req: PrefetchRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(_prefetch_chapter, req.url, req.novel_id, req.gemini_key, req.glossary, "gemini-2.0-flash")
    return {"status": "prefetching"}


# Frontend Static Files
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/assets", StaticFiles(directory=frontend_dir), name="assets")

    @app.get("/")
    async def serve_index():
        return FileResponse(
            os.path.join(frontend_dir, "index.html"),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
        )

    @app.get("/{full_path:path}")
    async def serve_static(full_path: str):
        file_path = os.path.join(frontend_dir, full_path)
        if os.path.isfile(file_path):
            headers = {"Cache-Control": "no-cache, must-revalidate"} if file_path.endswith((".html", ".js", ".css")) else {}
            return FileResponse(file_path, headers=headers)
        return FileResponse(
            os.path.join(frontend_dir, "index.html"),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
        )
