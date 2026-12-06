# Chạy local và triển khai online

## 1. Tạo Supabase

Tạo project Supabase, lấy Project URL, public anon key và service-role key. Đặt trong `.env` theo `.env.example`. Không gửi khóa trong chat, commit Git hoặc dùng service-role key thay cho anon key.

Với PostgreSQL, lấy connection string trong Connect. Dùng Supavisor **session pooler** nếu máy/hosting chỉ có IPv4; đổi prefix thành `postgresql+psycopg://`. Mật khẩu có ký tự đặc biệt cần URL-encode. Giữ `sslmode=require`.

Tìm ứng viên dùng Gemini Embedding (`gemini-embedding-001`, 768 chiều) và Supabase pgvector. Đặt `EMBEDDING_API_KEY` bằng Gemini API key có quyền embedding; nếu bỏ trống, hệ thống dùng `GEMINI_API_KEY`. CV mặc định không xuất hiện trong tìm kiếm; ứng viên phải bật quyền tìm thấy trong lúc nộp CV hoặc trang hồ sơ. Khi bật, nội dung CV được gửi đến Gemini để tạo embedding và tìm ứng viên. Tắt quyền sẽ xóa vector và chặn các lượt tìm kiếm sau đó, nhưng không rút CV đã được chia sẻ qua hồ sơ ứng tuyển. Đồng ý tìm kiếm không đồng nghĩa đồng ý phân tích AI.

Trong Auth → URL Configuration đặt Site URL là URL website và thêm `http://127.0.0.1:5173` cùng `http://127.0.0.1:5173/?auth=reset` vào redirect allowlist cho local. Thêm URL website production tương ứng, gồm `/?auth=reset`, vào allowlist. Luồng “Quên mật khẩu?” gửi email Supabase Auth; liên kết quay lại trang đặt mật khẩu mới. Mặc định xác nhận email theo cấu hình Supabase. Trong bản demo không có SMTP riêng, có thể tạo trước tài khoản thử và xác nhận email qua dashboard.

## 2. Database và CV

```powershell
python -m alembic upgrade head
python -m backend.check_services --setup-storage
```

Migration tạo bảng và bật RLS cho dữ liệu nghiệp vụ trên PostgreSQL. Không cấp policy trực tiếp cho `anon`/`authenticated`; các API dùng connection DB server, kiểm tra vai trò và quyền sở hữu. Không dùng DB connection role client không có quyền RLS để chạy backend.

Preflight chỉ tạo hoặc cập nhật bucket khi truyền `--setup-storage`, yêu cầu bucket `cvs` là private. Bucket giới hạn 5 MB và hỗ trợ MIME PDF, DOCX và `text/plain` cho CV nhập trực tiếp. Với bucket đã tồn tại, chạy lại lệnh trên để thêm `text/plain`. Không chuyển bucket sang public hoặc thêm policy tải public. Kiểm tra trong Storage dashboard sau khi tạo.

## 3. Gemini

Backend kết nối Gemini trực tiếp. Lưu khóa máy chủ trong `GEMINI_API_KEY`. `GEMINI_MODEL` chọn model phân tích CV và mặc định là `gemini-3.5-flash-lite`. Triển khai Gemini trong môi trường đủ điều kiện theo [điều khoản Gemini API](https://aistudio.google.com/docs/terms#age-requirements).

### Bật tạo JD

Quản trị viên đặt `GEMINI_API_KEY` và `GEMINI_JOB_DRAFT_MODEL=gemini-3.5-flash-lite` trên backend. `GEMINI_JOB_DRAFT_MODEL` để trống sẽ tắt tạo JD. Khóa chỉ lưu trong `.env` hoặc phần **Environment** của dịch vụ Render.

Sau khi chỉnh `.env`, khởi động lại backend. Trên Render, chọn **Save and deploy** để áp dụng biến cho bản đang chạy. Kiểm tra bằng cách mở **Đăng tin có AI**, chọn kỹ năng và bấm **Tạo JD bằng AI** với mô tả thử. [Thiết lập biến môi trường trên Render](https://render.com/docs/configure-environment-variables)

### Kiểm tra kết nối phân tích CV

```powershell
python -m backend.check_services --test-ai
```

Lệnh gửi một CV giả lập qua model sàng lọc. Tạo JD và phân tích CV dùng chung hạn mức của ứng dụng, mặc định 20 lượt mỗi ngày UTC và cách nhau ít nhất 12 giây.

## 4. Triển khai Render

1. Đưa repository lên GitHub/GitLab do bạn quản lý; không đẩy `.env`, `.venv`, file DB hoặc CV thật.
2. Trong Render tạo Blueprint từ repository, dùng `render.yaml`; Docker build frontend và cài backend.
3. Điền `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` và `GEMINI_API_KEY` trong **Environment**. Khi áp dụng Blueprint mới cho dịch vụ hiện có, nhập `GEMINI_API_KEY` trực tiếp trong Dashboard. Khai báo `sync: false` chỉ nhắc nhập khóa trong lần tạo Blueprint đầu tiên. [Biến bí mật trong Render Blueprint](https://render.com/docs/blueprint-spec#prompting-for-secret-values)
4. Startup chạy migration rồi Uvicorn một worker. Không dùng `--reload`, không tăng replicas/workers.
5. Cập nhật Supabase Site URL/redirect allowlist sang URL Render HTTPS.
6. Chạy preflight bằng cấu hình cùng dự án từ local. Tạo tài khoản ứng viên và nhà tuyển dụng, cập nhật doanh nghiệp, đăng tin và thử hai luồng bằng CV giả lập.
7. Xem `/api/health`, kiểm tra dữ liệu/CV sau một lần redeploy. Health check không gọi Gemini để tránh tiêu quota.

Không seed tự động trong production. Nếu cần 9 tin mẫu, đăng nhập nhà tuyển dụng trước, lấy ID từ `/api/me` và chạy:

```powershell
python -m backend.seed --owner-id ID_NHA_TUYEN_DUNG
```

Chạy lệnh với `DATABASE_URL` cùng project, không phải DB local. Seed không tạo tài khoản Auth hoặc mật khẩu và không cho phép đăng nhập bằng seed ID.

## 5. Vận hành và rollback

### Chẩn đoán lỗi tạo JD

Thông báo *Tính năng tạo JD bằng Gemini chưa được bật* xuất hiện khi backend chưa đọc được `GEMINI_API_KEY` hoặc `GEMINI_JOB_DRAFT_MODEL`. Kiểm tra tên biến trong đúng dịch vụ và xác nhận lần deploy mới đã áp dụng cấu hình. Sau khi vượt qua bước này, Google AI Studio hiển thị quyền truy cập model và hạn mức nếu API Gemini trả lỗi.

### PDF ảnh và OCR

Chạy lại `pip install -r backend/requirements.txt` sau khi cập nhật. PDF chữ dùng pypdf; trang ít chữ thử PDFium rồi OCR local bằng model đóng gói cùng RapidOCR, không gửi ảnh tới dịch vụ ngoài. Giới hạn 5 trang OCR và 45 giây/file; độ chính xác phụ thuộc chất lượng ảnh, model mặc định chưa bảo đảm dấu tiếng Việt. Khi cần chính xác, dùng PDF có lớp chữ/DOCX hoặc nhập nội dung CV. Docker cài thêm `libgl1`, `libglib2.0-0` cho thư viện ảnh. Cần thử lại build và bộ nhớ trên hosting thực tế trước khi deploy.

Render Free có thể ngủ, khởi động lại và có ổ đĩa tạm; mở website trước buổi demo. CV nằm Supabase Storage và DB nằm PostgreSQL nên không phụ thuộc ổ đĩa Render. Chỉ dựa vào kết quả đã lưu khi quota AI hết; không thay bằng điểm giả.

Theo dõi `/api/health`, log `analysis_id/status`, số pending/failed trên dashboard và quota AI Studio. Không bật log nội dung CV, khóa hoặc signed URL. Trước buổi demo xuất bản sao dữ liệu giả lập cần thiết từ Supabase; không coi free tier là có backup bảo đảm.

Rollback bằng phiên bản Docker/commit đã biết tốt trên Render. Không tự downgrade DB chứa dữ liệu thật; migration cần tương thích phiên bản trước hoặc phải có backup. Với migration hiện tại, đổi code không xóa dữ liệu nghiệp vụ.

Tài liệu chính thức: [Render Free](https://render.com/docs/free), [Supabase Auth](https://supabase.com/docs/reference/python/auth-getuser), [private Storage](https://supabase.com/docs/guides/storage/serving/downloads), [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output), [Gemini pricing/quota](https://ai.google.dev/gemini-api/docs/pricing).
