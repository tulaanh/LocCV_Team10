# Rà soát hệ thống hiện tại — 12/11/2026 (Cập nhật 06/12/2026)

Đây là bản kết luận hiện hành, thay cho các trạng thái lỗi API key và số kiểm thử cũ trong nhật ký SYSTEM_REVIEW.md. Phạm vi gồm mã nguồn frontend, API, quyền truy cập, lưu trữ, luồng tuyển dụng, worker AI, gợi ý việc làm, rubric, benchmark, kiểm thử và cấu hình bàn giao. Không phải chứng nhận không còn lỗi hay kiểm toán bảo mật độc lập.

> [!NOTE]
> **Cập nhật 06/12/2026 (sau migration `20261204_job_recommendations`):**
> - Hệ thống chuyển hoàn toàn sang **Gemini API trực tiếp** (`gemini-3.5-flash-lite`), prompt sàng lọc `hr-screening-v2` với quy tắc phân loại tất định `hr-screening-v1` theo tiêu chí **Bắt buộc (Must-have)** và **Ưu tiên (Nice-to-have)** (`Đề xuất phỏng vấn` / `Cân nhắc · Cần làm rõ` / `Chưa phù hợp hiện tại`), kèm câu hỏi phỏng vấn và chế độ **Cần xem thủ công** khi AI lỗi.
> - Bổ sung Career Onboarding, hồ sơ nghề nghiệp riêng tư, gợi ý việc làm (`Dành cho bạn`) dùng Jina v3 / xếp hạng dự phòng, gợi ý kỹ năng/tiêu chí TopCV và tạo JD nháp bằng Gemini (`GEMINI_JOB_DRAFT_MODEL`).
> - Phần đối chiếu con người lưu `humanRecommendation` và tính **tỷ lệ đồng thuận AI–HR** (`agreementRate`).
> - Kiểm thử xác minh ngày 06/12/2026: **175 ca backend (`pytest`)**, **17 ca frontend (`vitest`)**, **38 ca E2E Chromium (`playwright`, `LOCCV_E2E_FAKE_AI=1`)**, `tsc -b && vite build` đạt 0 lỗi; `npm audit` 0 lỗ hổng; `pip check` sạch; PostgreSQL Supabase ở `20261204_job_recommendations` với **15 bảng nghiệp vụ bật RLS**, private bucket `cvs` đạt và `backend.check_services --test-ai` xác minh gọi Gemini thật thành công.
> - Đã chuẩn bị bộ benchmark tương thích `hr-screening-v1` tại `artifacts/benchmark-v2` (15 CV, 60 ô nhãn/người đang trống); chưa hoàn tất chấm nhãn 2 người và chạy đánh giá độ chính xác AI thật.

## Kết luận và bằng chứng

Các luồng chính đã qua 117 kiểm thử backend, 14 kiểm thử frontend và 22 luồng Chromium; TypeScript/Vite build production thành công. Dịch vụ Auth/Storage/AI trong kiểm thử tích hợp được giả lập, OCR PDF ảnh chạy thật với dữ liệu tổng hợp. Những kết quả này chứng minh hành vi phần mềm trong các trường hợp đã kiểm tra, không đo độ chính xác model AI thực tế.

Kiểm tra đọc môi trường đang cấu hình: PostgreSQL truy cập được, migration `20261112_profile_details`, cả 9 bảng nghiệp vụ bật RLS, bucket CV private; endpoint NineRouter xác thực được và liệt kê alias `HR-TECH`. Việc liệt kê model chưa chứng minh chất lượng đầu ra hoặc tên model thực tế sau alias. Không gọi thêm sinh nội dung và giữ hạn mức chung 20 lượt/ngày.

`npm audit` không báo lỗ hổng; `pip check` không báo xung đột dependency. Chưa quét lỗ hổng toàn bộ thư viện Python, chưa kiểm toán lịch sử Git và chưa thử xâm nhập. Chưa chạy Docker build, triển khai public mới hoặc toàn bộ bộ test trên PostgreSQL thật trong đợt này.

## Phần đã sửa trong đợt rà soát này

- Đổi trạng thái hồ sơ phản hồi ngay, khóa riêng hồ sơ đang lưu và báo “Đang lưu thay đổi…”. Thành công mới báo đã lưu; lỗi trả về giá trị cũ và tải lại dữ liệu để đối chiếu. Request có thời hạn 20 giây; lỗi mạng có thể xảy ra sau khi server đã ghi, nên bản tải lại từ server là căn cứ cuối cùng.
- Ngăn phản hồi polling cũ ghi đè trạng thái vừa bấm. Đã kiểm tra mạng chậm, phản hồi lỗi, lưu thành công, tải lại trang và kiểm tra bằng tài khoản ứng viên.
- Menu trạng thái dùng tiêu đề ngắn “Tiến độ xử lý hồ sơ”; tên file dài được xuống dòng, không tạo thanh cuộn ngang. Các menu dùng chung cũng nhận cách xử lý văn bản dài.
- Tin đóng chặn cả ứng tuyển website và nhập CV file/text của nhà tuyển dụng. Hồ sơ đã nhận vẫn có thể xem xét, phân tích và đổi trạng thái.
- Thông báo phân tích phân biệt hồ sơ đang xử lý, dùng kết quả có sẵn và không đồng ý AI. Nút không chạy khi chưa có hồ sơ. Lỗi AI không biến thành điểm 0.
- Liên kết sai định dạng hoặc trang không tồn tại có thông báo và đường trở về; không làm vỡ ứng dụng.
- Xung đột khi đồng thời tạo phản hồi kiểm chứng được trả lỗi 409 thay vì lỗi server không kiểm soát. Chưa có lịch sử hoặc khóa phiên bản cho mọi lần sửa phản hồi.
- Loại thư mục output/tmp/.vscode khỏi Docker context để không đưa gói bàn giao và file tạm vào image.

## Ý nghĩa trạng thái và nghiệp vụ

Trạng thái tuyển dụng lưu tại `applications.status`, cập nhật bằng `PATCH /api/applications/{id}/status`. Backend kiểm tra chủ tin; ứng viên và nhà tuyển dụng khác không được sửa. Ứng viên xem trạng thái qua lịch sử ứng tuyển. Thay đổi này không sửa kết quả hay điểm AI.

- **Chờ sàng lọc (`received`):** đã tiếp nhận, chờ HR sàng lọc.
- **Đang rà soát (`reviewing`):** HR đang đọc CV và đối chiếu bằng chứng.
- **Hồ sơ tiềm năng (`shortlisted`):** CV có triển vọng, cần trao đổi làm rõ hoặc lưu dự phòng.
- **Mời phỏng vấn (`hired`):** đạt yêu cầu vòng lọc CV, chuyển sang mời phỏng vấn.
- **Chưa phù hợp (`rejected`):** chưa đáp ứng yêu cầu vị trí trong đợt tuyển này.

Hiện cho phép chủ tin sửa lại giữa năm trạng thái để khắc phục thao tác nhầm. Hệ thống chỉ lưu trạng thái hiện tại và tập trạng thái đã từng đi qua từ bảng thông báo; chưa có nhật ký chuyển trạng thái đầy đủ, lịch phỏng vấn hay đề nghị nhận việc. Không nên trình bày như một hệ thống ATS đầy đủ. Đóng tin là dừng nhận hồ sơ, không xóa hoặc tự từ chối hồ sơ cũ. Mở lại cùng tin giữ hồ sơ cũ; đợt tuyển dụng độc lập nên tạo tin mới.

## Các nhóm chức năng đã đối chiếu

### Tài khoản, doanh nghiệp và quyền

Supabase xử lý đăng ký/đăng nhập; backend xác minh token cho request riêng tư, vai trò đã lưu trong DB không được thay bằng metadata phía trình duyệt. Có kiểm tra email trùng và thông báo trường hợp chờ xác nhận email. Hồ sơ ứng viên có chuyên môn, khu vực và giới thiệu. Hồ sơ nhà tuyển dụng có thông tin nghề nghiệp và quản lý doanh nghiệp.

Doanh nghiệp lưu tên, giới thiệu, địa điểm, ngành, quy mô, website, địa chỉ, email/điện thoại liên hệ. Các trường công khai hiển thị trên JD; URL và email có kiểm tra định dạng. Quyền sở hữu được kiểm tra tại API, không chỉ bằng cách ẩn nút. Đây chưa phải xác minh pháp nhân doanh nghiệp. Chưa có quên mật khẩu trong UI, quản trị viên, xác minh công ty hoặc quy trình đổi vai trò.

### Việc làm và khám phá

Tìm kiếm, lọc, phân trang, xem JD, lưu tin, so sánh tối đa ba việc và tạo/sửa/đóng tin đã có luồng kiểm tra. Rubric đóng gọn ở JD để người ứng tuyển vẫn có thể đọc tiêu chí khi cần. Phân trang chỉ xuất hiện khi có nhiều trang. Địa chỉ không hợp lệ được xử lý có kiểm soát.

Career Lab đối chiếu từ khóa và tên kỹ năng tương đương như JS/JavaScript. Nó chưa dùng embedding và không phải điểm AI. Nhập kỹ năng ở đây không sửa hồ sơ tài khoản. Phần này và điểm CV–JD cần được giải thích tách biệt khi demo.

### CV và ứng tuyển

Ứng viên tải tệp hoặc nhập nội dung CV trong form ứng tuyển và xác nhận gửi hồ sơ. Phần lấy kỹ năng từ CV trong hồ sơ nghề nghiệp đọc tệp mà không lưu tệp. Đồng ý AI là lựa chọn riêng. Ứng viên có thể nộp lại nhiều lần hoặc nộp nhiều CV cho cùng một tin, và có thể rút hồ sơ đã nộp (`DELETE /api/applications/{id}`); không đồng ý AI vẫn nhận hồ sơ để xem xét thủ công.

Nhà tuyển dụng nhập CV từ nguồn khác chỉ sau khi xác nhận quyền sử dụng/gửi AI; không tự tạo tài khoản ứng viên. Nhập lô báo kết quả từng file. Kiểm tra trùng nội dung hiện có ở tầng ứng dụng; hai request nhập trùng đồng thời chưa có ràng buộc hash theo tin ở DB, là hạng mục cần bổ sung idempotency khi mở rộng.

PDF/DOCX tối đa 5 MB; PDF tối đa 50 trang, OCR tối đa 5 trang/45 giây, văn bản 30–30.000 ký tự. PDF ảnh được thử OCR local; không hạ ngưỡng để nhận hồ sơ rỗng. OCR có thể sai dấu tiếng Việt, bảng hoặc thứ tự cột. Cần đối chiếu văn bản trích xuất trước khi đánh giá AI. Có thể nhập văn bản sạch thay thế. Process OCR có timeout, chưa có sandbox giới hạn bộ nhớ hoàn chỉnh.

CV ở private bucket, tải qua API kiểm tra chủ CV/nhà tuyển dụng nhận hồ sơ và cấp URL 60 giây. Chỉ xóa được CV chưa gắn hồ sơ. Chưa có quy trình tự động xóa toàn bộ tài khoản/dữ liệu; DB và object storage chưa có transaction xuyên dịch vụ hoặc cơ chế đối soát toàn bộ file mồ côi.

### AI, rubric và hàng đợi

Luồng hiện tại: CV/JD → trích xuất và giảm thông tin liên hệ → snapshot JD/tiêu chí → hàng đợi DB → API model → kiểm tra schema/bằng chứng → backend phân loại tất định → giải thích, gợi ý câu hỏi phỏng vấn và nhà tuyển dụng xem xét. Chưa có model tự huấn luyện hay RAG hoàn chỉnh (Jina v3 mới dùng cho gợi ý kỹ năng/tiêu chí và tìm mẫu JD khi đăng tin).

Tin có rubric được con người xác nhận hoặc tin dùng tiêu chí tách từ JD đều chạy `hr-screening-v1`: mỗi tiêu chí có quy tắc đáp ứng đủ/một phần, nhóm và mức **Bắt buộc** hoặc **Ưu tiên** (không chia trọng số `%`). Model phân loại `met`, `partial`, `not_evidenced`, `contradicted`; backend phân loại tất định thành `Đề xuất phỏng vấn`, `Cân nhắc · Cần làm rõ` hoặc `Chưa phù hợp hiện tại`.

“Bắt buộc” dùng để phân loại mức ưu tiên xem xét và cảnh báo cần xác minh, chưa tự loại ứng viên. Không có bằng chứng trong CV không đồng nghĩa ứng viên thiếu năng lực.

Kiểm tra trích dẫn có trong văn bản giúp phát hiện bằng chứng bịa, nhưng chưa chứng minh trích dẫn hỗ trợ đúng kết luận. Model vẫn có thể suy luận sai, bị ảnh hưởng prompt injection hoặc bất ổn giữa các lần gọi. Không dùng các thuộc tính nhạy cảm làm tiêu chí tuyển dụng; giảm thông tin liên hệ không bảo đảm CV đã hoàn toàn ẩn danh.

Cache phân biệt CV, snapshot JD/revision, provider/model, temperature, consensus runs và prompt. Đổi tiêu chí tạo revision mới, không trộn kết quả cũ vào kết quả hiện hành. Kết quả cũ có thể được giữ để xem lịch sử. Hàng đợi có lease, retry, timeout và phục hồi; lỗi giữ kết quả rỗng. Worker, tạo JD nháp và công cụ đánh giá dùng chung quota DB 20/ngày; fallback request cũng có thể tiêu lượt. Ngày quota theo UTC, tương ứng đặt lại lúc 07:00 giờ Việt Nam.

Kiến trúc vận hành một instance/process; chưa nghiệm thu nhiều replica, distributed queue, giám sát/SLA hoặc hạn mức riêng theo từng người dùng.

### Đối chiếu con người và đo chất lượng

Nhận định đồng ý/không đồng ý/cần xác minh, kết luận sàng lọc của HR (`humanRecommendation`) và cơ sở đối chiếu được lưu riêng tại `analysis_reviews`, không ghi đè kết quả AI. “Cần xác minh” cho phép lưu mà chưa chốt kết luận sàng lọc; tỷ lệ đồng thuận `agreementRate` chỉ tính trên các phản hồi đồng ý/không đồng ý. Dashboard chỉ tổng hợp kết quả thuộc revision/model/prompt hiện hành.

Người xem đã thấy điểm AI có thể bị ảnh hưởng khi chấm. Các phản hồi này là giám sát vận hành, chưa phải bộ nhãn độc lập và không tự huấn luyện lại model. Mỗi kết quả hiện chỉ giữ phản hồi mới nhất; chưa có nhiều người chấm độc lập trong UI hay lịch sử sửa đầy đủ.

## Hiệu năng và giao diện

Đã có phân trang SQL, lấy doanh nghiệp/CV/kết quả mới nhất theo lô, dùng lại kết nối HTTP, gzip, chia chunk, cache GET công khai 15 giây và gộp request trùng. Cache API này không áp dụng dữ liệu riêng tư. Polling 2 giây khi AI đang chạy, 15 giây khi rảnh, tạm dừng tab ẩn và tránh request chồng. Việc đổi trạng thái phản hồi ngay trong khi lưu nền.

Với dữ liệu tổng hợp 20 bản ghi, SELECT danh sách việc giảm 22 → 3, danh sách hồ sơ 65 → 8. Đây là giảm truy vấn, không phải bằng chứng tốc độ tăng theo cùng tỷ lệ. Mạng đến Supabase/router và cold start vẫn tạo độ trễ. Chưa có load test, số liệu p95/p99 hay kiểm chứng băng thông/mạng yếu diện rộng. Thao tác ghi vẫn cần server xác nhận; upload/OCR và model có thời gian thực tế, không thể làm tức thì bằng đổi giao diện.

Đã kiểm tra desktop/mobile 390px, menu bằng bàn phím/Escape, thông báo lỗi/rỗng/đang tải, form hồ sơ/doanh nghiệp, file picker và phân trang. Chưa có kiểm toán WCAG toàn diện hoặc kiểm thử Safari/Firefox và mọi kích thước màn hình.

## Việc cần làm để bảo vệ phần AI có căn cứ

1. Chốt một JD/rubric rõ, đo được và được người phụ trách xác nhận. Ghi model thực tế phía sau alias, provider, prompt, quy tắc tính điểm và phiên bản dữ liệu.
2. Hoàn thiện nhãn độc lập. Bộ khởi đầu có 15 CV giả lập, 60 ô nhãn mỗi người còn trống; hai người đọc CV/JD và chấm từng yêu cầu mà chưa xem kết quả model, sau đó giải quyết bất đồng. Bộ nhỏ này kiểm tra quy trình trước, chưa đại diện thị trường tuyển dụng.
3. Tách tập phát triển để sửa prompt khỏi tập kiểm tra cuối. Nếu đã xem/sửa theo 15 mẫu, không gọi chúng là tập kiểm tra độc lập; cần thêm mẫu mới. Thêm CV diễn đạt tương đương, thiếu bằng chứng, trái yêu cầu, prompt injection, PDF nhiều cột/OCR và CV dài.
4. Đo coverage trước khi diễn giải accuracy/F1 từng trạng thái, MAE điểm tổng, độ chính xác thứ hạng, tính hợp lệ bằng chứng và độ ổn định lặp lại. Báo số mẫu, lỗi, lượt bỏ qua và từng trường hợp sai; không loại lỗi hệ thống để làm đẹp tỷ lệ. Chọn ngưỡng nghiệm thu trước khi chạy, dựa trên mục tiêu đồ án và mức đồng thuận người chấm.
5. Giữ quota 20/ngày và chạy nhiều ngày nếu cần. Bản v3 chưa có đánh giá model thật. Đợt cũ v2 chỉ có 3/15 CV, 2/27 cặp so sánh, coverage 7,41%, chưa đủ kết luận; không dùng “100%” từ hai cặp để quảng bá độ chính xác.
6. Khi có baseline và nhãn, mới thử embedding: dùng để tìm các đoạn CV liên quan hoặc lọc ứng viên sơ bộ, sau đó LLM đánh giá theo rubric. So sánh LLM hiện tại với embedding và phương án kết hợp trên cùng tập kiểm tra. Cosine similarity không phải điểm đủ điều kiện tuyển dụng; chỉ giữ phương án mới nếu chất lượng/chi phí/độ trễ đo được tốt hơn.

Lệnh và định dạng bộ nhãn: [RUBRIC_AND_BENCHMARK.md](RUBRIC_AND_BENCHMARK.md). Kiến trúc: [ARCHITECTURE.md](ARCHITECTURE.md). Nhật ký kiểm thử: [VERIFICATION.md](VERIFICATION.md).

## Giới hạn cần công khai khi bàn giao

Có thể demo các luồng hiện tại với dữ liệu tổng hợp và nói rõ AI hỗ trợ con người. Chưa có căn cứ tuyên bố độ chính xác đã được nghiệm thu, không thiên lệch, an toàn production hoặc hoàn thiện mọi nghiệp vụ tuyển dụng. Những hạng mục tiếp theo ngoài AI gồm nhật ký thao tác, xử lý xung đột nhiều phiên, idempotency import, reset mật khẩu, giới hạn request, giám sát, sao lưu/phục hồi được diễn tập và chính sách lưu/xóa dữ liệu.

Các PDF báo cáo trong `output/pdf` đã được tạo lại ngày 06/12/2026 theo tài liệu cập nhật; khi hoàn tất chấm nhãn độc lập và đo AI thật trên `artifacts/benchmark-v2` hoặc triển khai public mới, cần cập nhật số liệu benchmark và xuất lại PDF trước khi nộp chính thức.
