# Báo cáo triển khai và xác minh — 08/11/2026

## Đã triển khai trong mã nguồn

- Hồ sơ và hai vai trò; xác minh token Supabase phía server; vai trò giữ trong database.
- Doanh nghiệp, tạo/sửa/đóng tin, tìm kiếm, phân trang, seed và tin đã lưu.
- Upload/list/xóa CV chưa ứng tuyển; private Storage và signed download đúng quyền.
- Ứng tuyển, chống trùng, đồng ý AI, xét thủ công và lịch sử hồ sơ.
- Nhập tối đa 10 CV/đợt, kết quả riêng từng file; không tạo tài khoản cho CV nhập.
- Gemini structured output, xác minh bằng chứng, điểm có trọng số, cache và revision.
- Hàng đợi bền vững, lease/claim, quota, timeout, retry và phục hồi khi restart.
- Dashboard xếp hạng, giải thích, trạng thái hồ sơ và CSV.
- Migration, RLS PostgreSQL, Docker/Render, CI, tài liệu, generator 15 CV/3 yêu cầu và công cụ đánh giá AI.

## Kết quả đã chạy tại workspace

| Kiểm tra | Kết quả |
|---|---|
| `python -m pytest -q` | 33 passed; SQLite thật, dịch vụ Auth/Storage/AI được thay bằng test double |
| `npm test` | 3 passed; định dạng và giới hạn đầu vào CV, chuẩn hóa yêu cầu |
| `npm run build` | TypeScript và Vite build thành công |
| `npm run test:e2e` | 3 passed; Chromium, frontend build thật + backend/SQLite thật |
| `python -m alembic upgrade head` / `check` | Thành công; không có thay đổi schema chưa đưa vào migration |
| Migration upgrade/downgrade/re-upgrade | Đạt trên DB SQLite tạm riêng |
| PostgreSQL migration SQL offline | Sinh được DDL có RLS và lease; chưa kết nối PostgreSQL thật tại workspace |
| `npm audit` | 0 lỗ hổng được báo cáo ở thời điểm kiểm tra |
| `python -m backend.demo_data` | Đã tạo 15 DOCX giả lập, 3 yêu cầu và nhãn kỳ vọng |

Các ca backend gồm quyền truy cập, token sai, vai trò không thể sửa từ metadata sau khi tạo, file hợp lệ/hỏng/scan/mã hóa/quá lớn, request streamed quá lớn, ứng tuyển trùng, xét thủ công, nhập đợt lỗi, cache, AI timeout/quota/output sai, điểm null khi lỗi, phục hồi lease, revision, CSV, signed URL, bucket public bị từ chối, DB tồn tại sau tạo lại app và metric không báo đạt khi chưa đủ mẫu.

CI được cấu hình chạy lại test backend với PostgreSQL 16 qua service container. Chưa xác minh lần chạy CI trên GitHub trong phiên làm việc này.

Ba E2E:

1. Ứng viên đăng nhập, lưu tin, tải CV, ứng tuyển, xem lịch sử.
2. Nhà tuyển dụng đăng tin, nhập file hợp lệ/hỏng, xem điểm/bằng chứng, cập nhật trạng thái và xuất CSV.
3. Tìm việc trên màn hình 390 px, không tràn ngang và yêu cầu đăng nhập cho trang riêng tư.

Ảnh: `artifacts/candidate-history.png`, `artifacts/recruiter-results.png`, `artifacts/mobile-search.png`. Video WebM nằm trong thư mục từng ca tại `test-results/`. Đây là bằng chứng test với dịch vụ ngoài giả lập, không phải video dịch vụ cloud thật.

## Chưa thể xác minh trên dịch vụ thật

Sau khi chủ dự án bổ sung cấu hình, đã xác minh PostgreSQL Supabase có đủ 8 bảng, RLS, migration mới nhất và bucket CV private. Supabase Auth đã phản hồi thành công; server local đã nhận cấu hình này.

### Chỉ dùng Gemini trực tiếp

- Phân tích CV và embedding hiện gọi trực tiếp Gemini API. NineRouter đã bị loại khỏi runtime, cấu hình mẫu và Render manifest.
- 20 CV thử nghiệm trước đây được đưa vào hàng đợi khi NineRouter còn được chọn; các lần gọi đó bị từ chối. Lịch sử vẫn được giữ và hiển thị như kết quả từ cấu hình cũ, không tự chạy lại.
- Khóa Gemini đang cấu hình tại workspace chưa được xác thực thành công ở lần thử gần nhất (Gemini trả 401). Cần thay bằng API key hợp lệ rồi chạy `python -m backend.check_services --test-ai`; không tuyên bố preflight trực tiếp Gemini đạt cho tới khi lệnh đó thành công.
- Chưa đo mục tiêu xếp hạng ≥80% trên đủ 15 CV; một lần preflight không chứng minh chất lượng toàn bộ tập dữ liệu. Chưa deploy LOCCV lên Render HTTPS hoặc kiểm tra persistence qua redeploy thật. Chưa chạy Docker build vì môi trường hiện tại không có Docker CLI.

Để hoàn tất nghiệm thu online, làm theo [DEPLOYMENT](DEPLOYMENT.md), chạy preflight, đánh giá AI và quay lại hai luồng trên website đã deploy. Không coi 39 test đã qua là bằng chứng đạt chất lượng AI hoặc đã hoàn thành triển khai cloud.

## Giới hạn còn lại

PDF scan/DOC cũ không hỗ trợ; bộ dữ liệu nhỏ và nhân tạo; phụ thuộc quota/model. Chỉ hỗ trợ một process/instance, chưa có hàng đợi phân tán. Chưa có admin, chat, thanh toán hoặc email nghiệp vụ. CSV đã có xử lý công thức nguy hiểm; kết quả AI luôn cần người tuyển dụng xem xét.
