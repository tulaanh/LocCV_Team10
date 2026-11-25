# Sản phẩm 2 Báo cáo sản phẩm LOCCV

> Bản báo cáo ngày 11/11 dưới đây là bản lịch sử trước rubric v3. Khi chuẩn bị bản nộp chính thức, đối chiếu [SYSTEM_AUDIT.md](SYSTEM_AUDIT.md), [ARCHITECTURE.md](ARCHITECTURE.md) và [RUBRIC_AND_BENCHMARK.md](RUBRIC_AND_BENCHMARK.md) cho phiên bản 12/11. Các PDF đã xuất chưa được tạo lại; không dùng số liệu kiểm thử v2 làm bằng chứng độ chính xác v3.

Nhóm 10 · Hệ thống tuyển dụng và hỗ trợ đánh giá CV bằng AI

Ngày cập nhật 11 tháng 11 năm 2026

## 1 Tổng quan hệ thống và các chức năng

LOCCV giải quyết bài toán tiếp nhận, quản lý và đối chiếu hồ sơ ứng viên với yêu cầu tuyển dụng. Thay vì chỉ lưu file CV, hệ thống kết nối quy trình tìm việc, nộp hồ sơ, sàng lọc có giải thích và phản hồi của nhà tuyển dụng. AI đóng vai trò hỗ trợ; quyết định tuyển dụng vẫn do con người thực hiện.

Phạm vi sản phẩm gồm hai vai trò. Ứng viên đăng ký, đăng nhập, cập nhật hồ sơ, quản lý CV, tìm và lưu việc, so sánh tối đa ba tin, nộp hồ sơ và theo dõi trạng thái. Nhà tuyển dụng quản lý doanh nghiệp, tạo/sửa/đóng tin, đặt trọng số đánh giá, tiếp nhận hồ sơ, nhập nhiều CV, đọc kết quả AI, cập nhật trạng thái và xuất CSV. Hệ thống chưa có vai trò quản trị viên độc lập.

Career Lab hỗ trợ nhập kỹ năng và đối chiếu với yêu cầu tin tuyển dụng, chuẩn hóa một số tên tương đương như JS/JavaScript hoặc TS/TypeScript. Đây là xử lý từ khóa trong trình duyệt, không phải suy luận AI. Tính năng AI thực sự là phân tích văn bản CV với snapshot yêu cầu công việc qua provider đã cấu hình.

Trong đợt hoàn thiện này, giao diện được bổ sung phần giới thiệu cách đánh giá, trang Về AI, dashboard thống kê tuyển dụng và luồng kiểm chứng bởi con người. Dashboard dùng số liệu truy vấn từ database, không hiển thị số lượng người dùng hoặc độ chính xác giả. Giao diện dùng tông xanh, hệ thống thẻ và khoảng cách nhất quán, bố cục thích ứng desktop/mobile, trạng thái tải/lỗi và điều hướng rõ ràng.

## 2 Kiến trúc và thiết kế hệ thống

### 2.1 Kiến trúc tổng thể

Frontend dùng React 19, TypeScript và Vite. Backend dùng FastAPI, Pydantic và SQLAlchemy; Alembic quản lý migration. Supabase cung cấp Auth, PostgreSQL và Storage. Frontend gọi API cùng origin khi được phục vụ từ bản build; trong môi trường phát triển Vite chuyển tiếp API tới backend. Các trang nhà tuyển dụng và hướng dẫn AI được tách để tải theo nhu cầu.

Luồng chính: trình duyệt xác thực qua Supabase Auth, gửi access token tới FastAPI, backend kiểm tra danh tính và quyền sở hữu rồi thao tác database hoặc Storage. Khi có sự đồng ý AI, backend tạo analysis trong hàng đợi DB. Worker tuần tự gọi adapter provider, xác minh đầu ra và lưu kết quả để giao diện lấy lại theo chu kỳ.

Worker chạy trong một tiến trình backend. Thiết kế này giảm phức tạp cho đồ án và giữ công việc bền vững trong database, nhưng chưa sẵn sàng chạy nhiều replica. Muốn mở rộng cần tách worker, queue, cơ chế claim/lease phân tán và giới hạn tốc độ dùng chung.

### 2.2 Thiết kế dữ liệu

Chín bảng nghiệp vụ là users, companies, jobs, cvs, applications, analyses, saved_jobs, ai_usage và analysis_reviews. users lưu hồ sơ và vai trò nội bộ; companies thuộc nhà tuyển dụng; jobs chứa mô tả, yêu cầu, trọng số và revision. cvs lưu văn bản đã trích xuất cùng tham chiếu file riêng tư. applications nối tin tuyển dụng và CV, lưu sự đồng ý AI, nguồn hồ sơ và trạng thái xử lý.

analyses lưu snapshot yêu cầu, model, prompt version, trạng thái xử lý, điểm, kết quả và lỗi. Cache theo nội dung CV và phiên bản đánh giá tránh gọi lại khi dữ liệu không đổi. saved_jobs lưu lựa chọn của ứng viên. ai_usage đếm lượt theo ngày UTC. analysis_reviews lưu lần đối chiếu con người gần nhất, gồm nhận định, điểm, cơ sở nhận xét và người kiểm tra; không ghi đè điểm AI.

Ứng viên không được nộp trùng cùng một tin. CV nhập bởi nhà tuyển dụng không buộc tạo tài khoản ứng viên giả. Khi sửa nội dung ảnh hưởng đến đánh giá, job tăng revision; bảng xếp hạng và CSV chỉ dùng revision, model và prompt hiện tại. Kết quả cũ vẫn được giữ và đánh dấu cần đánh giá lại.

### 2.3 Bảo vệ dữ liệu và quyền truy cập

Backend xác minh token với Supabase Auth, không tin vai trò do trình duyệt tự khai sau khi tài khoản đã được tạo. Các endpoint riêng kiểm tra cả vai trò và chủ sở hữu. Tất cả bảng nghiệp vụ bật RLS trên PostgreSQL và không mở quyền truy cập trực tiếp cho client. Bucket CV riêng tư; URL tải ký có hiệu lực 60 giây và chỉ cấp sau kiểm tra quyền.

API key và service-role key nằm ở backend. Trước khi gửi AI, hệ thống che email và số điện thoại trong văn bản; đây chưa phải ẩn danh hoàn toàn. CV chỉ được gửi AI khi có sự đồng ý tương ứng. Dữ liệu đầu ra được kiểm tra schema; lỗi debug được lọc khóa và thông tin liên hệ. CSV có xử lý chuỗi có thể bị bảng tính hiểu là công thức.

## 3 Phương pháp mô hình và công nghệ AI

Hệ thống dùng mô hình ngôn ngữ qua API, không huấn luyện model riêng, không có RAG hoặc cơ sở vector trong phiên bản hiện tại. Adapter hỗ trợ Gemini trực tiếp và NineRouter qua giao thức tương thích chat completions. Lần kiểm tra ngày 11/11/2026 dùng NineRouter với alias HR-TECH. Chưa xác minh được tên và phiên bản model nền phía sau alias, vì vậy báo cáo không gán alias này cho một model cụ thể.

Prompt cv-match-v2 yêu cầu trả lời tiếng Việt, đánh giá độc lập ba tiêu chí kỹ năng, kinh nghiệm liên quan và dự án/thành tích. Thang điểm gồm 0 khi không có bằng chứng liên quan, 1–39 khi thiếu phần lớn yêu cầu, 40–69 khi đáp ứng một phần, 70–89 khi đáp ứng phần lớn và 90–100 khi có bằng chứng đáp ứng đầy đủ. Các mức này là rubric của đồ án, chưa được hiệu chuẩn với chuyên gia tuyển dụng.

Model phải trả JSON có điểm, bằng chứng, thông tin thiếu và giải thích cho từng tiêu chí; kèm kỹ năng trích xuất và tóm tắt. Pydantic từ chối trường dư, kiểu sai, điểm ngoài 0–100 và số không hữu hạn. Backend kiểm tra từng trích dẫn tồn tại trong văn bản CV sau chuẩn hóa khoảng trắng và chữ hoa/thường; điểm dương cần ít nhất một bằng chứng. Kiểm tra này không đủ để xác minh quan hệ ngữ nghĩa hoặc tính trung thực của nội dung CV.

Điểm tổng được backend tính theo công thức S = w_kỹ_năng × s_kỹ_năng / 100 + w_kinh_nghiệm × s_kinh_nghiệm / 100 + w_dự_án × s_dự_án / 100. Tổng trọng số bắt buộc bằng 100; mặc định 50/30/20. Điểm tổng là chỉ số phù hợp theo dữ liệu được cung cấp, không phải xác suất được tuyển hoặc xác suất thành công trong công việc.

PDF được đọc bằng pypdf, thử bộ đọc PDFium khi cần và dùng RapidOCR/ONNX local với trang ảnh thiếu chữ. Giới hạn hiện tại là file 5 MB, PDF 50 trang, tối đa 5 trang OCR, thời gian 45 giây/file và văn bản 30–30.000 ký tự. OCR có thể sai dấu tiếng Việt, bố cục nhiều cột và số liệu; người kiểm tra có thể xem lại văn bản hoặc nhập nội dung chính xác.

## 4 Cách thức tích hợp AI vào hệ thống

### 4.1 Từ hồ sơ đến kết quả

Khi tiếp nhận CV, backend kiểm tra định dạng, dung lượng, trích xuất văn bản và lưu hồ sơ. Application ghi lựa chọn đồng ý AI. Nếu được đồng ý, hệ thống tạo analysis với snapshot và cache key; nếu không, hồ sơ vẫn được xem xét thủ công.

Worker lấy công việc, giữ lượt ngân sách ngày chung trong database rồi gọi adapter với văn bản đã che thông tin liên hệ và snapshot. Gemini sử dụng structured output; NineRouter gửi JSON schema và có nhánh chuyển sang JSON object khi provider không hỗ trợ định dạng nghiêm ngặt. Lượt fallback cũng được tính quota. Worker, preflight và evaluation cùng dùng giới hạn lượt này.

Sau khi kiểm tra đầu ra, backend tính tổng và ghi trạng thái completed; nếu xác thực, quota, timeout hoặc schema lỗi thì ghi trạng thái lỗi với thông báo phù hợp. Không tạo điểm giả hoặc biến lỗi thành điểm 0. Giao diện thể hiện pending/running/completed/failed và cho phép thử lại theo cơ chế hàng đợi.

### 4.2 Kiểm chứng và phản hồi

Nhà tuyển dụng mở Xem giải thích để xem điểm thành phần, bằng chứng và thông tin thiếu. Phần Đối chiếu trước khi quyết định gọi API riêng, kiểm tra quyền chủ tin và trả văn bản CV đã che liên hệ cùng snapshot. Người kiểm tra nhập điểm, chọn đồng ý/không đồng ý/cần xác minh và ghi cơ sở nhận xét.

Phản hồi được lưu tách biệt. Dashboard truy vấn tổng số hồ sơ, phân bố trạng thái, số phân tích hiện hành, số phản hồi và sai số tuyệt đối trung bình giữa AI với người kiểm tra. Chỉ số này hỗ trợ phát hiện bất đồng, chưa phải độ chính xác độc lập vì người kiểm tra có thể đã nhìn thấy điểm AI. Chưa có chức năng tự học từ phản hồi hoặc lịch sử nhiều lần sửa phản hồi.

## 5 Quy trình triển khai và kết quả đạt được

Quy trình triển khai gồm cài dependency Python/Node, tạo .env từ file mẫu, cấu hình Supabase và provider, chạy Alembic, xác minh bucket private, build frontend rồi khởi chạy Uvicorn. Dockerfile và render.yaml chuẩn bị mô hình triển khai trên Render; phiên bản hiện tại yêu cầu một instance. Hướng dẫn cài đặt, sử dụng và xử lý lỗi nằm trong README, DEPLOYMENT và HANDOVER.

Các lỗi xác thực AI đã được phân biệt giữa HTTP 401 và 403. Sau khi người vận hành thay API key, kiểm tra /models thành công và HR-TECH được liệt kê. Ba CV giả lập nhận kết quả AI thật hợp lệ. Hạn mức nội bộ 20 lượt/ngày được giữ theo lựa chọn người vận hành, vì vậy bộ đánh giá chưa hoàn tất trong ngày này.

Các cải tiến đã triển khai gồm đọc PDF scan bằng OCR local, dashboard tuyển dụng, đối chiếu AI có lưu dữ liệu, trang hướng dẫn AI, kiểm tra bằng chứng nghiêm ngặt, hạn mức chung, tách kết quả theo phiên bản và thông báo lỗi có ý nghĩa. Migration mới 20261111_analysis_reviews đã được áp dụng trong môi trường làm việc.

Build frontend thành công; chunk chính khoảng 265,42 kB trước gzip, trang nhà tuyển dụng 24,46 kB và hướng dẫn AI 5,36 kB tải riêng. Các con số này phản ánh kích thước build, chưa phải đo tốc độ tải thực tế hoặc tổng chi phí mạng khi xác thực.

Chưa xác minh Docker build hoặc triển khai mới lên máy chủ công khai trong đợt này. Không đồng nhất việc chạy local với việc đã nghiệm thu hệ thống cloud. Video kiểm thử trình duyệt dùng provider giả lập chỉ để chứng minh hành vi giao diện và API.

## 6 Kiểm thử đánh giá và phân tích kết quả

### 6.1 Kiểm thử phần mềm

Bộ kiểm thử backend hoàn tất 83 ca, frontend hoàn tất 10 ca. Backend kiểm tra quyền sở hữu, xử lý CV, schema AI, bằng chứng, quota, cache, revision, migration và phản hồi con người. Kiểm thử mới xác nhận ứng viên/nhà tuyển dụng khác không đọc được văn bản kiểm chứng, không ghi phản hồi vào phân tích chưa hoàn tất, điểm con người không thay điểm AI và thống kê loại kết quả thuộc revision cũ.

Kiểm thử trình duyệt bao phủ đăng ký, tìm việc, so sánh, ứng tuyển, nhập văn bản, nhập nhiều CV, OCR PDF ảnh, xếp hạng, xuất CSV, lưu đối chiếu AI và giao diện mobile. Cả 12 ca kiểm thử trình duyệt đã đạt; kết quả cuối cùng được ghi trong docs/VERIFICATION.md. Phần lớn kiểm thử phần mềm dùng dịch vụ ngoài giả lập; không được dùng tỷ lệ test đạt làm độ chính xác của model.

### 6.2 Đánh giá AI thật

Bộ dữ liệu hiện tại có 15 CV DOCX giả lập cho ba vị trí Frontend, Marketing và Sales; mỗi vị trí có năm CV với mức phù hợp kỳ vọng. Nhãn do nhóm thiết kế, chưa có chuyên gia chấm độc lập. Metric chính là tỷ lệ đúng thứ tự trên các cặp cùng vị trí và khác nhãn hạng. Tổng số cặp dự kiến là 27; coverage đo tỷ lệ cặp có đủ kết quả.

Kết quả thực tế: FE01 đạt 87 điểm, FE02 đạt 88,5 và FE03 đạt 36,5. Cả ba qua kiểm tra cấu trúc và bằng chứng. FE01 và FE02 cùng nhãn hạng 1 nên không so sánh với nhau. Hai cặp FE01–FE03 và FE02–FE03 đều đúng thứ tự kỳ vọng. Còn 12 CV không có điểm vì ngân sách lượt nội bộ đã hết trước khi hoàn thành.

Do đó chỉ có 2/27 cặp được đánh giá, coverage 7,41%; pairwise accuracy trên phần có kết quả là 2/2 nhưng không đủ cơ sở suy ra độ chính xác tổng thể. targetMet=false. Nhóm chưa đạt mục tiêu đánh giá đủ 15 CV và tỷ lệ đúng cặp từ 80%. Không có kết quả thực nghiệm đầy đủ cho Marketing/Sales, không có MAE so với nhãn chuyên gia, kiểm tra ổn định nhiều lần hoặc kiểm tra công bằng đã hoàn thành.

### 6.3 Phân tích và kế hoạch xác thực tiếp

Ba kết quả đầu cho thấy pipeline có thể nhận CV, gọi provider, xác minh và tính điểm; CV có ít bằng chứng hơn được xếp thấp hơn hai CV mạnh trong nhóm nhỏ này. Kết luận chỉ giới hạn ở các trường hợp đã quan sát. Chưa thể đánh giá khả năng tổng quát, tỷ lệ bỏ sót ứng viên tốt hoặc mức chênh lệch giữa ngành nghề.

Bước tiếp theo là chạy nối tiếp evaluate khi quota đặt lại, giữ nguyên dữ liệu/model/prompt để có đủ coverage. Sau đó xây dựng tập lớn hơn do hai người chấm độc lập, tách tập phát triển và tập kiểm tra, đo pairwise accuracy, MAE từng tiêu chí, trích xuất kỹ năng, tính liên quan của bằng chứng, tỷ lệ lỗi và thời gian xử lý. Cần kiểm tra CV phủ định, từ khóa nhồi, chỉ dẫn đánh lừa AI, ảnh mờ và các bản đối chứng chỉ thay thuộc tính cá nhân.

## 7 Hạn chế và hướng phát triển

Hạn chế lớn nhất là chưa có bộ dữ liệu tuyển dụng được chuyên gia gán nhãn và kết quả đánh giá đủ mẫu. Model nền sau HR-TECH chưa được cố định/xác minh; thay đổi router có thể làm thay đổi đầu ra mà alias không đổi. OCR còn hạn chế tiếng Việt và bố cục phức tạp. Che email/điện thoại không bảo đảm ẩn danh; cần chính sách lưu trữ, xóa dữ liệu và kiểm soát provider rõ hơn trước khi dùng CV thật rộng rãi.

Backend chưa có distributed queue, rate limit theo người dùng/IP, audit log đầy đủ, lịch backup/khôi phục được diễn tập hoặc dashboard giám sát lỗi tập trung. Hạn mức ngày chung kiểm soát số lượt AI nhưng không thay thế các biện pháp chống lạm dụng. Giao diện chưa có luồng quên mật khẩu hoàn chỉnh, thông báo tiến độ qua email và dashboard quản trị riêng.

Ưu tiên phát triển trước nghiệm thu là hoàn thiện tập đánh giá, xác định model nền, bổ sung video provider thật và chốt cấu hình triển khai. Giai đoạn tiếp theo nên bổ sung phản hồi mù độc lập, đánh giá lại có phiên bản, lưu lịch sử phản hồi, hàng đợi tách riêng, quan sát thời gian/lỗi và chính sách dữ liệu. Chỉ thêm các khả năng AI như gợi ý câu hỏi phỏng vấn hoặc cải thiện CV sau khi có tiêu chí đánh giá và kiểm soát dữ liệu tương ứng.

## 8 Bàn giao và tài liệu minh chứng

Mã nguồn nằm trong backend và src, kèm tests, e2e, migration, dependency lockfiles và cấu hình triển khai. README và docs/HANDOVER.md hướng dẫn cài đặt/sử dụng; docs/DEMO.md hướng dẫn trình diễn; docs/ARCHITECTURE_BRIEF.md là bản đọc trước kiến trúc. docs/AI_VALIDATION.md mô tả vị trí kiểm chứng trên giao diện và phương pháp đánh giá định lượng.

Minh chứng AI thật là artifacts/evaluation.json cùng artifacts/synthetic/dataset.json và CV giả lập. Video demo chức năng được trích từ Playwright và ghi rõ dùng dịch vụ ngoài giả lập. Gói nộp không chứa .env, khóa API, database cá nhân hoặc CV thật chưa được phép. Nhóm cần điền thông tin hành chính theo mẫu học phần và bổ sung link triển khai khi thực sự có bản online đã được nghiệm thu.

## Nguồn đối chiếu trong mã nguồn

backend/ai.py: prompt, adapter, kiểm tra bằng chứng, điểm tổng, cache và worker. backend/evaluate.py và backend/demo_data.py: dữ liệu giả lập, metric và báo cáo AI thật. backend/routes/quality.py: kiểm chứng, lưu phản hồi và thống kê. backend/pdf_text.py và backend/files.py: trích xuất/OCR và lưu CV. backend/models.py và backend/migrations: mô hình dữ liệu. backend/tests, e2e/workflows.spec.ts, docs/VERIFICATION.md và artifacts/evaluation.json: bằng chứng kiểm thử và giới hạn kết luận.
