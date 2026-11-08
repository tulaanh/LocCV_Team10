# Kịch bản demo LOCCV

## Chuẩn bị

- Cấu hình và preflight Supabase/Gemini; website online và `/api/health` báo OK.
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

Mở báo cáo `artifacts/evaluation.json` từ lần gọi Gemini thật: số cặp đúng, tổng cặp, độ bao phủ và ví dụ sai. Nếu chưa có báo cáo, nói rõ chưa đo, không dùng điểm giả của test làm kết quả AI.

Nêu giới hạn: không OCR, không DOC, dữ liệu nhỏ, phụ thuộc quota và model, chưa scale nhiều instance. Redeploy thử trước buổi nghiệm thu để kiểm tra DB/CV vẫn còn.

## Video

`npm run test:e2e` tạo video WebM cho hai luồng và screenshot desktop/mobile. Video này dùng dịch vụ giả lập, phù hợp minh họa chức năng UI/API; video nghiệm thu dịch vụ thật cần quay sau khi cấu hình cloud và hoàn tất preflight.
