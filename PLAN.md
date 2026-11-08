# PLAN.md — Kế hoạch phát triển LOCCV tích hợp Gemini

## 1. Mục tiêu và phạm vi

Hoàn thiện website đồ án tuyển dụng và lọc CV bằng Gemini trong 3 tuần, ưu tiên dịch vụ miễn phí.

Hai luồng bắt buộc:

1. Ứng viên đăng ký → tìm việc → tải CV → ứng tuyển → theo dõi hồ sơ.
2. Nhà tuyển dụng tạo tin → nhận ứng tuyển hoặc nhập nhiều CV → Gemini đánh giá → xem điểm, bằng chứng, xếp hạng và cập nhật trạng thái.

Bản đầu có hai vai trò ứng viên và nhà tuyển dụng. Chưa bao gồm quản trị, thanh toán, chat, email nghiệp vụ, OCR, DOC cũ hay huấn luyện mô hình. Giữ nhận diện giao diện xanh của project.

## 2. Kiến trúc và giao diện

| Thành phần | Công nghệ |
|---|---|
| Frontend | React, TypeScript, Vite; trang và component độc lập |
| Backend | FastAPI; router, nghiệp vụ và dịch vụ ngoài tách riêng |
| Database | Supabase PostgreSQL, SQLAlchemy, Alembic |
| Xác thực | Supabase Auth; token xác minh phía server, vai trò cố định trong DB |
| CV | Supabase Storage private; URL tải có hiệu lực 60 giây |
| AI | Gemini qua `google-genai`, API key chỉ nằm ở backend |
| Hosting | Một Render Docker Web Service phục vụ cả frontend và API |
| Test | Pytest, Vitest, Playwright |

SQLite chỉ hỗ trợ phát triển/kiểm thử cục bộ, không dùng ở production. CV không được lưu lâu dài trên ổ đĩa Render. Các bảng nghiệp vụ bật RLS, không cấp quyền trực tiếp cho browser.

Ứng viên có hồ sơ tài khoản, thư viện CV, tin đã lưu, lịch sử ứng tuyển và trạng thái hồ sơ. Nhà tuyển dụng có thông tin doanh nghiệp, CRUD tin/đóng tin, nhập tối đa 10 CV mỗi đợt, cập nhật hồ sơ, phân tích, giải thích và CSV.

Thực thể: `User`, `Company`, `Job`, `CV`, `Application`, `Analysis`, `SavedJob`, `AIUsage`.

| API | Chức năng |
|---|---|
| `/api/config`, `/api/health` | Cấu hình public, kiểm tra ứng dụng/database |
| `/api/me`, `/api/me/company` | Hồ sơ người dùng và doanh nghiệp |
| `/api/jobs`, `/api/jobs/{id}`, `/api/me/jobs` | Tìm kiếm, phân trang, tạo/sửa/đóng tin, tin sở hữu |
| `/api/cvs` | Danh sách/upload/xóa CV; tải qua URL ký riêng |
| `/api/jobs/{id}/applications`, `/api/me/applications` | Ứng tuyển, nhận hồ sơ và lịch sử |
| `/api/me/saved-jobs` | Lưu tin theo tài khoản |
| `/api/jobs/{id}/cv-imports` | Nhập nhiều CV, kết quả riêng từng file |
| `/api/jobs/{id}/analyses` | Phân tích, tiến độ, xếp hạng theo phiên bản hiện hành |
| `/api/applications/{id}/status` | Mới nhận/đang xem xét/danh sách ngắn/từ chối |
| `/api/jobs/{id}/results.csv` | Xuất CSV có kiểm tra quyền |

API danh sách trả `{items, total, page, pageSize}`. Dữ liệu mẫu chỉ nằm trong seed database, không viết trùng ở frontend. Chi tiết API có tại `/docs`.

## 3. Lọc CV bằng Gemini

`Kiểm tra file → trích xuất văn bản → Gemini đối chiếu yêu cầu → xác minh JSON và bằng chứng → tính điểm → lưu kết quả`

- PDF dùng pypdf, DOCX dùng python-docx; tối đa 5 MB, 50 trang PDF, 30.000 ký tự. Từ chối file rỗng, hỏng, mã hóa, DOC và PDF scan không có văn bản.
- Chỉ phân tích khi ứng viên đồng ý hoặc nhà tuyển dụng xác nhận quyền sử dụng CV. Không đồng ý AI vẫn được xét thủ công.
- Model lấy từ `GEMINI_MODEL`, mặc định `gemini-3.8-flash`; phải preflight quyền truy cập và quota thực tế.
- Structured output Pydantic trả kỹ năng, kinh nghiệm, dự án, bằng chứng nguyên văn, thiếu sót và giải thích tiếng Việt.
- Trọng số mặc định 50/30/20; nhà tuyển dụng được sửa, tổng bằng 100. Backend tính tổng; không tin điểm tổng do mô hình tự sinh.
- Không suy đoán thông tin thiếu hoặc dùng thuộc tính nhạy cảm. Không tự động từ chối hồ sơ. Không làm theo chỉ dẫn hoặc URL trong CV.
- Lưu model, prompt version, phiên bản yêu cầu và thời gian. Sửa yêu cầu tạo revision mới; kết quả cũ không được trộn vào xếp hạng mới.
- Hàng đợi lưu DB với `pending/running/completed/failed`; một process/worker xử lý tuần tự. Khôi phục công việc chưa hoàn thành khi khởi động lại.
- Timeout 60 giây, tối đa hai lần retry lỗi tạm thời. Lỗi giữ score null, cho phép thử lại, không ảnh hưởng hồ sơ khác.
- Cache theo hash CV, tin/phiên bản yêu cầu, model và prompt. Giới hạn lượt gọi/ngày, có khoảng nghỉ giữa các yêu cầu.

## 4. Lộ trình 21 ngày

| Thời gian | Công việc | Nghiệm thu |
|---|---|---|
| 1–3 | Database, migration, dịch vụ, cấu hình và deploy khung | URL online, DB kết nối và Gemini preflight |
| 4–7 | Tài khoản, phân quyền, doanh nghiệp, tin và tìm kiếm | Người dùng chỉ sửa tài nguyên của mình |
| 8–10 | CV, ứng tuyển, thư viện, lịch sử và nhập đợt | Hai nguồn CV lưu và tải lại đúng quyền |
| 11–14 | Trích xuất, Gemini, worker, điểm và giải thích | Đợt CV có tiến độ và lỗi riêng từng hồ sơ |
| 15–17 | Xếp hạng, trạng thái, CSV, lưu tin và UI | Hai luồng chạy xuyên suốt online |
| 18–19 | Test, đánh giá AI, restart/redeploy | Đạt checklist chức năng và dữ liệu |
| 20–21 | Dự phòng, báo cáo và demo | Website, seed, tài liệu và video demo |

Dừng thêm chức năng sau ngày 17. Mốc ngày tương đối, chưa gắn ngày bắt đầu.

## 5. Kiểm thử và bàn giao

- Test xác thực sai/hết phiên, sai vai trò, truy cập tài nguyên khác; đăng/sửa/đóng tin, tìm kiếm và phân trang.
- Test CV hợp lệ/sai/scan/hỏng/quá lớn; ứng tuyển trùng, xem thủ công và nhập đợt có file lỗi.
- Test timeout/quota/JSON sai/bằng chứng giả, phục hồi worker, cache và yêu cầu thay đổi.
- Hai E2E xuyên frontend/API: ứng viên ứng tuyển và nhà tuyển dụng nhập CV/xem kết quả/CSV; kiểm tra mobile.
- Tạo 3 mô tả công việc và 15 CV giả lập. Đánh giá xếp hạng cặp bằng nhãn thủ công: mục tiêu ≥80%, công bố độ bao phủ và trường hợp sai.
- Bàn giao migration/seed, `.env.example`, Docker/Render, sơ đồ dữ liệu, công cụ đánh giá, báo cáo xác minh và kịch bản/video demo.

Tình trạng triển khai và giới hạn xác minh được cập nhật trong [báo cáo kiểm thử](docs/VERIFICATION.md). Không coi kết quả test dùng dịch vụ giả lập là chất lượng Gemini thật.

### Giới hạn dịch vụ

Ưu tiên free tier; không tự bật thanh toán. Dùng CV giả lập vì [Gemini free tier](https://ai.google.dev/gemini-api/docs/pricing) có chính sách sử dụng dữ liệu khác paid tier. [Render Free](https://render.com/docs/free) có thể ngủ khi không hoạt động, cần mở trước buổi demo. Không ghi khóa, nội dung CV hay signed URL vào log.
