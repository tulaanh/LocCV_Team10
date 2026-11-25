# Kịch bản demo LOCCV

## Chuẩn bị

- Cấu hình và preflight Supabase/provider AI; website online và `/api/health` báo OK.
- Đăng ký và xác nhận trước một ứng viên, một nhà tuyển dụng; không đưa mật khẩu/khóa lên slide.
- Chạy `python -m backend.demo_data`; dùng 15 CV trong `artifacts/synthetic` và yêu cầu tương ứng trong `dataset.json`.
- Mở website trước giờ demo để tránh cold start free tier. Kiểm tra quota và một lần phân tích trước buổi trình bày.

## 1. Nhà tuyển dụng thiết lập tin

Đăng nhập nhà tuyển dụng → Quản lý tuyển dụng → Thông tin doanh nghiệp → Đăng tin. Dùng yêu cầu Frontend React và trọng số 50/30/20. Mở trang chi tiết để chứng minh tin lấy từ database.

## 2. Ứng viên nộp hồ sơ

Trong cửa sổ khác đăng nhập ứng viên → tìm React → lưu tin → ứng tuyển bằng `FE01.docx` → nhập thư giới thiệu → đồng ý gửi hồ sơ và chọn phân tích AI. Mở lịch sử để xem hồ sơ thật và trạng thái.

Nếu không chọn AI, hồ sơ vẫn được nhận và nhà tuyển dụng xem thủ công. Không đổi lựa chọn đồng ý để ép chấm AI.

## 3. Nhà tuyển dụng nhập CV và xem kết quả

Mở lại dashboard → nhập FE02–FE05; có thể thêm một file hỏng để cho thấy lỗi riêng từng file. Xác nhận quyền sử dụng CV giả lập. Theo dõi pending/running/completed/failed, xem thứ tự theo điểm.

Mở “Xem giải thích” → trình bày điểm thành phần, bằng chứng nguyên văn, kỹ năng trích xuất và thông tin thiếu. Điểm chỉ là hỗ trợ đánh giá; không tự đổi hồ sơ sang từ chối. Chuyển một hồ sơ sang danh sách ngắn, xuất CSV.

## 4. Thay đổi yêu cầu

Sửa kỹ năng hoặc trọng số → revision tăng. Chứng minh kết quả cũ được đánh dấu và không xuất hiện trong bảng xếp hạng mới. Yêu cầu phân tích lại; dữ liệu cũ vẫn được giữ.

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

## Demo kiểm chứng AI và dashboard mới

Mở tin có kết quả → Xem giải thích → Xem CV và yêu cầu dùng để đánh giá. Đối chiếu bằng chứng với văn bản và file gốc, nhập điểm người kiểm tra, chọn nhận định và ghi cơ sở. Lưu đối chiếu, đóng hộp thoại để xem số hồ sơ được kiểm tra và độ lệch điểm cập nhật trên dashboard. Điểm AI và trạng thái tuyển dụng không bị thay đổi. Mở Về AI để giải thích cách tính điểm cho người nghe.

Ngày 11/11/2026 hạn mức 20 lượt/ngày đã dùng hết trong bộ đánh giá. Khi demo trước lúc đặt lại, trình bày kết quả đã có hoặc video E2E có nhãn giả lập; không gọi điểm FakeAnalyzer là kết quả model thật. Video chức năng đóng gói trong artifacts/demo.
