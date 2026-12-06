# LOCCV — Tuyển dụng và lọc CV bằng AI

React/TypeScript + FastAPI, Supabase Auth/PostgreSQL/Storage, Gemini API trực tiếp với kết quả JSON được xác minh. Hai luồng: ứng viên ứng tuyển và nhà tuyển dụng nhận/nhập CV để phân tích, xếp hạng và xem bằng chứng.

## Chạy trên Windows

Yêu cầu Python 3.13 và Node.js 22.12+ (Node 22 được dùng khi deploy). Mở PowerShell tại thư mục repository:

```powershell
python -m venv .venv
./.venv/Scripts/Activate.ps1
python -m pip install -r backend/requirements-dev.txt
npm ci
Copy-Item .env.example .env
```

Điền các biến Supabase và `GEMINI_API_KEY` trong `.env`. Phân tích CV và embedding đều gọi Gemini API trực tiếp; không hỗ trợ NineRouter. Xem [hướng dẫn dịch vụ và deploy](docs/DEPLOYMENT.md). Không có tài khoản demo hardcode; đăng ký qua Supabase Auth. Không có fallback AI giả khi thiếu key.

```powershell
python -m alembic upgrade head
python -m backend.seed
python -m backend.check_services --setup-storage
python -m uvicorn backend.main:app --reload --port 8000 --no-access-log
```

Terminal thứ hai:

```powershell
npm run dev
```

Mở `http://127.0.0.1:5173`. Swagger: `http://127.0.0.1:8000/docs`. Nếu chưa có credentials, vẫn có thể xem/tìm tin seed bằng SQLite local; đăng nhập, lưu file và AI sẽ báo chưa cấu hình. Production bắt buộc PostgreSQL và các biến dịch vụ.

Trên macOS/Linux, dùng `source .venv/bin/activate` thay cho Activate.ps1. Các lệnh sau khi activate giữ nguyên.

## Chức năng

- Ứng viên: đăng ký/đăng nhập, hồ sơ, CV, tìm/lưu việc, ứng tuyển, theo dõi trạng thái.
- Nhà tuyển dụng: doanh nghiệp, tạo/sửa/đóng tin, nhận hồ sơ, nhập tối đa 10 CV mỗi đợt, chấm điểm, giải thích, trạng thái và CSV.
- File PDF có văn bản/DOCX tối đa 5 MB, PDF tối đa 50 trang và tối đa 30.000 ký tự; không hỗ trợ DOC, OCR hoặc PDF mã hóa.
- AI theo đồng ý của người dùng; tiêu chí kỹ năng/kinh nghiệm/dự án với trọng số mặc định 50/30/20. Yêu cầu mới tách kết quả mới, lỗi AI không thành điểm 0.
- Dữ liệu và hàng đợi lưu DB, CV private, URL tải 60 giây. Một process/worker; chưa hỗ trợ scale nhiều replica.

## Kiểm thử

```powershell
python -m pytest -q
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Playwright chạy frontend đã build với backend/SQLite thật và dịch vụ ngoài giả lập **chỉ trong test server**. Không deploy `backend.tests.e2e_server`. Test không cần khóa hoặc tài khoản cloud, không đo chất lượng Gemini. Video/screenshot nằm trong `test-results/` và `artifacts/`.

Tạo dữ liệu và đo AI thật:

```powershell
python -m backend.demo_data
python -m backend.evaluate
```

Lệnh đầu tạo 15 CV DOCX giả lập + 3 yêu cầu tuyển dụng + nhãn kỳ vọng trong `artifacts/synthetic`. Lệnh sau cần API key của provider đã chọn, gọi AI thật và ghi `artifacts/evaluation.json`; hỗ trợ chạy lại bằng kết quả cache, tách riêng provider/endpoint/model. Mục tiêu xếp hạng ≥80% cặp so sánh và đủ độ bao phủ; không báo đạt nếu chưa chạy thực tế.

## Build và triển khai

`npm run build` tạo `dist`. Backend phục vụ `dist` và API cùng origin. Dockerfile/`render.yaml` chuẩn bị deploy Render với Supabase PostgreSQL + private Storage; xem [DEPLOYMENT](docs/DEPLOYMENT.md).

Tài liệu: [kế hoạch](PLAN.md), [kiến trúc và sơ đồ dữ liệu](docs/ARCHITECTURE.md), [báo cáo xác minh](docs/VERIFICATION.md), [kịch bản demo](docs/DEMO.md).
