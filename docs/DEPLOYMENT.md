# Chạy local và triển khai online

## 1. Tạo Supabase

Tạo project Supabase, lấy Project URL, public anon key và service-role key. Đặt trong `.env` theo `.env.example`. Không gửi khóa trong chat, commit Git hoặc dùng service-role key thay cho anon key.

Với PostgreSQL, lấy connection string trong Connect. Dùng Supavisor **session pooler** nếu máy/hosting chỉ có IPv4; đổi prefix thành `postgresql+psycopg://`. Mật khẩu có ký tự đặc biệt cần URL-encode. Giữ `sslmode=require`.

Semantic matching dùng Gemini Embedding (`gemini-embedding-001`, 768 chiều) và Supabase pgvector. Đặt `EMBEDDING_API_KEY` bằng Gemini API key có quyền embedding; nếu bỏ trống, hệ thống dùng `GEMINI_API_KEY`. Embedding chỉ xếp ưu tiên, không loại bỏ CV; LLM vẫn chấm điểm và kiểm tra bằng chứng như trước.

Trong Auth → URL Configuration đặt Site URL là URL website và thêm `http://127.0.0.1:5173` cùng `http://127.0.0.1:5173/?auth=reset` vào redirect allowlist cho local. Thêm URL website production tương ứng, gồm `/?auth=reset`, vào allowlist. Luồng “Quên mật khẩu?” gửi email Supabase Auth; liên kết quay lại trang đặt mật khẩu mới. Mặc định xác nhận email theo cấu hình Supabase. Trong bản demo không có SMTP riêng, có thể tạo trước tài khoản thử và xác nhận email qua dashboard.

## 2. Database và CV

```powershell
python -m alembic upgrade head
python -m backend.check_services --setup-storage
```

Migration tạo bảng và bật RLS cho dữ liệu nghiệp vụ trên PostgreSQL. Không cấp policy trực tiếp cho `anon`/`authenticated`; các API dùng connection DB server, kiểm tra vai trò và quyền sở hữu. Không dùng DB connection role client không có quyền RLS để chạy backend.

Preflight chỉ tạo hoặc cập nhật bucket khi truyền `--setup-storage`, yêu cầu bucket `cvs` là private. Bucket giới hạn 5 MB và hỗ trợ MIME PDF, DOCX và `text/plain` cho CV nhập trực tiếp. Với bucket đã tồn tại, chạy lại lệnh trên để thêm `text/plain`. Không chuyển bucket sang public hoặc thêm policy tải public. Kiểm tra trong Storage dashboard sau khi tạo.

## 3. Gemini

### Gemini API trực tiếp

Phân tích CV và embedding gọi Gemini API trực tiếp; không có cấu hình hay fallback NineRouter. Tạo API key trong Google AI Studio, đặt `GEMINI_API_KEY` và chọn model Gemini có structured output, ví dụ:

```dotenv
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
GEMINI_MODEL=gemini-3.5-flash
```

Đặt các biến trong `.env` hoặc Environment secrets. Chạy `python -m backend.check_services --test-ai` để gọi Gemini thật một lần bằng dữ liệu giả lập. Quota của nhà cung cấp phải kiểm tra trong AI Studio. Ứng dụng mặc định giới hạn 20 lượt/ngày UTC, nghỉ ít nhất 12 giây giữa các tác vụ; retry cũng tính quota. Điều chỉnh cấu hình theo hạn mức thực tế.

## 4. Triển khai Render

1. Đưa repository lên GitHub/GitLab do bạn quản lý; không đẩy `.env`, `.venv`, file DB hoặc CV thật.
2. Trong Render tạo Blueprint từ repository, dùng `render.yaml`; Docker build frontend và cài backend.
3. Điền `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` và `GEMINI_API_KEY` bằng Environment secrets. Chọn free plan như manifest; không tự nâng gói.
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

Render Free có thể ngủ, khởi động lại và có ổ đĩa tạm; mở website trước buổi demo. CV nằm Supabase Storage và DB nằm PostgreSQL nên không phụ thuộc ổ đĩa Render. Chỉ dựa vào kết quả đã lưu khi quota AI hết; không thay bằng điểm giả.

Theo dõi `/api/health`, log `analysis_id/status`, số pending/failed trên dashboard và quota AI Studio. Không bật log nội dung CV, khóa hoặc signed URL. Trước buổi demo xuất bản sao dữ liệu giả lập cần thiết từ Supabase; không coi free tier là có backup bảo đảm.

Rollback bằng phiên bản Docker/commit đã biết tốt trên Render. Không tự downgrade DB chứa dữ liệu thật; migration cần tương thích phiên bản trước hoặc phải có backup. Với migration hiện tại, đổi code không xóa dữ liệu nghiệp vụ.

Tài liệu chính thức: [Render Free](https://render.com/docs/free), [Supabase Auth](https://supabase.com/docs/reference/python/auth-getuser), [private Storage](https://supabase.com/docs/guides/storage/serving/downloads), [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output), [Gemini pricing/quota](https://ai.google.dev/gemini-api/docs/pricing).
