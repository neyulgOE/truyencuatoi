from collections import OrderedDict
from typing import Dict, Optional, Any


class RollingChapterCache:
    """
    In-memory rolling cache maintaining only 2-4 chapters per novel.
    Evicts older chapters when reading advances, keeping memory footprint ~0MB.
    """

    def __init__(self, max_chapters_per_novel: int = 4):
        self.max_chapters = max_chapters_per_novel
        # novel_id -> OrderedDict of {chapter_url: chapter_data}
        self._cache: Dict[str, OrderedDict[str, Any]] = {}

    def get(self, novel_id: str, chapter_url: str) -> Optional[Any]:
        if novel_id in self._cache and chapter_url in self._cache[novel_id]:
            # Move to end (most recently accessed)
            self._cache[novel_id].move_to_end(chapter_url)
            return self._cache[novel_id][chapter_url]
        return None

    def put(self, novel_id: str, chapter_url: str, data: Any):
        if novel_id not in self._cache:
            self._cache[novel_id] = OrderedDict()
        
        novel_cache = self._cache[novel_id]
        novel_cache[chapter_url] = data
        novel_cache.move_to_end(chapter_url)

        # Evict oldest if exceeding rolling window
        while len(novel_cache) > self.max_chapters:
            oldest_key, _ = novel_cache.popitem(last=False)

    def clear_novel(self, novel_id: str):
        if novel_id in self._cache:
            del self._cache[novel_id]


chapter_cache = RollingChapterCache(max_chapters_per_novel=4)
