# Hướng dẫn sử dụng và bàn giao LOCCV

## Mở hệ thống hiện tại

Dùng `.\scripts\start_backend.ps1` để chạy, hoặc `.\scripts\start_backend.ps1 -Restart` để nạp lại mã nguồn/cấu hình. Script nhận diện backend của repository theo cổng và command line, không yêu cầu nhập PID. Nếu cổng thuộc ứng dụng khác, script dừng với thông báo để kiểm tra thủ công.

Backend phục vụ bản frontend đã build tại http://127.0.0.1:8000. Trong chế độ phát triển có thể mở Vite tại http://127.0.0.1:5173 sau `npm run dev`. Chỉ chạy một backend trên cổng 8000. Nếu gặp WinError 10048, kiểm tra tiến trình đang nghe cổng bằng `Get-NetTCPConnection -LocalPort 8000 -State Listen`; không mở thêm server trên cùng cổng và không dừng tiến trình chưa xác định.

## Cài đặt từ mã nguồn

Yêu cầu Python 3.13, Node.js 22.12+, một dự án Supabase và API key provider. Từ thư mục repository trên PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
npm ci
Copy-Item .env.example .env
```

Lệnh Copy-Item chỉ dùng khi chưa có .env; không chép đè cấu hình đang sử dụng. Điền `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_CV_BUCKET`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_JOB_DRAFT_MODEL` và `JINA_API_KEY` theo `docs/DEPLOYMENT.md`. Giữ khóa thật bên ngoài Git.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.check_services --setup-storage
npm run build
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

`backend.seed` là lệnh riêng để thêm dữ liệu tin minh họa khi cần. Dữ liệu kiểm thử và fake services không được dùng làm server sản phẩm. Sau sửa .env, restart backend để nạp cấu hình mới.

## Luồng ứng viên

Đăng ký vai trò ứng viên, xác nhận email nếu Supabase yêu cầu, đăng nhập. Cập nhật hồ sơ, tải CV PDF/DOCX hoặc nhập văn bản. Tìm vị trí theo từ khóa, địa điểm, ngành; thử đối chiếu kỹ năng và so sánh tối đa ba tin. Mở chi tiết tin, chọn CV, nhập thư giới thiệu, xác nhận gửi hồ sơ và tùy chọn đồng ý AI. Theo dõi tại Hồ sơ đã nộp; kết quả lỗi AI không làm mất hồ sơ.

PDF tối đa 5 MB, 50 trang; OCR tối đa 5 trang ảnh trong 45 giây. Văn bản cần 30–30.000 ký tự. Với file scan mờ hoặc lỗi dấu, dùng DOCX hoặc nhập nội dung chính xác. CV đã gắn hồ sơ không thể tự xóa qua chức năng xóa CV chưa sử dụng.

## Luồng nhà tuyển dụng

Đăng ký vai trò nhà tuyển dụng, thiết lập doanh nghiệp, tạo tin (truyền thống hoặc có AI gợi ý kỹ năng Jina v3 + tạo JD nháp Gemini) và xác nhận tiêu chí **Bắt buộc / Ưu tiên**. Nhận ứng tuyển hoặc nhập tối đa 10 CV mỗi đợt khi có quyền sử dụng và gửi AI. Một file lỗi không làm mất toàn bộ file hợp lệ trong đợt.

Dashboard của vị trí thống kê toàn bộ hồ sơ theo 5 trạng thái, phân bố đề xuất AI hiện hành và tỷ lệ đồng thuận AI–HR. Mở **Xem phiếu sàng lọc** để đọc đối chiếu từng tiêu chí, trích dẫn nguyên văn và câu hỏi phỏng vấn; phần kiểm chứng cho phép xem văn bản nguồn, snapshot tiêu chí và lưu nhận định/kết luận sàng lọc riêng của HR. Đổi trạng thái hồ sơ bằng danh sách trạng thái; xuất CSV để lưu kết quả. Sửa yêu cầu hoặc tiêu chí tạo revision mới và cần phân tích lại.

## Kiểm tra trước demo

```powershell
.\.venv\Scripts\python.exe -m backend.check_services --setup-storage
.\.venv\Scripts\python.exe -m backend.check_services --test-ai
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm test
npm run build
npx playwright install chromium
$env:LOCCV_E2E_FAKE_AI = "1"
npm run test:e2e
```

`--test-ai`, `backend.evaluate` và `backend.benchmark run/stability` gọi Gemini thật và dùng chung hạn mức ngày (mặc định 20 lượt/ngày UTC, tương ứng 07:00 Việt Nam). Không xóa bảng `ai_usage` hay thay kết quả lỗi bằng kết quả giả.

## Gói cần nộp

- Mã nguồn backend, src, e2e, dependency lockfiles, migration, Dockerfile, render.yaml và .env.example đã loại khóa.
- README, docs/DEPLOYMENT.md, tài liệu này và docs/DEMO.md làm hướng dẫn cài đặt/sử dụng/demo.
- docs/ARCHITECTURE_BRIEF.md là bản đọc trước; docs/ARCHITECTURE.md có sơ đồ chi tiết; docs/PRODUCT_REPORT.md và output/pdf/LOCCV_Bao_cao_san_pham.pdf là báo cáo.
- artifacts/evaluation.json, bộ CV giả lập và video demo chức năng trong artifacts/demo làm minh chứng. Video dùng dịch vụ ngoài giả lập phải được ghi nhãn rõ; chưa thay thế video nghiệm thu cloud thật.
- Chạy `powershell -File scripts/package_submission.ps1` để đóng gói các đường dẫn cho phép vào output/LOCCV_submission.zip. Script không đưa .env, node_modules, .venv, database cá nhân hoặc file log vào gói nộp.

## Các việc nhóm cần hoàn tất trước nghiệm thu chính thức

Bổ sung tên thành viên, lớp và thông tin học phần theo mẫu của giảng viên. Nếu phải nộp link online, triển khai theo `docs/DEPLOYMENT.md` và quay video có dịch vụ thật. Hoàn tất chấm nhãn độc lập 2 người trên `artifacts/benchmark-v2`, chạy `backend.benchmark run/report/stability` và `backend.evaluate` đủ 15/15 CV với Gemini (`gemini-3.5-flash-lite`) rồi cập nhật kết quả vào báo cáo. Chưa được công bố đạt ngưỡng độ chính xác trước khi đủ dữ liệu và kiểm tra điều kiện nghiệm thu.
