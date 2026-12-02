import re
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional
from urllib.parse import quote, urljoin, urlparse
from bs4 import BeautifulSoup
from curl_cffi import CurlOpt, requests

from backend.scrapers.base import BaseScraper, ChapterContent, ChapterSummary, NovelDetail
from backend.services.vietphrase import vietphrase_service


class EightFiveNovelScraper(BaseScraper):
    BASE_URL = "https://www.85novel.com"

    def __init__(self):
        self._thread_local = threading.local()
        self._novel_cache: Dict[str, NovelDetail] = {}

    def _get_session(self) -> requests.Session:
        session = getattr(self._thread_local, "session", None)
        if session is None:
            session = requests.Session(impersonate="chrome124", verify=False)
            try:
                session.curl.setopt(CurlOpt.IPRESOLVE, 1)  # Prefer IPv4 to avoid IPv6 stalls
            except Exception:
                pass
            session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-TW,zh;q=0.9,zh-CN;q=0.8,en;q=0.7",
            })
            self._thread_local.session = session
        return session

    def can_handle(self, url: str) -> bool:
        return "85novel.com" in url.lower()

    @staticmethod
    def _clean_cover_url(raw_cover: Optional[str], book_id: Optional[str]) -> Optional[str]:
        if raw_cover:
            cleaned = re.sub(r"^(?:https?:/*)+", "https://", raw_cover.strip(), flags=re.I)
            if cleaned.startswith("//"):
                cleaned = "https:" + cleaned
            elif cleaned.startswith("/"):
                cleaned = urljoin(EightFiveNovelScraper.BASE_URL, cleaned)
            if cleaned.startswith("http"):
                return cleaned
        if book_id:
            return f"{EightFiveNovelScraper.BASE_URL}/cover/{book_id}.jpg"
        return None

    @staticmethod
    def _restore_split_items(items: List, mode: int) -> List:
        grouped = list(items)
        if mode in (1, 2):
            grouped.reverse()

        even_first = mode in (1, 3)
        first_count = (len(grouped) + 1) // 2 if even_first else len(grouped) // 2
        first = grouped[:first_count]
        second = grouped[first_count:]
        even = first if even_first else second
        odd = second if even_first else first

        restored = []
        for idx in range(max(len(even), len(odd))):
            if idx < len(even):
                restored.append(even[idx])
            if idx < len(odd):
                restored.append(odd[idx])
        return restored

    @classmethod
    def _extract_ordered_paragraphs(cls, soup: BeautifulSoup) -> List[str]:
        content = soup.select_one("[data-chapter-content]")
        if not content:
            return []

        is_restored = content.get("data-content-restored") == "true"
        try:
            mode = int(content.get("data-content-order-mode", "-1"))
        except ValueError:
            mode = -1
        strategy = content.get("data-content-order-strategy", "")

        blocks = [
            child for child in content.find_all(recursive=False)
            if child.has_attr("data-chapter-content-block")
        ]
        if not blocks:
            blocks = content.select("[data-chapter-content-block]")

        if not blocks:
            paragraphs = [
                p.get_text(" ", strip=True)
                for p in content.find_all("p")
            ]
            return [p for p in paragraphs if p]

        ordered_blocks: List[List[str]] = []
        for block in blocks:
            # Keep empty <p> elements until after index restoration so positions stay exact.
            p_tags = block.find_all("p")
            if not is_restored and mode in (0, 1, 2, 3) and strategy in ("split", "reverse"):
                if strategy == "split":
                    p_tags = cls._restore_split_items(p_tags, mode)
                elif mode in (1, 2):
                    p_tags = list(reversed(p_tags))
            ordered_blocks.append([p.get_text(" ", strip=True) for p in p_tags])

        if not is_restored and mode in (0, 1, 2, 3) and strategy in ("split", "reverse"):
            reverse_blocks = (mode in (1, 2)) if strategy == "split" else (mode in (1, 3))
            if reverse_blocks and len(ordered_blocks) > 1:
                ordered_blocks.reverse()

        return [line for blk in ordered_blocks for line in blk if line]

    def _post_action(self, session: requests.Session, page_url: str, payload: dict, cookies: Optional[dict] = None) -> dict:
        xsrf = (cookies or {}).get("_xsrf") or session.cookies.get("_xsrf") or ""
        action_url = f"{page_url}?_xsrf={quote(xsrf)}" if xsrf else page_url
        headers = {
            "Referer": page_url,
            "Origin": self.BASE_URL,
            "Accept": "application/json, text/plain, */*",
        }
        resp = session.post(action_url, json=payload, headers=headers, cookies=cookies, timeout=15)
        if resp.status_code != 200:
            return {}
        try:
            return resp.json()
        except Exception:
            return {}

    def _fetch_chapter_slice(self, book_url: str, slice_pair: List[int], cookies: dict) -> List[dict]:
        session = self._get_session()
        data = self._post_action(session, book_url, {"action": "chapters", "slice": slice_pair}, cookies=cookies)
        return data.get("result", {}).get("chapters", []) or []

    def get_novel_info(self, url: str) -> NovelDetail:
        clean_url = url.split("?")[0].split("#")[0]
        book_match = re.search(r"/book/(\d+)", clean_url)
        book_id = book_match.group(1) if book_match else None
        book_url = f"{self.BASE_URL}/book/{book_id}.html" if book_id else clean_url

        cache_key = book_id or book_url
        if cache_key in self._novel_cache:
            return self._novel_cache[cache_key]

        session = self._get_session()
        resp = session.get(book_url, timeout=15)
        if resp.status_code == 404:
            raise ValueError(f"Không tìm thấy truyện ID #{book_id} trên 85novel (404).")
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        title = ""
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(strip=True)
        if not title:
            og_title = soup.find("meta", attrs={"property": "og:title"})
            if og_title and og_title.get("content"):
                title = re.sub(r"\s*85[小小说説]網?.*$", "", og_title["content"]).strip()
        if not title:
            title = f"Truyện 85novel #{book_id or ''}".strip()

        author = "Chưa rõ"
        if h1 and h1.parent:
            author_span = h1.parent.find("span")
            if author_span:
                raw_author = author_span.get_text(" ", strip=True)
                raw_author = re.sub(r"\s*著\s*$", "", raw_author).strip()
                if raw_author:
                    author = raw_author

        desc = ""
        og_desc = soup.find("meta", attrs={"property": "og:description"})
        if og_desc and og_desc.get("content"):
            desc = og_desc["content"].strip()
        if not desc:
            desc_box = soup.select_one("div.overflow-y-auto")
            if desc_box:
                desc = desc_box.get_text("\n", strip=True)

        og_img = soup.find("meta", attrs={"property": "og:image"})
        cover_url = self._clean_cover_url(og_img.get("content") if og_img else None, book_id)

        cookies = session.cookies.get_dict()
        auth_data = self._post_action(session, book_url, {"action": "auth"}, cookies=cookies)
        cookies.update(session.cookies.get_dict())
        total_chapters = int(auth_data.get("result", {}).get("chapters") or 0)

        raw_chapters: List[dict] = []
        if total_chapters > 0:
            slices: List[List[int]] = []
            start = 1
            while start <= total_chapters and len(slices) < 30:
                end = min(start + 199, total_chapters)
                slices.append([start, end])
                start = end + 1

            if len(slices) == 1:
                raw_chapters = self._fetch_chapter_slice(book_url, slices[0], cookies)
            else:
                with ThreadPoolExecutor(max_workers=min(6, len(slices))) as executor:
                    slice_results = list(
                        executor.map(lambda sl: self._fetch_chapter_slice(book_url, sl, cookies), slices)
                    )
                for chunk in slice_results:
                    raw_chapters.extend(chunk)

        chapters: List[ChapterSummary] = []
        seen_urls = set()
        for idx, ch in enumerate(raw_chapters, 1):
            c_title = (ch.get("ChapterName") or f"Chương {idx}").strip()
            c_rel = (ch.get("ChapterUrl") or "").lstrip("/")
            if not c_rel:
                continue
            c_url = f"{self.BASE_URL}/book/{c_rel}"
            if c_url in seen_urls:
                continue
            seen_urls.add(c_url)
            c_id = str(ch.get("ChapterID") or idx)
            chapters.append(ChapterSummary(
                id=c_id,
                title=c_title,
                translated_title=vietphrase_service.translate_chapter_title(c_title),
                url=c_url,
                order=len(chapters) + 1,
            ))

        # Fallback to links in static HTML if API returned empty
        if not chapters and book_id:
            for a in soup.find_all("a", href=re.compile(rf"/book/{book_id}/\d+\.html")):
                href = urljoin(self.BASE_URL, a["href"])
                if href in seen_urls:
                    continue
                seen_urls.add(href)
                c_title = a.get_text(strip=True) or f"Chương {len(chapters) + 1}"
                cid_match = re.search(r"/(\d+)\.html", href)
                chapters.append(ChapterSummary(
                    id=cid_match.group(1) if cid_match else str(len(chapters) + 1),
                    title=c_title,
                    translated_title=vietphrase_service.translate_chapter_title(c_title),
                    url=href,
                    order=len(chapters) + 1,
                ))

        detail = NovelDetail(
            id=f"85novel_{book_id}" if book_id else re.sub(r"\W+", "_", urlparse(book_url).path.strip("/")),
            title=title,
            translated_title=vietphrase_service.translate_title(title),
            author=author,
            translated_author=vietphrase_service.translate_title(author) if author != "Chưa rõ" else "Chưa rõ",
            cover_url=cover_url,
            description=desc,
            translated_description=vietphrase_service.translate_text(desc) if desc else "",
            source_name="85Novel (Raw Tàu)",
            source_url=book_url,
            is_chinese_raw=True,
            chapters=chapters,
        )

        if chapters:
            self._novel_cache[cache_key] = detail

        return detail

    def get_chapter_content(self, url: str) -> ChapterContent:
        clean_url = url.split("?")[0].split("#")[0]
        m = re.search(r"/book/(\d+)/(\d+)\.html", clean_url)
        book_id = m.group(1) if m else "unknown"
        chap_id = m.group(2) if m else "unknown"

        session = self._get_session()
        resp = session.get(clean_url, timeout=15)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        paragraphs = self._extract_ordered_paragraphs(soup)

        cookies = session.cookies.get_dict()
        auth_data = self._post_action(session, clean_url, {"action": "auth"}, cookies=cookies)
        result = auth_data.get("result", {}) if isinstance(auth_data, dict) else {}

        c_info = result.get("cInfo") or {}
        p_info = result.get("pCInfo") or {}
        n_info = result.get("nCInfo") or {}

        title = (c_info.get("ChapterName") or "").strip()
        if not title:
            h_tag = soup.find(["h1", "h2"])
            title = h_tag.get_text(strip=True) if h_tag else "Chương không rõ"

        prev_url = f"{self.BASE_URL}/book/{p_info['ChapterUrl'].lstrip('/')}" if p_info.get("ChapterUrl") else None
        next_url = f"{self.BASE_URL}/book/{n_info['ChapterUrl'].lstrip('/')}" if n_info.get("ChapterUrl") else None

        return ChapterContent(
            novel_id=f"85novel_{book_id}",
            chapter_id=chap_id,
            title=title,
            url=clean_url,
            paragraphs=paragraphs,
            raw_text="\n\n".join(paragraphs),
            is_translated=False,
            original_language="zh",
            prev_chapter_url=prev_url,
            next_chapter_url=next_url,
        )
