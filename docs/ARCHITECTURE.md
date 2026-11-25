# Kiến trúc LOCCV

## Rubric theo yêu cầu ngày 12/11/2026

Job có `rubric` và `rubric_confirmed`; API yêu cầu tổng trọng số 100%, ID duy nhất, quy tắc đầy đủ/một phần và xác nhận. Snapshot lưu cả rubric và `requirement-status-v1`. Prompt cv-match-v3 trả `requirementMatches`; worker xác minh đủ ID/trích dẫn và backend quy đổi trạng thái thành điểm rồi tổng hợp nhóm. Tin cũ không có rubric giữ cách tính ba nhóm. Bộ chấm độc lập và báo cáo cấp yêu cầu chạy bằng `backend.benchmark`; bộ nhãn khởi đầu chưa có người chấm. Migration hiện hành là `20261112_job_rubric`.

```mermaid
flowchart LR
  Browser[React / TypeScript] -->|email + password| Auth[Supabase Auth]
  Auth -->|access token| Browser
  Browser -->|Bearer token + API| API[FastAPI trên Render]
  API -->|xác minh token| Auth
  API --> DB[(Supabase PostgreSQL)]
  API --> Files[Supabase Storage private]
  Worker[Worker một process] --> DB
  Worker -->|văn bản + yêu cầu| Gemini[Gemini hoặc NineRouter JSON schema]
  API -->|phục vụ dist| Browser
```

## Dữ liệu

```mermaid
erDiagram
  USERS ||--o| COMPANIES : owns
  COMPANIES ||--o{ JOBS : publishes
  USERS ||--o{ CVS : uploads
  USERS ||--o{ APPLICATIONS : submits
  JOBS ||--o{ APPLICATIONS : receives
  CVS ||--o{ APPLICATIONS : attached_to
  APPLICATIONS ||--o{ ANALYSES : evaluated_by
  JOBS ||--o{ ANALYSES : revision_snapshot
  USERS ||--o{ SAVED_JOBS : saves
  JOBS ||--o{ SAVED_JOBS : referenced_by
  ANALYSES ||--o| ANALYSIS_REVIEWS : human_verification
  USERS ||--o{ ANALYSIS_REVIEWS : reviews
```

`Application.candidate_id` có thể null khi nhà tuyển dụng nhập CV, không tự tạo tài khoản ứng viên. Unique `(job_id, candidate_id)` ngăn ứng tuyển trùng. CV gắn với hồ sơ không được xóa qua API để tránh phá lịch sử.

Mỗi Analysis lưu snapshot yêu cầu và trọng số bất biến. Revision tăng khi nội dung dùng để đánh giá thay đổi. Bảng xếp hạng/CSV chỉ lấy revision, model và prompt version hiện hành. Lịch sử vẫn cho xem kết quả cũ kèm nhãn cần đánh giá lại.

## Ranh giới truy cập

Supabase Auth quản lý mật khẩu và refresh token. Browser dùng public anon key; service-role key và DB URL chỉ nằm trên server. Backend gọi `/auth/v1/user` để xác minh access token; không tin sessionStorage hoặc JWT chưa xác minh.

Lần truy cập đầu tạo hồ sơ từ vai trò đăng ký candidate/recruiter. Sau đó vai trò được lấy từ database, không thay bằng metadata người dùng sửa. Không có vai trò admin trong API.

Các bảng nghiệp vụ bật RLS và không có policy cho client truy cập trực tiếp. Backend phải kết nối bằng role server có quyền truy cập schema. CV bucket private, không thêm policy public. Mọi signed URL đều đi qua kiểm tra chủ CV hoặc chủ tin nhận hồ sơ, hạn 60 giây. Không bật access log Uvicorn để tránh ghi URL nhạy cảm.

## Worker

Chạy đúng một Uvicorn process, một instance. Worker tuần tự đọc hàng đợi DB, tính quota ngày UTC và ghi kết quả. Graceful shutdown trả công việc về pending; phục hồi công việc bị gián đoạn dựa trên lease khi restart. Không mở rộng nhiều replica trước khi bổ sung distributed queue/lease phù hợp.

Dịch vụ AI chỉ nhận văn bản và snapshot; không gửi file gốc, không bật tools hay truy cập URL trong CV. Email và chuỗi điện thoại được che ở bước gửi AI; đây không phải bảo đảm ẩn danh hoàn toàn. Điểm thành phần được xác thực, bằng chứng phải có trong văn bản đầu vào. Lỗi không được thay bằng điểm 0.

## Thư mục

- `backend/routes`: API theo nghiệp vụ; `models`, `schemas`, `presenters`: dữ liệu và wire format.
- `backend/files.py`: kiểm tra/extract và Supabase Storage.
- `backend/ai.py`: Gemini và NineRouter adapters, prompt, cache và worker.
- `src/pages`, `src/components`, `src/lib`: giao diện, gọi API và xử lý trạng thái.
- `backend/tests`, `e2e`: test có dịch vụ giả lập; production không import các module này.

## Kiểm chứng bởi con người

`analysis_reviews` lưu lần đối chiếu gần nhất theo analysis_id: người kiểm tra, nhận định, điểm đối chiếu, cơ sở nhận xét và thời gian. PUT cập nhật phản hồi; không thay đổi điểm AI. Chỉ chủ tin được đọc văn bản CV và ghi phản hồi. Bảng mới bật RLS trên PostgreSQL, không cấp policy client. API insights đếm toàn bộ hồ sơ và tính sai số tuyệt đối trung bình trên phân tích hoàn tất thuộc revision/model/prompt hiện tại. Đây là chỉ số phản hồi vận hành, không phải độ chính xác độc lập.
