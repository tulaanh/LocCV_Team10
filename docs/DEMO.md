# Kịch bản demo LOCCV

## Chuẩn bị

- Cấu hình và preflight Supabase/Gemini (`python -m backend.check_services --setup-storage` và `--test-ai`); website online và `/api/health` báo OK.
- Đăng ký và xác nhận trước một ứng viên, một nhà tuyển dụng; không đưa mật khẩu/khóa lên slide.
- Chạy `python -m backend.demo_data`; dùng 15 CV trong `artifacts/synthetic` và yêu cầu tương ứng trong `dataset.json`.
- Mở website trước giờ demo để tránh cold start free tier. Kiểm tra quota và một lần phân tích trước buổi trình bày.

## 1. Nhà tuyển dụng thiết lập tin

Đăng nhập nhà tuyển dụng → Quản lý tuyển dụng → Thông tin doanh nghiệp → **+ Đăng tin**. Chọn **Đăng tin có AI** (gợi ý kỹ năng Jina v3, xem mẫu yêu cầu TopCV, tạo JD nháp bằng Gemini) hoặc **Đăng tin truyền thống**, cấu hình tiêu chí **Bắt buộc (Must-have)** / **Ưu tiên (Nice-to-have)** rồi xác nhận. Mở trang chi tiết để chứng minh tin lấy từ database.

## 2. Ứng viên khám phá, nhận gợi ý và nộp hồ sơ

Trong cửa sổ khác đăng nhập ứng viên → hoàn tất Career Onboarding hoặc cập nhật Hồ sơ nghề nghiệp → xem tab **Dành cho bạn** → tìm React → lưu tin → ứng tuyển bằng `FE01.docx` (hoặc nhập văn bản CV) → nhập thư giới thiệu → đồng ý gửi hồ sơ và chọn phân tích AI. Mở **Hồ sơ đã nộp** để xem trạng thái và thông báo.

Nếu không chọn AI, hồ sơ vẫn được nhận và nhà tuyển dụng xem thủ công. Không đổi lựa chọn đồng ý để ép chấm AI.

## 3. Nhà tuyển dụng nhập CV và xem phiếu sàng lọc

Mở lại dashboard → nhập FE02–FE05; có thể thêm một file hỏng để cho thấy lỗi riêng từng file. Xác nhận quyền sử dụng CV giả lập. Theo dõi `pending/running/completed/failed`, lọc theo nhóm kết quả (`Đề xuất phỏng vấn`, `Cân nhắc · Cần làm rõ`, `Chưa phù hợp hiện tại`).

Mở **Xem phiếu sàng lọc** → trình bày đối chiếu từng tiêu chí Bắt buộc/Ưu tiên, trích dẫn nguyên văn, điểm mạnh/rủi ro và câu hỏi phỏng vấn gợi ý. Kết quả chỉ hỗ trợ sàng lọc; không tự từ chối hồ sơ. Chuyển một hồ sơ sang **Hồ sơ tiềm năng** hoặc **Mời phỏng vấn**, xuất CSV.

## 4. Thay đổi tiêu chí yêu cầu

Sửa yêu cầu hoặc tiêu chí rubric → `revision` tăng. Chứng minh kết quả cũ được đánh dấu và không xuất hiện trong bảng hiện hành. Yêu cầu phân tích lại; dữ liệu cũ vẫn được giữ.

## 5. Đánh giá và giới hạn

Mở báo cáo `artifacts/evaluation.json` từ lần gọi provider thật: số cặp đúng, tổng cặp, độ bao phủ và ví dụ sai. Nếu chưa có báo cáo, nói rõ chưa đo, không dùng điểm giả của test làm kết quả AI.

Nêu giới hạn: OCR local tối đa 5 trang/45 giây và có thể sai dấu tiếng Việt; không DOC, dữ liệu nhỏ, phụ thuộc quota và model, chưa scale nhiều instance. Redeploy thử trước buổi nghiệm thu để kiểm tra DB/CV vẫn còn.

## Video

`npm run test:e2e` tạo video WebM cho hai luồng và screenshot desktop/mobile. Video này dùng dịch vụ giả lập, phù hợp minh họa chức năng UI/API; video nghiệm thu dịch vụ thật cần quay sau khi cấu hình cloud và hoàn tất preflight.

## Demo phần nâng cấp Career Lab và kiểm tra email

1. Tại trang đăng ký, dùng lại email đã đăng ký và xác nhận: giao diện báo email đã được đăng ký, không hiển thị thông báo tạo tài khoản thành công.
2. Tại trang việc làm, nhập `ReactJS, TS`: tin Frontend React trong dữ liệu seed hiện khớp 2/4 kỹ năng; CSS và Testing là phần cần bổ sung. Giải thích đây là đối chiếu từ khóa với tên tương đương, tách biệt với phân tích CV bằng AI.
3. Chọn 2–3 tin để so sánh. Mở “So sánh ngay” và trình bày khác biệt về lương, địa điểm, kinh nghiệm, kỹ năng. Khi đã chọn 3 tin, các lựa chọn mới được khóa cho đến khi bỏ một tin.
4. Thử trên màn hình điện thoại, bỏ từng lựa chọn và xóa kỹ năng để thấy kết quả cập nhật ngay.

## Demo kiểm chứng AI–HR và dashboard

Mở tin có kết quả → **Xem phiếu sàng lọc → Đối chiếu trước khi quyết định → Xem CV và yêu cầu dùng để đánh giá**. Đối chiếu bằng chứng với văn bản và file gốc, chọn nhận định (`đồng ý`/`không đồng ý`/`cần xác minh`), chọn kết luận sàng lọc độc lập của HR và ghi cơ sở. Lưu đối chiếu, đóng hộp thoại để xem **tỷ lệ đồng thuận AI–HR** (`agreementRate`) cập nhật trên dashboard. Kết quả AI và trạng thái tuyển dụng không bị thay đổi. Mở **Về AI** để giải thích quy tắc phân loại tất định Bắt buộc / Ưu tiên cho người nghe.

Video chức năng E2E dùng dịch vụ ngoài giả lập đóng gói trong `artifacts/demo`; không gọi kết quả giả lập là kết quả model thật.
