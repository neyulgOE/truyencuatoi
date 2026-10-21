import re
from typing import List, Optional
from urllib.parse import urlparse, urljoin
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from curl_cffi import requests

from backend.scrapers.base import BaseScraper, NovelDetail, ChapterSummary, ChapterContent


class TruyenFullScraper(BaseScraper):
    def __init__(self):
        self.session = requests.Session(impersonate="chrome124", verify=False)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "vi,en;q=0.9",
        })

    def can_handle(self, url: str) -> bool:
        return "truyenfull" in url.lower()

    def _normalize_url(self, url: str) -> str:
        """Normalizes any TruyenFull domain (e.g. .vn, .com, .io) to the currently unblocked .live mirror."""
        return re.sub(r"https?://(?:www\.)?truyenfull\.[a-z]+", "https://truyenfull.live", url, flags=re.I)

    def _clean_chapter_title(self, raw_title: str) -> str:
        if not raw_title:
            return "Chương"
        cleaned = re.sub(r"^(Chương)(\d+)", r"\1 \2: ", raw_title.strip())
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned.strip()

    def get_novel_info(self, url: str) -> NovelDetail:
        url = self._normalize_url(url)
        resp = self.session.get(url, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        # 1. Title
        title_tag = soup.find(["h3", "h1"], class_="title")
        title = title_tag.get_text(strip=True) if title_tag else "Truyện không tiêu đề"

        # 2. Author
        author_tag = soup.find("a", itemprop="author") or soup.find("a", href=re.compile(r"/tac-gia/"))
        author = author_tag.get_text(strip=True) if author_tag else "Chưa rõ"

        # 3. Cover URL
        cover_url = None
        book_div = soup.find("div", class_="book")
        if book_div and book_div.find("img"):
            cover_url = book_div.find("img").get("src")
        if not cover_url:
            img = soup.find("img", itemprop="image")
            if img:
                cover_url = img.get("src")

        # 4. Description
        desc = ""
        desc_div = soup.find("div", class_="desc-text")
        if desc_div:
            desc = desc_div.get_text(separator="\n", strip=True)

        # 5. Extract Chapters across pagination
        base_clean = url.rstrip("/")
        # Remove any trailing /trang-X/
        base_clean = re.sub(r"/trang-\d+.*$", "", base_clean)

        # Detect total pages
        total_pages = 1
        pagination = soup.find("ul", class_="pagination")
        if pagination:
            for a in pagination.find_all("a", href=True):
                m = re.search(r"trang-(\d+)", a["href"])
                if m:
                    p_num = int(m.group(1))
                    if p_num > total_pages:
                        total_pages = p_num

        def _fetch_page_chapters(p_num: int) -> tuple[int, List[dict]]:
            p_url = f"{base_clean}/trang-{p_num}/#list-chapter" if p_num > 1 else f"{base_clean}/"
            try:
                page_resp = self.session.get(p_url, timeout=12)
                sp = BeautifulSoup(page_resp.text, "html.parser")
                page_chaps = []
                for ul in sp.find_all("ul", class_="list-chapter"):
                    for a in ul.find_all("a", href=True):
                        href = a["href"]
                        t = a.get_text(strip=True)
                        if href and "/chuong-" in href:
                            full_url = urljoin(origin, href)
                            page_chaps.append({"title": t, "url": full_url})
                return p_num, page_chaps
            except Exception as e:
                print(f"[TruyenFullScraper] Error fetching page {p_num}: {e}")
                return p_num, []

        chapters: List[ChapterSummary] = []
        # Limit max pages to 50 (up to 2,500 chapters) for responsiveness
        pages_to_fetch = list(range(1, min(total_pages + 1, 51)))

        if len(pages_to_fetch) == 1:
            # Single page, already in soup
            order = 1
            for ul in soup.find_all("ul", class_="list-chapter"):
                for a in ul.find_all("a", href=True):
                    href = a["href"]
                    t = a.get_text(strip=True)
                    if href and "/chuong-" in href:
                        chapters.append(ChapterSummary(
                            id=str(order),
                            title=self._clean_chapter_title(t),
                            url=urljoin(origin, href),
                            order=order
                        ))
                        order += 1
        else:
            with ThreadPoolExecutor(max_workers=10) as executor:
                results = list(executor.map(_fetch_page_chapters, pages_to_fetch))

            order = 1
            for p_num, page_chaps in sorted(results, key=lambda x: x[0]):
                for c in page_chaps:
                    chapters.append(ChapterSummary(
                        id=str(order),
                        title=self._clean_chapter_title(c["title"]),
                        url=c["url"],
                        order=order
                    ))
                    order += 1

        slug = parsed.path.strip("/").split("/")[-1]
        return NovelDetail(
            id=f"truyenfull_{slug}",
            title=title,
            translated_title=title,
            author=author,
            translated_author=author,
            cover_url=cover_url,
            description=desc,
            translated_description=desc,
            source_name="Truyện Full",
            source_url=url,
            is_chinese_raw=False,
            chapters=chapters
        )

    def get_chapter_content(self, url: str) -> ChapterContent:
        url = self._normalize_url(url)
        resp = self.session.get(url, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        # Clean tags
        for s in soup(["script", "style", "noscript", "iframe"]):
            s.decompose()

        # Title
        title_tag = soup.find(["a", "h2", "h1"], class_="chapter-title")
        raw_title = title_tag.get_text(strip=True) if title_tag else "Chương"
        title = self._clean_chapter_title(raw_title)

        # Paragraphs from div.chapter-c
        paragraphs: List[str] = []
        content_div = soup.find("div", class_="chapter-c")
        if content_div:
            # Remove ad wrappers or nested divs
            for unwanted in content_div.find_all(["div", "script", "style"]):
                unwanted.decompose()
            raw_text = content_div.get_text(separator="\n", strip=True)
            for line in raw_text.splitlines():
                line = line.strip()
                if not line or len(line) < 2:
                    continue
                if line.lower() == title.lower() or "truyenfull" in line.lower():
                    continue
                paragraphs.append(line)

        # Prev / Next URLs
        prev_btn = soup.find("a", id="prev_chap")
        next_btn = soup.find("a", id="next_chap")

        prev_url = None
        next_url = None
        if prev_btn and prev_btn.get("href") and "chuong-" in prev_btn.get("href", ""):
            prev_url = urljoin(origin, prev_btn["href"])
        if next_btn and next_btn.get("href") and "chuong-" in next_btn.get("href", ""):
            next_url = urljoin(origin, next_btn["href"])

        path_parts = parsed.path.strip("/").split("/")
        novel_slug = path_parts[0] if path_parts else "novel"
        chap_slug = path_parts[1] if len(path_parts) > 1 else "chap"

        return ChapterContent(
            novel_id=f"truyenfull_{novel_slug}",
            chapter_id=chap_slug,
            title=title,
            url=url,
            paragraphs=paragraphs,
            raw_text="\n\n".join(paragraphs),
            is_translated=False,
            original_language="vi",
            prev_chapter_url=prev_url,
            next_chapter_url=next_url
        )
