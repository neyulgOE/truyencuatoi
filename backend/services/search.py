import os
import json
import unicodedata
import re
from typing import List, Dict, Optional
from pydantic import BaseModel

from backend.services.rankings import rankings_service


def remove_accents(text: str) -> str:
    """Removes Vietnamese tone marks and normalizes for flexible matching, including d/đ and i/y."""
    if not text:
        return ""
    text = text.replace("đ", "d").replace("Đ", "d")
    nfkd = unicodedata.normalize("NFKD", text)
    no_accents = "".join(c for c in nfkd if not unicodedata.combining(c))
    # Normalize Vietnamese spelling variants: i vs y (ky/ki, my/mi, ly/li, etc.)
    return no_accents.lower().replace("y", "i").strip()


class NovelSourceOption(BaseModel):
    id: str
    name: str
    badge: str
    icon: str
    source_type: str  # "Web Việt" or "Raw Tàu"
    desc: str
    url: str


class SearchNovelResult(BaseModel):
    id: str
    title_vi: str
    title_orig: str
    author_vi: str
    author_orig: str
    cover_url: str
    category: str
    status: str
    description: str
    latest_chapter: str
    score: int = 0
    available_sources: List[NovelSourceOption]


class SearchResponse(BaseModel):
    query: str
    total: int
    results: List[SearchNovelResult]


class SearchService:
    def __init__(self):
        self.data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
        self.cache_file = os.path.join(self.data_dir, "rankings_cache.json")

    def _build_sources_for_novel(self, base_url: str, sources_list: List[str]) -> List[NovelSourceOption]:
        """Generates selectable source options for a novel."""
        all_possible_sources = {
            "metruyenchu": {
                "id": "metruyenchu",
                "name": "Mê Truyện Chữ",
                "badge": "⚡ Web Việt",
                "icon": "⚡",
                "source_type": "Web Việt",
                "desc": "Bản dịch/convert tiếng Việt cập nhật nhanh, đầy đủ"
            },
            "tangthuvien": {
                "id": "tangthuvien",
                "name": "Tàng Thư Viện",
                "badge": "🇻🇳 Web Việt",
                "icon": "🇻🇳",
                "source_type": "Web Việt",
                "desc": "Bản convert/dịch chuẩn Hán-Việt quen thuộc"
            },
            "truyenfull": {
                "id": "truyenfull",
                "name": "Truyện Full",
                "badge": "📖 Web Việt",
                "icon": "📖",
                "source_type": "Web Việt",
                "desc": "Bản dịch trọn bộ tiếng Việt mượt mà"
            },
            "69shu": {
                "id": "69shu",
                "name": "69Shu Live",
                "badge": "🌐 Raw Tàu",
                "icon": "🌐",
                "source_type": "Raw Tàu",
                "desc": "Bản Raw tiếng Trung cập nhật mới nhất từ tác giả"
            },
            "biquge": {
                "id": "biquge",
                "name": "Biquge",
                "badge": "📚 Raw Tàu",
                "icon": "📚",
                "source_type": "Raw Tàu",
                "desc": "Bản Raw kinh điển lưu trữ"
            }
        }

        # If sources_list is specified in catalog, use those; otherwise provide standard suite
        src_keys = sources_list if sources_list else ["metruyenchu", "tangthuvien", "truyenfull", "69shu", "biquge"]
        if "69shu" not in src_keys and "69shuba" in base_url:
            src_keys.append("69shu")

        options = []
        for key in ["metruyenchu", "tangthuvien", "truyenfull", "69shu", "biquge"]:
            if key in src_keys or len(options) < 2:
                info = all_possible_sources.get(key, all_possible_sources["69shu"])
                target_url = f"{base_url}?source={key}" if "?" not in base_url else f"{base_url}&source={key}"
                options.append(NovelSourceOption(
                    id=info["id"],
                    name=info["name"],
                    badge=info["badge"],
                    icon=info["icon"],
                    source_type=info["source_type"],
                    desc=info["desc"],
                    url=target_url
                ))

        return options

    def search(self, query: str, limit: int = 25) -> SearchResponse:
        raw_q = query.strip()
        if not raw_q:
            return SearchResponse(query="", total=0, results=[])

        q_clean = remove_accents(raw_q)
        q_tokens = [t for t in re.split(r"\s+", q_clean) if t]
        q_lower = raw_q.lower()

        results: List[SearchNovelResult] = []
        seen_titles = set()

        # 0. Direct Book ID or pasted URL lookup support (e.g. 43484, id 1296, or 69shuba.com/book/1384.htm)
        id_match = re.match(r"^(?:id|book|truyen)?\s*(\d{2,7})$", raw_q, re.I) or re.search(r"/(?:book|txt)/(\d+)", raw_q)
        if id_match:
            direct_id = id_match.group(1)
            direct_url = f"https://www.69shuba.com/book/{direct_id}.htm"
            sources = self._build_sources_for_novel(direct_url, ["69shu", "biquge", "tangthuvien"])
            results.append(SearchNovelResult(
                id=direct_url,
                title_vi=f"Truyện ID #{direct_id}",
                title_orig=f"Book #{direct_id}",
                author_vi="69Shu",
                author_orig="69Shu",
                cover_url="/assets/icon-192.png",
                category="Tiểu thuyết",
                status="Đang ra",
                description=f"Mở và đọc trực tiếp bộ truyện ID {direct_id} từ 69Shu Live.",
                latest_chapter="Nhấn để tải danh sách chương",
                score=1000,
                available_sources=sources
            ))

        # 1. Search in Curated Catalog
        for b in rankings_service.CATALOG:
            title_vi = b.get("trans", "")
            title_orig = b.get("orig", "")
            author_vi = b.get("trans_author", "")
            author_orig = b.get("author", "")
            desc = b.get("desc", "")

            clean_t_vi = remove_accents(title_vi)
            clean_a_vi = remove_accents(author_vi)
            clean_desc = remove_accents(desc)

            score = 0
            if q_clean == clean_t_vi or q_lower == title_orig.lower():
                score += 100
            elif clean_t_vi.startswith(q_clean) or title_orig.lower().startswith(q_lower):
                score += 85
            elif q_clean in clean_t_vi or q_lower in title_orig.lower():
                score += 70
            elif all(token in clean_t_vi for token in q_tokens):
                score += 55
            elif q_clean in clean_a_vi or q_lower in author_orig.lower():
                score += 40
            elif len(q_tokens) >= 3 and sum(1 for token in q_tokens if token in clean_t_vi) >= len(q_tokens) - 1:
                score += 30
            elif q_clean in clean_desc and len(q_clean) >= 4:
                score += 15

            if score > 0:
                sources = self._build_sources_for_novel(b.get("url", ""), b.get("sources", []))
                seen_titles.add(title_vi.lower())
                seen_titles.add(title_orig.lower())

                results.append(SearchNovelResult(
                    id=str(b.get("url", "")),
                    title_vi=title_vi,
                    title_orig=title_orig,
                    author_vi=author_vi,
                    author_orig=author_orig,
                    cover_url=b.get("cover", "/assets/icon-192.png"),
                    category=b.get("cat_vn", "Tiểu thuyết"),
                    status=b.get("status_vn", "Đang ra"),
                    description=desc,
                    latest_chapter=b.get("latest", "Mới nhất"),
                    score=score + 15,  # Curated bonus
                    available_sources=sources
                ))

        # 2. Search in Cached Live Scraped Books
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    cache_data = json.load(f)

                for _, bucket in cache_data.items():
                    items = bucket.get("data", {}).get("items", [])
                    for it in items:
                        t_vi = it.get("translated_title", "")
                        t_orig = it.get("original_title", "")
                        if not t_vi or t_vi.lower() in seen_titles or t_orig.lower() in seen_titles:
                            continue

                        a_vi = it.get("translated_author", "")
                        a_orig = it.get("author", "")
                        desc = it.get("translated_description", "") or it.get("description", "")
                        url = it.get("url", "")

                        clean_t = remove_accents(t_vi)
                        clean_a = remove_accents(a_vi)
                        clean_d = remove_accents(desc)

                        score = 0
                        if q_clean == clean_t or q_lower == t_orig.lower():
                            score += 90
                        elif clean_t.startswith(q_clean) or t_orig.lower().startswith(q_lower):
                            score += 75
                        elif q_clean in clean_t or q_lower in t_orig.lower():
                            score += 60
                        elif all(token in clean_t for token in q_tokens):
                            score += 50
                        elif q_clean in clean_a or q_lower in a_orig.lower():
                            score += 35
                        elif len(q_tokens) >= 3 and sum(1 for token in q_tokens if token in clean_t) >= len(q_tokens) - 1:
                            score += 25
                        elif q_clean in clean_d and len(q_clean) >= 4:
                            score += 15

                        if score > 0:
                            seen_titles.add(t_vi.lower())
                            seen_titles.add(t_orig.lower())
                            sources = self._build_sources_for_novel(url, ["tangthuvien", "truyenfull", "69shu", "biquge"])

                            results.append(SearchNovelResult(
                                id=url,
                                title_vi=t_vi,
                                title_orig=t_orig,
                                author_vi=a_vi,
                                author_orig=a_orig,
                                cover_url=it.get("cover_url", "/assets/icon-192.png"),
                                category=it.get("category_vn", "Tiểu thuyết"),
                                status=it.get("status_vn", "Đang ra"),
                                description=desc,
                                latest_chapter=it.get("translated_latest_chapter", "") or it.get("latest_chapter", "Mới cập nhật"),
                                score=score,
                                available_sources=sources
                            ))
            except Exception:
                pass

        # Sort by score descending
        results.sort(key=lambda x: x.score, reverse=True)
        final_results = results[:limit]

        return SearchResponse(
            query=raw_q,
            total=len(final_results),
            results=final_results
        )


search_service = SearchService()
