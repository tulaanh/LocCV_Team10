# Chạy local và triển khai online

## 1. Tạo Supabase

Tạo project Supabase, lấy Project URL, public anon key và service-role key. Đặt trong `.env` theo `.env.example`. Không gửi khóa trong chat, commit Git hoặc dùng service-role key thay cho anon key.

Với PostgreSQL, lấy connection string trong Connect. Dùng Supavisor **session pooler** nếu máy/hosting chỉ có IPv4; đổi prefix thành `postgresql+psycopg://`. Mật khẩu có ký tự đặc biệt cần URL-encode. Giữ `sslmode=require`.

Trong Auth → URL Configuration đặt Site URL là URL website và thêm `http://127.0.0.1:5173` vào redirect allowlist cho local. Mặc định xác nhận email theo cấu hình Supabase. Trong bản demo không có SMTP riêng, có thể tạo trước tài khoản thử và xác nhận email qua dashboard.

## 2. Database và CV

```powershell
python -m alembic upgrade head
python -m backend.check_services --setup-storage
```

Migration tạo bảng và bật RLS cho dữ liệu nghiệp vụ trên PostgreSQL. Không cấp policy trực tiếp cho `anon`/`authenticated`; các API dùng connection DB server, kiểm tra vai trò và quyền sở hữu. Không dùng DB connection role client không có quyền RLS để chạy backend.

Preflight chỉ tạo hoặc cập nhật bucket khi truyền `--setup-storage`, yêu cầu bucket `cvs` là private. Bucket giới hạn 5 MB và hỗ trợ MIME PDF, DOCX và `text/plain` cho CV nhập trực tiếp. Với bucket đã tồn tại, chạy lại lệnh trên để thêm `text/plain`. Không chuyển bucket sang public hoặc thêm policy tải public. Kiểm tra trong Storage dashboard sau khi tạo.

## 3. Gemini

### Dùng NineRouter thay cho Gemini trực tiếp

Cấu hình hiện tại dùng NineRouter theo yêu cầu của chủ dự án:

```dotenv
AI_PROVIDER=nine_router
NINE_ROUTER_BASE_URL=https://nine-router-i15k.onrender.com/v1
NINE_ROUTER_API_KEY=YOUR_SERVER_ONLY_KEY
NINE_ROUTER_MODEL=HR-TECH
```

`HR-TECH` là alias được endpoint này trả về qua `/v1/models`, không phải model ID dùng trực tiếp với Google. Backend gọi `/v1/chat/completions`, yêu cầu JSON Schema và xác minh lại kết quả/bằng chứng bằng Pydantic. Nếu upstream báo rõ không hỗ trợ JSON Schema, dùng JSON object kèm schema trong prompt và vẫn kiểm tra đầy đủ ở server. Không có fallback sang điểm giả.

Khóa NineRouter chỉ nằm trong `.env`/Render secrets, không được trả về `/api/config` hoặc đưa vào frontend. Model, provider và fingerprint endpoint nằm trong định danh task/cache để không dùng nhầm kết quả giữa hai dịch vụ. Tác vụ của cấu hình cũ không tự chạy qua provider mới; nhà tuyển dụng cần yêu cầu phân tích lại để tạo task phù hợp.

`python -m backend.check_services --test-ai` và `python -m backend.evaluate` dùng provider đã chọn. Bước preflight đã xác minh một CV giả lập qua NineRouter; chưa thay thế việc đánh giá đủ 15 CV. Nội dung đồng ý gửi dữ liệu trên UI hiển thị provider hiện hành. Không suy đoán model phía sau alias hoặc cam kết chính sách dữ liệu của router.

### Dùng Gemini trực tiếp

Đặt `AI_PROVIDER=gemini`, sau đó cấu hình khóa/model Google như dưới đây. Các biến NineRouter không được dùng trong chế độ này.

Tạo API key trong Google AI Studio, đặt `GEMINI_API_KEY`. `GEMINI_MODEL` mặc định `gemini-3.5-flash-lite`; nếu tài khoản không có model/hạn mức, thay bằng model structured-output khả dụng rồi chạy preflight. Không tự bật thanh toán để giải quyết lỗi quota.

```powershell
python -m backend.check_services --test-ai
```

Lệnh này gọi Gemini thật một lần bằng dữ liệu giả lập. Quota của nhà cung cấp phải kiểm tra trong AI Studio. Ứng dụng mặc định giới hạn 20 lượt/ngày UTC, nghỉ ít nhất 12 giây giữa các tác vụ; retry cũng tính quota. Điều chỉnh cấu hình theo hạn mức thực tế.

## 4. Triển khai Render

1. Đưa repository lên GitHub/GitLab do bạn quản lý; không đẩy `.env`, `.venv`, file DB hoặc CV thật.
2. Trong Render tạo Blueprint từ repository, dùng `render.yaml`; Docker build frontend và cài backend.
3. Điền `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `NINE_ROUTER_BASE_URL`, `NINE_ROUTER_API_KEY` bằng Environment secrets. Manifest hiện chọn `AI_PROVIDER=nine_router`, model `HR-TECH`; nếu chọn Gemini phải đổi provider và cung cấp biến Gemini tương ứng. Chọn free plan như manifest; không tự nâng gói.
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

### Chẩn đoán máy chạy được, máy bị từ chối AI

Chạy `python -m backend.check_services --check-ai-access` trên từng máy. Lệnh kiểm tra `/v1/models` bằng khóa trong cấu hình và không gửi CV. Nếu HTTP 401, kiểm tra khóa **của router đúng endpoint đó**, không nhầm với khóa Gemini/OpenAI ở phía upstream; nếu đã sửa `.env`, khởi động lại backend. Nếu xác thực được nhưng alias không được liệt kê, kiểm tra `NINE_ROUTER_MODEL` trong dashboard router. Không dùng việc đổi/bỏ header bảo vệ để bỏ qua xác thực.

### PDF ảnh và OCR

Chạy lại `pip install -r backend/requirements.txt` sau khi cập nhật. PDF chữ dùng pypdf; trang ít chữ thử PDFium rồi OCR local bằng model đóng gói cùng RapidOCR, không gửi ảnh tới dịch vụ ngoài. Giới hạn 5 trang OCR và 45 giây/file; độ chính xác phụ thuộc chất lượng ảnh, model mặc định chưa bảo đảm dấu tiếng Việt. Khi cần chính xác, dùng PDF có lớp chữ/DOCX hoặc nhập nội dung CV. Docker cài thêm `libgl1`, `libglib2.0-0` cho thư viện ảnh. Cần thử lại build và bộ nhớ trên hosting thực tế trước khi deploy.

Render Free có thể ngủ, khởi động lại và có ổ đĩa tạm; mở website trước buổi demo. CV nằm Supabase Storage và DB nằm PostgreSQL nên không phụ thuộc ổ đĩa Render. Chỉ dựa vào kết quả đã lưu khi quota AI hết; không thay bằng điểm giả.

Theo dõi `/api/health`, log `analysis_id/status`, số pending/failed trên dashboard và quota AI Studio. Không bật log nội dung CV, khóa hoặc signed URL. Trước buổi demo xuất bản sao dữ liệu giả lập cần thiết từ Supabase; không coi free tier là có backup bảo đảm.

Rollback bằng phiên bản Docker/commit đã biết tốt trên Render. Không tự downgrade DB chứa dữ liệu thật; migration cần tương thích phiên bản trước hoặc phải có backup. Với migration hiện tại, đổi code không xóa dữ liệu nghiệp vụ.

Tài liệu chính thức: [Render Free](https://render.com/docs/free), [Supabase Auth](https://supabase.com/docs/reference/python/auth-getuser), [private Storage](https://supabase.com/docs/guides/storage/serving/downloads), [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output), [Gemini pricing/quota](https://ai.google.dev/gemini-api/docs/pricing).
