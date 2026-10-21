# 📖 TruyenCuaToi Reader - Trình Đọc Truyện Cá Nhân (Zero-Storage & AI Dịch 0Đ)

Hệ thống đọc truyện cá nhân đa nguồn theo mô hình **On-Demand (Đọc đến đâu - Kéo & Dịch đến đó)**, tối ưu bộ nhớ gần như **0 MB**, sử dụng AI dịch chương tiếng Trung mượt mà với chi phí **hoàn toàn 0 đồng**.

---

## 🎯 1. Triết Lý Thiết Kế (Core Principles)

1. **Zero-Storage (Không tốn ổ cứng/RAM):**
   - Không cào cả bộ truyện về lưu trữ cục bộ.
   - Đọc chương nào -> Kéo text chương đó -> Dịch -> Hiển thị trực tiếp.
   - **Rolling Cache (Bộ nhớ đệm xoay vòng):** Chỉ lưu tạm 2–4 chương (chương hiện tại và các chương kế tiếp để lật trang tức thì). Sang chương mới thì chương cũ tự động giải phóng.
   - Dữ liệu duy nhất lưu lại: **Lịch sử đọc & Bookmark** (chỉ vài KB lưu trong `localStorage`).

2. **Chi phí 0 Đồng (100% Free - Tận dụng Free Tier):**
   - **Bộ dịch AI chính:** Sử dụng **Google Gemini 2.0 Flash / 1.5 Flash API** qua Google AI Studio:
     - Hạn mức miễn phí vĩnh viễn: **15 requests/phút** và **1.500 requests/ngày** (thừa sức đọc 50–100 chương/ngày mà không tốn 1 xu).
     - Tốc độ phản hồi cực nhanh (~1-3 giây/chương), dịch văn phong tiểu thuyết Hán-Việt mượt mà.
   - **Bộ dịch dự phòng (Fallback):** Tích hợp từ điển **Vietphrase** chạy offline nhẹ tênh (< 50MB RAM, 0% CPU) phòng khi mất mạng hoặc chạm quota.

3. **Đa nguồn (Multi-Source Ingestion):**
   - **Nguồn truyện Việt:** Mê Truyện Chữ (Live Server Actions), Truyện Full, Tàng Thư Viện...
   - **Nguồn truyện Tàu (Raw Live):** 69shuba, Biquge... (lấy raw mới nhất từ tác giả, tự động dịch sang tiếng Việt).

---

## ☁️ 2. Hướng Dẫn Triển Khai 24/7 (Phương Án 2: Cloudflare Pages + Cloud Python)

Phương án này giúp bạn đọc truyện mọi lúc mọi nơi trên điện thoại và máy tính, ngay cả khi tắt máy tính ở nhà.

### Bước 1: Đẩy mã nguồn lên GitHub
```bash
git add .
git commit -m "deploy truyencuatoi"
git remote add origin https://github.com/<username>/truyencuatoi.git
git push -u origin main
```

### Bước 2: Deploy Backend lên Render.com (Miễn phí 24/7)
1. Truy cập [render.com](https://render.com) và đăng nhập bằng GitHub.
2. Bấm **New +** -> Chọn **Web Service**.
3. Chọn repository `truyencuatoi`.
4. Render sẽ tự nhận diện file `Dockerfile` và `render.yaml`:
   - **Runtime:** `Docker`
   - **Region:** `Singapore` (gần Việt Nam, tốc độ cao nhất)
   - **Plan:** `Free`
5. Bấm **Deploy Web Service**.
6. Sau 2-3 phút, bạn sẽ nhận được URL Backend tĩnh dạng:
   👉 `https://truyencuatoi-api.onrender.com`

### Bước 3: Deploy Frontend lên Cloudflare Pages
1. Truy cập [dash.cloudflare.com](https://dash.cloudflare.com) -> vào mục **Workers & Pages**.
2. Bấm **Create application** -> Tab **Pages** -> **Connect to Git**.
3. Chọn repo `truyencuatoi`.
4. Điền cấu hình:
   - **Project name:** `truyencuatoi` (hoặc tên bạn thích)
   - **Framework preset:** `None`
   - **Build output directory:** `frontend`
5. Trong mục **Environment variables**:
   - Thêm biến: `BACKEND_API_URL` = `https://truyencuatoi-api.onrender.com` (URL backend Render vừa tạo ở Bước 2).
6. Bấm **Save and Deploy**.
7. Sau 30 giây, Cloudflare Pages sẽ cấp cho bạn tên miền:
   👉 `https://truyencuatoi.pages.dev`

---

## 💻 3. Chạy Cục Bộ (Local Desktop)

Nếu bạn muốn đọc ngay trên máy Linux cá nhân:
```bash
# Khởi động nhanh desktop app
./launch.sh

# Hoặc chạy backend thủ công
python3 run.py
```
Ứng dụng sẽ tự mở cửa sổ độc lập như một ứng dụng Native, tách biệt hoàn toàn với profile Google Chrome chính.

---

## 📂 4. Cấu Trúc Dự Án

```text
TruyenCuaToi/
├── Dockerfile                # Đóng gói container chạy Cloud 24/7
├── render.yaml               # Cấu hình tự động cho Render.com
├── requirements.txt          # Thư viện Python siêu nhẹ
├── run.py                    # Khởi động server (tự nhận $PORT)
├── launch.sh                 # Launcher mở app độc lập trên Linux
├── TruyenCuaToi.desktop      # Phím tắt ứng dụng máy tính
├── backend/                  # FastAPI & Web Scrapers
│   ├── main.py               # API Gateway & static mounts
│   ├── scrapers/             # Scraper MeTruyenChu, TruyenFull, 69shu
│   ├── services/             # BXH thời gian thực, Gemini AI, Vietphrase
│   └── utils/cache.py        # Rolling Cache in-memory
├── frontend/                 # Giao diện PWA Cloudflare Pages
│   ├── _redirects            # Rule proxy ngược /api/* tới Cloud Backend
│   ├── functions/api/        # Cloudflare Pages Edge Worker Proxy
│   ├── index.html            # Giao diện đọc truyện & BXH
│   ├── css/reader.css        # Hệ thống giao diện (Dark, OLED, Sepia)
│   └── js/                   # Bộ điều khiển app & cài đặt
```
