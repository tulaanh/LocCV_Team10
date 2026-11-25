# Bản đọc trước kiến trúc hệ thống LOCCV

> Bản đọc trước này được viết ngày 11/11. Thay đổi rubric v3, hiệu năng và trạng thái nghiệp vụ ngày 12/11 được ghi ở [ARCHITECTURE.md](ARCHITECTURE.md) và [SYSTEM_AUDIT.md](SYSTEM_AUDIT.md); PDF tương ứng vẫn là bản lịch sử.

Nhóm 10 · Cập nhật ngày 11 tháng 11 năm 2026

LOCCV là hệ thống tuyển dụng có AI hỗ trợ đối chiếu CV với yêu cầu công việc. Hệ thống phục vụ hai vai trò: ứng viên và nhà tuyển dụng. AI cung cấp điểm, trích dẫn và thông tin còn thiếu; nhà tuyển dụng quyết định trạng thái hồ sơ. Phiên bản hiện tại phù hợp trình diễn đồ án và thử nghiệm có kiểm soát, chưa có đủ bằng chứng để khẳng định chất lượng tuyển dụng trong thực tế.

## 1 Những thành phần cần nhớ

- React và TypeScript cung cấp giao diện tìm việc, ứng tuyển, quản lý tuyển dụng và kiểm chứng AI. Vite đóng gói frontend; các trang nhà tuyển dụng và hướng dẫn AI được tải theo nhu cầu.
- FastAPI xử lý nghiệp vụ, kiểm tra dữ liệu, vai trò và quyền sở hữu. SQLAlchemy truy cập dữ liệu; Alembic quản lý thay đổi schema.
- Supabase Auth xác thực tài khoản. PostgreSQL lưu dữ liệu nghiệp vụ. Supabase Storage lưu file CV trong bucket riêng tư.
- Worker chạy cùng tiến trình backend, đọc hàng đợi trong database và xử lý AI tuần tự. Cấu hình triển khai hiện tại yêu cầu một process, một instance.
- Adapter AI hỗ trợ Gemini trực tiếp hoặc NineRouter qua giao thức chat completions. Cấu hình đã xác thực trong lần rà soát này dùng NineRouter, alias HR-TECH. Alias không chứng minh tên model nền; phải xem cấu hình router để xác định.
- Bộ xử lý PDF chạy ở tiến trình con có thời gian giới hạn; thử trích xuất chữ trước rồi OCR local trên trang ảnh khi cần.

## 2 Luồng nghiệp vụ chính

Ứng viên đăng nhập qua Supabase Auth. Trình duyệt gửi access token tới FastAPI; backend xác minh token và lấy vai trò từ database. Ứng viên tải CV hoặc nhập văn bản, chọn tin và đồng ý gửi hồ sơ. Đồng ý phân tích AI là lựa chọn riêng, không bắt buộc để nộp hồ sơ.

Backend lưu CV, tạo application và tạo analysis nếu được phép AI. Analysis chứa snapshot yêu cầu công việc, trọng số, revision, model và prompt version. Worker che thông tin liên hệ, giữ một lượt trong hạn mức chung rồi gọi provider. Đầu ra phải hợp lệ theo schema, điểm nằm trong 0–100, mỗi trích dẫn phải xuất hiện trong văn bản và mỗi điểm dương phải có bằng chứng. Backend tính điểm tổng, ghi kết quả hoặc ghi lỗi rõ ràng.

Nhà tuyển dụng xem bảng xếp hạng hiện hành, mở giải thích, đối chiếu văn bản CV với snapshot yêu cầu và lưu phản hồi con người. Phản hồi nằm trong analysis_reviews, không sửa điểm AI. Thay đổi yêu cầu công việc tạo revision mới; kết quả cũ được giữ để xem lịch sử nhưng không dùng cho bảng xếp hạng hiện tại.

## 3 Dữ liệu và ranh giới tin cậy

Chín bảng nghiệp vụ gồm users, companies, jobs, cvs, applications, analyses, saved_jobs, ai_usage và analysis_reviews. Company gắn với một chủ sở hữu; job thuộc company; application nối job với CV. CV do nhà tuyển dụng nhập có thể không có tài khoản ứng viên tương ứng. Mỗi analysis gắn với application và snapshot bất biến; một analysis có tối đa một phản hồi con người hiện hành.

Mật khẩu do Supabase Auth quản lý. API key AI, khóa service-role và URL database chỉ được cấu hình ở backend. Browser không được truy cập trực tiếp các bảng nghiệp vụ bằng anon key. Các bảng bật RLS trên PostgreSQL. File CV riêng tư; URL ký chỉ được tạo sau kiểm tra quyền và hết hạn sau 60 giây.

Nội dung CV và mô tả công việc được coi là dữ liệu không đáng tin. Prompt yêu cầu bỏ qua chỉ dẫn được nhúng trong CV; model không có công cụ để mở link hoặc thực thi lệnh. Kiểm tra bằng chứng giúp phát hiện trích dẫn bịa, nhưng không bảo đảm diễn giải ngữ nghĩa đúng hoặc nội dung CV là sự thật.

## 4 Các quyết định thiết kế cần giải thích khi bảo vệ

- Hàng đợi trong DB giúp giữ công việc khi restart. Một worker giữ thiết kế đơn giản và kiểm soát tốc độ; cần queue và cơ chế đồng bộ phù hợp trước khi tăng replica.
- Cache gắn CV, yêu cầu, revision, provider, endpoint, model và prompt nhằm tránh dùng lại kết quả không còn phù hợp. Thay model nền phía sau cùng alias vẫn có thể làm thay đổi hành vi mà hệ thống chưa nhận biết.
- Điểm tổng do backend tính từ ba điểm thành phần và trọng số, tránh giao toàn bộ phép tính cho model.
- Lỗi hoặc hết quota không được biến thành điểm 0. Không đủ bằng chứng khác với không đủ năng lực; người đánh giá cần phỏng vấn xác minh.
- OCR tăng khả năng đọc CV ảnh nhưng có giới hạn 5 trang OCR, 45 giây/file và khả năng sai dấu tiếng Việt. Văn bản OCR được cung cấp lại cho người kiểm tra để đối chiếu.
- Lưu phản hồi con người tạo dữ liệu phục vụ cải tiến; chưa có tự huấn luyện hoặc tự sửa model từ phản hồi.

## 5 Trạng thái đã xác minh

Khóa NineRouter mới xác thực thành công và HR-TECH có trong danh sách model. Ba CV giả lập đã nhận kết quả AI thật hợp lệ: FE01 đạt 87, FE02 đạt 88,5, FE03 đạt 36,5. Bộ đánh giá dự kiến 15 CV và 27 cặp có thứ hạng khác nhau; hiện chỉ so sánh được 2 cặp, cả hai đúng kỳ vọng. Coverage là 7,41%, chưa đạt điều kiện nghiệm thu chất lượng.

Hạn mức 20 lượt/ngày được giữ nguyên theo lựa chọn của người vận hành; hạn mức dùng chung với worker, preflight và evaluation. Đặt lại theo ngày UTC, tương ứng 07:00 ở Việt Nam. Lần chạy tiếp sẽ tái sử dụng kết quả thành công nếu nội dung và cấu hình đánh giá không đổi.

Đọc tiếp docs/ARCHITECTURE.md để xem sơ đồ, docs/AI_VALIDATION.md để xem phương pháp đánh giá và docs/PRODUCT_REPORT.md để đọc báo cáo sản phẩm đầy đủ.
