from backend.scrapers.base import BaseScraper, NovelDetail, ChapterContent
from backend.scrapers.shu69 import Shu69Scraper
from backend.scrapers.novel85 import EightFiveNovelScraper
from backend.scrapers.metruyenchu import MeTruyenChuScraper
from backend.scrapers.truyenfull import TruyenFullScraper
from backend.scrapers.generic import GenericScraper


class ScraperManager:
    def __init__(self):
        self.scrapers: list[BaseScraper] = [
            Shu69Scraper(),
            EightFiveNovelScraper(),
            MeTruyenChuScraper(),
            TruyenFullScraper(),
            GenericScraper(),
        ]

    def get_scraper(self, url: str) -> BaseScraper:
        for scraper in self.scrapers:
            if scraper.can_handle(url):
                return scraper
        return self.scrapers[-1]  # Generic fallback

    def get_novel_info(self, url: str) -> NovelDetail:
        scraper = self.get_scraper(url)
        return scraper.get_novel_info(url)

    def get_chapter_content(self, url: str) -> ChapterContent:
        scraper = self.get_scraper(url)
        return scraper.get_chapter_content(url)


scraper_manager = ScraperManager()
