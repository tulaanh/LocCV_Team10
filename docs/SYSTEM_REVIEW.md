# Nhật ký lịch sử — xem kết luận mới trước

Kết luận hiện hành ngày 12/11/2026 nằm ở [SYSTEM_AUDIT.md](SYSTEM_AUDIT.md). API key đã xác thực được; prompt hiện tại cv-match-v3, migration 20261112_profile_details. Những trạng thái 401, số ca kiểm thử và version phía dưới là lịch sử, không phải kết luận hiện tại. Chất lượng AI v3 chưa được đo bằng bộ nhãn độc lập.

# Cập nhật bản hoàn thiện 11/11/2026

Đã bổ sung dashboard dùng dữ liệu thật, luồng kiểm chứng AI có lưu phản hồi tách điểm AI, trang hướng dẫn AI, migration analysis_reviews và bộ bàn giao sản phẩm. Backend 83 test, frontend 10 test, E2E 12 test đạt. Khóa mới xác thực thành công; 3 CV AI thật hoàn tất nhưng chỉ 2/27 cặp có dữ liệu, chưa đủ kết luận chất lượng. Xem PRODUCT_REPORT.md và AI_VALIDATION.md để đọc trạng thái hiện tại; phần bên dưới là nhật ký rà soát trước khi thay khóa.

# Rà soát và cải thiện LOCCV — 11/11/2026

Hệ thống có nền tảng phù hợp cho đồ án và thử nghiệm các luồng tuyển dụng. Chưa thể nghiệm thu phần AI thật: NineRouter hiện từ chối xác thực. Chưa có số liệu chứng minh độ chính xác xếp hạng, và chưa xác minh triển khai production trong phiên này.

**Bổ sung sau phản ánh lỗi PDF:** đã thêm bộ đọc PDF dự phòng và OCR local khi từng trang có ít chữ, tối đa 5 trang OCR/45 giây mỗi file. Có kiểm thử bằng PDF chỉ chứa ảnh và PDF trộn trang chữ/trang ảnh; không hạ ngưỡng 30 ký tự để nhận hồ sơ rỗng. OCR mặc định thiên về tiếng Anh/Trung, có thể sai dấu tiếng Việt; chưa có PDF thật của người dùng để xác minh từng file. PDF được xử lý ở process riêng với giới hạn thời gian, chưa phải sandbox bộ nhớ hoàn chỉnh.

**Chẩn đoán AI mới:** `/v1/models` của endpoint đang cấu hình trả HTTP 401 với khóa hiện tại, cả khi dùng Bearer, `x-api-key` hoặc cả hai. `.env` và cấu hình được đọc bởi tiến trình chẩn đoán khớp nhau; không có khoảng trắng ở hai đầu khóa. Hai người chạy máy riêng phải đối chiếu endpoint/model và khóa hợp lệ do router đó cấp. Lệnh `python -m backend.check_services --check-ai-access` kiểm tra cổng xác thực mà không gửi CV hoặc gọi sinh nội dung; không sửa khóa hoặc bỏ qua xác thực.

Phạm vi: frontend React, backend FastAPI, schema/migration, xác thực và phân quyền, lưu trữ CV, worker, hai adapter AI, công cụ đánh giá, CI và các bài kiểm thử. Các thay đổi có sẵn trong workspace được giữ lại. Không triển khai website, thay khóa trong `.env`, xóa dữ liệu nghiệp vụ hoặc thay cấu hình bucket cloud.

## Những nền tảng đang có và đã kiểm tra

- Quyền ứng viên/nhà tuyển dụng và quyền sở hữu được kiểm tra ở API. Backend xác minh access token qua Supabase; vai trò lấy từ DB sau lần tạo hồ sơ đầu.
- Ứng tuyển có ràng buộc chống trùng; phân tích AI cần sự đồng ý. Hồ sơ không đồng ý vẫn được xem xét thủ công.
- CV ở bucket private, tải qua API kiểm tra quyền rồi cấp URL 60 giây. File có giới hạn dung lượng, trang và ký tự; DOCX có kiểm tra kích thước giải nén.
- Kết quả AI có schema, bằng chứng, điểm tổng do server tính, cache theo CV/yêu cầu/provider/model/prompt. Lỗi giữ điểm null.
- Hàng đợi trong DB có claim, lease, retry, timeout và phục hồi sau gián đoạn; cấu hình hiện hỗ trợ một process/instance.
- PostgreSQL thật phản hồi thành công; migration hiện tại và head đều là `20261110_unique_email`. Đủ 8 bảng nghiệp vụ bật RLS; index email chuẩn hóa duy nhất có tồn tại. Đây là kiểm tra đọc trạng thái cloud, không phải chạy lại toàn bộ test trên PostgreSQL cloud.

## Đã sửa trong lần rà soát

### Frontend

- Làm lại phần đầu trang theo bố cục hai cột, thêm hướng dẫn hành trình, chỉnh hệ màu, khoảng cách, cỡ chữ và thẻ việc làm.
- Hiển thị kỹ năng trên thẻ, đánh dấu trang đang mở, trạng thái bộ lọc cho trình đọc màn hình, trạng thái rỗng có hướng dẫn và nút thử lại khi tìm kiếm lỗi. Không hiển thị kết quả cũ như kết quả của truy vấn bị lỗi.
- Điều chỉnh desktop/mobile, giữ Career Lab và so sánh việc làm hiện có. Danh sách tin của nhà tuyển dụng có vùng cuộn để không đẩy nội dung làm việc quá xa trên mobile.
- Bổ sung trạng thái bật/tạm dừng AI và số lượt còn lại trong hạn mức chung; phân biệt cấu hình đã bật với bằng chứng dịch vụ thực sự gọi được. Thẻ trạng thái không phải kiểm tra kết nối provider trực tiếp.
- Giải thích điểm AI, thêm thanh điểm từng tiêu chí và nhắc xem xét bằng chứng.
- Tách trang tuyển dụng và thư viện Supabase thành chunk riêng. Entry JavaScript từ 505,79 KB xuống 264,10 KB trước gzip; chunk Supabase vẫn tải khi Auth được cấu hình. Không diễn giải thành tổng lượng tải giảm một nửa.

### Backend và AI

- Xóa chuỗi có dạng API key khỏi `.env.example`; giữ khóa thật trong `.env`. Không phát hiện các giá trị khóa đang cấu hình trong file được Git theo dõi hoặc file mới không bị ignore tại thời điểm kiểm tra. Chưa kiểm tra toàn bộ lịch sử Git.
- Xử lý phản hồi Auth sai định dạng bằng lỗi có kiểm soát, tránh lỗi server ngoài dự kiến.
- Siết đầu ra AI: cấm thuộc tính ngoài schema, điểm dạng chuỗi/boolean/NaN/Infinity, văn bản trống và mục văn bản quá dài.
- Prompt `cv-match-v2` có thang chấm rõ hơn; yêu cầu bằng chứng riêng cho kinh nghiệm và dự án, tránh suy diễn từ danh sách kỹ năng. Các hướng dẫn này cần đo thực tế, không bảo đảm loại bỏ mọi sai lệch hoặc prompt injection.
- Sửa che thông tin liên hệ để giữ khoảng năm kinh nghiệm như `2019 - 2024`. Đây là giảm thông tin liên hệ gửi đi, không phải bảo đảm ẩn danh toàn bộ CV.
- Đánh dấu kết quả cũ khi prompt/provider/model thay đổi; worker không chạy task của prompt cũ dưới prompt mới. Nhà tuyển dụng cần yêu cầu phân tích lại; bảng xếp hạng dùng cấu hình hiện hành.
- Dùng chung hạn mức DB cho worker, preflight và evaluation. Lần fallback JSON Schema sang JSON object cũng tính thêm một lượt.
- Che khóa đã cấu hình và thông tin liên hệ trong debug output trước khi giới hạn độ dài và lưu; không trả nội dung lỗi provider trực tiếp trong thông báo lỗi thông thường.
- Evaluation dùng cùng redaction với production; dừng gọi tiếp khi gặp lỗi xác thực hoặc hết hạn mức; các CV chưa gọi được đánh dấu skipped. Kiểm tra độ bao phủ, đủ nhóm dữ liệu và ID trùng trước khi báo đạt benchmark.

## Kết quả xác minh

- Backend: **80 test passed**, dùng DB test tách biệt và Auth/Storage/AI giả lập; OCR dùng renderer và model thật trên dữ liệu tổng hợp. Có test migration upgrade/check/downgrade và sinh SQL PostgreSQL. Còn ba warning của thư viện test/reflection index SQLite; test vẫn qua.
- Frontend: **10 test passed**. TypeScript + Vite build thành công.
- Trình duyệt: **11 E2E** kiểm tra đăng ký, ứng tuyển file/text và thử lại, lưu tin, tuyển dụng/import/xếp hạng/CSV, Career Lab/so sánh, mobile, lỗi tìm kiếm, hiển thị hạn mức và tải PDF chỉ chứa ảnh qua OCR. Dịch vụ ngoài trong E2E được giả lập; OCR local chạy thật.
- `npm audit`: không báo lỗ hổng tại thời điểm kiểm tra. Đây không phải bảo đảm không có lỗ hổng hoặc kiểm toán dependency Python.
- Preflight đọc cloud: database và bucket private đạt. Không dùng tài khoản người dùng thật để thử đăng nhập hoặc ứng tuyển cloud.
- Đã xem ảnh desktop, mobile và dashboard tuyển dụng trong `artifacts/`.

### AI thật: chưa đạt nghiệm thu

Đã gửi CV giả lập qua provider đang cấu hình. Provider trả lỗi xác thực, được ánh xạ từ nhóm HTTP 401/403. Báo cáo cuối ở `artifacts/evaluation.json` có 15 trường hợp: một trường hợp gọi thất bại và 14 trường hợp bỏ qua sau lỗi hệ thống. Một đợt trước đã được dừng khi phát hiện cùng lỗi.

- 27 cặp kỳ vọng; **0 cặp có đủ điểm để so sánh**.
- Coverage: **0%**; pairwise accuracy: **chưa xác định**, không phải 0% độ chính xác.
- `targetMet: false`. Không tạo điểm giả để hoàn thành dữ liệu.

Cần cập nhật `NINE_ROUTER_API_KEY` hợp lệ trong `.env` và xác nhận quyền dùng alias `HR-TECH`. Vì chuỗi khóa từng có trong file mẫu, nên thu hồi/thay khóa đó nếu từng dùng thật. Không đưa khóa mới vào chat, frontend hoặc file mẫu. Sau đó khởi động lại backend và chạy:

```powershell
./.venv/Scripts/python.exe -m backend.check_services --test-ai
./.venv/Scripts/python.exe -m backend.evaluate
```

Hai lệnh có dùng hạn mức chung trong DB. Kết quả thành công được cache theo nội dung/cấu hình; trường hợp lỗi được gọi lại khi chạy lại. Không tự tăng quota hoặc bật thanh toán. Benchmark 15 CV nhân tạo chỉ là kiểm tra ban đầu; cần thêm CV tiếng Việt đa dạng, phủ định kỹ năng, ngày tháng chồng nhau, prompt injection và đánh giá bởi người tuyển dụng trước khi dùng thực tế.

## Backend còn cần bổ sung trước khi dùng công khai

1. **Chống lạm dụng theo tài khoản/IP và giới hạn lưu trữ.** Hiện có giới hạn từng request/file và quota AI chung, chưa có rate limit API hoặc quota lưu trữ theo người dùng. Một tài khoản có thể chiếm hạn mức dùng chung; cần chính sách và kiểm soát ở gateway/backend.
2. **Audit log và vòng đời dữ liệu.** Lưu lịch sử ai đổi trạng thái/yêu cầu và khi nào; thiết kế thu hồi đồng ý, thời hạn giữ CV và quy trình xóa hồ sơ đã ứng tuyển/tài khoản. API hiện chỉ xóa CV chưa gắn với hồ sơ; không tự xóa dữ liệu đang dùng.
3. **Vận hành production.** Xác minh backup/restore, cảnh báo worker/queue lỗi, health/readiness, chống parse file kéo dài bằng process có giới hạn tài nguyên, và kiểm tra redeploy thật. Kiểm tra giải nén hiện tại chưa thay thế được giới hạn CPU/bộ nhớ cho parser.
4. **Mở rộng khi cần.** Trước khi chạy nhiều replica, cần hàng đợi/lease và điều phối tốc độ gọi AI dùng chung; hiện chưa hỗ trợ scale ngang. Truy vấn xếp hạng hiện tải cả danh sách rồi phân trang Python, cần chuyển phân trang/sắp xếp về DB khi dữ liệu lớn.
5. **Hoàn thiện sản phẩm.** Khôi phục mật khẩu, chọn lại CV đã có khi ứng tuyển, thông báo nghiệp vụ và xác minh doanh nghiệp là các bước tiếp theo; không phải chức năng đã triển khai trong đợt sửa này. Nên khóa phiên bản dependency Python để tăng khả năng tái lập deploy.

## Cơ sở kỹ thuật

JSON có cấu trúc giúp kiểm soát định dạng; chất lượng đối chiếu vẫn phải được đo bằng bộ dữ liệu có nhãn và kiểm tra bằng chứng của ứng dụng. Tham khảo [Google structured output](https://ai.google.dev/gemini-api/docs/structured-output) và [Pydantic configuration](https://docs.pydantic.dev/latest/api/config/). Không suy đoán model thực phía sau alias NineRouter.
