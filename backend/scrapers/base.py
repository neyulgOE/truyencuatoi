from abc import ABC, abstractmethod
from typing import List, Optional
from pydantic import BaseModel


class ChapterSummary(BaseModel):
    id: str
    title: str
    translated_title: Optional[str] = None
    url: str
    order: int


class NovelDetail(BaseModel):
    id: str
    title: str
    translated_title: Optional[str] = None
    author: Optional[str] = "Chưa rõ"
    translated_author: Optional[str] = None
    cover_url: Optional[str] = None
    description: Optional[str] = None
    translated_description: Optional[str] = None
    source_name: str
    source_url: str
    is_chinese_raw: bool = False
    chapters: List[ChapterSummary] = []


class ChapterContent(BaseModel):
    novel_id: str
    chapter_id: str
    title: str
    url: str
    paragraphs: List[str]
    raw_text: str
    is_translated: bool = False
    original_language: str = "vi"  # 'zh' or 'vi'
    prev_chapter_url: Optional[str] = None
    next_chapter_url: Optional[str] = None


class BaseScraper(ABC):
    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Check if scraper can handle this URL"""
        pass

    @abstractmethod
    def get_novel_info(self, url: str) -> NovelDetail:
        """Extract novel metadata and table of contents"""
        pass

    @abstractmethod
    def get_chapter_content(self, url: str) -> ChapterContent:
        """Extract text content of a single chapter"""
        pass
