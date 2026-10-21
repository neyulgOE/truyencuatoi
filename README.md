# 📖 Xaulem Reader - Trình Đọc Truyện Cá Nhân (Zero-Storage & AI Dịch 0Đ)

Hệ thống đọc truyện cá nhân đa nguồn theo mô hình **On-Demand (Đọc đến đâu - Kéo & Dịch đến đó)**, tối ưu bộ nhớ gần như **0 MB**, sử dụng AI dịch chương tiếng Trung mượt mà với chi phí **hoàn toàn 0 đồng**.

---

## 🎯 1. Triết Lý Thiết Kế (Core Principles)

1. **Zero-Storage (Không tốn ổ cứng/RAM):**
   - Không cào cả bộ truyện về lưu trữ cục bộ.
   - Đọc chương nào -> Kéo text chương đó -> Dịch -> Hiển thị trực tiếp.
   - **Rolling Cache (Bộ nhớ đệm xoay vòng):** Chỉ lưu tạm 2–3 chương (chương hiện tại và 1–2 chương kế tiếp để lật trang tức thì). Sang chương mới thì chương cũ tự động bị hủy.
   - Dữ liệu duy nhất lưu lại: **Lịch sử đọc & Bookmark** (chỉ vài KB lưu trong `localStorage` hoặc SQLite tí hon).

2. **Chi phí 0 Đồng (100% Free - Tận dụng Free Tier):**
   - **Bộ dịch AI chính:** Sử dụng **Google Gemini 2.0 Flash / 1.5 Flash API** qua Google AI Studio:
     - Hạn mức miễn phí vĩnh viễn: **15 requests/phút** và **1.500 requests/ngày** (thừa sức đọc 50–100 chương/ngày mà không tốn 1 xu).
     - Tốc độ phản hồi cực nhanh (~1-3 giây/chương), dịch văn phong tiểu thuyết Hán-Việt mượt mà.
   - **Bộ dịch dự phòng (Fallback):** Tích hợp từ điển **Vietphrase** chạy offline nhẹ tênh (< 50MB RAM, 0% CPU) phòng khi mất mạng hoặc chạm quota.

3. **Đa nguồn (Multi-Source Ingestion):**
   - **Nguồn truyện Việt:** TruyenFull, Wikidich, Tangthuvien, Metruyenchu... (bóc HTML lấy text sạch không quảng cáo).
   - **Nguồn truyện Tàu (Raw):** 69shu, Biquge, Uukanshu... (lấy raw mới nhất từ tác giả, tự động dịch sang tiếng Việt).

---

## 🏗️ 2. Kiến Trúc Hệ Thống (Architecture)

```mermaid
flowchart TD
    User([Người dùng mở Chương N]) --> Client[Reader App / Web PWA]
    Client -->|Yêu cầu nội dung| API[Backend Service / Gateway]
    
    API --> CheckCache{Có trong Cache tạm?}
    CheckCache -- Có --> Client
    CheckCache -- Chưa --> Crawler[Scraper Module]
    
    Crawler --> SourceSelect{Loại nguồn truyện?}
    SourceSelect -- Web Việt --> ExtractVN[Bóc tách Text tiếng Việt sạch]
    SourceSelect -- Web Tàu Raw --> ExtractCN[Bóc tách Text tiếng Trung]
    
    ExtractCN --> AITranslator[Gemini Flash Free API\n+ Prompt Tiên Hiệp & Bảng Tra Tên]
    AITranslator --> StreamBuffer[Stream chữ / Format Markdown]
    
    ExtractVN --> StreamBuffer
    StreamBuffer --> CacheMem[Rolling Cache\nGiữ tạm 2-3 chương]
    StreamBuffer --> Client
    
    Client -->|Lưu tiến độ đọc| Storage[Local Bookmark / History ~2KB]
```

---

## 🧠 3. Giải Pháp Dịch AI & Xử Lý Văn Phong

### 3.1. System Prompt Tối Ưu Cho Truyện Mạng
Để AI dịch mượt như dịch giả con người, không bị sượng kiểu Google Dịch hay convert thô:

```markdown
Bạn là một dịch giả tiểu thuyết mạng chuyên nghiệp (Tiên hiệp, Huyền huyễn, Đô thị, Kiếm hiệp).
Nhiệm vụ: Dịch đoạn văn tiếng Trung sau sang tiếng Việt chuẩn văn phong truyện mạng.

Yêu cầu:
1. Giữ nguyên các đại từ nhân xưng, danh từ Hán-Việt quen thuộc: Huynh, muội, sư phụ, trưởng lão, đạo hữu, tông môn, công pháp, đan điền...
2. Xưng hô tự nhiên theo bối cảnh: Ta - ngươi, hắn - nàng, lão phu, tiểu bối...
3. Tên người và địa danh phải phiên âm Hán-Việt chuẩn xác.
4. Câu văn trôi chảy, đúng ngữ pháp tiếng Việt, loại bỏ cấu trúc ngữ pháp ngược của tiếng Trung.
5. Chỉ trả về nội dung đã dịch, không thêm lời chào, giải thích hoặc ghi chú ngoài lề.
```

### 3.2. Quản Lý Glossary (Tên riêng / Môn phái)
- Mỗi bộ truyện có một danh sách tên nhân vật, địa danh cốt lõi (ví dụ: *Lý Phù Trần, Thương Lan Tông, Thần Hành Thể*).
- Danh sách này được truyền kèm vào Prompt để đảm bảo từ chương 1 đến chương 1000 tên nhân vật không bị dịch mỗi lúc một kiểu.

---

## 💻 4. Công Nghệ Đề Xuất (Tech Stack)

| Thành phần | Công nghệ lựa chọn | Lý do |
| :--- | :--- | :--- |
| **Giao diện (Frontend)** | **Next.js / React** hoặc **HTML5 + Vanilla CSS/JS (PWA)** | Cực nhẹ, mở trên điện thoại hay PC đều đẹp, cài icon ra màn hình chính như app native. |
| **Backend / Scraper** | **Python (FastAPI + HTTPX + BeautifulSoup)** hoặc **Node.js (Express/Fastify + Cheerio)** | Bóc tách HTML siêu nhanh, quản lý luồng Stream mượt mà. |
| **AI Translation** | **Google Gemini 2.0 Flash (Free Tier)** | 0 đồng, 1500 req/ngày, dịch nhanh ~2s/chương, văn phong Hán Việt xuất sắc. |
| **Lưu trữ** | **IndexedDB / localStorage** (Client-side) | Lưu vị trí chương, độ cuộn màn hình, font chữ; dung lượng < 500KB. |

---

## 📂 5. Cấu Trúc Thư Mục Dự Kiến

```text
Xaulem/
├── README.md                 # Tài liệu kiến trúc và hướng dẫn
├── .env.example              # Khai báo GEMINI_API_KEY (Free)
├── backend/                  # Dịch vụ Backend & Crawler
│   ├── main.py               # API Gateway (FastAPI)
│   ├── scrapers/             # Bộ cào từng trang web
│   │   ├── base.py           # Interface cào truyện
│   │   ├── truyenfull.py     # Cào nguồn Việt
│   │   └── shu69.py          # Cào nguồn Tàu (69shu)
│   ├── services/
│   │   ├── translator.py     # Tích hợp Gemini Flash API
│   │   └── vietphrase.py     # Fallback offline dictionary
│   └── utils/
│       └── cache.py          # Bộ nhớ đệm xoay vòng (LRU)
└── frontend/                 # Giao diện đọc truyện (PWA)
    ├── index.html            # Trang đọc truyện
    ├── css/
    │   └── reader.css        # Giao diện ban đêm (Dark Mode), Sepia, Oled
    └── js/
        ├── app.js            # Logic tải chương, cuộn trang, bookmark
        └── reader-settings.js# Đổi cỡ chữ, đổi màu nền, font chữ
```

---

## 🚀 6. Lộ Trình Triển Khai (Roadmap)

### Giai đoạn 1: Proof of Concept (Cào & Dịch cơ bản)
- [ ] Viết script Python cào thử 1 chương từ `69shu` (Trung) và `TruyenFull` (Việt).
- [ ] Tích hợp API Gemini Flash để dịch trực tiếp đoạn text tiếng Trung sang tiếng Việt.
- [ ] Đánh giá chất lượng dịch và tinh chỉnh Prompt.

### Giai đoạn 2: Backend API & Cơ Chế Pre-fetch (Tải trước)
- [ ] Dựng API lấy mục lục truyện: `GET /api/novel?url=...`
- [ ] Dựng API lấy nội dung chương: `GET /api/chapter?url=...`
- [ ] Xây dựng cơ chế **Pre-fetch**: Khi người dùng đang đọc chương $N$, background tự động kéo và dịch trước chương $N+1$.

### Giai đoạn 3: Giao Diện Trình Đọc (Reader UI)
- [ ] Thiết kế giao diện đọc sách chuẩn: Nền đen OLED, vàng Sepia, trắng xám.
- [ ] Tùy biến font chữ (Merriweather, Bookerly, Inter), khoảng cách dòng, kích cỡ chữ.
- [ ] Tự động lưu vị trí cuộn trang (khi tắt trình duyệt mở lại đọc tiếp ngay đoạn cũ).
- [ ] Thao tác chuyển chương mượt mà bằng phím bấm hoặc chạm mép màn hình.

### Giai đoạn 4: Hoàn Thiện & Tối Ưu
- [ ] Thêm tính năng PWA (cài app lên điện thoại không cần qua App Store/Google Play).
- [ ] Tích hợp Text-To-Speech (Edge TTS miễn phí) để nghe truyện như Audiobook.
