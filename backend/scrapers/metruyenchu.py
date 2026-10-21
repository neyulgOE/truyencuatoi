import re
import json
from typing import List, Optional
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
from curl_cffi import requests

from backend.scrapers.base import BaseScraper, NovelDetail, ChapterSummary, ChapterContent


class MeTruyenChuScraper(BaseScraper):
    # Next.js Server Action ID for actionGetChapters
    ACTION_GET_CHAPTERS = "4085bd969619aebef5c567242716bdca5b78f94199"

    def __init__(self):
        self.session = requests.Session(impersonate="chrome124", verify=False)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "vi,en;q=0.9",
        })

    def can_handle(self, url: str) -> bool:
        return "metruyenchu.co" in url or "metruyenchu" in url

    def get_novel_info(self, url: str) -> NovelDetail:
        resp = self.session.get(url, timeout=15)
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        # 1. Extract Title
        title = "Truyện MeTruyenChu"
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(strip=True)
        elif soup.title:
            title = soup.title.get_text().split("-")[0].strip()

        # 2. Extract Author, Cover, Description
        author = "Chưa rõ"
        author_link = soup.find("a", href=re.compile(r"/tac-gia/"))
        if author_link:
            author = author_link.get_text(strip=True)

        desc = ""
        for div in soup.find_all("div"):
            classes = div.get("class", [])
            if "prose" in classes or "whitespace-break-spaces" in classes:
                desc = div.get_text(separator="\n", strip=True)
                break
        if not desc:
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc and meta_desc.get("content"):
                desc = meta_desc["content"]

        cover_url = None
        for img in soup.find_all("img"):
            src = img.get("src", "")
            if "cover" in src or "ttyapi.site" in src:
                cover_url = src
                break

        # 3. Extract Book ID for Next.js Server Action
        book_id = None
        id_match = re.search(r"\\?\"_id\\?\":\\?\"([a-f0-9]{24})\\?\"", html)
        if id_match:
            book_id = id_match.group(1)

        chapters: List[ChapterSummary] = []
        slug = parsed.path.strip("/").split("/")[-1]

        # Call Server Action to get complete chapter list
        if book_id:
            try:
                headers = {
                    "Next-Action": self.ACTION_GET_CHAPTERS,
                    "Accept": "text/x-component",
                    "Content-Type": "text/plain;charset=UTF-8",
                    "Origin": origin,
                    "Referer": url
                }
                body = json.dumps([{"bookId": book_id, "page": 1, "limit": 10000, "isNewest": False}])
                action_resp = self.session.post(url, headers=headers, data=body, timeout=20)
                for line in action_resp.text.splitlines():
                    if line.startswith("1:"):
                        data_json = json.loads(line[2:])
                        chap_list = data_json.get("data", [])
                        for idx, c in enumerate(chap_list, 1):
                            num = c.get("number", idx)
                            c_name = c.get("name", f"Chương {num}")
                            c_url = f"{origin}/truyen/{slug}/chuong-{num}"
                            chapters.append(ChapterSummary(
                                id=str(num),
                                title=c_name,
                                url=c_url,
                                order=idx
                            ))
                        break
            except Exception as e:
                print(f"[MeTruyenChuScraper] Error fetching server action chapters: {e}")

        # Fallback if server action didn't return chapters
        if not chapters:
            seen_urls = set()
            order = 1
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "/chuong-" in href:
                    full_url = urljoin(origin, href)
                    if full_url not in seen_urls:
                        seen_urls.add(full_url)
                        chapters.append(ChapterSummary(
                            id=str(order),
                            title=a.get_text(strip=True) or f"Chương {order}",
                            url=full_url,
                            order=order
                        ))
                        order += 1

        return NovelDetail(
            id=f"metruyenchu_{slug}",
            title=title,
            translated_title=title,
            author=author,
            translated_author=author,
            cover_url=cover_url,
            description=desc,
            translated_description=desc,
            source_name="Mê Truyện Chữ",
            source_url=url,
            is_chinese_raw=False,
            chapters=chapters
        )

    def get_chapter_content(self, url: str) -> ChapterContent:
        resp = self.session.get(url, timeout=15)
        soup = BeautifulSoup(resp.text, "html.parser")
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        # Clean tags
        for s in soup(["script", "style", "noscript", "iframe"]):
            s.decompose()

        # Chapter Title
        title = "Chương"
        for el in soup.find_all(["div", "h1", "h2", "h3", "p"]):
            text = el.get_text(strip=True)
            if re.match(r"^Chương\s+\d+", text, re.I) and len(text) < 120:
                title = text
                break
        if title == "Chương" and soup.title:
            title = soup.title.get_text().split("-")[0].strip()

        # Paragraphs from <article>
        paragraphs: List[str] = []
        article = soup.find("article")
        if article:
            for p in article.find_all("p"):
                t = p.get_text(strip=True)
                if t and len(t) >= 2 and t != title:
                    paragraphs.append(t)

        # Fallback if no article found
        if not paragraphs:
            for div in soup.find_all("div"):
                classes = div.get("class", [])
                if "main-container" in classes:
                    for p in div.find_all("p"):
                        t = p.get_text(strip=True)
                        if t and len(t) >= 2 and t != title:
                            paragraphs.append(t)
                    if paragraphs:
                        break

        # Prev / Next URLs
        prev_url = None
        next_url = None
        for a in soup.find_all("a", href=True):
            t = a.get_text(strip=True).lower()
            href = a["href"]
            if "chương trước" in t or "chuong truoc" in t:
                prev_url = urljoin(origin, href)
            elif "chương sau" in t or "chuong sau" in t:
                next_url = urljoin(origin, href)

        path_parts = parsed.path.strip("/").split("/")
        novel_slug = path_parts[1] if len(path_parts) > 1 else "novel"
        chap_slug = path_parts[-1] if len(path_parts) > 2 else "chap"

        return ChapterContent(
            novel_id=f"metruyenchu_{novel_slug}",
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
