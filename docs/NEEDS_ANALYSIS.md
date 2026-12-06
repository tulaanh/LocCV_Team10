# Sản phẩm 1 — Báo cáo phân tích sự cần thiết của hệ thống LOCCV

**Học phần:** Trí tuệ nhân tạo (Application Track — Phát triển ứng dụng tích hợp AI)  
**Đề tài:** LOCCV — Hệ thống tuyển dụng và hỗ trợ sàng lọc CV bằng Trí tuệ nhân tạo  
**Nhóm thực hiện:** Nhóm 10 *(Thành viên / MSSV / Lớp: bổ sung trước khi in nộp)*  
**Ngày cập nhật:** 06 tháng 12 năm 2026

---

## 1. Bối cảnh và vấn đề thực tiễn

Trong hoạt động tuyển dụng hiện nay, đặc biệt ở nhóm doanh nghiệp vừa và nhỏ (SME) và các đội ngũ nhân sự quy mô gọn tại Việt Nam, khâu tiếp nhận và sàng lọc hồ sơ ứng viên (CV) thường trở thành nút thắt lớn nhất của quy trình tuyển dụng. Một tin tuyển dụng phổ thông ở các nhóm ngành Công nghệ thông tin, Marketing hay Kinh doanh có thể thu về hàng chục đến hàng trăm hồ sơ chỉ trong vài ngày, với định dạng và cách trình bày rất không đồng nhất (PDF có lớp chữ, PDF xuất từ công cụ thiết kế/scan dạng ảnh, DOCX, hoặc văn bản tự do).

Khi xử lý thủ công hoàn toàn, quy trình tuyển dụng gặp năm vấn đề thực tiễn rõ rệt:

- **Tốn thời gian và dễ bỏ sót hồ sơ tốt:** Chuyên viên nhân sự (HR) phải mở từng tệp CV, đối chiếu rời rạc từng yêu cầu công việc (JD), dễ rơi vào tình trạng đọc lướt khi khối lượng hồ sơ lớn.
- **Đánh giá mang tính cảm tính và khó giải trình:** Thiếu bộ tiêu chí chuẩn hóa tách bạch giữa yêu cầu **Bắt buộc (Must-have)** và **Ưu tiên (Nice-to-have)** khiến hai người đọc cùng một CV có thể đưa ra nhận định khác nhau; khi trao đổi với trưởng bộ phận chuyên môn, HR khó chỉ ra nhanh bằng chứng cụ thể nằm ở câu nào trong CV.
- **Chất lượng mô tả công việc (JD) không đồng đều:** Nhiều nhà tuyển dụng nhỏ viết JD chung chung hoặc thiếu danh mục kỹ năng cốt lõi, làm giảm khả năng thu hút đúng ứng viên và gây khó khăn cho chính khâu sàng lọc về sau.
- **Trải nghiệm ứng viên thiếu minh bạch và khó định hướng:** Ứng viên khó biết kỹ năng của mình khớp đến đâu với từng vị trí, phải tự dò tìm trong danh sách dài mà ít có công cụ so sánh trực quan hoặc gợi ý cá nhân hóa theo hồ sơ nghề nghiệp.
- **Rủi ro bảo mật khi dùng công cụ AI rời rạc:** Việc sao chép thủ công CV chứa đầy đủ email, số điện thoại vào các chatbot công khai tiềm ẩn rủi ro lộ lọt thông tin cá nhân, thiếu sự đồng ý rõ ràng của ứng viên và không lưu vết được phiên bản yêu cầu tại thời điểm đánh giá.

## 2. Đối tượng người dùng và nhu cầu sử dụng

Hệ thống LOCCV tập trung phục vụ hai nhóm người dùng cốt lõi với nhu cầu bổ trợ lẫn nhau trong cùng một nền tảng:

| Đối tượng | Đặc điểm bối cảnh | Nỗi đau hiện tại | Nhu cầu sử dụng cụ thể |
|---|---|---|---|
| **Nhà tuyển dụng / Chuyên viên HR (Recruiter)** | Doanh nghiệp SME, startup hoặc nhóm tuyển dụng có nguồn lực nhân sự hạn chế | Quá tải đọc CV đa định dạng (kể cả PDF ảnh); mất thời gian soạn JD; khó tổng hợp câu hỏi phỏng vấn cho từng ứng viên; dễ quên cập nhật trạng thái | Tạo/sửa/đóng tin nhanh có AI gợi ý kỹ năng và nháp JD; thiết lập tiêu chí Bắt buộc/Ưu tiên rõ ràng; nhận CV trực tuyến lẫn nhập lô từ nguồn ngoài; xem phiếu sàng lọc có trích dẫn nguyên văn và câu hỏi phỏng vấn; tự đối chiếu AI–HR; quản lý 5 trạng thái hồ sơ và xuất CSV |
| **Ứng viên tìm việc (Candidate)** | Sinh viên sắp tốt nghiệp, người đi làm tìm cơ hội mới | Khó lọc việc phù hợp kỹ năng và mong muốn; không rõ thiếu kỹ năng gì so với JD; ít nắm được hồ sơ của mình đang ở bước nào sau khi nộp | Tạo hồ sơ nghề nghiệp nhanh (hỗ trợ trích kỹ năng từ CV); nhận gợi ý việc làm cá nhân hóa; đối chiếu kỹ năng (Career Lab) và so sánh tối đa 3 tin; nộp CV linh hoạt (PDF/DOCX hoặc nhập văn bản), có quyền chọn đồng ý hay từ chối AI; theo dõi trạng thái và nhận thông báo tức thời |

## 3. Khảo sát các giải pháp hiện có

Trước khi thiết kế LOCCV, nhóm đã khảo sát bốn hướng giải pháp phổ biến hiện nay trên thị trường và trong thực tế vận hành:

| Tiêu chí so sánh | Cổng việc làm truyền thống (TopCV, VietnamWorks) | Phần mềm ATS thương mại (Base E-Hiring, Greenhouse...) | Dùng LLM chatbot rời rạc (ChatGPT, Gemini web) | **Hệ thống LOCCV (Đề xuất)** |
|---|---|---|---|---|
| **Quy trình tuyển dụng đầu–cuối** | Mạnh về đăng tin & tìm việc; lọc sâu theo rubric riêng còn hạn chế ở gói cơ bản | Đầy đủ quy trình ATS, nhưng cấu hình phức tạp và chi phí bản quyền cao | Không có quản lý tin, hồ sơ, trạng thái hay lịch sử ứng tuyển | Tích hợp gọn 2 luồng Ứng viên & HR trong 1 hệ thống thống nhất |
| **Sàng lọc CV bằng AI** | Chủ yếu khớp từ khóa hoặc điểm tổng hộp đen | Một số gói nâng cao có AI, thường tính phí theo lượt/ghế | Dễ bịa bằng chứng, điểm số dao động giữa các lần hỏi, không chuẩn hóa JSON | Sàng lọc theo từng tiêu chí Bắt buộc/Ưu tiên, **kiểm tra trích dẫn nguyên văn**, phân loại tất định ở backend |
| **Hỗ trợ soạn thảo JD & tiêu chí** | Mẫu JD tĩnh, chưa gắn chặt rubric sàng lọc | Mẫu cố định theo doanh nghiệp | Phải tự viết prompt, dễ bịa thông tin lương/phúc lợi không có thật | Gợi ý kỹ năng bằng Jina v3, truy xuất mẫu TopCV, tạo nháp JD bằng Gemini có chống bịa dữ kiện |
| **Quyền riêng tư & đồng ý AI** | Chính sách chung nền tảng | Theo hợp đồng doanh nghiệp | Rủi ro copy-paste lộ email/SĐT, không ghi nhận đồng ý AI của ứng viên | Đồng ý AI riêng biệt, che email/SĐT trước khi gửi AI, lưu CV ở private bucket (signed URL 60s), bật RLS toàn bộ bảng DB |
| **Kiểm chứng & Human-in-the-loop** | Ít cơ chế đo mức đồng thuận AI–HR | Chủ yếu scorecard thủ công | Không lưu đối chiếu theo phiên bản yêu cầu (revision) | Lưu snapshot yêu cầu/revision, hộp thoại đối chiếu AI–HR, đo `agreementRate`, có chế độ **Cần xem thủ công** khi AI lỗi |

**Nhận xét từ khảo sát:** Các giải pháp hiện có thường rơi vào một trong hai thái cực — hoặc quá đắt đỏ/cồng kềnh đối với doanh nghiệp nhỏ, hoặc quá rời rạc/thiếu kiểm chứng khi dùng AI thủ công. Đặc biệt, bài toán **AI sàng lọc có giải thích minh bạch (explainable screening), kiểm tra trích dẫn nguyên văn và không tự động loại ứng viên** vẫn là khoảng trống rất phù hợp để giải quyết bằng một ứng dụng tích hợp AI bài bản.

## 4. Lý do cần xây dựng hệ thống LOCCV

Từ bối cảnh thực tế và kết quả khảo sát, việc xây dựng LOCCV là cần thiết vì bốn lý do chính:

1. **Chuẩn hóa quy trình sàng lọc từ cảm tính sang dựa trên bằng chứng:** Thay vì chấm một con số `/100` mơ hồ dễ gây hiểu nhầm, LOCCV buộc việc đánh giá phải bám vào từng tiêu chí cụ thể (Bắt buộc / Ưu tiên), kèm câu trích dẫn nguyên văn từ CV và danh mục thông tin còn thiếu cần xác minh khi phỏng vấn.
2. **Kết nối hai chiều giữa cung và cầu tuyển dụng:** Hệ thống không chỉ phục vụ HR lọc hồ sơ mà còn giúp ứng viên định hướng nghề nghiệp qua Career Onboarding, Career Lab, so sánh việc làm và gợi ý việc làm cá nhân hóa.
3. **Đảm bảo tính kiểm soát, an toàn dữ liệu và khả năng tái lập:** Tích hợp đầy đủ xác thực phía server, phân quyền theo vai trò và chủ sở hữu, Row-Level Security (RLS) trên PostgreSQL, kho lưu trữ CV riêng tư, hàng đợi phân tích bền vững trong cơ sở dữ liệu và tách kết quả theo `revision` khi JD thay đổi.
4. **Tính khả thi cao để triển khai và trình diễn thực tế:** Kiến trúc gọn nhẹ (React/TypeScript + FastAPI + Supabase + Gemini API + Jina v3 + RapidOCR local) có thể vận hành ổn định ngay trên tầng miễn phí (free tier) cho quy mô đồ án và thử nghiệm thực tế tại doanh nghiệp nhỏ.

## 5. Vai trò và lợi ích của việc tích hợp AI

Trong LOCCV, trí tuệ nhân tạo **không phải thành phần gắn thêm mang tính hình thức** mà đảm nhiệm trực tiếp bốn chức năng nghiệp vụ cốt lõi mà lập trình quy tắc thuần túy khó giải quyết hiệu quả:

1. **Sàng lọc CV theo tiêu chí có trích dẫn & sinh câu hỏi phỏng vấn (Gemini API — `gemini-3.5-flash-lite`, prompt `hr-screening-v2`):**
   - *Vai trò:* Hiểu ngữ nghĩa CV viết bằng tiếng Việt/tiếng Anh với nhiều cách diễn đạt khác nhau, đối chiếu từng tiêu chí Bắt buộc/Ưu tiên theo quy tắc `full`/`partial`, trích xuất bằng chứng nguyên văn, chỉ ra thông tin còn thiếu, tóm tắt nhanh trong 30 giây và gợi ý tối đa 5 câu hỏi phỏng vấn trọng tâm.
   - *Kiểm soát kỹ thuật:* Backend dùng Structured Output (Pydantic JSON schema), kiểm tra mọi trích dẫn phải tồn tại nguyên văn trong CV, tự động hạ mức `met → partial` khi kỹ năng chỉ được liệt kê thiếu ngữ cảnh dự án, và tính phân loại cuối (`Đề xuất phỏng vấn` / `Cân nhắc · Cần làm rõ` / `Chưa phù hợp hiện tại`) hoàn toàn **tất định** ở backend (`hr-screening-v1`).
2. **Gợi ý kỹ năng & Soạn thảo JD nháp theo ngữ cảnh (Jina Embeddings v3 + Gemini API):**
   - *Vai trò:* Biến mô tả công việc thô của nhà tuyển dụng thành vector 1.024 chiều (`jina-embeddings-v3`) để truy xuất kỹ năng liên quan và mẫu yêu cầu tham khảo từ kho JD TopCV; sau đó Gemini tổng hợp thành bản nháp JD rõ ràng, gắn chặt kỹ năng vào đầu việc thực tế mà không bịa lương hay chính sách.
3. **Gợi ý việc làm cá nhân hóa "Dành cho bạn" (Jina Embeddings v3 + xếp hạng lai):**
   - *Vai trò:* Khi ứng viên đồng ý, hệ thống tạo embedding từ nhãn kỹ năng chuẩn hóa, ngành quan tâm và nhóm kinh nghiệm (không gửi nguyên văn CV thô) để tính độ tương đồng ngữ nghĩa với các tin đang mở, kết hợp độ phủ kỹ năng, địa điểm, hình thức làm việc và mức lương. Khi dịch vụ vector tạm gián đoạn, hệ thống tự động dùng xếp hạng tất định dự phòng.
4. **Nhận dạng ký tự quang học cục bộ (RapidOCR / ONNX Runtime):**
   - *Vai trò:* Xử lý các CV PDF dạng ảnh scan vốn không có lớp chữ, chạy trực tiếp tại backend (tối đa 5 trang/45 giây) mà không phải gửi ảnh CV ra bên ngoài.

**Lợi ích đo lường được của tích hợp AI:**
- Giảm đáng kể thời gian đọc sơ loại ban đầu nhờ phiếu sàng lọc tóm tắt 30 giây và phân nhóm ưu tiên xem xét.
- Tăng tính nhất quán và minh bạch: mọi nhận định đều gắn bằng chứng nguyên văn và câu hỏi xác minh cụ thể.
- Bảo toàn quyền quyết định của con người (*Human-in-the-loop*): AI không tự loại hồ sơ, không tự đổi trạng thái tuyển dụng; HR có giao diện đối chiếu độc lập và thống kê tỷ lệ đồng thuận AI–HR (`agreementRate`).

## 6. Mục tiêu, phạm vi và kết quả kỳ vọng

### 6.1 Mục tiêu
- Xây dựng hoàn chỉnh ứng dụng web tuyển dụng 2 vai trò (Ứng viên & Nhà tuyển dụng) có khả năng chạy thử cục bộ và triển khai trực tuyến.
- Tích hợp sâu 4 năng lực AI thực tế (Sàng lọc CV Gemini, Soạn JD nháp Gemini, Gợi ý kỹ năng & việc làm Jina v3, OCR cục bộ) với cơ chế xác minh đầu ra, quản lý hạn mức và dự phòng an toàn khi lỗi.
- Thiết lập quy trình kiểm thử toàn diện (Unit, Integration, E2E trình duyệt, hiệu năng truy vấn và bộ công cụ benchmark đánh giá AI trên nhãn độc lập).

### 6.2 Phạm vi phiên bản hiện hành (LOCCV 2.0)
- **Trong phạm vi:** Xác thực & phân quyền 2 vai trò; quản lý doanh nghiệp và CRUD/đóng tin tuyển dụng; đăng tin có AI (gợi ý kỹ năng, mẫu TopCV, tạo JD nháp, rubric Bắt buộc/Ưu tiên); Career Onboarding, hồ sơ nghề nghiệp, gợi ý việc làm, Career Lab, so sánh tối đa 3 việc; tải CV PDF/DOCX/text, OCR PDF ảnh, nhập lô tối đa 10 CV; hàng đợi phân tích AI bền vững; phiếu sàng lọc, đối chiếu AI–HR, 5 trạng thái hồ sơ, thông báo hai chiều và xuất CSV.
- **Ngoài phạm vi (để lại cho hướng phát triển):** Vai trò quản trị viên hệ thống, thanh toán trực tuyến, chat trực tiếp/đặt lịch phỏng vấn tự động, gửi email nghiệp vụ SMTP riêng, hỗ trợ tệp `.doc` cũ, tự huấn luyện lại mô hình từ phản hồi và mở rộng đa replica/distributed queue.

### 6.3 Kết quả kỳ vọng
- **Về phần mềm:** 100% ca kiểm thử tự động backend (`pytest`), frontend (`vitest`) và luồng E2E trình duyệt (`playwright`) trên desktop/mobile vượt qua; biên dịch production không lỗi; toàn bộ bảng nghiệp vụ bật RLS và lưu CV ở kho riêng tư.
- **Về kết nối AI:** Preflight xác minh thành công kết nối Gemini thật, trả JSON hợp lệ và vượt qua kiểm tra trích dẫn nguyên văn; lỗi AI không tạo điểm giả hay làm mất hồ sơ.
- **Về đánh giá chất lượng AI:** Chuẩn hóa bộ benchmark có nhãn mù từ 2 người chấm độc lập (`artifacts/benchmark-v2`) và bộ đánh giá xếp hạng cặp 15 CV (`backend.evaluate`), hướng tới độ bao phủ 100% và độ chính xác xếp hạng cặp ≥ 80% trên tập thử nghiệm, công bố trung thực mọi ca sai và giới hạn.
