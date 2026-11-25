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

Lệnh Copy-Item chỉ dùng khi chưa có .env; không chép đè cấu hình đang sử dụng. Điền DATABASE_URL, SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_CV_BUCKET và nhóm biến AI theo docs/DEPLOYMENT.md. Giữ khóa thật bên ngoài Git. Chọn AI_PROVIDER=nine_router hoặc gemini; endpoint NineRouter phải là HTTPS kết thúc bằng /v1 và dùng khóa do router tương ứng cấp.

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

Đăng ký vai trò nhà tuyển dụng, thiết lập doanh nghiệp, tạo tin và chọn trọng số tổng 100%. Nhận ứng tuyển hoặc nhập tối đa 10 CV mỗi đợt khi có quyền sử dụng và gửi AI. Một file lỗi không làm mất toàn bộ file hợp lệ trong đợt.

Dashboard của vị trí thống kê toàn bộ hồ sơ theo trạng thái, số kết quả AI hiện hành và phản hồi đối chiếu. Mở Xem giải thích để đọc điểm và bằng chứng; phần kiểm chứng cho phép xem văn bản nguồn, snapshot yêu cầu và lưu điểm/nhận xét riêng. Đổi trạng thái hồ sơ bằng danh sách trạng thái; xuất CSV để lưu kết quả. Sửa yêu cầu hoặc trọng số tạo revision mới và cần phân tích lại.

## Kiểm tra trước demo

```powershell
.\.venv\Scripts\python.exe -m backend.check_services --check-ai-access
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Access check không gọi model tạo nội dung. `--test-ai` và `backend.evaluate` có dùng lượt hạn mức chung. Hiện giữ 20 lượt/ngày; ngày 11/11 bộ đánh giá đã gặp hết hạn mức. 00:00 UTC tương ứng 07:00 Việt Nam là mốc ngày mới. Không tăng hạn mức hoặc sửa bảng quota để vượt lựa chọn của người vận hành.

## Gói cần nộp

- Mã nguồn backend, src, e2e, dependency lockfiles, migration, Dockerfile, render.yaml và .env.example đã loại khóa.
- README, docs/DEPLOYMENT.md, tài liệu này và docs/DEMO.md làm hướng dẫn cài đặt/sử dụng/demo.
- docs/ARCHITECTURE_BRIEF.md là bản đọc trước; docs/ARCHITECTURE.md có sơ đồ chi tiết; docs/PRODUCT_REPORT.md và output/pdf/LOCCV_Bao_cao_san_pham.pdf là báo cáo.
- artifacts/evaluation.json, bộ CV giả lập và video demo chức năng trong artifacts/demo làm minh chứng. Video dùng dịch vụ ngoài giả lập phải được ghi nhãn rõ; chưa thay thế video nghiệm thu cloud thật.
- Chạy `powershell -File scripts/package_submission.ps1` để đóng gói các đường dẫn cho phép vào output/LOCCV_submission.zip. Script không đưa .env, node_modules, .venv, database cá nhân hoặc file log vào gói nộp.

## Các việc nhóm cần hoàn tất trước nghiệm thu chính thức

Bổ sung tên thành viên, lớp và thông tin học phần theo mẫu của giảng viên. Nếu phải nộp link online, triển khai theo DEPLOYMENT và quay video có provider thật khi còn quota. Đánh giá đủ tập CV, lập tập nhãn do người chấm độc lập, ghi model nền thực sự của alias HR-TECH. Chưa được công bố “AI đạt độ chính xác 80%” trước khi đủ dữ liệu và kiểm tra điều kiện targetMet.
