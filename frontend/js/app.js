/**
 * TruyenCuaToi Reader - Main Application Controller
 */

class TruyenCuaToiApp {
  constructor() {
    this.currentNovel = null;
    this.currentChapter = null;
    this.currentChapterIndex = -1;
    this.allChapters = [];
    this.isTTSActive = false;
    this.speechSynth = window.speechSynthesis;
    this.currentUtterance = null;

    // Rankings state
    this.currentRankingSource = 'metruyenchu';
    this.currentRankingType = 'hot';
    this.currentRankingCategory = 0;
    this.currentRankingStatus = 0;
    this.isRankingLoading = false;

    // Table of contents sorting: 'asc' = Chapter 1 to N, 'desc' = Newest to 1
    this.tocSortOrder = 'asc';

    // Active novel in intro modal
    this.activeIntroNovelUrl = null;
    this.activeIntroData = null;

    window.app = this;

    this.dom = {
      brandLink: document.getElementById('brand-link'),
      homeView: document.getElementById('home-view'),
      readerView: document.getElementById('reader-view'),
      inputUrl: document.getElementById('input-novel-url'),
      btnFetch: document.getElementById('btn-fetch-novel'),
      recentShelf: document.getElementById('recent-novels-grid'),
      
      // Rankings Elements
      rankingsSection: document.getElementById('rankings-section'),
      selectRankingSource: document.getElementById('select-ranking-source'),
      rankingsSourceDesc: document.getElementById('rankings-source-desc'),
      btnRefreshRankings: document.getElementById('btn-refresh-rankings'),
      rankingsList: document.getElementById('rankings-list'),
      rankingTabs: document.getElementById('ranking-type-tabs'),
      categoryPills: document.getElementById('category-pills'),
      statusChips: document.getElementById('status-chips'),
      rankingsUpdatedText: document.getElementById('rankings-updated-text'),
      toastContainer: document.getElementById('toast-container'),

      // Novel Intro Modal Elements
      novelIntroModal: document.getElementById('novel-intro-modal'),
      introBackdrop: document.getElementById('intro-backdrop'),
      btnCloseIntro: document.getElementById('btn-close-intro'),
      introCoverImg: document.getElementById('intro-cover-img'),
      introStatusPill: document.getElementById('intro-status-pill'),
      introTransTitle: document.getElementById('intro-trans-title'),
      introOrigTitle: document.getElementById('intro-orig-title'),
      introAuthor: document.getElementById('intro-author'),
      introCategory: document.getElementById('intro-category'),
      introSource: document.getElementById('intro-source'),
      introChapterCount: document.getElementById('intro-chapter-count'),
      introProgressBanner: document.getElementById('intro-progress-banner'),
      introProgressTitle: document.getElementById('intro-progress-title'),
      introProgressSub: document.getElementById('intro-progress-sub'),
      btnIntroReadFirst: document.getElementById('btn-intro-read-first'),
      btnIntroReadContinue: document.getElementById('btn-intro-read-continue'),
      btnContinueSub: document.getElementById('btn-continue-sub'),
      btnIntroOpenTOC: document.getElementById('btn-intro-open-toc'),
      btnIntroBookmark: document.getElementById('btn-intro-bookmark'),
      introBookmarkIcon: document.getElementById('intro-bookmark-icon'),
      introBookmarkText: document.getElementById('intro-bookmark-text'),
      introSynopsisContent: document.getElementById('intro-synopsis-content'),
      btnPreviewViewAll: document.getElementById('btn-preview-view-all'),
      introPreviewList: document.getElementById('intro-preview-list'),

      // Reader View Elements
      novelBannerTitle: document.getElementById('reader-novel-name'),
      chapterStatusTag: document.getElementById('reader-status-tag'),
      chapterTitle: document.getElementById('reader-chapter-title'),
      chapterBody: document.getElementById('reader-body'),
      btnPrevChapter: document.getElementById('btn-prev-chapter'),
      btnNextChapter: document.getElementById('btn-next-chapter'),
      btnOpenTOC: document.getElementById('btn-open-toc'),
      btnBackHome: document.getElementById('btn-back-home'),
      btnTTS: document.getElementById('btn-toggle-tts'),

      // Drawer Elements
      tocDrawer: document.getElementById('toc-drawer'),
      drawerOverlay: document.getElementById('drawer-overlay'),
      btnCloseTOC: document.getElementById('btn-close-toc'),
      btnToggleTOCSort: document.getElementById('btn-toggle-toc-sort'),
      drawerNovelSubtitle: document.getElementById('drawer-novel-subtitle'),
      tocSearchInput: document.getElementById('toc-search-input'),
      tocList: document.getElementById('toc-list'),
      drawerNovelTitle: document.getElementById('drawer-novel-title'),

      // Search Modal Elements
      searchResultsModal: document.getElementById('search-results-modal'),
      searchBackdrop: document.getElementById('search-backdrop'),
      btnCloseSearch: document.getElementById('btn-close-search'),
      searchModalKeyword: document.getElementById('search-modal-keyword'),
      searchModalCount: document.getElementById('search-modal-count'),
      searchModalBody: document.getElementById('search-modal-body')
    };

    this.init();
  }

  init() {
    this.bindEvents();
    this.bindIntroModalEvents();
    this.renderRecentNovels();
    this.initRankings();
    this.checkInitialUrlParams();
  }

  bindEvents() {
    // Brand link: return to home view
    this.dom.brandLink?.addEventListener('click', (e) => {
      e.preventDefault();
      this.showHomeView();
    });

    // Search / Fetch button
    this.dom.btnFetch?.addEventListener('click', () => {
      const url = this.dom.inputUrl.value.trim();
      if (url) this.loadNovelOrChapter(url);
    });

    this.dom.inputUrl?.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        const url = this.dom.inputUrl.value.trim();
        if (url) this.loadNovelOrChapter(url);
      }
    });

    // Sample buttons -> open Novel Intro
    document.querySelectorAll('.btn-sample-novel').forEach(btn => {
      btn.addEventListener('click', () => {
        const url = btn.dataset.url;
        this.dom.inputUrl.value = url;
        this.showNovelIntro(url);
      });
    });

    // Reader Navigation
    this.dom.btnBackHome?.addEventListener('click', () => this.showHomeView());
    this.dom.btnPrevChapter?.addEventListener('click', () => this.navigateChapter(-1));
    this.dom.btnNextChapter?.addEventListener('click', () => this.navigateChapter(1));

    // Drawer / TOC
    this.dom.btnOpenTOC?.addEventListener('click', () => this.openTOC());
    this.dom.btnCloseTOC?.addEventListener('click', () => this.closeTOC());
    this.dom.drawerOverlay?.addEventListener('click', () => this.closeTOC());
    this.dom.btnToggleTOCSort?.addEventListener('click', () => this.toggleTOCSort());
    
    this.dom.tocSearchInput?.addEventListener('input', (e) => {
      this.filterTOC(e.target.value.trim().toLowerCase());
    });

    // Search Modal Close Events
    this.dom.btnCloseSearch?.addEventListener('click', () => this.closeSearchModal());
    this.dom.searchBackdrop?.addEventListener('click', () => this.closeSearchModal());

    // Text to Speech
    this.dom.btnTTS?.addEventListener('click', () => this.toggleTTS());

    // Keyboard Shortcuts
    window.addEventListener('keydown', (e) => {
      // Escape key closes modals/drawers
      if (e.key === 'Escape') {
        if (this.dom.searchResultsModal?.classList.contains('active')) {
          this.closeSearchModal();
          return;
        }
        if (this.dom.novelIntroModal?.classList.contains('active')) {
          this.closeNovelIntro();
          return;
        }
        if (this.dom.tocDrawer?.classList.contains('active')) {
          this.closeTOC();
          return;
        }
      }

      if (this.dom.readerView.style.display !== 'block') return;
      if (['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) return;

      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        this.navigateChapter(-1);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        this.navigateChapter(1);
      }
    });
  }

  bindIntroModalEvents() {
    this.dom.btnCloseIntro?.addEventListener('click', () => this.closeNovelIntro());
    this.dom.introBackdrop?.addEventListener('click', () => this.closeNovelIntro());

    // Option 1: Đọc từ đầu (Chương 1)
    this.dom.btnIntroReadFirst?.addEventListener('click', () => {
      this.closeNovelIntro();
      if (this.allChapters && this.allChapters.length > 0) {
        this.loadChapter(this.allChapters[0].url, 0);
      } else if (this.activeIntroNovelUrl) {
        this.loadNovelAndRead(this.activeIntroNovelUrl, 'first');
      }
    });

    // Option 2: Đọc tiếp (Chương gần nhất / đang đọc dở)
    this.dom.btnIntroReadContinue?.addEventListener('click', () => {
      this.closeNovelIntro();
      const history = storage.getHistory();
      const existing = history.find(h => h.source_url === this.activeIntroNovelUrl);
      if (existing && existing.last_chapter_url) {
        this.loadChapter(existing.last_chapter_url);
      } else if (this.allChapters && this.allChapters.length > 0) {
        this.loadChapter(this.allChapters[0].url, 0);
      } else if (this.activeIntroNovelUrl) {
        this.loadNovelAndRead(this.activeIntroNovelUrl, 'continue');
      }
    });

    // Option 3: Mở mục lục
    this.dom.btnIntroOpenTOC?.addEventListener('click', () => {
      this.closeNovelIntro();
      this.openTOC();
    });

    this.dom.btnPreviewViewAll?.addEventListener('click', () => {
      this.closeNovelIntro();
      this.openTOC();
    });

    // Option 4: Thêm vào / xóa khỏi Tủ Sách
    this.dom.btnIntroBookmark?.addEventListener('click', () => {
      if (this.activeIntroNovelUrl) {
        this.toggleBookmark(this.activeIntroNovelUrl);
      }
    });
  }

  apiUrl(path) {
    const custom = storage?.settings?.customBackendUrl?.trim();
    if (custom) {
      return custom.replace(/\/+$/, '') + path;
    }
    return path;
  }

  checkInitialUrlParams() {
    const params = new URLSearchParams(window.location.search);
    const novelUrl = params.get('novel');
    const chapterUrl = params.get('chapter');
    if (chapterUrl) {
      this.loadChapter(chapterUrl);
    } else if (novelUrl) {
      this.showNovelIntro(novelUrl);
    }
  }

  async loadNovelOrChapter(input) {
    if (!input) return;
    let trimmed = input.trim();

    // Direct book ID support (e.g. 43484, 1384)
    if (/^\d{2,7}$/.test(trimmed)) {
      const novelUrl = `https://www.69shuba.com/book/${trimmed}.htm`;
      await this.showNovelIntro(novelUrl);
      return;
    }

    // Auto prepend https if user pasted a domain without protocol
    if (/^[a-zA-Z0-9-]+\.[a-zA-Z]{2,}\//.test(trimmed) && !trimmed.startsWith('http://') && !trimmed.startsWith('https://')) {
      trimmed = 'https://' + trimmed;
    }

    if (trimmed.startsWith('http://') || trimmed.startsWith('https://')) {
      if (trimmed.includes('/txt/') || trimmed.includes('/chuong-') || trimmed.includes('chapter')) {
        // Direct chapter URL
        await this.loadChapter(trimmed);
      } else {
        // Direct novel URL
        await this.showNovelIntro(trimmed);
      }
    } else {
      // Keyword search across multi-sources!
      await this.searchNovels(trimmed);
    }
  }

  // ==================== MULTI-SOURCE SEARCH VIEW ====================

  async searchNovels(keyword) {
    if (!keyword) return;
    const modal = this.dom.searchResultsModal;
    if (!modal) return;

    modal.classList.add('active');
    document.body.style.overflow = 'hidden';

    if (this.dom.searchModalKeyword) {
      this.dom.searchModalKeyword.textContent = keyword;
    }
    if (this.dom.searchModalCount) {
      this.dom.searchModalCount.textContent = 'Đang tìm kiếm truyện trên các nguồn...';
    }
    if (this.dom.searchModalBody) {
      this.dom.searchModalBody.innerHTML = `
        <div style="padding: 3.5rem 1rem; text-align: center; color: var(--text-muted);">
          <div style="margin: 0 auto 1.25rem; width: 40px; height: 40px; border: 3px solid rgba(255,255,255,0.12); border-top-color: var(--accent); border-radius: 50%; animation: spin 0.8s linear infinite;"></div>
          <div style="font-size: 1.05rem; font-weight: 600; color: var(--text-primary); margin-bottom: 0.35rem;">
            Đang tìm "${this.escapeHtml(keyword)}"
          </div>
          <div style="font-size: 0.85rem; color: var(--text-muted);">
            Tìm kiếm trên Tàng Thư Viện, Truyện Full, 69Shu, Biquge...
          </div>
        </div>
      `;
    }

    try {
      const resp = await fetch(this.apiUrl(`/api/novels/search?q=${encodeURIComponent(keyword)}`));
      if (!resp.ok) throw new Error('Không thể tải kết quả tìm kiếm lúc này');
      const data = await resp.json();

      this.currentSearchResults = data.results || [];

      if (this.dom.searchModalCount) {
        if (data.total > 0) {
          this.dom.searchModalCount.textContent = `Tìm thấy ${data.total} tác phẩm phù hợp trên các nguồn:`;
        } else {
          this.dom.searchModalCount.textContent = `Không tìm thấy truyện phù hợp`;
        }
      }

      this.renderSearchResults(this.currentSearchResults, keyword);
    } catch (err) {
      if (this.dom.searchModalBody) {
        this.dom.searchModalBody.innerHTML = `
          <div style="padding: 2.5rem 1rem; text-align: center; color: #ef4444; background: rgba(239, 68, 68, 0.08); border-radius: 16px;">
            ⚠️ ${this.escapeHtml(err.message)}
          </div>
        `;
      }
    }
  }

  closeSearchModal() {
    this.dom.searchResultsModal?.classList.remove('active');
    document.body.style.overflow = '';
  }

  renderSearchResults(results, searchKeyword = '') {
    if (!this.dom.searchModalBody) return;
    if (!results || results.length === 0) {
      const popularSuggestions = [
        "Đấu Phá Thương Khung", "Đấu La Đại Lục", "Phàm Nhân Tu Tiên", 
        "Kiếm Lai", "Cổ Chân Nhân", "Mục Thần Ký", "Quang Âm Chi Ngoại",
        "Hoàn Mỹ Thế Giới", "Già Thiên", "Ngự Thú Từ Điểm 0", "Chúa Tể Bí Ẩn"
      ];

      this.dom.searchModalBody.innerHTML = `
        <div style="padding: 2.5rem 1.5rem; text-align: center; background: var(--bg-tertiary); border-radius: 20px; border: 1px solid var(--border-color);">
          <div style="font-size: 2.75rem; margin-bottom: 0.75rem;">🔍</div>
          <div style="font-size: 1.2rem; font-weight: 700; color: var(--text-primary); margin-bottom: 0.5rem;">
            Không tìm thấy truyện phù hợp cho "${this.escapeHtml(searchKeyword)}"
          </div>
          <p style="font-size: 0.9rem; max-width: 520px; margin: 0 auto 1.5rem; color: var(--text-secondary); line-height: 1.6;">
            Bạn có thể thử tìm theo các tựa truyện kinh điển đang có sẵn, hoặc dán trực tiếp ID / link truyện từ 69shu, Biquge, Web Việt vào ô bên dưới:
          </p>

          <div style="display: flex; flex-wrap: wrap; gap: 0.5rem; justify-content: center; max-width: 600px; margin: 0 auto 2rem;">
            ${popularSuggestions.map(s => `
              <button 
                type="button" 
                class="category-tab" 
                style="padding: 0.4rem 0.85rem; font-size: 0.82rem; background: var(--bg-secondary); border: 1px solid var(--border-color); cursor: pointer;"
                onclick="app.searchNovels('${this.escapeHtml(s)}')"
              >
                📖 ${this.escapeHtml(s)}
              </button>
            `).join('')}
          </div>

          <div style="max-width: 480px; margin: 0 auto; display: flex; gap: 0.5rem;">
            <input 
              type="text" 
              id="empty-search-direct-input" 
              class="search-input" 
              style="padding: 0.65rem 1rem; font-size: 0.88rem; background: var(--bg-secondary); border: 1px solid var(--border-color); border-radius: 10px; flex: 1;"
              placeholder="Nhập ID (VD: 43484) hoặc dán link truyện..."
            >
            <button 
              type="button" 
              class="btn" 
              style="padding: 0.65rem 1.25rem; font-size: 0.88rem; white-space: nowrap;"
              onclick="const val = document.getElementById('empty-search-direct-input').value.trim(); if(val) { app.closeSearchModal(); app.loadNovelOrChapter(val); }"
            >
              Mở Đọc ⚡
            </button>
          </div>
        </div>
      `;
      return;
    }

    let html = '';
    results.forEach((novel, nIdx) => {
      const cover = novel.cover_url || '/assets/icon-192.png';
      const statusPill = novel.status === 'Hoàn thành' ? 'status-full' : 'status-serial';

      let sourcesHtml = '';
      if (novel.available_sources && novel.available_sources.length > 0) {
        sourcesHtml = `
          <div class="search-sources-box">
            <div class="search-sources-header">
              <span>🌐 Chọn web bạn muốn đọc:</span>
              <small>${novel.available_sources.length} nguồn khả dụng</small>
            </div>
            <div class="search-sources-grid">
              ${novel.available_sources.map((src, sIdx) => `
                <button 
                  type="button"
                  class="btn-search-source" 
                  onclick="app.selectSearchSource(${nIdx}, ${sIdx})"
                  title="${this.escapeHtml(src.desc)}"
                >
                  <div class="source-btn-main">
                    <span>${src.icon}</span>
                    <span>${this.escapeHtml(src.name)}</span>
                  </div>
                  <span class="source-type-pill ${src.source_type === 'Web Việt' ? 'type-web-viet' : 'type-raw-tau'}">
                    ${this.escapeHtml(src.source_type)}
                  </span>
                </button>
              `).join('')}
            </div>
          </div>
        `;
      }

      html += `
        <article class="search-novel-card">
          <div class="search-card-cover" onclick="app.selectSearchSource(${nIdx}, 0)" style="cursor: pointer;">
            <img 
              src="${this.escapeHtml(cover)}" 
              alt="${this.escapeHtml(novel.title_vi)}"
              loading="lazy"
              referrerpolicy="no-referrer"
              onerror="this.src='/assets/icon-192.png'"
            >
          </div>

          <div class="search-card-info">
            <div class="search-titles-row">
              <h3 class="search-card-title-vi" onclick="app.selectSearchSource(${nIdx}, 0)" style="cursor: pointer;">
                ${this.escapeHtml(novel.title_vi)}
              </h3>
              ${novel.title_orig ? `<span class="search-card-title-orig">${this.escapeHtml(novel.title_orig)}</span>` : ''}
            </div>

            <div class="search-meta-row">
              <span>✍️ ${this.escapeHtml(novel.author_vi || novel.author_orig || 'Chưa rõ')}</span>
              <span>•</span>
              <span>🏷️ ${this.escapeHtml(novel.category || 'Tiểu thuyết')}</span>
              <span>•</span>
              <span class="intro-status-pill ${statusPill}" style="padding: 0.15rem 0.5rem; font-size: 0.72rem;">${this.escapeHtml(novel.status)}</span>
              ${novel.latest_chapter ? `<span>• 📖 ${this.escapeHtml(novel.latest_chapter)}</span>` : ''}
            </div>

            <p class="search-desc" title="${this.escapeHtml(novel.description)}">
              ${this.escapeHtml(novel.description || 'Chưa có tóm tắt văn án tác phẩm.')}
            </p>

            ${sourcesHtml}
          </div>
        </article>
      `;
    });

    this.dom.searchModalBody.innerHTML = html;
  }

  selectSearchSource(novelIdx, sourceIdx) {
    const novel = this.currentSearchResults?.[novelIdx];
    if (!novel) return;
    const source = novel.available_sources?.[sourceIdx];
    if (!source) return;

    this.closeSearchModal();

    // Prepare preloaded data with chosen source
    const preloaded = {
      title: novel.title_orig,
      translated_title: novel.title_vi,
      original_title: novel.title_orig,
      author: novel.author_orig,
      translated_author: novel.author_vi,
      cover_url: novel.cover_url,
      description: novel.description,
      translated_description: novel.description,
      category: novel.category,
      category_vn: novel.category,
      status: novel.status,
      status_vn: novel.status,
      source_name: source.name,
      chosen_source: source.id
    };

    // Update current ranking source to reflect chosen source
    if (['tangthuvien', 'truyenfull', '69shu', 'biquge'].includes(source.id)) {
      this.currentRankingSource = source.id;
    }

    this.showNovelIntro(source.url, preloaded);
  }

  // ==================== NOVEL INTRODUCTION VIEW ====================

  async showNovelIntro(novelUrl, preloadedData = null) {
    if (!novelUrl) return;
    this.activeIntroNovelUrl = novelUrl;
    this.activeIntroData = preloadedData;

    const modal = this.dom.novelIntroModal;
    if (!modal) return;

    // Reset and open modal immediately
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';

    // Populate with preloaded data or fallback
    const transTitle = preloadedData?.translated_title || preloadedData?.title || 'Đang tải thông tin...';
    const origTitle = preloadedData?.original_title || preloadedData?.title || '';
    const author = preloadedData?.translated_author || preloadedData?.author || 'Chưa rõ';
    const cat = preloadedData?.category_vn || preloadedData?.category || 'Tiểu thuyết';
    const cover = preloadedData?.cover_url || '/assets/icon-192.png';
    const desc = preloadedData?.translated_description || preloadedData?.description || 'Đang tải tóm tắt & văn án tác phẩm...';
    const statusVn = preloadedData?.status_vn || (preloadedData?.status === '全本' ? 'Hoàn thành' : 'Đang ra');

    if (this.dom.introTransTitle) this.dom.introTransTitle.textContent = transTitle;
    if (this.dom.introOrigTitle) this.dom.introOrigTitle.textContent = origTitle;
    if (this.dom.introAuthor) this.dom.introAuthor.textContent = author;
    if (this.dom.introCategory) this.dom.introCategory.textContent = cat;
    if (this.dom.introCoverImg) this.dom.introCoverImg.src = cover;
    if (this.dom.introSynopsisContent) this.dom.introSynopsisContent.textContent = desc;

    if (this.dom.introStatusPill) {
      this.dom.introStatusPill.textContent = statusVn;
      this.dom.introStatusPill.className = `intro-status-pill ${statusVn === 'Hoàn thành' ? 'status-full' : 'status-serial'}`;
    }

    if (this.dom.introSource) {
      if (preloadedData?.source_name) {
        this.dom.introSource.textContent = preloadedData.source_name;
      } else if (novelUrl.includes('metruyenchu') || this.currentRankingSource === 'metruyenchu') {
        this.dom.introSource.textContent = '⚡ Mê Truyện Chữ';
      } else if (novelUrl.includes('truyenfull') || this.currentRankingSource === 'truyenfull') {
        this.dom.introSource.textContent = '📖 Truyện Full';
      } else if (novelUrl.includes('source=tangthuvien') || this.currentRankingSource === 'tangthuvien') {
        this.dom.introSource.textContent = '🇻🇳 Tàng Thư Viện';
      } else if (novelUrl.includes('source=featured') || this.currentRankingSource === 'featured') {
        this.dom.introSource.textContent = '💎 Tuyển Chọn TruyenCuaToi';
      } else if (novelUrl.includes('source=biquge') || this.currentRankingSource === 'biquge') {
        this.dom.introSource.textContent = '📚 Biquge';
      } else if (novelUrl.includes('69shuba')) {
        this.dom.introSource.textContent = '🌐 69Shu (Raw Live)';
      } else {
        this.dom.introSource.textContent = 'Web Novel';
      }
    }

    if (this.dom.introChapterCount) {
      this.dom.introChapterCount.textContent = 'Đang tải...';
    }

    if (this.dom.introPreviewList) {
      this.dom.introPreviewList.innerHTML = `<div style="grid-column: 1/-1; padding: 1rem; text-align: center; color: var(--text-muted); font-size: 0.85rem;">Đang tải danh sách chương...</div>`;
    }

    // Check reading history
    this.updateReadingProgressUI(novelUrl);
    this.updateIntroBookmarkButton(novelUrl);

    // Fetch full novel metadata & chapter list
    try {
      const resp = await fetch(this.apiUrl('/api/novel/info'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: novelUrl })
      });

      if (!resp.ok) {
        throw new Error('Không thể tải chi tiết truyện');
      }

      const novelInfo = await resp.json();
      this.currentNovel = novelInfo;
      this.allChapters = novelInfo.chapters || [];

      // Ensure chapters start strictly at Chapter 1
      this.normalizeChapterOrder();

      // Update fields with complete scraped data
      if (novelInfo.translated_title && this.dom.introTransTitle) {
        this.dom.introTransTitle.textContent = novelInfo.translated_title;
      }
      if (novelInfo.title && this.dom.introOrigTitle) {
        this.dom.introOrigTitle.textContent = novelInfo.title;
      }
      if ((novelInfo.translated_author || novelInfo.author) && this.dom.introAuthor) {
        this.dom.introAuthor.textContent = novelInfo.translated_author || novelInfo.author;
      }
      if (novelInfo.cover_url && this.dom.introCoverImg) {
        this.dom.introCoverImg.src = novelInfo.cover_url;
      }
      if ((novelInfo.translated_description || novelInfo.description) && this.dom.introSynopsisContent) {
        this.dom.introSynopsisContent.textContent = novelInfo.translated_description || novelInfo.description;
      }
      if (novelInfo.source_name && this.dom.introSource) {
        this.dom.introSource.textContent = novelInfo.source_name;
      }
      if (this.dom.introChapterCount) {
        this.dom.introChapterCount.textContent = `${this.allChapters.length} chương`;
      }

      // Render first 8 preview chapters starting from Chapter 1
      if (this.allChapters.length > 0) {
        this.renderIntroPreviewChapters(this.allChapters.slice(0, 8));
      } else if (this.dom.introPreviewList) {
        this.dom.introPreviewList.innerHTML = `
          <div style="grid-column: 1/-1; padding: 1.5rem 1rem; text-align: center; color: var(--text-muted); background: var(--bg-tertiary); border-radius: 12px;">
            <div style="margin-bottom: 0.5rem;">Nguồn đang bận hoặc truyện chưa có chương công khai.</div>
            <button type="button" class="btn" style="padding: 0.4rem 1rem; font-size: 0.8rem;" onclick="app.showNovelIntro('${this.escapeHtml(novelUrl)}')">Tải Lại 🔄</button>
          </div>
        `;
      }

      // Re-verify progress with newly acquired chapter list
      this.updateReadingProgressUI(novelUrl);

    } catch (e) {
      if (this.dom.introChapterCount) {
        this.dom.introChapterCount.textContent = 'Chưa tải được';
      }
      if (this.dom.introPreviewList) {
        this.dom.introPreviewList.innerHTML = `
          <div style="grid-column: 1/-1; padding: 1.5rem 1rem; text-align: center; color: #ef4444; background: rgba(239, 68, 68, 0.08); border-radius: 12px;">
            <div style="margin-bottom: 0.5rem; font-weight: 600;">⚠️ ${this.escapeHtml(e.message || 'Không thể kết nối đến nguồn truyện')}</div>
            <button type="button" class="btn" style="padding: 0.4rem 1rem; font-size: 0.8rem; background: var(--accent); color: #fff;" onclick="app.showNovelIntro('${this.escapeHtml(novelUrl)}')">Thử Tải Lại 🔄</button>
          </div>
        `;
      }
    }
  }

  closeNovelIntro() {
    this.dom.novelIntroModal?.classList.remove('active');
    document.body.style.overflow = '';
  }

  updateReadingProgressUI(novelUrl) {
    const history = storage.getHistory();
    const existing = history.find(h => h.source_url === novelUrl);

    if (existing && (existing.last_chapter_title || existing.last_chapter_url)) {
      if (this.dom.introProgressTitle) this.dom.introProgressTitle.textContent = 'Tiến độ đọc của bạn';
      if (this.dom.introProgressSub) {
        const titleSnippet = existing.last_chapter_title ? existing.last_chapter_title.slice(0, 45) : 'Chương đã lưu';
        this.dom.introProgressSub.textContent = `Đang đọc dở: ${titleSnippet} • Bấm "Đọc tiếp" để vào ngay.`;
      }
      if (this.dom.btnContinueSub) {
        this.dom.btnContinueSub.textContent = 'Chương đang đọc';
      }
    } else {
      if (this.dom.introProgressTitle) this.dom.introProgressTitle.textContent = 'Trạng thái đọc';
      if (this.dom.introProgressSub) {
        this.dom.introProgressSub.textContent = 'Bạn chưa đọc truyện này lần nào. Hãy bấm "Đọc từ đầu" để bắt đầu!';
      }
      if (this.dom.btnContinueSub) {
        this.dom.btnContinueSub.textContent = 'Chương 1';
      }
    }
  }

  updateIntroBookmarkButton(novelUrl) {
    const history = storage.getHistory();
    const isBookmarked = history.some(h => h.source_url === novelUrl);
    if (this.dom.introBookmarkIcon) {
      this.dom.introBookmarkIcon.textContent = isBookmarked ? '❤️' : '⭐';
    }
    if (this.dom.introBookmarkText) {
      this.dom.introBookmarkText.textContent = isBookmarked ? 'Đã lưu' : 'Tủ sách';
    }
  }

  toggleBookmark(novelUrl) {
    if (!novelUrl) return;
    const history = storage.getHistory();
    const exists = history.some(h => h.source_url === novelUrl);
    if (exists) {
      storage.removeNovel(novelUrl);
      this.showToast('Đã xóa khỏi Tủ Sách');
    } else {
      const novelToSave = this.currentNovel || {
        source_url: novelUrl,
        title: this.dom.introOrigTitle?.textContent || 'Truyện',
        translated_title: this.dom.introTransTitle?.textContent || 'Truyện',
        author: this.dom.introAuthor?.textContent || 'Chưa rõ',
        cover_url: this.dom.introCoverImg?.src || '',
        current_chapter_title: this.allChapters[0]?.title || 'Chương 1',
        current_chapter_url: this.allChapters[0]?.url || novelUrl
      };
      storage.saveNovelProgress(novelToSave);
      this.showToast('✨ Đã lưu vào Tủ Sách của bạn!');
    }
    this.renderRecentNovels();
    this.updateIntroBookmarkButton(novelUrl);
  }

  renderIntroPreviewChapters(chapters) {
    if (!this.dom.introPreviewList) return;
    if (!chapters || chapters.length === 0) {
      this.dom.introPreviewList.innerHTML = `<div style="grid-column: 1/-1; padding: 1rem; text-align: center; color: var(--text-muted); font-size: 0.85rem;">Không có chương</div>`;
      return;
    }

    let html = '';
    chapters.forEach((chap, idx) => {
      const titleDisp = chap.translated_title || chap.title;
      html += `
        <div class="preview-chapter-item" data-url="${this.escapeHtml(chap.url)}" data-index="${idx}" title="${this.escapeHtml(titleDisp)}">
          📖 ${this.escapeHtml(titleDisp)}
        </div>
      `;
    });

    this.dom.introPreviewList.innerHTML = html;

    // Click on preview chapter opens chapter directly
    this.dom.introPreviewList.querySelectorAll('.preview-chapter-item').forEach(item => {
      item.addEventListener('click', () => {
        const url = item.dataset.url;
        const index = parseInt(item.dataset.index);
        this.closeNovelIntro();
        this.loadChapter(url, index);
      });
    });
  }

  async loadNovelAndRead(novelUrl, mode = 'first') {
    this.showLoading('Đang tải danh sách chương & bắt đầu đọc...');
    try {
      const resp = await fetch(this.apiUrl('/api/novel/info'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: novelUrl })
      });
      if (!resp.ok) throw new Error('Không thể tải truyện');

      this.currentNovel = await resp.json();
      this.allChapters = this.currentNovel.chapters || [];
      this.normalizeChapterOrder();

      if (this.allChapters.length === 0) {
        alert('Truyện chưa có chương nào được cập nhật.');
        this.showHomeView();
        return;
      }

      if (mode === 'continue') {
        const history = storage.getHistory();
        const existing = history.find(h => h.source_url === novelUrl);
        if (existing && existing.last_chapter_url) {
          await this.loadChapter(existing.last_chapter_url);
          return;
        }
      }

      // Default: read first chapter (Chapter 1)
      await this.loadChapter(this.allChapters[0].url, 0);
    } catch (e) {
      alert(`Lỗi: ${e.message}`);
      this.showHomeView();
    }
  }

  normalizeChapterOrder() {
    if (!this.allChapters || this.allChapters.length < 2) return;

    // Check if chapters are currently in reverse (newest first)
    const extractNum = (str) => {
      if (!str) return null;
      const m = str.match(/(?:第|Chương|chuong|chap)?\s*(\d+)/i);
      return m ? parseInt(m[1], 10) : null;
    };

    const firstNum = extractNum(this.allChapters[0].title);
    const lastNum = extractNum(this.allChapters[this.allChapters.length - 1].title);

    if (firstNum !== null && lastNum !== null && firstNum > lastNum) {
      this.allChapters.reverse();
      this.allChapters.forEach((ch, idx) => { ch.order = idx + 1; });
    }
  }

  resetReaderScroll() {
    if (document.activeElement && typeof document.activeElement.blur === 'function') {
      document.activeElement.blur();
    }
    try {
      window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
    } catch {}
    window.scrollTo(0, 0);
    document.documentElement.scrollTop = 0;
    document.body.scrollTop = 0;
    if (this.dom.readerView) {
      this.dom.readerView.scrollTop = 0;
    }
  }

  // ==================== CHAPTER READER LOGIC ====================

  async loadChapter(url, knownIndex = -1) {
    this.stopTTS();
    this.resetReaderScroll();
    this.showReaderLoading();
    window.currentChapterUrl = url;

    try {
      const resp = await fetch(this.apiUrl('/api/chapter/read'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Gemini-Key': storage.settings.geminiKey || ''
        },
        body: JSON.stringify({
          url: url,
          gemini_key: storage.settings.geminiKey || '',
          model: storage.settings.geminiModel || 'gemini-2.0-flash',
          glossary: this.currentNovel ? storage.getGlossary(this.currentNovel.id) : {}
        })
      });

      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || 'Không thể tải chương');
      }

      const chapter = await resp.json();
      this.currentChapter = chapter;

      // Deduce chapter index in TOC
      if (knownIndex >= 0) {
        this.currentChapterIndex = knownIndex;
      } else if (this.allChapters.length > 0) {
        this.currentChapterIndex = this.allChapters.findIndex(c => c.url === url);
      }

      // If we don't have the novel TOC yet, fetch it in background
      if (this.allChapters.length === 0 && chapter.novel_id) {
        this.fetchNovelTOCInBackground(url);
      }

      this.renderChapter(chapter);

      // Save reading progress to shelf
      if (this.currentNovel) {
        storage.saveNovelProgress({
          ...this.currentNovel,
          current_chapter_title: chapter.title,
          current_chapter_url: url
        });
        this.renderRecentNovels();
      }

      // Ensure scroll is strictly reset to top of chapter
      this.resetReaderScroll();
      requestAnimationFrame(() => {
        this.resetReaderScroll();
        setTimeout(() => this.resetReaderScroll(), 50);
      });

    } catch (e) {
      this.dom.chapterBody.innerHTML = `
        <div style="padding: 3rem 1rem; text-align: center; color: #ef4444;">
          <h3>⚠️ Không thể tải chương</h3>
          <p style="margin-top: 0.5rem; color: var(--text-secondary);">${this.escapeHtml(e.message)}</p>
          <button class="btn btn-secondary" style="margin-top: 1.5rem;" onclick="app.showHomeView()">Trở về trang chủ</button>
        </div>
      `;
    }
  }

  async fetchNovelTOCInBackground(chapterUrl) {
    try {
      const resp = await fetch(this.apiUrl('/api/novel/info'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: chapterUrl })
      });
      if (resp.ok) {
        this.currentNovel = await resp.json();
        this.allChapters = this.currentNovel.chapters || [];
        this.normalizeChapterOrder();
        this.currentChapterIndex = this.allChapters.findIndex(c => c.url === chapterUrl);
        this.updateNavButtons();
      }
    } catch {}
  }

  renderChapter(chapter) {
    this.dom.homeView.style.display = 'none';
    this.dom.readerView.style.display = 'block';

    // Banner & Titles
    if (this.currentNovel) {
      const displayTitle = this.currentNovel.translated_title
        ? `${this.currentNovel.translated_title} (${this.currentNovel.title})`
        : this.currentNovel.title;
      this.dom.novelBannerTitle.textContent = `📖 ${displayTitle}`;
    } else {
      this.dom.novelBannerTitle.textContent = `📖 TruyenCuaToi Reader`;
    }

    this.dom.chapterTitle.textContent = chapter.title;

    // Status Tag
    if (chapter.provider.includes('gemini')) {
      this.dom.chapterStatusTag.innerHTML = `✨ AI Dịch (${chapter.provider.split(' ')[1] || 'Flash'})`;
      this.dom.chapterStatusTag.style.color = '#10b981';
      this.dom.chapterStatusTag.style.background = 'rgba(16, 185, 129, 0.12)';
    } else if (chapter.provider.includes('neural')) {
      this.dom.chapterStatusTag.innerHTML = `🤖 AI Dịch 0Đ (Tự Động)`;
      this.dom.chapterStatusTag.style.color = '#10b981';
      this.dom.chapterStatusTag.style.background = 'rgba(16, 185, 129, 0.12)';
    } else if (chapter.provider.includes('vietphrase')) {
      this.dom.chapterStatusTag.innerHTML = `⚡ Dịch Vietphrase Thuần Việt (Offline)`;
      this.dom.chapterStatusTag.style.color = '#f59e0b';
      this.dom.chapterStatusTag.style.background = 'rgba(245, 158, 11, 0.12)';
    } else {
      this.dom.chapterStatusTag.innerHTML = `📖 Tiếng Việt Gốc`;
      this.dom.chapterStatusTag.style.color = '#60a5fa';
      this.dom.chapterStatusTag.style.background = 'rgba(96, 165, 250, 0.12)';
    }

    // Body Paragraphs
    let html = '';
    if (chapter.notice) {
      html += `<div class="translation-notice">${this.escapeHtml(chapter.notice)}</div>`;
    }

    if (chapter.paragraphs && Array.isArray(chapter.paragraphs)) {
      chapter.paragraphs.forEach((p, idx) => {
        html += `<p data-p-idx="${idx}">${this.escapeHtml(p)}</p>`;
      });
    }

    // In-flow Bottom Navigation Buttons
    let hasPrev = !!(this.currentChapter?.prev_chapter_url || (this.currentChapterIndex > 0));
    let hasNext = !!(this.currentChapter?.next_chapter_url || (this.currentChapterIndex >= 0 && this.currentChapterIndex < this.allChapters.length - 1));

    html += `
      <div class="chapter-end-nav">
        <button type="button" class="btn btn-secondary" onclick="app.navigateChapter(-1)" ${!hasPrev ? 'disabled' : ''}>
          <span>←</span> <span>Chương trước</span>
        </button>
        <button type="button" class="btn btn-secondary" onclick="app.openTOC()">
          <span>📑</span> <span>Mục lục</span>
        </button>
        <button type="button" class="btn btn-primary" onclick="app.navigateChapter(1)" ${!hasNext ? 'disabled' : ''}>
          <span>Chương sau</span> <span>→</span>
        </button>
      </div>
    `;

    this.dom.chapterBody.innerHTML = html;
    this.updateNavButtons();

    // Reset scroll position immediately and asynchronously to overcome browser scroll anchoring
    this.resetReaderScroll();
    requestAnimationFrame(() => {
      this.resetReaderScroll();
      setTimeout(() => this.resetReaderScroll(), 50);
    });
  }

  updateNavButtons() {
    let hasPrev = false;
    let hasNext = false;

    if (this.currentChapter?.prev_chapter_url) {
      hasPrev = true;
    } else if (this.currentChapterIndex > 0) {
      hasPrev = true;
    }

    if (this.currentChapter?.next_chapter_url) {
      hasNext = true;
    } else if (this.currentChapterIndex >= 0 && this.currentChapterIndex < this.allChapters.length - 1) {
      hasNext = true;
    }

    this.dom.btnPrevChapter.disabled = !hasPrev;
    this.dom.btnNextChapter.disabled = !hasNext;
  }

  navigateChapter(direction) {
    if (this.allChapters.length > 0 && this.currentChapterIndex >= 0) {
      const targetIndex = this.currentChapterIndex + direction;
      if (targetIndex >= 0 && targetIndex < this.allChapters.length) {
        this.loadChapter(this.allChapters[targetIndex].url, targetIndex);
        return;
      }
    }

    if (direction < 0 && this.currentChapter?.prev_chapter_url) {
      this.loadChapter(this.currentChapter.prev_chapter_url);
    } else if (direction > 0 && this.currentChapter?.next_chapter_url) {
      this.loadChapter(this.currentChapter.next_chapter_url);
    }
  }

  // ==================== TABLE OF CONTENTS (TOC) ====================

  openTOC() {
    if (this.currentNovel) {
      this.dom.drawerNovelTitle.textContent = this.currentNovel.translated_title || this.currentNovel.title;
    }
    this.normalizeChapterOrder();
    this.updateTOCSortUI();
    this.renderTOCList(this.allChapters);
    this.dom.tocDrawer.classList.add('active');
    this.dom.drawerOverlay.classList.add('active');
  }

  closeTOC() {
    this.dom.tocDrawer.classList.remove('active');
    this.dom.drawerOverlay.classList.remove('active');
  }

  toggleTOCSort() {
    this.tocSortOrder = this.tocSortOrder === 'asc' ? 'desc' : 'asc';
    this.updateTOCSortUI();
    this.filterTOC(this.dom.tocSearchInput?.value.trim().toLowerCase() || '');
  }

  updateTOCSortUI() {
    if (this.dom.drawerNovelSubtitle) {
      this.dom.drawerNovelSubtitle.textContent = this.tocSortOrder === 'asc' 
        ? 'Thứ tự: Từ Chương 1 trở đi' 
        : 'Thứ tự: Từ chương mới nhất';
    }
    if (this.dom.btnToggleTOCSort) {
      this.dom.btnToggleTOCSort.title = this.tocSortOrder === 'asc' 
        ? 'Đang xếp: Chương 1 → Cuối (Bấm để đảo ngược)' 
        : 'Đang xếp: Mới nhất → Chương 1 (Bấm để đảo ngược)';
    }
  }

  renderTOCList(chapters) {
    if (!chapters || chapters.length === 0) {
      this.dom.tocList.innerHTML = `<li style="padding: 2rem; text-align: center; color: var(--text-muted);">Không có mục lục</li>`;
      return;
    }

    // Apply sort order
    let displayList = [...chapters];
    if (this.tocSortOrder === 'desc') {
      displayList.reverse();
    }

    let html = '';
    displayList.forEach((chap) => {
      const origIndex = this.allChapters.findIndex(c => c.url === chap.url);
      const isCurrent = this.currentChapter && (this.currentChapter.url === chap.url || this.currentChapterIndex === origIndex);
      const titleDisp = chap.translated_title ? `${chap.translated_title} (${chap.title})` : chap.title;
      html += `
        <li class="toc-item ${isCurrent ? 'current' : ''}" data-url="${chap.url}" data-index="${origIndex}">
          <span>${titleDisp}</span>
          <span style="font-size: 0.75rem; color: var(--text-muted);">#${chap.order || origIndex + 1}</span>
        </li>
      `;
    });

    this.dom.tocList.innerHTML = html;

    // Bind item click
    this.dom.tocList.querySelectorAll('.toc-item').forEach(item => {
      item.addEventListener('click', () => {
        const url = item.dataset.url;
        const index = parseInt(item.dataset.index);
        this.closeTOC();
        this.loadChapter(url, index);
      });
    });

    // Scroll current into view
    const currentElem = this.dom.tocList.querySelector('.toc-item.current');
    if (currentElem) {
      currentElem.scrollIntoView({ block: 'center' });
    }
  }

  filterTOC(query) {
    if (!query) {
      this.renderTOCList(this.allChapters);
      return;
    }
    const filtered = this.allChapters.filter(c => 
      c.title.toLowerCase().includes(query) || (c.translated_title && c.translated_title.toLowerCase().includes(query))
    );
    this.renderTOCList(filtered);
  }

  // ==================== TEXT TO SPEECH (TTS) ====================

  toggleTTS() {
    if (!('speechSynthesis' in window)) {
      alert('Trình duyệt của bạn không hỗ trợ Web Speech API.');
      return;
    }

    if (this.isTTSActive) {
      this.stopTTS();
    } else {
      this.startTTS();
    }
  }

  startTTS() {
    const paragraphs = Array.from(this.dom.chapterBody.querySelectorAll('p')).map(p => p.textContent);
    if (paragraphs.length === 0) return;

    this.speechSynth.cancel();
    const fullText = paragraphs.join('.\n\n');
    this.currentUtterance = new SpeechSynthesisUtterance(fullText);

    const voices = this.speechSynth.getVoices();
    const vnVoice = voices.find(v => v.lang.startsWith('vi') || v.name.includes('Vietnamese'));
    if (vnVoice) {
      this.currentUtterance.voice = vnVoice;
    } else {
      this.currentUtterance.lang = 'vi-VN';
    }

    this.currentUtterance.rate = 1.0;
    this.currentUtterance.pitch = 1.0;

    this.currentUtterance.onend = () => {
      this.stopTTS();
    };

    this.currentUtterance.onerror = () => {
      this.stopTTS();
    };

    this.speechSynth.speak(this.currentUtterance);
    this.isTTSActive = true;
    this.dom.btnTTS.classList.add('active');
    this.dom.btnTTS.title = 'Dừng đọc (TTS)';
  }

  stopTTS() {
    if (this.speechSynth) {
      this.speechSynth.cancel();
    }
    this.isTTSActive = false;
    this.currentUtterance = null;
    this.dom.btnTTS?.classList.remove('active');
    if (this.dom.btnTTS) this.dom.btnTTS.title = 'Đọc thành tiếng (TTS)';
  }

  // ==================== VIEW MODES & HELPERS ====================

  showHomeView() {
    this.stopTTS();
    this.dom.readerView.style.display = 'none';
    this.dom.homeView.style.display = 'block';
    this.renderRecentNovels();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  showLoading(text = 'Đang tải...') {
    this.dom.readerView.style.display = 'none';
    this.dom.homeView.style.display = 'block';
  }

  showReaderLoading() {
    this.resetReaderScroll();
    this.dom.homeView.style.display = 'none';
    this.dom.readerView.style.display = 'block';
    this.dom.chapterTitle.textContent = 'Đang tải chương...';
    this.dom.chapterStatusTag.innerHTML = `⏳ Đang tải...`;
    this.dom.chapterBody.innerHTML = `
      <div style="padding: 4rem 1rem; text-align: center; color: var(--text-muted);">
        <div class="skeleton-text skeleton" style="width: 70%; height: 24px; margin: 0 auto 1.5rem;"></div>
        <div class="skeleton-text skeleton" style="width: 90%; height: 16px; margin: 0 auto 1rem;"></div>
        <div class="skeleton-text skeleton" style="width: 85%; height: 16px; margin: 0 auto 1rem;"></div>
        <div class="skeleton-text skeleton" style="width: 80%; height: 16px; margin: 0 auto 1rem;"></div>
      </div>
    `;
  }

  renderRecentNovels() {
    const history = storage.getHistory();
    if (!this.dom.recentShelf) return;

    if (history.length === 0) {
      this.dom.recentShelf.innerHTML = `
        <div style="grid-column: 1 / -1; padding: 2rem; text-align: center; color: var(--text-muted); background: var(--bg-secondary); border-radius: 12px; border: 1px dashed var(--border-color);">
          📖 Chưa có truyện nào trong tủ sách. Dán link hoặc chọn từ Bảng Xếp Hạng bên dưới để bắt đầu!
        </div>
      `;
      return;
    }

    let html = '';
    history.forEach(item => {
      const displayTitle = item.translated_title || item.title;
      const origSubtitle = (item.translated_title && item.translated_title !== item.title)
        ? `<div style="font-size: 0.78rem; color: var(--text-muted); margin-bottom: 0.35rem;">Gốc: ${this.escapeHtml(item.title)}</div>`
        : '';
      const displayAuthor = item.translated_author ? `${item.translated_author} (${item.author})` : (item.author || 'Chưa rõ');
      const readingChapter = item.last_chapter_title ? this.escapeHtml(item.last_chapter_title.slice(0, 24)) + '...' : 'Chương 1';

      html += `
        <div class="novel-card" data-url="${this.escapeHtml(item.source_url)}" title="Bấm để xem giới thiệu & chọn đọc">
          <span class="novel-badge">${this.escapeHtml(item.source_name || 'Web')}</span>
          <h3 class="novel-card-title">${this.escapeHtml(displayTitle)}</h3>
          ${origSubtitle}
          <p class="novel-card-author">Tác giả: ${this.escapeHtml(displayAuthor)}</p>
          <div class="novel-card-meta">
            <span>Đang đọc: ${readingChapter}</span>
            <button class="btn btn-secondary" style="padding: 0.35rem 0.75rem; font-size: 0.8rem;" onclick="event.stopPropagation(); app.showNovelIntro('${this.escapeHtml(item.source_url)}')">Chi tiết</button>
          </div>
        </div>
      `;
    });

    this.dom.recentShelf.innerHTML = html;

    // Click card opens Novel Introduction modal
    this.dom.recentShelf.querySelectorAll('.novel-card').forEach(card => {
      card.addEventListener('click', () => {
        const url = card.dataset.url;
        const historyItem = storage.getHistory().find(h => h.source_url === url);
        this.showNovelIntro(url, historyItem);
      });
    });
  }

  // ==================== RANKINGS / LEADERBOARD LOGIC ====================

  async initRankings() {
    this.renderCategoryPills();
    this.bindRankingEvents();
    await this.fetchRankings(false);
  }

  renderCategoryPills() {
    const categories = [
      { id: 0, vn: "Tất cả", icon: "✨" },
      { id: 1, vn: "Huyền Huyễn", icon: "⚡" },
      { id: 2, vn: "Tiên Hiệp", icon: "🗡️" },
      { id: 9, vn: "Đô Thị", icon: "🏙️" },
      { id: 8, vn: "Đồng Nhân", icon: "🪄" },
      { id: 6, vn: "Khoa Huyễn", icon: "🚀" },
      { id: 5, vn: "Võng Du", icon: "🎮" },
      { id: 3, vn: "Ngôn Tình", icon: "🌸" },
      { id: 4, vn: "Lịch Sử", icon: "📜" },
      { id: 11, vn: "Xuyên Không", icon: "🌀" },
      { id: 7, vn: "Huyền Nghi", icon: "🕵️" },
    ];

    if (!this.dom.categoryPills) return;

    let html = '';
    categories.forEach(cat => {
      const isActive = cat.id === this.currentRankingCategory;
      html += `
        <button class="category-pill ${isActive ? 'active' : ''}" data-cat="${cat.id}">
          <span>${cat.icon}</span>
          <span>${cat.vn}</span>
        </button>
      `;
    });

    this.dom.categoryPills.innerHTML = html;

    // Bind category clicks
    this.dom.categoryPills.querySelectorAll('.category-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        const catId = parseInt(btn.dataset.cat);
        if (catId === this.currentRankingCategory) return;
        this.currentRankingCategory = catId;
        this.dom.categoryPills.querySelectorAll('.category-pill').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        this.fetchRankings(false);
      });
    });
  }

  bindRankingEvents() {
    // Source dropdown change
    this.dom.selectRankingSource?.addEventListener('change', (e) => {
      this.currentRankingSource = e.target.value;

      // Update subtitle based on source
      if (this.dom.rankingsSourceDesc) {
        if (this.currentRankingSource === 'metruyenchu') {
          this.dom.rankingsSourceDesc.textContent = 'Bảng xếp hạng thời gian thực từ Mê Truyện Chữ: nhiều lượt đọc, đề cử, mới nổi, đánh giá cao.';
        } else if (this.currentRankingSource === 'tangthuvien') {
          this.dom.rankingsSourceDesc.textContent = 'Kho tàng tiểu thuyết dịch & convert kinh điển, tiên hiệp, huyền huyễn hàng đầu Việt Nam từ Tàng Thư Viện.';
        } else if (this.currentRankingSource === 'truyenfull') {
          this.dom.rankingsSourceDesc.textContent = 'Bảng xếp hạng tiểu thuyết đọc nhiều nhất trên các diễn đàn đọc truyện Việt Nam: Ngôn tình, tiên hiệp, huyền huyễn.';
        } else if (this.currentRankingSource === 'featured') {
          this.dom.rankingsSourceDesc.textContent = 'Tuyển tập những siêu phẩm tiểu thuyết đỉnh cao được cộng đồng độc giả Việt Nam yêu thích và đánh giá cao nhất.';
        } else if (this.currentRankingSource === 'biquge') {
          this.dom.rankingsSourceDesc.textContent = 'Kho tiểu thuyết kinh điển Biquge: Tiên hiệp, đô thị, huyền huyễn, võng du nổi tiếng mọi thời đại.';
        } else {
          this.dom.rankingsSourceDesc.textContent = 'Khám phá truyện hot nhất thời gian thực từ 69Shuba Live. Tên gốc giữ chuẩn kèm bản dịch tiếng Việt, đọc và dịch tức thì.';
        }
      }

      this.fetchRankings(false);
    });

    // Refresh button
    this.dom.btnRefreshRankings?.addEventListener('click', () => {
      this.fetchRankings(true);
    });

    // Ranking tabs
    this.dom.rankingTabs?.querySelectorAll('.ranking-tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const type = btn.dataset.type;
        if (type === this.currentRankingType) return;
        this.currentRankingType = type;
        this.dom.rankingTabs.querySelectorAll('.ranking-tab-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        this.fetchRankings(false);
      });
    });

    // Status chips
    this.dom.statusChips?.querySelectorAll('.status-chip').forEach(chip => {
      chip.addEventListener('click', () => {
        const st = parseInt(chip.dataset.status);
        if (st === this.currentRankingStatus) return;
        this.currentRankingStatus = st;
        this.dom.statusChips.querySelectorAll('.status-chip').forEach(c => c.classList.remove('active'));
        chip.classList.add('active');
        this.fetchRankings(false);
      });
    });
  }

  async fetchRankings(forceRefresh = false) {
    if (this.isRankingLoading) return;
    this.isRankingLoading = true;

    // Visual loading state
    const refreshIcon = this.dom.btnRefreshRankings?.querySelector('.refresh-icon');
    const refreshText = this.dom.btnRefreshRankings?.querySelector('span:last-child');
    if (refreshIcon) refreshIcon.classList.add('spinning');
    if (refreshText) refreshText.textContent = forceRefresh ? 'Đang cập nhật...' : 'Đang tải...';

    // Skeleton loading in list
    this.renderRankingsSkeleton();

    try {
      const url = this.apiUrl(`/api/rankings?source=${this.currentRankingSource}&type=${this.currentRankingType}&category=${this.currentRankingCategory}&status=${this.currentRankingStatus}&refresh=${forceRefresh}`);
      const resp = await fetch(url);
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || 'Không thể tải bảng xếp hạng');
      }

      const data = await resp.json();
      this.renderRankings(data);

      if (this.dom.rankingsUpdatedText) {
        const cacheNotice = data.is_cached ? ' (Bản lưu)' : '';
        this.dom.rankingsUpdatedText.textContent = `Cập nhật: ${data.updated_at}${cacheNotice}`;
      }

      if (forceRefresh) {
        this.showToast(`✨ Đã cập nhật bảng xếp hạng ${data.ranking_title} mới nhất!`);
      }
    } catch (e) {
      if (this.dom.rankingsList) {
        this.dom.rankingsList.innerHTML = `
          <div style="padding: 3rem 1rem; text-align: center; color: var(--text-muted); background: var(--bg-tertiary); border-radius: 16px;">
            <p style="color: #ef4444; font-weight: 600; margin-bottom: 0.5rem;">⚠️ Lỗi kết nối bảng xếp hạng</p>
            <p style="font-size: 0.88rem; margin-bottom: 1.25rem;">${this.escapeHtml(e.message)}</p>
            <button class="btn btn-secondary" onclick="app.fetchRankings(true)">Thử lại ngay</button>
          </div>
        `;
      }
      this.showToast(`⚠️ Không thể cập nhật BXH: ${e.message}`);
    } finally {
      if (refreshIcon) refreshIcon.classList.remove('spinning');
      if (refreshText) refreshText.textContent = 'Cập nhật BXH';
      this.isRankingLoading = false;
    }
  }

  renderRankingsSkeleton() {
    if (!this.dom.rankingsList) return;
    let html = '';
    for (let i = 0; i < 5; i++) {
      html += `<div class="skeleton-card"></div>`;
    }
    this.dom.rankingsList.innerHTML = html;
  }

  renderRankings(data) {
    if (!this.dom.rankingsList) return;

    if (!data.items || data.items.length === 0) {
      this.dom.rankingsList.innerHTML = `
        <div style="padding: 3.5rem 1rem; text-align: center; color: var(--text-muted); background: var(--bg-tertiary); border-radius: 16px;">
          📖 Chưa có truyện nào trong bảng xếp hạng này. Hãy thử chọn thể loại khác!
        </div>
      `;
      return;
    }

    let html = '';
    this.currentRankingsItems = data.items || [];
    this.currentRankingsItems.forEach((item, index) => {
      let rankClass = '';
      let crownOrIcon = '';
      if (item.rank === 1) {
        rankClass = 'rank-top-1';
        crownOrIcon = '<span class="rank-icon">👑</span>';
      } else if (item.rank === 2) {
        rankClass = 'rank-top-2';
        crownOrIcon = '<span class="rank-icon">⭐</span>';
      } else if (item.rank === 3) {
        rankClass = 'rank-top-3';
        crownOrIcon = '<span class="rank-icon">🥉</span>';
      }

      const coverImg = item.cover_url || '/assets/icon-192.png';
      const statusClass = item.status_vn === 'Hoàn thành' ? 'status-full' : 'status-serial';
      const latestChapText = item.translated_latest_chapter || item.latest_chapter || 'Mới cập nhật';

      html += `
        <article class="ranking-card ${rankClass}" data-url="${this.escapeHtml(item.url)}">
          <div class="rank-badge">
            <span class="rank-number">#${item.rank}</span>
            ${crownOrIcon}
          </div>

          <div class="ranking-cover-wrapper" onclick="app.showNovelIntroFromRankings(${index})">
            <img 
              src="${this.escapeHtml(coverImg)}" 
              alt="${this.escapeHtml(item.translated_title || item.original_title)}"
              loading="lazy"
              referrerpolicy="no-referrer"
              onerror="this.src='/assets/icon-192.png'"
            >
            <span class="cover-status-tag ${statusClass}">
              ${this.escapeHtml(item.status_vn)}
            </span>
          </div>

          <div class="ranking-info-wrapper">
            <div class="ranking-titles-row">
              <h3 class="ranking-orig-title" onclick="app.showNovelIntroFromRankings(${index})">
                ${this.escapeHtml(item.original_title)}
              </h3>
              <span class="ranking-trans-badge" title="Tên dịch tiếng Việt chuẩn">
                <span class="trans-flag">🇻🇳</span>
                <span class="trans-text">${this.escapeHtml(item.translated_title)}</span>
              </span>
            </div>

            <div class="ranking-meta-row">
              <span class="meta-author" title="Tác giả">✍️ ${this.escapeHtml(item.author)} <small>(${this.escapeHtml(item.translated_author)})</small></span>
              <span class="meta-dot">•</span>
              <span class="meta-category">🏷️ ${this.escapeHtml(item.category_vn || item.category)}</span>
              <span class="meta-dot">•</span>
              <span class="meta-metric">🔥 ${this.escapeHtml(item.hot_metric || 'Hot')}</span>
            </div>

            <p class="ranking-desc" title="${this.escapeHtml(item.translated_description || item.description)}">
              ${this.escapeHtml(item.translated_description || item.description)}
            </p>

            <div class="ranking-footer-row">
              <div class="ranking-latest-chapter" title="${this.escapeHtml(item.latest_chapter || '')}">
                <span>📖 ${this.escapeHtml(latestChapText)}</span>
              </div>
              <div class="ranking-actions">
                <button class="btn btn-sm btn-toc" onclick="app.viewNovelTOC('${this.escapeHtml(item.url)}')" title="Xem mục lục truyện">
                  <span>📑 Mục lục</span>
                </button>
                <button class="btn btn-sm btn-read-now" onclick="app.showNovelIntroFromRankings(${index})" title="Xem giới thiệu & chọn đọc">
                  <span>⚡ Chi tiết & Đọc</span>
                </button>
              </div>
            </div>
          </div>
        </article>
      `;
    });

    this.dom.rankingsList.innerHTML = html;
  }

  showNovelIntroFromRankings(idx) {
    const item = this.currentRankingsItems?.[idx];
    if (item) {
      this.showNovelIntro(item.url, item);
    }
  }

  async viewNovelTOC(novelUrl) {
    this.showReaderLoading();
    try {
      const resp = await fetch(this.apiUrl('/api/novel/info'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: novelUrl })
      });
      if (!resp.ok) {
        throw new Error('Không thể tải mục lục truyện');
      }

      this.currentNovel = await resp.json();
      this.allChapters = this.currentNovel.chapters || [];
      this.normalizeChapterOrder();
      
      // Save progress to shelf
      storage.saveNovelProgress({
        ...this.currentNovel,
        current_chapter_title: this.allChapters[0]?.title || '',
        current_chapter_url: this.allChapters[0]?.url || ''
      });
      this.renderRecentNovels();

      // Open TOC drawer on Home view
      this.showHomeView();
      this.openTOC();
    } catch (e) {
      alert(`Lỗi: ${e.message}`);
      this.showHomeView();
    }
  }

  showToast(message, duration = 3200) {
    if (!this.dom.toastContainer) return;

    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.innerHTML = `<span>🔔</span><span>${this.escapeHtml(message)}</span>`;
    this.dom.toastContainer.appendChild(toast);

    requestAnimationFrame(() => {
      toast.classList.add('show');
    });

    setTimeout(() => {
      toast.classList.remove('show');
      setTimeout(() => {
        toast.remove();
      }, 300);
    }, duration);
  }

  escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }
}

// Global App Instance & Compatibility Aliases
const XaulemApp = TruyenCuaToiApp;
window.TruyenCuaToiApp = TruyenCuaToiApp;
window.XaulemApp = TruyenCuaToiApp;

let app;
document.addEventListener('DOMContentLoaded', () => {
  app = new TruyenCuaToiApp();
  window.app = app;
});
