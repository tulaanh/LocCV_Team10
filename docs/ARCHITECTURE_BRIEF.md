# Bản đọc trước kiến trúc hệ thống LOCCV

Nhóm 10 · Cập nhật ngày 06 tháng 12 năm 2026

LOCCV là hệ thống tuyển dụng có AI hỗ trợ gợi ý kỹ năng/việc làm, soạn thảo JD nháp và sàng lọc CV theo tiêu chí. Hệ thống phục vụ hai vai trò: ứng viên và nhà tuyển dụng. AI cung cấp mức đáp ứng từng tiêu chí, trích dẫn nguyên văn, điểm mạnh/rủi ro và câu hỏi phỏng vấn gợi ý; nhà tuyển dụng quyết định trạng thái hồ sơ. Phiên bản hiện tại phù hợp trình diễn đồ án và thử nghiệm có kiểm soát; chưa công bố chứng nhận độ chính xác tuyển dụng trên dữ liệu thị trường thực tế.

## 1 Những thành phần cần nhớ

- **Frontend (React 19, TypeScript, Vite)**: cung cấp giao diện khám phá việc làm, Career Lab, Career Onboarding, hồ sơ nghề nghiệp, gợi ý việc làm Dành cho bạn, nộp hồ sơ, quản lý tuyển dụng, đăng tin có AI và đối chiếu AI–HR. Các trang riêng tư và hướng dẫn AI được tách chunk tải theo nhu cầu.
- **Backend (FastAPI, SQLAlchemy, Alembic)**: xử lý nghiệp vụ, kiểm tra dữ liệu, vai trò, quyền sở hữu, trích xuất CV và quản lý hàng đợi phân tích.
- **Dữ liệu & Lưu trữ (Supabase)**: Supabase Auth xác thực tài khoản; PostgreSQL lưu 15 bảng nghiệp vụ đều bật RLS; Supabase Storage lưu tệp CV trong bucket riêng tư `cvs`.
- **Worker nền trong tiến trình**: gồm `AnalysisWorker` (xử lý tuần tự hàng đợi sàng lọc CV bền vững trong DB) và vòng lặp làm mới vector gợi ý việc làm. Kiến trúc triển khai hiện hành chạy đúng một process, một instance.
- **Dịch vụ AI**: kết nối trực tiếp **Gemini API** (`google-genai`, mặc định `gemini-3.5-flash-lite`) cho sàng lọc CV (`hr-screening-v2`) và tạo bản nháp JD (`GEMINI_JOB_DRAFT_MODEL`); kết nối **Jina Embeddings v3** (`jina-embeddings-v3`, 1.024 chiều) cho gợi ý kỹ năng/tiêu chí và gợi ý việc làm (có xếp hạng dự phòng tất định khi thiếu vector).
- **Bộ đọc CV & OCR**: kiểm tra định dạng/dung lượng, ưu tiên trích xuất lớp chữ (pypdf/PDFium/python-docx) và fallback RapidOCR/ONNX local cho tối đa 5 trang ảnh trong 45 giây.

## 2 Luồng nghiệp vụ chính

Ứng viên đăng nhập qua Supabase Auth (hoặc chế độ local khi phát triển), trình duyệt gửi Bearer token tới FastAPI để xác minh danh tính và vai trò trong database. Ứng viên hoàn thành Career Onboarding / hồ sơ nghề nghiệp để nhận gợi ý việc làm, dùng Career Lab đối chiếu kỹ năng hoặc so sánh tối đa 3 tin, tải CV hoặc nhập văn bản để ứng tuyển (được phép nộp nhiều lần và rút hồ sơ). Đồng ý phân tích AI là lựa chọn riêng; không đồng ý AI vẫn tiếp nhận để HR xem thủ công.

Nhà tuyển dụng cấu hình doanh nghiệp, đăng tin truyền thống hoặc **Đăng tin có AI** (gợi ý kỹ năng Jina v3, xem mẫu yêu cầu TopCV, tạo JD nháp bằng Gemini, xác nhận tiêu chí **Bắt buộc / Ưu tiên**), nhận hồ sơ hoặc nhập lô tối đa 10 CV.

Với hồ sơ được đồng ý AI, backend tạo bản ghi phân tích kèm snapshot tiêu chí bất biến, revision, model và prompt version (`hr-screening-v2`). Worker che email/SĐT (giữ nguyên khoảng năm kinh nghiệm), trừ hạn mức chung trong DB, gọi Gemini structured output, kiểm tra trích dẫn nguyên văn và tự động hạ mức kỹ năng chỉ liệt kê thiếu ngữ cảnh. Backend phân loại tất định (`hr-screening-v1`) thành `Đề xuất phỏng vấn`, `Cân nhắc · Cần làm rõ` hoặc `Chưa phù hợp hiện tại`. Nhà tuyển dụng đối chiếu và lưu phản hồi vào `analysis_reviews` mà không ghi đè kết quả AI.

## 3 Dữ liệu và ranh giới tin cậy

Mười lăm bảng nghiệp vụ gồm `users`, `companies`, `jobs`, `career_profiles`, `job_recommendation_vectors`, `recommendation_dismissals`, `criterion_suggestion_indexes`, `cvs`, `applications`, `status_notifications`, `recruiter_notifications`, `analyses`, `saved_jobs`, `ai_usage` và `analysis_reviews` (migration `20261204_job_recommendations`).

Mật khẩu do Supabase Auth quản lý. Khóa API Gemini/Jina, service-role key và `DATABASE_URL` chỉ nằm trên server. Toàn bộ 15 bảng bật RLS và thu hồi quyền truy cập trực tiếp từ `anon`/`authenticated`. Tệp CV nằm trong private bucket; URL tải ký có hiệu lực 60 giây và chỉ cấp sau khi kiểm tra chủ CV hoặc chủ tin tuyển dụng.

Nội dung CV và mô tả công việc được coi là dữ liệu không đáng tin. Prompt yêu cầu bỏ qua chỉ dẫn nhúng trong CV; model không được cấp công cụ mở liên kết hay chạy lệnh. Kiểm tra trích dẫn nguyên văn giúp chặn bằng chứng bịa nhưng chưa bảo đảm diễn giải ngữ nghĩa tuyệt đối.

## 4 Các quyết định thiết kế cần giải thích khi bảo vệ

- **Phân loại tất định thay vì chấm điểm `/100` tự sinh**: tách biệt khâu trích xuất bằng chứng (LLM) và khâu xếp nhóm đề xuất (quy tắc `hr-screening-v1` ở backend), giảm dao động điểm số và tăng khả năng giải thích cho HR.
- **Hàng đợi & hạn mức bền vững trong DB**: giữ công việc khi restart nhờ cơ chế lease/recover, chia sẻ ngân sách gọi AI theo ngày UTC giữa worker, preflight, tạo JD và benchmark.
- **Cache theo ngữ cảnh đầy đủ**: khóa cache gắn hash CV, job/revision, snapshot tiêu chí, model, prompt version, temperature và consensus runs; đổi tiêu chí tự tăng revision để không trộn kết quả cũ.
- **Tách lỗi AI khỏi quyết định tuyển dụng**: lỗi mạng/quota/schema giữ kết quả rỗng và mở chế độ **Cần xem thủ công**, không biến lỗi thành điểm 0 và không tự loại ứng viên.
- **Tối ưu truy vấn & trải nghiệm**: tải theo lô, phân trang SQL, cache GET công khai ngắn hạn và cập nhật trạng thái lạc quan có rollback khi lỗi giúp giảm truy vấn danh sách việc làm từ 22 → 1 SELECT và danh sách hồ sơ từ 65 → 7 SELECT trên dữ liệu chuẩn đo.

## 5 Trạng thái đã xác minh (06/12/2026)

- **Kiểm thử tự động**: 175 ca backend (`pytest`), 17 ca frontend (`vitest`) và 38 ca E2E Chromium (`playwright`, `LOCCV_E2E_FAKE_AI=1`) đều đạt; `tsc -b && vite build` đạt 0 lỗi; `npm audit` 0 lỗ hổng; `pip check` sạch.
- **Dịch vụ thật**: Supabase PostgreSQL đã ở `20261204_job_recommendations` với 15 bảng bật RLS; private bucket `cvs` đạt; `backend.check_services --test-ai` xác minh gọi Gemini thật (`gemini-3.5-flash-lite`) thành công.
- **Chưa hoàn tất**: chấm nhãn độc lập 2 người và chạy đánh giá AI thật trên bộ `artifacts/benchmark-v2` (15 CV, 60 ô nhãn/người); kiểm thử Docker build và triển khai public mới trên Render.

Đọc tiếp `docs/ARCHITECTURE.md` để xem sơ đồ, `docs/RUBRIC_AND_BENCHMARK.md` để xem quy trình đánh giá AI và `docs/PRODUCT_REPORT.md` để đọc báo cáo sản phẩm đầy đủ.
