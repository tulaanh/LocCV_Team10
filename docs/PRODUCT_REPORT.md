# Sản phẩm 2 — Báo cáo sản phẩm LOCCV

**Học phần:** Trí tuệ nhân tạo (Application Track — Phát triển ứng dụng tích hợp AI)  
**Đề tài:** LOCCV — Hệ thống tuyển dụng và hỗ trợ sàng lọc CV bằng Trí tuệ nhân tạo  
**Nhóm thực hiện:** Nhóm 10 *(Thành viên / MSSV / Lớp: bổ sung trước khi in nộp)*  
**Ngày cập nhật:** 06 tháng 12 năm 2026

---

## 1. Tổng quan hệ thống và các chức năng

LOCCV là hệ thống web tuyển dụng tích hợp trí tuệ nhân tạo phục vụ hai nhóm vai trò chính: **Ứng viên (Candidate)** và **Nhà tuyển dụng (Recruiter)**. Hệ thống kết nối liền mạch quy trình đăng tin có AI, tìm kiếm và gợi ý việc làm cá nhân hóa, nộp hồ sơ đa hình thức, sàng lọc CV có trích dẫn nguyên văn và đối chiếu bởi con người (*Human-in-the-loop*). AI đóng vai trò công cụ hỗ trợ phân tích và ưu tiên xem xét; mọi quyết định tuyển dụng và trạng thái hồ sơ đều do nhà tuyển dụng thực hiện.

### 1.1 Nhóm chức năng cho Ứng viên
- **Tài khoản, Khôi phục mật khẩu & Career Onboarding:** Đăng ký/đăng nhập (kiểm tra trùng email kể cả biến thể hoa/thường và khoảng trắng), luồng **Quên mật khẩu / Đặt lại mật khẩu** (`PasswordResetPage.tsx`), hoàn thành quy trình định hướng 6 bước khi đăng nhập lần đầu.
- **Hồ sơ nghề nghiệp riêng tư, Quyền tìm thấy CV & Trích kỹ năng:** Lưu vị trí mong muốn, ngành quan tâm, kỹ năng, hình thức làm việc, mức lương kỳ vọng và số năm kinh nghiệm; hỗ trợ đọc tệp PDF/DOCX để gợi ý kỹ năng mà không lưu tệp; lựa chọn riêng quyền đồng ý tạo vector gợi ý (Jina v3) và quyền cho phép nhà tuyển dụng tìm thấy CV (`discoverable`, tắt sẽ tự xóa vector khỏi `cv_embeddings`).
- **Khám phá việc làm, Career Lab & So sánh:** Tìm kiếm, lọc theo ngành/địa điểm, phân trang; dùng Career Lab đối chiếu kỹ năng trực tiếp trên trình duyệt (chuẩn hóa tên tương đương như `JS/JavaScript`, `TS/TypeScript`, `ReactJS/React` — tách biệt hoàn toàn với sàng lọc AI); chọn tối đa 3 tin để so sánh trực quan và giữ lựa chọn qua các bước tìm kiếm.
- **Việc làm dành cho bạn (`#/for-you`):** Hiển thị danh sách việc làm được cá nhân hóa theo hồ sơ nghề nghiệp, cho phép ẩn hoặc hoàn tác gợi ý và lưu tin.
- **Ứng tuyển & Theo dõi trạng thái:** Nộp hồ sơ bằng tệp PDF/DOCX hoặc nhập trực tiếp nội dung văn bản; lựa chọn đồng ý phân tích AI độc lập (không đồng ý vẫn nộp và được xem thủ công); hỗ trợ nộp lại nhiều lần/nhiều CV cho cùng một vị trí, rút hồ sơ (`DELETE /api/applications/{id}`), theo dõi 5 trạng thái và nhận thông báo qua chuông thông báo.

### 1.2 Nhóm chức năng cho Nhà tuyển dụng
- **Hồ sơ doanh nghiệp & Quản lý tin tuyển dụng:** Quản lý thông tin doanh nghiệp công khai trên tin (lĩnh vực, quy mô, website, địa chỉ, liên hệ); tạo, sửa và đóng tin tuyển dụng. Khi tin đã đóng, hệ thống chặn toàn bộ nộp hồ sơ mới và nhập CV mới nhưng vẫn cho phép xử lý các hồ sơ đã tiếp nhận.
- **Đăng tin có AI & Cấu hình tiêu chí (Rubric):** Hỗ trợ hai chế độ **Đăng tin truyền thống** và **Đăng tin có AI** (gợi ý kỹ năng từ kho JD qua Jina v3, xem mẫu yêu cầu tham khảo từ TopCV, tạo bản nháp JD bằng Gemini, cấu hình tiêu chí **Bắt buộc / Ưu tiên** cùng quy tắc đáp ứng đầy đủ/một phần rồi xác nhận).
- **Tiếp nhận, Tìm kiếm CV ngữ nghĩa & Nhập lô CV:** Nhận hồ sơ từ ứng viên website, **tìm kiếm CV phù hợp theo ngữ nghĩa (`pgvector` + Jina v3 1.024 chiều)** trong tập CV được ứng viên bật quyền tìm thấy (`discoverable = true`) rồi thêm vào tin tuyển dụng (vẫn giữ đồng ý AI riêng), hoặc nhập tối đa 10 tệp CV mỗi đợt (hoặc nhập CV văn bản) sau khi xác nhận quyền sử dụng dữ liệu; lỗi ở từng tệp được tách riêng, không làm hỏng cả đợt.
- **Sàng lọc AI, Đối chiếu AI–HR & Xuất báo cáo:** Theo dõi hàng đợi phân tích, lọc bảng kết quả theo nhóm đề xuất (`Đề xuất phỏng vấn`, `Cân nhắc · Cần làm rõ`, `Chưa phù hợp hiện tại`, `Chờ xử lý / Lỗi`) và từ khóa; mở **Phiếu sàng lọc** xem mức đáp ứng từng tiêu chí, trích dẫn nguyên văn, điểm mạnh/rủi ro và câu hỏi phỏng vấn gợi ý; lưu đối chiếu AI–HR (`agreementRate`); cập nhật 5 trạng thái (`Chờ sàng lọc`, `Đang rà soát`, `Hồ sơ tiềm năng`, `Mời phỏng vấn`, `Chưa phù hợp`) và xuất CSV an toàn chống công thức bảng tính.

---

## 2. Kiến trúc và thiết kế hệ thống

### 2.1 Kiến trúc tổng thể
LOCCV áp dụng kiến trúc phân tách rõ giữa giao diện SPA, tầng nghiệp vụ API, dữ liệu/lưu trữ đám mây và các tiến trình nền bất đồng bộ:

- **Frontend:** React 19, TypeScript, Vite (hash routing), chia tách code theo trang (`RecruiterPage`, `AccountPages`, `AuthPage`, `AIGuidePage`), tối ưu cache công khai 15 giây, gộp GET trùng và cập nhật trạng thái lạc quan có rollback khi lỗi mạng.
- **Backend:** FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic quản lý migration, GZipMiddleware và BodyLimitMiddleware (chặn request vượt 52 MB). Khi build production, FastAPI phục vụ trực tiếp `dist/` cùng origin với `/api/*`.
- **Dữ liệu & Lưu trữ:** Supabase Auth (xác thực tài khoản), Supabase PostgreSQL (lưu trữ 15 bảng nghiệp vụ), Supabase Storage (private bucket `cvs`, cấp signed URL 60 giây sau kiểm tra quyền). Chế độ `LOCCV_LOCAL_MODE=true` chỉ phục vụ phát triển trên SQLite và bị chặn ở `APP_ENV=production`.
- **Worker nền trong tiến trình:** Chạy trong đúng một Uvicorn process (1 instance), gồm `AnalysisWorker` (xử lý tuần tự hàng đợi sàng lọc CV bền vững trong DB) và `recommendation_worker` (cập nhật vector Jina v3 theo lô).

### 2.2 Thiết kế cơ sở dữ liệu (17 bảng nghiệp vụ)
Schema hiện hành ở migration `20261207_jina_embeddings_1024` gồm **17 bảng nghiệp vụ** đều được bật Row-Level Security (RLS) trên PostgreSQL và thu hồi quyền truy cập trực tiếp từ `PUBLIC`, `anon`, `authenticated`:

| Nhóm dữ liệu | Các bảng chính | Vai trò nghiệp vụ |
|---|---|---|
| Tài khoản & Tổ chức | `users`, `companies`, `saved_jobs` | Lưu vai trò cố định phía server, thông tin doanh nghiệp và danh sách việc đã lưu |
| Tin tuyển dụng & Gợi ý | `jobs`, `career_profiles`, `job_recommendation_vectors`, `recommendation_dismissals`, `criterion_suggestion_indexes` | Lưu tin tuyển dụng (kèm `rubric`, `revision`, lương, hạn nộp; tự động embed ngay khi đăng/sửa), hồ sơ nghề nghiệp, vector Jina v3, mục ẩn gợi ý và chỉ mục kỹ năng/mẫu JD TopCV |
| Hồ sơ, Tìm kiếm CV & Ứng tuyển | `cvs`, `cv_embeddings`, `job_embeddings`, `applications`, `status_notifications`, `recruiter_notifications` | Lưu văn bản trích xuất + hash CV + quyền `discoverable`, vector **pgvector 1.024 chiều** (chỉ mục HNSW cosine) cho tìm kiếm ứng viên ngữ nghĩa, quan hệ ứng tuyển, 5 trạng thái và thông báo hai chiều |
| AI & Kiểm chứng | `analyses`, `analysis_reviews`, `ai_usage` | Lưu hàng đợi/lease, snapshot tiêu chí bất biến, `semantic_score`, kết quả sàng lọc, phản hồi đối chiếu HR và hạn mức lượt gọi AI chung theo ngày UTC |

### 2.3 Bảo vệ dữ liệu và ranh giới truy cập
- Mọi API riêng tư xác minh Bearer token trực tiếp với Supabase Auth (`/auth/v1/user`), không tin vai trò do client tự khai sau khi tạo tài khoản, và kiểm tra quyền sở hữu tài nguyên ở tầng backend.
- Khóa bí mật (`GEMINI_API_KEY`, `JINA_API_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL`) chỉ tồn tại trên server, không lộ ra `/api/config`, `/api/health`, log hay phản hồi lỗi (`safe_error`, `sanitize_debug`).
- Trước khi gửi văn bản CV tới Gemini, `redact_contacts()` che email và số điện thoại nhưng bảo toàn các chuỗi mốc thời gian kinh nghiệm (ví dụ `2019 - 2024`).

---

## 3. Phương pháp, mô hình và công nghệ AI

LOCCV tích hợp bốn thành phần AI/ML thực tế có vai trò tách bạch, giải thích được và kiểm soát chặt đầu ra:

### 3.1 Sàng lọc CV theo tiêu chí bằng Gemini API (`hr-screening-v2` + `hr-screening-v1`)
- **Mô hình:** Google **Gemini API** qua SDK chính thức `google-genai`, mặc định `gemini-3.5-flash-lite`, đặt `temperature = 0`, `seed = 0`, tắt hoàn toàn tool/URL browsing để giảm dao động và chặn rò rỉ.
- **Đầu ra có cấu trúc (Structured Output):** Buộc mô hình trả JSON tuân thủ chặt schema Pydantic `AIResult`, gồm:
  - `requirementMatches`: đối chiếu **đúng một lần** mỗi tiêu chí (`id`) trong `job.criteria`, liệt kê `evidence` (trích dẫn nguyên văn), `missing` (thông tin cần xác minh) và `explanation` **trước** khi kết luận `status` thuộc 4 mức: `met`, `partial`, `not_evidenced`, `contradicted`.
  - `extractedSkills`, `strengths` (tối đa 5), `concerns` (tối đa 5), `interviewQuestions` (tối đa 5 câu hỏi gắn đúng `requirementId`) và `summary` (2–3 câu đọc nhanh trong 30 giây).
- **Quy tắc phân loại tất định ở Backend (`hr-screening-v1` — `backend/rubric.py`):** Thay vì để LLM tự sinh điểm `/100` thiếu nhất quán, backend tự tổng hợp đề xuất sàng lọc từ các trạng thái tiêu chí đã xác minh:
  - **Chưa phù hợp hiện tại (`hold`):** Khi có ít nhất 1 tiêu chí bắt buộc bị `contradicted`, hoặc số tiêu chí bắt buộc có bằng chứng (`met + partial`) dưới 50%.
  - **Đề xuất phỏng vấn (`interview`):** Khi đạt `met` toàn bộ 100% tiêu chí bắt buộc (hoặc khi không có tiêu chí bắt buộc thì đạt `met` ≥ 50% tiêu chí ưu tiên và không có `contradicted`).
  - **Cân nhắc · Cần làm rõ (`clarify`):** Các trường hợp còn lại (đạt một phần tiêu chí bắt buộc, cần hỏi sâu hơn khi trao đổi).
  -Backend tính thêm chỉ số `priority` nội bộ chỉ để sắp xếp thứ tự hiển thị trong từng nhóm (`interview`: nền 3000, `clarify`: nền 2000, `hold`: nền 1000).
- **Lớp kiểm định chống bịa bằng chứng (`validate_evidence` & `limit_listed_skills`):**
  - Mọi trạng thái khác `not_evidenced` bắt buộc phải có trích dẫn tồn tại nguyên văn trong văn bản CV sau chuẩn hóa (`normalize_for_evidence`); `not_evidenced` không được có trích dẫn và mọi trạng thái khác `met` bắt buộc nêu `missing`.
  - Với tiêu chí kỹ năng tách từ JD, nếu CV chỉ liệt kê kỹ năng trong mục `Skills` mà không có ngữ cảnh áp dụng ở mục kinh nghiệm/dự án, `limit_listed_skills()` tự động hạ từ `met` xuống `partial` kèm câu hỏi xác minh.

### 3.2 Tạo bản nháp JD tham khảo mẫu thực tế (Gemini + Jina v3)
- Khi nhà tuyển dụng chọn **Đăng tin có AI**, mô tả thô được gửi tới **Jina Embeddings v3** (`jina-embeddings-v3`, 1.024 chiều) để tính độ tương đồng cosine với kho chỉ mục kỹ năng và mẫu JD TopCV (`CRITERIA_TOPIC_MIN_SIMILARITY = 0.55`).
- Hệ thống lấy tối đa 3 JD tham khảo đạt ngưỡng cùng các câu yêu cầu theo kỹ năng đã chọn, gửi sang Gemini (`GEMINI_JOB_DRAFT_MODEL`) với `JOB_DRAFT_PROMPT` yêu cầu chỉ học cấu trúc diễn đạt, **không** bịa lương, địa điểm hay phúc lợi. Hàm `ground_job_requirements()` hậu kiểm để bảo đảm mỗi tiêu chí đã chọn tương ứng đúng một câu yêu cầu gắn tên kỹ năng.

### 3.3 Tìm kiếm CV ngữ nghĩa (pgvector) & Gợi ý việc làm cá nhân hóa
- **Tìm kiếm ứng viên cho Nhà tuyển dụng (`backend/embeddings.py`):** Lưu vector 1.024 chiều (`jina-embeddings-v3`) trong bảng `cv_embeddings` và `job_embeddings` với chỉ mục **pgvector HNSW (`vector_cosine_ops`)** trên Supabase PostgreSQL (SQLite dùng fallback JSON cho kiểm thử). Chỉ các CV được ứng viên chủ động bật `discoverable = true` mới tham gia tìm kiếm; tắt quyền này tự động xóa vector tương ứng.
- **Gợi ý việc làm cho Ứng viên ("Dành cho bạn"):** Khi tin mới được đăng/sửa, `embed_job_now()` tự động cập nhật vector Jina v3 ở nền mà không làm chậm thao tác đăng tin. Hồ sơ nghề nghiệp chỉ gửi **nhãn kỹ năng đã chuẩn hóa, ngành quan tâm và nhóm kinh nghiệm** (không gửi nguyên văn CV thô) khi ứng viên đồng ý riêng (`embedding_allowed = true`). Thuật toán xếp hạng kết hợp độ tương đồng vector với độ phủ kỹ năng, vị trí, ngành nghề, địa điểm, hình thức làm việc và mức lương kỳ vọng; tự chuyển sang xếp hạng tất định dự phòng khi dịch vụ gián đoạn.

### 3.4 Trích xuất văn bản CV & OCR cục bộ
- Tệp PDF/DOCX giới hạn tối đa **5 MB**, PDF tối đa **50 trang**, độ dài văn bản sau trích xuất **30–30.000 ký tự**; từ chối tệp `.doc` cũ, tệp rỗng, hỏng hoặc PDF mã hóa.
- PDF được đọc theo chuỗi ưu tiên: `pypdf` → `pypdfium2` → **RapidOCR (ONNX Runtime)** chạy cục bộ trong tiến trình con có giới hạn thời gian (tối đa **5 trang ảnh / 45 giây**), không gửi hình ảnh CV sang dịch vụ bên ngoài.

---

## 4. Cách thức tích hợp AI vào hệ thống

### 4.1 Luồng xử lý bền vững từ tiếp nhận CV đến phiếu sàng lọc
1. Ứng viên nộp hồ sơ hoặc nhà tuyển dụng nhập CV → Backend kiểm tra tệp, trích xuất văn bản, tính `content_hash`, lưu tệp vào Supabase Storage private và lưu bản ghi `CV` + `Application`.
2. Nếu hồ sơ có đồng ý AI (`ai_consent = true`), backend tạo `Analysis` trạng thái `pending` kèm **snapshot bất biến** của JD/tiêu chí và `cache_key` (băm từ `content_hash`, `job.id`, `revision`, `snapshot`, `model`, `PROMPT_VERSION`, `temperature`, `consensus_runs`). Nếu đã có bản phân tích hoàn tất trùng `cache_key`, hệ thống tái sử dụng ngay mà không tốn thêm lượt API.
3. `AnalysisWorker` giành quyền xử lý bằng cơ chế **lease** trong DB (`status = running`, `lease_expires_at`), trừ 1 lượt trong bảng `ai_usage` (hạn mức chung 20 lượt/ngày UTC, khoảng nghỉ 12 giây), gọi Gemini trong giới hạn timeout 60 giây.
4. Nếu đầu ra vi phạm cấu trúc hoặc trích dẫn không khớp, worker thực hiện **1 lượt sửa có kiểm soát** (`retry_with_evidence` theo mã dòng `L1, L2...` hoặc `retry_invalid_response`); lỗi mạng/429/5xx được thử lại tối đa 2 lần với backoff. Nếu vẫn thất bại, bản ghi chuyển `failed` với thông báo an toàn, không biến thành điểm 0 và giao diện tự mở chế độ **Cần xem thủ công**.
5. Khi hoàn tất, worker ghi kết quả, gửi thông báo tới `recruiter_notifications` và giao diện nhà tuyển dụng tự đồng bộ qua polling thông minh (2 giây khi đang chạy, 15 giây khi rảnh, tạm dừng khi ẩn tab).

### 4.2 Kiểm soát phiên bản và đối chiếu AI–HR
- Mọi chỉnh sửa JD ảnh hưởng đến tiêu chí đều tự tăng `job.revision`; bảng kết quả hiện hành và CSV chỉ lấy đúng `revision`, `model` và `prompt_version` mới nhất, đồng thời giữ lịch sử kết quả cũ kèm cảnh báo cần phân tích lại.
- Tại hộp thoại **Đối chiếu trước khi quyết định**, nhà tuyển dụng đọc lại văn bản CV và snapshot tiêu chí đã chụp tại thời điểm sàng lọc, lưu nhận định (`agree` / `disagree` / `needs_verification`) và kết luận độc lập `humanRecommendation` vào `analysis_reviews`. Dashboard tính `agreementRate` trên các phản hồi đã kết luận để theo dõi mức độ phù hợp thực tế.

---

## 5. Quy trình triển khai và kết quả đạt được

### 5.1 Quy trình triển khai
1. **Cài đặt & cấu hình môi trường:** Tạo `.venv` Python, cài `backend/requirements-dev.txt`, chạy `npm ci`, cấu hình `.env` từ `.env.example` (`DATABASE_URL`, Supabase keys, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_JOB_DRAFT_MODEL`, `JINA_API_KEY`).
2. **Khởi tạo cơ sở dữ liệu & lưu trữ:** Chạy `python -m alembic upgrade head` (đạt `20261204_job_recommendations`, bật RLS toàn bộ 15 bảng) và `python -m backend.check_services --setup-storage` (xác minh bucket `cvs` private).
3. **Đóng gói & chạy sản phẩm:** `npm run build` sinh `dist/`, khởi chạy backend qua `.\scripts\start_backend.ps1` (local) hoặc đóng gói multi-stage Docker (`Dockerfile` + `render.yaml`) chạy 1 Uvicorn worker trên Render HTTPS.

### 5.2 Kết quả đạt được tính đến ngày 07/12/2026
- Hoàn thiện trọn vẹn **2 luồng người dùng** (Ứng viên & Nhà tuyển dụng) với đầy đủ các phân hệ nâng cao: Quên/Đặt lại mật khẩu, Career Onboarding, Hồ sơ nghề nghiệp, Gợi ý việc làm (tự động embed JD mới), Career Lab, So sánh 3 tin, Đăng tin có AI + tạo JD nháp, Tìm kiếm CV ngữ nghĩa (`pgvector` + Jina v3 1.024d), Rubric Bắt buộc/Ưu tiên, OCR PDF ảnh, Hàng đợi AI bền vững, Đối chiếu AI–HR, Thông báo hai chiều và Xuất CSV.
- Build production hoàn chỉnh không lỗi: bundle chính `298,42 kB` (`92,30 kB` gzip), trang nhà tuyển dụng `66,42 kB` (`18,65 kB` gzip), trang đặt lại mật khẩu `2,10 kB` (`1,01 kB` gzip) và trang hướng dẫn AI `6,66 kB` (`2,27 kB` gzip) tải riêng theo nhu cầu.
- Hệ thống đã kết nối thành công với **Supabase PostgreSQL** (`20261207_jina_embeddings_1024`, **17/17 bảng nghiệp vụ bật RLS** + pgvector HNSW 1.024 chiều), **Supabase Storage private bucket `cvs`** và **Gemini API thật (`gemini-3.5-flash-lite`)**.

---

## 6. Kiểm thử, đánh giá và phân tích kết quả

### 6.1 Tổng hợp kết quả kiểm thử phần mềm (xác minh ngày 07/12/2026)

| Tầng kiểm thử | Công cụ / Lệnh chạy | Kết quả | Phạm vi đã xác minh |
|---|---|---|---|
| **Backend Unit & Integration** | `pytest -q` (21 file test) | **187/187 PASS** (0 fail) | Xác thực/RBAC, phân quyền chủ sở hữu, migration upgrade/downgrade/offline SQL, tìm kiếm CV pgvector & auto-embed JD, upload PDF/DOCX/OCR thật, che liên hệ, `validate_evidence`, `limit_listed_skills`, `hr-screening-v1`, cache/revision, hàng đợi/lease/timeout/quota, gợi ý kỹ năng & JD nháp, gợi ý việc làm, đối chiếu AI–HR, CSV an toàn |
| **Frontend Unit** | `vitest run` (5 file test) | **17/17 PASS** (0 fail) | Chuẩn hóa kỹ năng, định dạng/kiểm tra tệp CV, gộp GET công khai, cache công khai/riêng tư, kiểm tra đăng ký trùng email |
| **TypeScript & Build** | `tsc -b && vite build` | **PASS** (0 lỗi) | Toàn bộ kiểu dữ liệu frontend và đóng gói production (107 modules) |
| **Browser E2E (Desktop 1440px & Mobile 390px)** | `playwright test` (`LOCCV_E2E_FAKE_AI=1`) | **38/38 PASS** | Đăng ký trùng email, Career Onboarding, Hồ sơ nghề nghiệp + trích kỹ năng từ CV/ảnh PDF, Gợi ý việc làm, Career Lab + so sánh 3 việc, Đăng tin có AI & JD nháp, Nhập lô hỗn hợp + lọc/xuất CSV, Rubric + đối chiếu AI–HR, Chế độ Cần xem thủ công, Cập nhật trạng thái lạc quan có rollback, Thông báo hai chiều |
| **Preflight dịch vụ thật** | `backend.check_services --test-ai` | **PASS** | Kết nối Supabase PostgreSQL (`20261207_jina_embeddings_1024`, 17/17 bảng RLS), xác minh bucket `cvs` private, gọi **Gemini API thật** (`gemini-3.5-flash-lite`) trả JSON hợp lệ và qua kiểm tra bằng chứng nguyên văn |
| **Tối ưu truy vấn SQL** | `scripts.measure_queries` (20 bản ghi SQLite) | **22 → 1 SELECT** (jobs); **65 → 7 SELECT** (applications) | Loại bỏ truy vấn N+1 nhờ tải theo lô và phân trang SQL |
| **An toàn phụ thuộc** | `npm audit` & `pip check` | **0 lỗ hổng** / **0 xung đột** | Kiểm tra gói Node.js và Python hiện hành (bao gồm `pgvector`) |

### 6.2 Thực nghiệm so sánh và lựa chọn mô hình Embedding (Dữ liệu thật — 06/12/2026)
Để có cơ sở định lượng cho khâu tìm kiếm CV ngữ nghĩa và gợi ý việc làm (vòng lọc sơ bộ trước khi đưa qua LLM), nhóm đã thực nghiệm so sánh **3 mô hình Embedding thực tế** bằng [scripts/benchmark_embeddings.py](scripts/benchmark_embeddings.py) trên bộ dữ liệu tiếng Việt gồm **94 tin tuyển dụng và 120 CV thuộc 6 nhóm ngành** (214 văn bản, chi tiết tại `docs/EMBEDDING_BENCHMARK.md`):

| Tiêu chí thực nghiệm (214 văn bản tiếng Việt) | **Jina v3 (`jina-embeddings-v3`)** | NVIDIA (`nemotron-3.5-embed-1b`) | Gemini (`gemini-embedding-001`) |
|---|---|---|---|
| Tỷ lệ đúng ngành trong Top-5 CV gợi ý | 80,9% | 90,4% | 91,5% |
| Tỷ lệ nhận diện đúng ngành của CV | 96,1% | 99,0% | 100% |
| Đưa ứng viên tốt nhất lên đầu (MRR/Top-1) | 0,68 | 0,68 | 0,69 |
| Xếp đúng cặp ứng viên mạnh/yếu cùng ngành | 58,3% | 65,6% | 63,9% |
| **Độ chênh tách điểm CV phù hợp vs sai ngành** | **0,16 (cao nhất)** | 0,15 | 0,07 |
| **Tổng thời gian chạy xong 214 văn bản** | **21 giây (nhanh nhất)** | 72 giây | 119 giây |
| **Số lần lỗi / nghẽn giới hạn tốc độ** | **0 lần** | 0 lần | 9 lần |
| **Số chiều & dung lượng cho 100.000 CV** | **1.024 (~391 MB)** | 2.048 (~781 MB) | 3.072 (~1.172 MB) |

**Kết luận lựa chọn kiến trúc 2 tầng:** Nhóm chọn **Jina v3 (1.024 chiều)** cho tầng tìm kiếm ngữ nghĩa & gợi ý vì nhanh gấp **5,7 lần** Gemini (21s vs 119s), **0 lỗi** rate-limit, không tranh chấp hạn mức với Gemini đang chấm chi tiết, gọn gấp 3 lần về lưu trữ trên `pgvector` và tách biệt CV sai ngành rõ nhất (chênh lệch `0,16`). Nhược điểm xếp hạng sâu cùng ngành của embedding thuần (58,3%) được khắc phục trực tiếp nhờ tầng 2 dùng **Gemini (`hr-screening-v2`)** chấm chi tiết theo tiêu chí Bắt buộc/Ưu tiên.

### 6.3 Phân tích lỗi đã phát hiện & Tình trạng bộ benchmark sàng lọc LLM
Trong đợt tổng kiểm thử 06–07/12/2026, bộ test tự động đã phát hiện và khắc phục dứt điểm 6 vấn đề kỹ thuật thực tế: (1) thiếu `import httpx` trong `check_services.py`; (2) lỗi tách 2 nhánh migration và bản ghi `alembic_version` mồ côi trên DB cloud; (3) lỗi hạ cột `semantic_score` không idempotent khi downgrade trong `20261112_embeddings.py` & `20261206_semantic_score.py`; (4) lỗi hợp nhất chữ hoa/thường kỹ năng trong `CareerProfilePanel.tsx`; (5) thiếu `GEMINI_JOB_DRAFT_MODEL` & `JINA_API_KEY` trên `render.yaml`; (6) lệch phiên bản schema ở `benchmark-v1`.

**Phân biệt rạch ròi với chất lượng sàng lọc LLM thật:** Kết quả **242/242 kiểm thử tự động** chứng minh phần mềm và tầng kiểm định đầu ra vận hành chính xác, còn thực nghiệm ở Mục 6.2 đo định lượng tầng Embedding trên 214 văn bản thật. Riêng khâu đánh giá độ chính xác sàng lọc chi tiết của LLM (`hr-screening-v2`), nhóm đã chuẩn bị bộ `artifacts/benchmark-v2` (15 ca CV–JD, chia 9 `dev` / 6 `test`, 60 ô nhãn/người tương thích `hr-screening-v1`) để hai thành viên chấm mù độc lập và chạy đo `backend.benchmark` (`report` + `stability`) cùng `backend.evaluate` (thay thế số liệu lịch sử ngày 11/11 chỉ đạt coverage 7,41% trên prompt cũ).

---

## 7. Hạn chế và hướng phát triển

### 7.1 Hạn chế hiện tại
- **Quy mô tập đánh giá AI:** Bộ benchmark khởi đầu mới gồm 15 CV giả lập tiếng Anh; chưa có tập 60–100 CV tiếng Việt đa ngành, nhiều biến thể phủ định/nhồi từ khóa/prompt injection được chuyên gia HR gán nhãn độc lập.
- **Giới hạn kiểm tra bằng chứng:** Kiểm tra trích dẫn nguyên văn chặn được trích dẫn bịa, nhưng chưa tự động xác minh tính đúng đắn về ngữ nghĩa hay xác thực thông tin trong CV là sự thật.
- **OCR và định dạng tệp:** OCR cục bộ (RapidOCR) giới hạn tối đa 5 trang/45 giây, có thể sai dấu tiếng Việt hoặc đảo thứ tự cột trên PDF thiết kế phức tạp; chưa hỗ trợ `.doc` cũ và PDF mã hóa.
- **Khả năng mở rộng hạ tầng:** Kiến trúc hiện dùng 1 Uvicorn process với worker nội bộ và hạn mức chung 20 lượt AI/ngày UTC; chưa hỗ trợ đa replica, distributed queue (Redis/Celery), rate-limit theo từng tài khoản hay kiểm thử tải (load test p95/p99).
- **Nghiệp vụ ATS nâng cao:** Chưa có quản trị viên, xác minh pháp nhân doanh nghiệp, nhật ký kiểm toán đầy đủ mọi lần chuyển trạng thái hay đặt lịch phỏng vấn.

### 7.2 Hướng phát triển tiếp theo
1. **Mở rộng bộ benchmark tiếng Việt & phân tích lỗi chuyên sâu:** Xây dựng tập 60–100 CV–JD tiếng Việt/song ngữ có 2 chuyên gia HR chấm độc lập (đo thêm Cohen's kappa), bổ sung bộ test công bằng đối chứng (thay tên/giới tính giữ nguyên năng lực) và kiểm thử chống prompt injection có hệ thống.
2. **Nâng cấp kiến trúc triển khai mở rộng:** Tách worker AI và worker embedding thành dịch vụ độc lập qua message queue phân tán, bổ sung rate-limiting theo tài khoản, giám sát độ trễ p95/p99 và sao lưu tự động.
3. **Cải thiện trích xuất CV & RAG chọn lọc:** Nâng cấp bộ OCR chuyên biệt tiếng Việt và bố cục nhiều cột; thử nghiệm truy xuất đoạn CV liên quan theo từng tiêu chí cho CV dài rồi so sánh định lượng với phương án hiện tại trên cùng tập test.
4. **Hoàn thiện nghiệp vụ tuyển dụng:** Bổ sung nhật ký lịch sử chuyển trạng thái, đặt lịch phỏng vấn, gửi email thông báo nghiệp vụ, quản trị kiểm duyệt tin tuyển dụng và quy trình tự xóa tài khoản/dữ liệu theo yêu cầu người dùng.
