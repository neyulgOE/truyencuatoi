import re
from typing import List, Optional
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from curl_cffi import requests

from backend.scrapers.base import BaseScraper, NovelDetail, ChapterSummary, ChapterContent
from backend.services.vietphrase import vietphrase_service


class Shu69Scraper(BaseScraper):
    def __init__(self):
        self.session = requests.Session(impersonate="chrome124", verify=False)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
        })
        self._novel_cache: dict[str, NovelDetail] = {}

    def _get_mirror_urls(self, url: str) -> List[str]:
        """Generates URLs for both 69shuba.cx and 69shuba.com mirrors."""
        # Replace whatever domain with .cx first, then .com
        path = re.sub(r"^https?://[^/]+", "", url)
        return [
            f"https://www.69shuba.cx{path}",
            f"https://www.69shuba.com{path}"
        ]

    def can_handle(self, url: str) -> bool:
        domains = ["69shuba.com", "69shuba.cx", "69shu.me", "69shu.pro", "69xinshu.com", "69shu.top"]
        return any(d in url.lower() for d in domains)

    def _fetch_html(self, url: str, referer: Optional[str] = None) -> BeautifulSoup:
        # Try both active mirrors with timeout and retry
        mirror_urls = self._get_mirror_urls(url)
        last_error = None

        for candidate_url in mirror_urls:
            domain = urlparse(candidate_url).netloc
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Referer": referer or f"https://{domain}/",
                "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            }

            try:
                resp = self.session.get(candidate_url, headers=headers, timeout=10, verify=False)
                
                # Check for rate limiting or Cloudflare interstitial
                if resp.status_code in [429, 403, 502, 503]:
                    continue

                try:
                    html = resp.content.decode("gbk")
                except UnicodeDecodeError:
                    try:
                        html = resp.content.decode("utf-8")
                    except Exception:
                        html = resp.text

                if "Just a moment..." in html or "<title>69书吧_404</title>" in html:
                    if "<title>69书吧_404</title>" in html:
                        return BeautifulSoup(html, "html.parser")
                    continue

                if resp.status_code == 200 and html.strip():
                    return BeautifulSoup(html, "html.parser")

            except Exception as e:
                last_error = e
                continue

        # If both mirrors failed or were challenged, make one final attempt with warm-up
        try:
            fallback_url = mirror_urls[0]
            resp = self.session.get(fallback_url, timeout=12, verify=False)
            try:
                html = resp.content.decode("gbk", errors="ignore")
            except Exception:
                html = resp.text
            return BeautifulSoup(html, "html.parser")
        except Exception:
            if last_error:
                raise last_error
            return BeautifulSoup("<html><body></body></html>", "html.parser")

    def get_novel_info(self, url: str) -> NovelDetail:
        # Clean URL of query parameters
        clean_url = url.split("?")[0]
        book_match = re.search(r"/(?:book|txt)/(\d+)", clean_url)
        book_id = book_match.group(1) if book_match else None

        # Check Cache first
        cache_key = book_id or clean_url
        if cache_key in self._novel_cache:
            cached = self._novel_cache[cache_key]
            # Copy and update source_name based on current request
            source_name = "69shuba"
            if "source=tangthuvien" in url:
                source_name = "Tàng Thư Viện (Web Việt)"
            elif "source=truyenfull" in url:
                source_name = "Truyện Full (Web Việt)"
            elif "source=biquge" in url:
                source_name = "Biquge (Kinh Điển Tàu)"
            elif "source=featured" in url:
                source_name = "Tuyển Chọn TruyenCuaToi"

            return NovelDetail(
                id=cached.id,
                title=cached.title,
                translated_title=cached.translated_title,
                author=cached.author,
                translated_author=cached.translated_author,
                cover_url=cached.cover_url,
                description=cached.description,
                translated_description=cached.translated_description,
                source_name=source_name,
                source_url=url,
                is_chinese_raw=True,
                chapters=cached.chapters
            )

        origin = "https://www.69shuba.cx"
        catalog_url = f"{origin}/book/{book_id}/" if book_id else clean_url
        info_url = f"{origin}/book/{book_id}.htm" if book_id else clean_url

        soup_info = self._fetch_html(info_url)
        
        # Check if 404
        if soup_info.find("title") and "404" in soup_info.find("title").text:
            raise ValueError(f"Không tìm thấy truyện ID #{book_id} trên hệ thống (404). Có thể truyện đã đổi ID hoặc bị hạ.")

        title_tag = soup_info.find("h1")
        title = title_tag.text.strip() if title_tag else "Truyện 69shu"

        # Author and description
        author = "Chưa rõ"
        author_tag = soup_info.find("a", href=re.compile(r"author="))
        if author_tag:
            author = author_tag.text.strip()

        desc_tag = soup_info.find("div", class_="navtxt") or soup_info.find("div", class_="jianjie")
        desc = ""
        if desc_tag:
            desc = desc_tag.get_text(separator="\n").strip()

        cover_img = soup_info.find("div", class_="bookcover")
        cover_url = None
        if cover_img and cover_img.find("img"):
            cover_url = urljoin(origin, cover_img.find("img").get("src", ""))

        # Catalog
        soup_cat = self._fetch_html(catalog_url, referer=info_url)
        chapters: List[ChapterSummary] = []
        
        # 69shu list chapters
        links = soup_cat.find_all("a")
        pattern = f"/txt/{book_id}/" if book_id else "/txt/"
        
        seen_urls = set()
        order = 1
        for a in links:
            href = a.get("href", "")
            if pattern in href and href not in seen_urls:
                seen_urls.add(href)
                c_url = urljoin(origin, href)
                c_title = a.text.strip()
                if c_title and not any(k in c_title for k in ["首页", "上一页", "下一页", "加入书架"]):
                    # extract chapter id
                    c_id_match = re.search(r"/(\d+)$", href)
                    c_id = c_id_match.group(1) if c_id_match else str(order)
                    trans_c_title = vietphrase_service.translate_chapter_title(c_title)
                    chapters.append(ChapterSummary(
                        id=c_id,
                        title=c_title,
                        translated_title=trans_c_title,
                        url=c_url,
                        order=order
                    ))
                    order += 1

        # 69shuba catalog lists newest chapters at the top and Chapter 1 at the bottom.
        # Reverse so chapters are ordered chronologically from Chapter 1 onwards!
        if len(chapters) > 1:
            chapters.reverse()
            for idx, ch in enumerate(chapters, 1):
                ch.order = idx

        trans_title = vietphrase_service.translate_title(title)
        trans_author = vietphrase_service.translate_title(author)
        trans_desc = vietphrase_service.translate_text(desc) if desc else ""

        source_name = "69shuba"
        if "source=tangthuvien" in url:
            source_name = "Tàng Thư Viện (Web Việt)"
        elif "source=truyenfull" in url:
            source_name = "Truyện Full (Web Việt)"
        elif "source=biquge" in url:
            source_name = "Biquge (Kinh Điển Tàu)"
        elif "source=featured" in url:
            source_name = "Tuyển Chọn TruyenCuaToi"

        detail = NovelDetail(
            id=book_id or "unknown",
            title=title,
            translated_title=trans_title,
            author=author,
            translated_author=trans_author,
            cover_url=cover_url,
            description=desc,
            translated_description=trans_desc,
            source_name=source_name,
            source_url=url,
            is_chinese_raw=True,
            chapters=chapters
        )

        # Cache if valid
        if len(chapters) > 0 and title != "Truyện 69shu":
            self._novel_cache[cache_key] = detail

        return detail

    def get_chapter_content(self, url: str) -> ChapterContent:
        book_match = re.search(r"/(?:txt|book)/(\d+)(?:/(\d+))?", url)
        book_id = book_match.group(1) if book_match else "unknown"
        chap_id = book_match.group(2) if book_match and book_match.group(2) else "unknown"

        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        referer = f"{origin}/book/{book_id}/"

        soup = self._fetch_html(url, referer=referer)
        
        title_tag = soup.find("h1") or soup.find("div", class_="hide720")
        title = title_tag.text.strip() if title_tag else "Chương không rõ"

        txt_div = soup.find("div", class_="txtnav")
        paragraphs = []
        if txt_div:
            # Clean unwanted elements: ads, script, style, hide elements
            for unwanted in txt_div.find_all(["div", "script", "style", "p"]):
                # check if p contains ads
                if unwanted.name == "p" and "69shu" in unwanted.text.lower():
                    unwanted.decompose()
                elif unwanted.name in ["div", "script", "style"]:
                    unwanted.decompose()

            raw_full = txt_div.get_text(separator="\n")
            for line in raw_full.split("\n"):
                line = line.strip()
                if not line:
                    continue
                # remove advertisement lines
                if any(ad in line.lower() for ad in ["69shu", "69书吧", "天才一秒记住", "最新章节", "http", "www."]):
                    continue
                # remove duplicated chapter title in first paragraph
                if line == title:
                    continue
                paragraphs.append(line)

        # Prev / Next links
        prev_url = None
        next_url = None
        for a in soup.find_all("a"):
            text = a.text.strip()
            href = a.get("href", "")
            if "上一章" in text and "/txt/" in href:
                prev_url = urljoin(origin, href)
            elif "下一章" in text and "/txt/" in href:
                next_url = urljoin(origin, href)

        return ChapterContent(
            novel_id=book_id,
            chapter_id=chap_id,
            title=title,
            url=url,
            paragraphs=paragraphs,
            raw_text="\n\n".join(paragraphs),
            is_translated=False,
            original_language="zh",
            prev_chapter_url=prev_url,
            next_chapter_url=next_url
        )
