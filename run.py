#!/usr/bin/env python3
import os
import sys
import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    host = os.environ.get("HOST", "0.0.0.0")
    is_prod = os.environ.get("ENV") == "production" or os.environ.get("RENDER") == "true"

    print("=" * 60)
    print(" 📖 Khởi động TruyenCuaToi Reader - Trình Đọc Truyện AI 0Đ")
    print(f" 🚀 Server running at: http://{host}:{port}")
    print("=" * 60)
    uvicorn.run("backend.main:app", host=host, port=port, reload=not is_prod, ws="none")
