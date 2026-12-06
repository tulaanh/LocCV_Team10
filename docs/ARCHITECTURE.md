# Kiến trúc LOCCV

Cập nhật ngày 06/12/2026 (migration `20261206_candidate_embeddings`, prompt `hr-screening-v2`, quy tắc `hr-screening-v1`).

## Sơ đồ thành phần

```mermaid
flowchart LR
  Browser[React 19 / TypeScript] -->|email + password| Auth[Supabase Auth]
  Auth -->|access token| Browser
  Browser -->|Bearer token + API| API[FastAPI trên Render]
  API -->|xác minh token| Auth
  API --> DB[(Supabase PostgreSQL - 15 bảng RLS)]
  API --> Files[Supabase Storage private - bucket cvs]
  Worker[Worker một process] --> DB
  Worker -->|văn bản CV + tiêu chí| Gemini[Gemini API - gemini-3.5-flash-lite]
  API -->|JD nháp + embedding CV đã đồng ý| Gemini
  API -->|gợi ý kỹ năng| Jina[Jina Embeddings v3]
  Worker -->|vector việc làm & hồ sơ| Jina
  API -->|phục vụ dist| Browser
```

## Dữ liệu (17 bảng nghiệp vụ)

```mermaid
erDiagram
  USERS ||--o| COMPANIES : owns
  USERS ||--o| CAREER_PROFILES : maintains
  COMPANIES ||--o{ JOBS : publishes
  JOBS ||--o| JOB_RECOMMENDATION_VECTORS : indexed_by
  JOBS ||--o{ JOB_EMBEDDINGS : semantic_search
  USERS ||--o{ RECOMMENDATION_DISMISSALS : hides
  JOBS ||--o{ RECOMMENDATION_DISMISSALS : dismissed_in
  USERS ||--o{ CVS : uploads
  CVS ||--o| CV_EMBEDDINGS : opt_in_search
  USERS ||--o{ APPLICATIONS : submits
  JOBS ||--o{ APPLICATIONS : receives
  CVS ||--o{ APPLICATIONS : attached_to
  APPLICATIONS ||--o{ ANALYSES : evaluated_by
  JOBS ||--o{ ANALYSES : revision_snapshot
  APPLICATIONS ||--o{ STATUS_NOTIFICATIONS : notifies_candidate
  APPLICATIONS ||--o{ RECRUITER_NOTIFICATIONS : notifies_recruiter
  USERS ||--o{ SAVED_JOBS : saves
  JOBS ||--o{ SAVED_JOBS : referenced_by
  ANALYSES ||--o| ANALYSIS_REVIEWS : human_verification
  USERS ||--o{ ANALYSIS_REVIEWS : reviews
```

Bảng độc lập bổ sung: `ai_usage` (đếm lượt gọi AI chung theo ngày UTC) và `criterion_suggestion_indexes` (chỉ mục kỹ năng/tiêu chí và mẫu JD TopCV cho gợi ý đăng tin).

`CV.discoverable` mặc định tắt. Khi ứng viên bật quyền tìm thấy, Gemini tạo embedding từ văn bản CV để recruiter tìm theo độ tương đồng. Tắt quyền sẽ xóa vector và chặn tìm kiếm mới; CV đã được thêm vào hồ sơ ứng tuyển vẫn được giữ và chỉ phân tích AI khi ứng viên đồng ý riêng.

`Application.candidate_id` có thể null khi nhà tuyển dụng nhập CV, không tự tạo tài khoản ứng viên. Ứng viên được phép nộp nhiều lần/nhiều CV cho cùng một tin và rút hồ sơ (`DELETE /api/applications/{id}`). CV đã gắn với hồ sơ không bị xóa nhầm qua API xóa CV chưa sử dụng.

Mỗi `Analysis` lưu snapshot tiêu chí bất biến (`criteria`, `criteriaSource`, `rubricConfirmed`, `screeningVersion`). Revision tăng khi nội dung dùng để đánh giá thay đổi. Bảng kết quả/CSV chỉ lấy revision, model và prompt version hiện hành (`hr-screening-v2`). Lịch sử vẫn giữ kết quả cũ kèm nhãn cần đánh giá lại.

## Ranh giới truy cập

Supabase Auth quản lý mật khẩu và refresh token (chế độ `LOCCV_LOCAL_MODE=true` chỉ hoạt động với `APP_ENV=development` và SQLite cục bộ). Browser dùng public anon key; service-role key, `GEMINI_API_KEY`, `JINA_API_KEY` và `DATABASE_URL` chỉ nằm trên server. Backend gọi `/auth/v1/user` để xác minh access token; không tin JWT chưa xác minh.

Lần truy cập đầu tạo hồ sơ từ vai trò đăng ký `candidate`/`recruiter`. Sau đó vai trò cố định theo database, không thay bằng metadata phía trình duyệt. Không có vai trò admin trong API.

Toàn bộ 17 bảng nghiệp vụ bật RLS trên PostgreSQL và thu hồi quyền từ `PUBLIC`, `anon`, `authenticated`. CV bucket `cvs` là private. Mọi signed URL đều đi qua kiểm tra chủ CV hoặc chủ tin nhận hồ sơ, hết hạn sau 60 giây. Không bật access log Uvicorn để tránh ghi URL nhạy cảm.

## Worker và AI

Chạy đúng một Uvicorn process, một instance.
- `AnalysisWorker`: đọc tuần tự hàng đợi DB (`pending` → `running` có lease → `completed`/`failed`), kiểm soát hạn mức ngày UTC, che email/SĐT trước khi gửi Gemini, xác minh JSON schema + trích dẫn nguyên văn, thử sửa trích dẫn/định dạng khi cần, hạ mức kỹ năng chỉ liệt kê thiếu ngữ cảnh (`limit_listed_skills`) và áp dụng quy tắc phân loại tất định `hr-screening-v1` (`interview` / `clarify` / `hold`). Graceful shutdown trả công việc về `pending`; phục hồi công việc bị gián đoạn dựa trên lease khi restart.
- `recommendation_worker`: làm mới vector Jina v3 theo lô cho các tin mở và hồ sơ nghề nghiệp được ứng viên đồng ý. Khi thiếu `JINA_API_KEY` hoặc dịch vụ gián đoạn, API gợi ý tự chuyển sang xếp hạng tất định theo kỹ năng, vị trí, ngành nghề và sở thích.

## Thư mục chính

- `backend/routes`: API theo nghiệp vụ (`profiles`, `jobs`, `cvs`, `applications`, `quality`, `recommendations`); `models`, `schemas`, `presenters`, `rubric`: dữ liệu, wire format và quy tắc sàng lọc.
- `backend/files.py`, `backend/pdf_text.py`, `backend/text_clean.py`: kiểm tra tệp, trích xuất PDF/DOCX, OCR local RapidOCR/ONNX và Supabase Storage.
- `backend/ai.py`: adapter Gemini (`GeminiAnalyzer`), prompt `hr-screening-v2` và `JOB_DRAFT_PROMPT`, kiểm tra bằng chứng, cache và `AnalysisWorker`.
- `backend/criteria.py`, `backend/criterion_embeddings.py`, `backend/recommendations.py`, `backend/recommendation_worker.py`: gợi ý kỹ năng/tiêu chí Jina v3 và hệ thống gợi ý việc làm.
- `src/pages`, `src/components`, `src/lib`: giao diện React/TypeScript, cache công khai/riêng tư và gọi API.
- `backend/tests`, `e2e`: kiểm thử tự động với dịch vụ giả lập; production không import các module này.

## Kiểm chứng bởi con người

`analysis_reviews` lưu lần đối chiếu gần nhất theo `analysis_id`: người kiểm tra, nhận định (`agree`/`disagree`/`needs_verification`), kết luận sàng lọc độc lập của HR (`humanRecommendation`), ghi chú cơ sở và thời gian. PUT cập nhật phản hồi mà không ghi đè kết quả AI. API `/api/jobs/{id}/insights` thống kê toàn bộ hồ sơ và tính `agreementRate` trên các phản hồi đã kết luận (`agree`/`disagree`). Đây là chỉ số giám sát vận hành, chưa phải độ chính xác trên tập nhãn độc lập.
