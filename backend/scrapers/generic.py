import re
from typing import List, Optional
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from curl_cffi import requests

from backend.scrapers.base import BaseScraper, NovelDetail, ChapterSummary, ChapterContent


def is_mostly_chinese(text: str) -> bool:
    if not text:
        return False
    chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    total_alpha = len(re.findall(r"[a-zA-Z\u4e00-\u9fff\u00C0-\u1EF9]", text))
    if total_alpha == 0:
        return False
    return (chinese_chars / total_alpha) > 0.25


class GenericScraper(BaseScraper):
    def __init__(self):
        self.session = requests.Session(impersonate="chrome124", verify=False)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "vi,en,zh;q=0.8",
        })

    def can_handle(self, url: str) -> bool:
        # Generic scraper acts as fallback for any URL
        return url.startswith("http://") or url.startswith("https://")

    def _fetch_html(self, url: str, referer: Optional[str] = None) -> BeautifulSoup:
        headers = {}
        if referer:
            headers["Referer"] = referer
        resp = self.session.get(url, headers=headers, timeout=15, verify=False)
        # Try detecting encoding
        content = resp.content
        for enc in ["utf-8", "gbk", "gb18030", "big5"]:
            try:
                html = content.decode(enc)
                if "<html" in html.lower() or "<body" in html.lower():
                    return BeautifulSoup(html, "html.parser")
            except UnicodeDecodeError:
                continue
        return BeautifulSoup(resp.text, "html.parser")

    def get_novel_info(self, url: str) -> NovelDetail:
        soup = self._fetch_html(url)
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        # Title
        title = "Truyện không tiêu đề"
        title_tag = soup.find(["h1", "h2"])
        if title_tag:
            title = title_tag.get_text().strip()
        elif soup.title:
            title = soup.title.get_text().split("-")[0].split("|")[0].strip()

        # Description
        desc = ""
        desc_div = soup.find("div", class_=re.compile(r"desc|intro|summary|jianjie", re.I))
        if desc_div:
            desc = desc_div.get_text(separator="\n").strip()

        # Author
        author = "Chưa rõ"
        author_tag = soup.find(text=re.compile(r"Tác giả|Author|作者", re.I))
        if author_tag and author_tag.parent:
            author = author_tag.parent.get_text().replace("Tác giả:", "").replace("Tác giả", "").replace("作者:", "").strip()

        # Cover
        cover_url = None
        img_tag = soup.find("img", class_=re.compile(r"cover|thumb|poster", re.I))
        if img_tag and img_tag.get("src"):
            cover_url = urljoin(origin, img_tag["src"])

        # Chapters
        chapters: List[ChapterSummary] = []
        links = soup.find_all("a")
        seen_urls = set()
        order = 1

        for a in links:
            href = a.get("href", "")
            t = a.get_text().strip()
            if not href or href.startswith("#") or href.startswith("javascript:"):
                continue
            
            # Check if text looks like a chapter
            is_chap = False
            if re.search(r"(chương|chuong|chapter|hồi|tiết|第.+章|第\s*\d+)", t, re.I):
                is_chap = True
            elif re.search(r"/(chuong|chapter|chap|\d+)\b", href, re.I):
                is_chap = True

            if is_chap and t and len(t) < 150:
                full_url = urljoin(origin, href)
                if full_url not in seen_urls:
                    seen_urls.add(full_url)
                    chapters.append(ChapterSummary(
                        id=str(order),
                        title=t,
                        url=full_url,
                        order=order
                    ))
                    order += 1

        is_raw = is_mostly_chinese(title + " " + desc + " ".join(c.title for c in chapters[:5]))
        trans_title = None
        trans_author = None
        trans_desc = None
        if is_raw:
            from backend.services.vietphrase import vietphrase_service
            trans_title = vietphrase_service.translate_title(title)
            trans_author = vietphrase_service.translate_title(author)
            trans_desc = vietphrase_service.translate_text(desc) if desc else ""
            for c in chapters:
                c.translated_title = vietphrase_service.translate_chapter_title(c.title)

        return NovelDetail(
            id=re.sub(r"\W+", "_", parsed.path.strip("/")),
            title=title,
            translated_title=trans_title,
            author=author,
            translated_author=trans_author,
            cover_url=cover_url,
            description=desc,
            translated_description=trans_desc,
            source_name=parsed.netloc,
            source_url=url,
            is_chinese_raw=is_raw,
            chapters=chapters
        )

    def get_chapter_content(self, url: str) -> ChapterContent:
        soup = self._fetch_html(url)
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        # Clean script, style, comments
        for s in soup(["script", "style", "noscript", "iframe", "header", "footer", "nav"]):
            s.decompose()

        # Title
        title_tag = soup.find(["h1", "h2"])
        title = title_tag.get_text().strip() if title_tag else "Chương"

        # Content candidate selectors
        candidates = [
            soup.find("div", id=re.compile(r"chapter-c|chapter-content|content|htmlContent|txtnav|BookText", re.I)),
            soup.find("div", class_=re.compile(r"chapter-c|chapter-content|reading-content|txtnav|entry-content", re.I)),
            soup.find("div", class_="content"),
            soup.find("article"),
        ]

        content_div = None
        for c in candidates:
            if c and len(c.get_text().strip()) > 200:
                content_div = c
                break

        # Fallback: find div with maximum text length
        if not content_div:
            best_len = 0
            for div in soup.find_all(["div", "section"]):
                text_len = len(div.get_text().strip())
                if text_len > best_len:
                    best_len = text_len
                    content_div = div

        paragraphs: List[str] = []
        if content_div:
            raw_text = content_div.get_text(separator="\n")
            for line in raw_text.splitlines():
                line = line.strip()
                if not line or len(line) < 2:
                    continue
                if line == title:
                    continue
                paragraphs.append(line)

        # Detect language
        joined_text = "\n".join(paragraphs[:15])
        is_zh = is_mostly_chinese(joined_text)

        # Prev / Next links
        prev_url = None
        next_url = None
        for a in soup.find_all("a"):
            t = a.get_text().strip().lower()
            href = a.get("href", "")
            if not href or href == "#":
                continue
            if any(k in t for k in ["chương trước", "trước", "chap trước", "prev", "上一章"]):
                prev_url = urljoin(origin, href)
            elif any(k in t for k in ["chương sau", "tiếp", "chap sau", "next", "下一章"]):
                next_url = urljoin(origin, href)

        return ChapterContent(
            novel_id=re.sub(r"\W+", "_", parsed.path.strip("/")),
            chapter_id="chap",
            title=title,
            url=url,
            paragraphs=paragraphs,
            raw_text="\n\n".join(paragraphs),
            is_translated=False,
            original_language="zh" if is_zh else "vi",
            prev_chapter_url=prev_url,
            next_chapter_url=next_url
        )
