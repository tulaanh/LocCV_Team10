# Sản phẩm 2 Báo cáo sản phẩm LOCCV

Nhóm 10 · Hệ thống tuyển dụng và hỗ trợ sàng lọc CV bằng AI

Ngày cập nhật 06 tháng 12 năm 2026

## 1 Tổng quan hệ thống và các chức năng

LOCCV giải quyết bài toán tiếp nhận, quản lý, gợi ý việc làm và đối chiếu hồ sơ ứng viên với yêu cầu tuyển dụng. Thay vì chỉ lưu file CV, hệ thống kết nối quy trình tìm việc, cá nhân hóa gợi ý việc làm, nộp hồ sơ, sàng lọc có trích dẫn nguyên văn và đối chiếu bởi nhà tuyển dụng. AI đóng vai trò hỗ trợ; quyết định tuyển dụng vẫn do con người thực hiện.

Phạm vi sản phẩm gồm hai vai trò. Ứng viên đăng ký, đăng nhập, thực hiện Career Onboarding, cập nhật hồ sơ cá nhân và hồ sơ nghề nghiệp riêng tư (có trích kỹ năng từ tệp CV mà không lưu tệp), nhận gợi ý việc làm tại mục Dành cho bạn, tìm và lưu việc, so sánh tối đa ba tin, nộp hồ sơ (tải PDF/DOCX hoặc nhập văn bản, hỗ trợ nộp nhiều lần và rút hồ sơ), theo dõi tiến độ xử lý và nhận thông báo. Nhà tuyển dụng quản lý doanh nghiệp, tạo/sửa/đóng tin theo hai chế độ Truyền thống hoặc Có AI (gợi ý kỹ năng từ kho JD qua Jina v3, xem mẫu yêu cầu TopCV, tạo bản nháp JD bằng Gemini, cấu hình tiêu chí Bắt buộc / Ưu tiên), nhận hồ sơ hoặc nhập tối đa 10 CV mỗi đợt, xem phiếu sàng lọc kèm bằng chứng và câu hỏi phỏng vấn, đối chiếu AI–HR, cập nhật 5 trạng thái hồ sơ và xuất CSV. Hệ thống chưa có vai trò quản trị viên độc lập.

Career Lab hỗ trợ nhập kỹ năng và đối chiếu với yêu cầu tin tuyển dụng, chuẩn hóa một số tên tương đương như JS/JavaScript hoặc TS/TypeScript. Đây là xử lý từ khóa trong trình duyệt, không phải suy luận AI. Tính năng AI thực sự gồm phân tích văn bản CV theo tiêu chí bằng Gemini API, tạo bản nháp JD bằng Gemini và tạo vector gợi ý kỹ năng/việc làm bằng Jina Embeddings v3.

Giao diện dùng tông xanh nhất quán, bố cục thích ứng desktop/mobile (đã kiểm thử tới 390px), trạng thái tải giữ khung ổn định, thông báo lỗi rõ ràng, trang Về AI giải thích quy trình phân loại tất định Bắt buộc / Ưu tiên và hộp thoại đối chiếu cho người phụ trách.

## 2 Kiến trúc và thiết kế hệ thống

### 2.1 Kiến trúc tổng thể

Frontend dùng React 19, TypeScript và Vite. Backend dùng FastAPI, Pydantic và SQLAlchemy; Alembic quản lý migration. Supabase cung cấp Auth, PostgreSQL và Storage. Frontend gọi API cùng origin khi được phục vụ từ bản build; trong môi trường phát triển Vite chuyển tiếp API tới backend. Các trang nhà tuyển dụng, tài khoản và hướng dẫn AI được tách chunk tải theo nhu cầu. Môi trường phát triển local hỗ trợ chế độ SQLite và kho tệp cục bộ độc lập (chỉ dùng cho phát triển/kiểm thử, bị chặn ở production).

Luồng chính: trình duyệt xác thực qua Supabase Auth, gửi access token tới FastAPI, backend kiểm tra danh tính và quyền sở hữu rồi thao tác database hoặc Storage. Khi có sự đồng ý AI, backend tạo bản ghi phân tích trong hàng đợi DB. Worker tuần tự gọi Gemini API, xác minh JSON và trích dẫn nguyên văn, áp dụng quy tắc phân loại tất định và lưu kết quả. Worker gợi ý chạy song song để cập nhật vector Jina v3 cho tin tuyển dụng và hồ sơ nghề nghiệp được đồng ý.

Worker chạy trong một tiến trình backend. Thiết kế này giảm phức tạp cho đồ án và giữ công việc bền vững trong database, nhưng chưa sẵn sàng chạy nhiều replica. Muốn mở rộng cần tách worker, queue, cơ chế claim/lease phân tán và giới hạn tốc độ dùng chung.

### 2.2 Thiết kế dữ liệu

Mười lăm bảng nghiệp vụ gồm users, companies, jobs, career_profiles, job_recommendation_vectors, recommendation_dismissals, criterion_suggestion_indexes, cvs, applications, status_notifications, recruiter_notifications, analyses, saved_jobs, ai_usage và analysis_reviews. Toàn bộ 15 bảng đều bật RLS trên PostgreSQL và thu hồi quyền truy cập trực tiếp từ anon/authenticated. Migration hiện hành là `20261204_job_recommendations`.

users lưu hồ sơ và vai trò nội bộ; companies thuộc nhà tuyển dụng; jobs chứa mô tả, yêu cầu, tiêu chí rubric, mức lương, hình thức làm việc, hạn nộp và revision. career_profiles lưu hồ sơ nghề nghiệp riêng tư và tùy chọn đồng ý tạo embedding; job_recommendation_vectors và recommendation_dismissals phục vụ gợi ý việc làm. criterion_suggestion_indexes lưu chỉ mục kỹ năng và mẫu JD tham khảo. cvs lưu văn bản đã trích xuất cùng tham chiếu file riêng tư. applications nối tin tuyển dụng và CV, lưu sự đồng ý AI, nguồn hồ sơ và 5 trạng thái xử lý (`received`, `reviewing`, `shortlisted`, `hired`, `rejected`).

analyses lưu snapshot yêu cầu/tiêu chí, model, prompt version (`hr-screening-v2`), trạng thái xử lý, phân loại đề xuất (`interview`, `clarify`, `hold`), độ ưu tiên sắp xếp, kết quả JSON và lỗi. Cache theo nội dung CV, snapshot, revision, model, prompt, temperature và số lần chạy đồng thuận. analysis_reviews lưu lần đối chiếu gần nhất của HR (`verdict`, `humanRecommendation`, ghi chú) mà không ghi đè kết quả AI.

### 2.3 Bảo vệ dữ liệu và quyền truy cập

Backend xác minh token với Supabase Auth, không tin vai trò do trình duyệt tự khai sau khi tài khoản đã được tạo. Các endpoint riêng kiểm tra cả vai trò và chủ sở hữu. Tất cả 15 bảng nghiệp vụ bật RLS trên PostgreSQL. Bucket CV riêng tư; URL tải ký có hiệu lực 60 giây và chỉ cấp sau kiểm tra quyền.

API key Gemini, Jina và service-role key nằm hoàn toàn ở backend. Trước khi gửi AI, hệ thống che email và số điện thoại trong văn bản (giữ nguyên khoảng năm kinh nghiệm như 2019–2024); đây chưa phải ẩn danh hoàn toàn. CV chỉ được gửi AI khi có sự đồng ý tương ứng. Dữ liệu đầu ra được kiểm tra schema và bằng chứng nguyên văn; lỗi debug được lọc khóa bí mật và thông tin liên hệ. CSV có xử lý chuỗi chống công thức bảng tính.

## 3 Phương pháp mô hình và công nghệ AI

Hệ thống tích hợp trực tiếp **Gemini API** (`google-genai`, mặc định `gemini-3.5-flash-lite`) cho hai tác vụ: sàng lọc CV theo tiêu chí (prompt `hr-screening-v2`) và tạo bản nháp JD tham khảo mẫu TopCV (`GEMINI_JOB_DRAFT_MODEL`). Hệ thống dùng **Jina Embeddings v3** (`jina-embeddings-v3`, 1.024 chiều) cho gợi ý kỹ năng/tiêu chí khi đăng tin và gợi ý việc làm cho ứng viên (có cơ chế xếp hạng dự phòng theo kỹ năng/vị trí/ngành khi chưa có vector hoặc dịch vụ gián đoạn).

Trong sàng lọc CV, mỗi tin tuyển dụng có danh sách tiêu chí **Bắt buộc (Must-have)** và **Ưu tiên (Nice-to-have)** cùng quy tắc đáp ứng đầy đủ/một phần (do HR xác nhận hoặc tách tất định từ JD), không chấm điểm `/100` hay chia trọng số `%`. Model trả về JSON chuẩn hóa gồm trạng thái từng tiêu chí (`met`, `partial`, `not_evidenced`, `contradicted`), trích dẫn nguyên văn, thông tin thiếu cần xác minh, điểm mạnh, điểm cần lưu ý, câu hỏi phỏng vấn gợi ý và tóm tắt 2–3 câu.

Backend xác minh từng tiêu chí được đánh giá đúng một lần, mọi trạng thái có bằng chứng đều chứa trích dẫn tồn tại nguyên văn trong CV, trạng thái chưa đủ bằng chứng phải nêu thông tin cần xác minh và tự động hạ mức từ `met` xuống `partial` nếu kỹ năng chỉ được liệt kê trong mục kỹ năng mà thiếu ngữ cảnh dự án/công việc. Nếu phản hồi lỗi định dạng hoặc trích dẫn không khớp, worker thực hiện một lượt sửa trích dẫn/định dạng có kiểm soát trước khi báo lỗi.

Phân loại đề xuất được tính **tất định ở backend** theo quy tắc `hr-screening-v1`: nếu có tiêu chí bắt buộc bị trái yêu cầu (`contradicted`) hoặc thiếu bằng chứng trên 50% tiêu chí bắt buộc thì xếp **Chưa phù hợp hiện tại** (`hold`); đạt đủ toàn bộ tiêu chí bắt buộc thì xếp **Đề xuất phỏng vấn** (`interview`); còn lại xếp **Cân nhắc · Cần làm rõ** (`clarify`). Phân loại chỉ nhằm ưu tiên thứ tự xem xét, không tự loại ứng viên.

PDF được đọc bằng pypdf, thử PDFium khi cần và dùng RapidOCR/ONNX local với trang ảnh thiếu chữ. Giới hạn hiện tại là file 5 MB, PDF 50 trang, tối đa 5 trang OCR, thời gian 45 giây/file và văn bản 30–30.000 ký tự. OCR có thể sai dấu tiếng Việt hoặc bố cục nhiều cột; người dùng có thể đối chiếu văn bản trích xuất hoặc nhập nội dung CV trực tiếp.

## 4 Cách thức tích hợp AI vào hệ thống

### 4.1 Từ hồ sơ đến kết quả

Khi tiếp nhận CV, backend kiểm tra định dạng, dung lượng, trích xuất văn bản và lưu hồ sơ. Nếu được đồng ý AI, hệ thống tạo analysis với snapshot và cache key; nếu không, hồ sơ vẫn được xem xét thủ công. Worker giữ lượt trong hạn mức chung theo ngày UTC (mặc định 20 lượt/ngày, khoảng nghỉ 12 giây), gọi Gemini structured output, xác minh bằng chứng và ghi kết quả. Khi AI lỗi hoặc hết hạn mức, kết quả giữ rỗng và hiển thị chế độ **Cần xem thủ công**, không biến lỗi thành điểm 0.

### 4.2 Kiểm chứng và đối chiếu AI–HR

Nhà tuyển dụng mở **Xem phiếu sàng lọc → Đối chiếu trước khi quyết định** để đọc văn bản CV đã trích xuất, snapshot tiêu chí tại thời điểm phân tích, lưu nhận định (`đồng ý` / `không đồng ý` / `cần xác minh`), kết luận sàng lọc độc lập của HR và cơ sở nhận xét. Dashboard thống kê toàn bộ hồ sơ theo trạng thái, phân bố đề xuất AI và **tỷ lệ đồng thuận AI–HR** (`agreementRate`) trên các phản hồi đã kết luận. Đây là chỉ số giám sát vận hành, chưa thay thế bộ nhãn đánh giá độc lập.

## 5 Quy trình triển khai, kiểm thử và kết quả đạt được

Cập nhật xác minh ngày 06/12/2026:

- **Kiểm thử tự động**: **175/175 ca backend (`pytest`) đạt**, **17/17 ca frontend (`vitest`) đạt**, **38/38 kịch bản trình duyệt Chromium (`playwright`, `LOCCV_E2E_FAKE_AI=1`) đạt** trên cả desktop 1440px và mobile 390px. Các bài test bao phủ phân quyền, đăng ký trùng email, Career Onboarding, hồ sơ nghề nghiệp, gợi ý việc làm, đăng tin có AI và tạo JD nháp, rubric Bắt buộc/Ưu tiên, OCR PDF ảnh, đối chiếu AI–HR, cập nhật trạng thái lạc quan có rollback, thông báo hai chiều và xử lý lỗi mạng/AI.
- **Build & Bảo mật phụ thuộc**: `tsc -b && vite build` thành công (0 lỗi TypeScript); chunk chính ~297 kB (gzip 92 kB), trang nhà tuyển dụng ~64 kB (gzip 18 kB) tải riêng. `npm audit` báo 0 lỗ hổng; `pip check` không báo xung đột.
- **Cơ sở dữ liệu & Preflight dịch vụ thật**: PostgreSQL Supabase đã nâng cấp lên migration `20261204_job_recommendations`, đủ **15 bảng nghiệp vụ bật RLS**; private CV bucket `cvs` đạt kiểm tra. Lệnh `python -m backend.check_services --test-ai` đã gọi **Gemini API thật** (`gemini-3.5-flash-lite`) thành công, trả JSON đúng schema và vượt qua kiểm tra trích dẫn nguyên văn.
- **Tối ưu truy vấn**: đo bằng `scripts.measure_queries` trên SQLite giả lập 20 bản ghi cho thấy truy vấn danh sách việc làm giảm **22 → 1 SELECT**, danh sách hồ sơ giảm **65 → 7 SELECT**.
- **Đánh giá chất lượng AI diện rộng**: đã khởi tạo bộ benchmark mới `artifacts/benchmark-v2` (15 CV–JD giả lập, 60 ô nhãn/người tương thích `hr-screening-v1`) với nhãn trống để hai người chấm độc lập. Chưa chạy hoàn tất đánh giá độ chính xác AI thật cho `hr-screening-v2` trên tập nhãn đã đồng thuận; bộ số liệu cũ ngày 11/11 (`cv-match-v2`, 3/15 CV, coverage 7,41%) chỉ mang tính lịch sử và không dùng để kết luận độ chính xác của phiên bản hiện hành.
- **Hạng mục cần hoàn tất khi triển khai thực tế**: xác minh Docker build và deploy public trên Render với đầy đủ biến môi trường (`GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_JOB_DRAFT_MODEL`, `JINA_API_KEY`), hoàn thành chấm nhãn độc lập và chạy đo `backend.benchmark` + `backend.evaluate` đủ mẫu trước buổi bảo vệ.
