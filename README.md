# LOCCV

Bản demo tuyển dụng với React và API tìm kiếm mẫu bằng FastAPI. Cần mở hai terminal trong thư mục dự án.

Terminal 1, chạy API Python:

```powershell
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --reload --port 8000
```

Terminal 2, chạy giao diện:

```powershell
npm install
npm run dev
```

Mở địa chỉ Vite hiển thị (thường là `http://127.0.0.1:5173/`). Đăng nhập thử với `demo@loccv.vn` và `Demo1234!`.

Nút **Tìm kiếm** trong `src/main.tsx` gọi `GET /api/jobs?q=...&location=...`. Vite chuyển tiếp yêu cầu này tới FastAPI; hàm `search_jobs` trong `backend/main.py` lọc danh sách việc làm mẫu và trả JSON. Có thể thử API tại `http://127.0.0.1:8000/docs`.

Tài khoản và đăng ký vẫn là bản demo phía trình duyệt. Kiểm tra bản build giao diện: `npm run build`.
