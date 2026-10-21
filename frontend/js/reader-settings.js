/**
 * Reader Settings & HUD Controller
 */

class ReaderSettingsController {
  constructor() {
    this.settings = storage.settings;
    this.modal = document.getElementById('settings-modal');
    this.progressBar = document.getElementById('reading-progress');
    this.header = document.querySelector('.reader-header');
    this.footerNav = document.querySelector('.reader-footer-nav');
    this.lastScrollY = window.scrollY;
    this.scrollTicking = false;

    this.init();
  }

  init() {
    this.applySettings();
    this.bindEvents();
    this.bindScroll();
  }

  applySettings() {
    document.body.setAttribute('data-theme', this.settings.theme || 'dark');
    
    // Apply CSS variables
    const fontMap = {
      'Literata': "'Literata', serif",
      'Merriweather': "'Merriweather', serif",
      'Be Vietnam Pro': "'Be Vietnam Pro', sans-serif",
      'Plus Jakarta Sans': "'Plus Jakarta Sans', sans-serif"
    };

    const fontStyle = fontMap[this.settings.fontFamily] || "'Literata', serif";
    document.documentElement.style.setProperty('--reader-font', fontStyle);
    document.documentElement.style.setProperty('--reader-size', `${this.settings.fontSize}px`);
    document.documentElement.style.setProperty('--reader-line-height', this.settings.lineHeight);
    document.documentElement.style.setProperty('--reader-max-width', `${this.settings.maxWidth}px`);

    // Sync input values if modal is open
    this.syncModalInputs();
  }

  syncModalInputs() {
    // Theme buttons
    document.querySelectorAll('.theme-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.setTheme === this.settings.theme);
    });

    // Font buttons
    document.querySelectorAll('.font-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.setFont === this.settings.fontFamily);
    });

    // Sliders
    const sizeSlider = document.getElementById('slider-font-size');
    if (sizeSlider) {
      sizeSlider.value = this.settings.fontSize;
      const valDisplay = document.getElementById('val-font-size');
      if (valDisplay) valDisplay.textContent = `${this.settings.fontSize}px`;
    }

    const lineSlider = document.getElementById('slider-line-height');
    if (lineSlider) {
      lineSlider.value = this.settings.lineHeight;
      const valDisplay = document.getElementById('val-line-height');
      if (valDisplay) valDisplay.textContent = this.settings.lineHeight;
    }

    const widthSlider = document.getElementById('slider-max-width');
    if (widthSlider) {
      widthSlider.value = this.settings.maxWidth;
      const valDisplay = document.getElementById('val-max-width');
      if (valDisplay) valDisplay.textContent = `${this.settings.maxWidth}px`;
    }

    // Gemini API Key & Model
    const keyInput = document.getElementById('gemini-api-key');
    if (keyInput) keyInput.value = this.settings.geminiKey || '';

    const modelSelect = document.getElementById('gemini-model-select');
    if (modelSelect) modelSelect.value = this.settings.geminiModel || 'gemini-2.0-flash';

    const backendInput = document.getElementById('custom-backend-url');
    if (backendInput) backendInput.value = this.settings.customBackendUrl || '';

    this.updateKeyStatusBadge();
  }

  updateKeyStatusBadge() {
    const badge = document.getElementById('gemini-status-badge');
    if (!badge) return;
    if (this.settings.geminiKey && this.settings.geminiKey.trim().length > 10) {
      badge.textContent = '✨ Gemini AI Flash';
      badge.className = 'brand-badge';
      badge.style.color = '#10b981';
      badge.style.borderColor = 'rgba(16, 185, 129, 0.4)';
      badge.style.background = 'rgba(16, 185, 129, 0.15)';
    } else {
      badge.textContent = '🤖 AI Dịch 0Đ (Tự Động)';
      badge.className = 'brand-badge';
      badge.style.color = '#10b981';
      badge.style.borderColor = 'rgba(16, 185, 129, 0.4)';
      badge.style.background = 'rgba(16, 185, 129, 0.15)';
    }
  }

  bindEvents() {
    // Open Settings Modal
    document.getElementById('btn-open-settings')?.addEventListener('click', () => {
      this.syncModalInputs();
      this.modal.classList.add('active');
    });

    // Close Settings Modal
    document.getElementById('btn-close-settings')?.addEventListener('click', () => {
      this.modal.classList.remove('active');
    });

    this.modal?.addEventListener('click', (e) => {
      if (e.target === this.modal) this.modal.classList.remove('active');
    });

    // Theme Picker
    document.querySelectorAll('.theme-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const theme = btn.dataset.setTheme;
        storage.saveSettings({ theme });
        this.settings.theme = theme;
        this.applySettings();
      });
    });

    // Font Picker
    document.querySelectorAll('.font-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const fontFamily = btn.dataset.setFont;
        storage.saveSettings({ fontFamily });
        this.settings.fontFamily = fontFamily;
        this.applySettings();
      });
    });

    // Font Size Slider
    document.getElementById('slider-font-size')?.addEventListener('input', (e) => {
      const val = parseInt(e.target.value);
      storage.saveSettings({ fontSize: val });
      this.settings.fontSize = val;
      this.applySettings();
    });

    // Line Height Slider
    document.getElementById('slider-line-height')?.addEventListener('input', (e) => {
      const val = parseFloat(e.target.value);
      storage.saveSettings({ lineHeight: val });
      this.settings.lineHeight = val;
      this.applySettings();
    });

    // Max Width Slider
    document.getElementById('slider-max-width')?.addEventListener('input', (e) => {
      const val = parseInt(e.target.value);
      storage.saveSettings({ maxWidth: val });
      this.settings.maxWidth = val;
      this.applySettings();
    });

    // Save Gemini Key
    document.getElementById('btn-save-gemini')?.addEventListener('click', () => {
      const keyInput = document.getElementById('gemini-api-key');
      const modelSelect = document.getElementById('gemini-model-select');
      const backendInput = document.getElementById('custom-backend-url');
      const newKey = keyInput ? keyInput.value.trim() : '';
      const newModel = modelSelect ? modelSelect.value : 'gemini-2.0-flash';
      const newBackend = backendInput ? backendInput.value.trim().replace(/\/+$/, '') : '';

      storage.saveSettings({ geminiKey: newKey, geminiModel: newModel, customBackendUrl: newBackend });
      this.settings.geminiKey = newKey;
      this.settings.geminiModel = newModel;
      this.settings.customBackendUrl = newBackend;
      this.updateKeyStatusBadge();

      alert('Đã lưu cấu hình cài đặt thành công!');
    });
  }

  bindScroll() {
    window.addEventListener('scroll', () => {
      if (!this.scrollTicking) {
        window.requestAnimationFrame(() => {
          this.handleScroll();
          this.scrollTicking = false;
        });
        this.scrollTicking = true;
      }
    });
  }

  handleScroll() {
    const currentY = window.scrollY;
    const docHeight = document.documentElement.scrollHeight - window.innerHeight;
    
    // Progress calculation
    if (docHeight > 0 && this.progressBar) {
      const pct = Math.min(100, Math.max(0, (currentY / docHeight) * 100));
      this.progressBar.style.width = `${pct}%`;
      
      // Save scroll for current chapter
      if (window.currentChapterUrl) {
        storage.saveScrollPosition(window.currentChapterUrl, pct);
      }
    }

    // Auto-hide HUD on scroll down, show on scroll up
    const isScrollingDown = currentY > this.lastScrollY && currentY > 120;
    if (this.header) {
      this.header.classList.toggle('hud-hidden', isScrollingDown);
    }
    if (this.footerNav) {
      this.footerNav.classList.toggle('hud-hidden', isScrollingDown);
    }

    this.lastScrollY = currentY;
  }
}

// Instantiate controller when DOM is ready
let readerSettings;
document.addEventListener('DOMContentLoaded', () => {
  readerSettings = new ReaderSettingsController();
});
