/**
 * LocalStorage Manager for TruyenCuaToi Reader
 * Stores Reading History, Bookmarks, UI Settings, Gemini Key, and Backend URL.
 */

const STORAGE_KEYS = {
  SETTINGS: 'truyencuatoi_settings',
  HISTORY: 'truyencuatoi_history',
  BOOKMARKS: 'truyencuatoi_bookmarks',
  GLOSSARY: 'truyencuatoi_glossary'
};

const LEGACY_STORAGE_KEYS = {
  SETTINGS: 'xaulem_settings',
  HISTORY: 'xaulem_history',
  BOOKMARKS: 'xaulem_bookmarks',
  GLOSSARY: 'xaulem_glossary'
};

const DEFAULT_SETTINGS = {
  theme: 'dark',
  fontFamily: 'Literata',
  fontSize: 19,
  lineHeight: 1.85,
  maxWidth: 820,
  geminiKey: '',
  geminiModel: 'gemini-2.0-flash',
  autoPrefetch: true,
  customBackendUrl: ''
};

class StorageService {
  constructor() {
    this.settings = this.loadSettings();
  }

  loadSettings() {
    try {
      let data = localStorage.getItem(STORAGE_KEYS.SETTINGS);
      if (!data) {
        // Automatic migration from legacy xaulem settings
        const legacyData = localStorage.getItem(LEGACY_STORAGE_KEYS.SETTINGS);
        if (legacyData) {
          data = legacyData;
          localStorage.setItem(STORAGE_KEYS.SETTINGS, legacyData);
        }
      }
      return data ? { ...DEFAULT_SETTINGS, ...JSON.parse(data) } : { ...DEFAULT_SETTINGS };
    } catch {
      return { ...DEFAULT_SETTINGS };
    }
  }

  saveSettings(newSettings) {
    this.settings = { ...this.settings, ...newSettings };
    localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(this.settings));
    return this.settings;
  }

  // Reading History (Recent Novels)
  getHistory() {
    try {
      let data = localStorage.getItem(STORAGE_KEYS.HISTORY);
      if (!data) {
        const legacyData = localStorage.getItem(LEGACY_STORAGE_KEYS.HISTORY);
        if (legacyData) {
          data = legacyData;
          localStorage.setItem(STORAGE_KEYS.HISTORY, legacyData);
        }
      }
      return data ? JSON.parse(data) : [];
    } catch {
      return [];
    }
  }

  saveNovelProgress(novel) {
    if (!novel || !novel.id) return;
    let history = this.getHistory();
    // remove existing if present
    history = history.filter(item => item.id !== novel.id);
    // add to front
    history.unshift({
      id: novel.id,
      title: novel.title,
      translated_title: novel.translated_title || null,
      author: novel.author,
      translated_author: novel.translated_author || null,
      source_name: novel.source_name,
      source_url: novel.source_url,
      cover_url: novel.cover_url,
      last_chapter_title: novel.current_chapter_title || '',
      last_chapter_url: novel.current_chapter_url || '',
      updated_at: Date.now()
    });
    // keep max 20
    if (history.length > 20) history = history.slice(0, 20);
    localStorage.setItem(STORAGE_KEYS.HISTORY, JSON.stringify(history));
  }

  // Scroll Position
  getScrollPosition(chapterUrl) {
    try {
      return parseFloat(localStorage.getItem(`scroll_${chapterUrl}`)) || 0;
    } catch {
      return 0;
    }
  }

  saveScrollPosition(chapterUrl, percentage) {
    if (!chapterUrl) return;
    try {
      localStorage.setItem(`scroll_${chapterUrl}`, percentage.toFixed(2));
    } catch {}
  }

  // Glossary
  getGlossary(novelId) {
    try {
      const data = localStorage.getItem(`${STORAGE_KEYS.GLOSSARY}_${novelId}`);
      return data ? JSON.parse(data) : {};
    } catch {
      return {};
    }
  }

  saveGlossary(novelId, glossaryObj) {
    if (!novelId) return;
    localStorage.setItem(`${STORAGE_KEYS.GLOSSARY}_${novelId}`, JSON.stringify(glossaryObj));
  }
}

const storage = new StorageService();
