# Rubric và kiểm định matching CV JD

## Gợi ý kỹ năng khi đăng tin

Trong **Quản lý tuyển dụng**, bấm **+ Đăng tin** rồi chọn **Đăng tin có AI**. Nhập **Mô tả công việc** rồi bấm **Tiếp tục** để tự tải hai danh sách kỹ năng. Cả hai cột ưu tiên kỹ năng xuất hiện trong mô tả, kể cả tên tương đương. Cột đầu dùng độ tương đồng, cột sau dùng số JD chứa kỹ năng để xếp thứ tự trong từng nhóm. Các tên vai trò chung trong nguồn kỹ năng được lọc khỏi danh sách. Nhóm đó gồm các JD đạt ngưỡng `CRITERIA_TOPIC_MIN_SIMILARITY`, mặc định 0,55 với Jina v3.

Chọn các kỹ năng phù hợp rồi bấm **Xem mẫu yêu cầu từ TopCV** để xem đoạn yêu cầu, tiêu đề và mã JD tham khảo cho từng kỹ năng. Hệ thống ưu tiên các JD liên quan đã gắn kỹ năng đó và tìm câu có tên kỹ năng hoặc tên tương đương. Kỹ năng thiếu mẫu được đánh dấu riêng và vẫn giữ trong phiếu.

Ở bước chọn kỹ năng, bấm **Tạo JD bằng AI** sau khi xem gợi ý. Bạn có thể tạo bản nháp với danh sách kỹ năng đã chọn hoặc để trống. Backend tạo vector cho mô tả, tìm tối đa ba JD TopCV đạt ngưỡng tương đồng và gửi các đoạn nhiệm vụ, yêu cầu đã giới hạn độ dài cho Gemini. Nếu đã chọn kỹ năng, mẫu yêu cầu theo kỹ năng được bổ sung từ cùng kết quả truy xuất. Gemini dùng các mẫu để tham khảo cách trình bày, còn dữ kiện tuyển dụng đến từ mô tả và các tiêu chí đã chọn.

Bản nháp điền tên vị trí, nhiệm vụ, yêu cầu và kỹ năng vào biểu mẫu. Danh sách JD tham khảo hiện ở đầu bản nháp. Nếu không có nguồn phù hợp hoặc dịch vụ truy xuất tạm thời gián đoạn, Gemini vẫn có thể tạo bản nháp từ nội dung nhà tuyển dụng cung cấp. HR có thể sửa trước khi lưu. Dùng **Điền thủ công** nếu muốn tự viết JD, hoặc **Quay lại** để sửa mô tả.

Khi sửa tin, nút **Gợi ý tiêu chí** trong bộ tiêu chí sàng lọc xếp hạng theo 70% độ tương đồng và 30% tần suất cùng ngành.

Backend gửi nội dung cần tạo vector tới Jina AI. Cấu hình `JINA_API_KEY` ở backend, ví dụ trong tệp `.env` của môi trường chạy hoặc phần biến môi trường trên máy chủ. Chỉ mục sử dụng `jina-embeddings-v3` ở chế độ mặc định với 1.024 chiều. Cấu hình này khớp với cách tạo vector trong nguồn 9router.

Bước tạo JD dùng Gemini API và dùng chung hạn mức `AI_MAX_REQUESTS_PER_DAY`. Với môi trường triển khai đủ điều kiện theo [điều khoản Gemini API](https://ai.google.dev/gemini-api/terms), backend dùng `GEMINI_API_KEY` và `GEMINI_JOB_DRAFT_MODEL`, ví dụ `gemini-3.5-flash-lite`. Biến `GEMINI_MODEL` chọn model Gemini dùng để phân tích CV.

### Dùng vector đã có từ 9router

Chạy lệnh sau từ thư mục LOCCV. `DATABASE_URL` xác định cơ sở dữ liệu đích. Lệnh đọc tệp SQLite nguồn ở chế độ chỉ đọc, nạp lại chỉ mục từ `jobs`, `canonical_skills` và `job_canonical_skills` hoặc cặp bảng kỹ năng thô khi chưa có bảng chuẩn hóa.

```powershell
.\.venv\Scripts\python.exe -m backend.criteria import-jina-db "D:\DuLieu\jobs_jina.db"
```

Để lưu cả mô tả công việc và yêu cầu ứng viên từ kho TopCV trong chỉ mục, dùng tệp JSON đã được phép sử dụng. Lệnh ghép theo mã JD và dùng lại vector hiện có. Nạp lại chỉ mục có TopCV thì kèm cùng tùy chọn.

```powershell
.\.venv\Scripts\python.exe -m backend.criteria import-jina-db "D:\DuLieu\jobs_jina.db" --topcv-raw "D:\DuLieu\topcv_raw_jds.json"
```

Chỉ mục cũ được lập lại bằng lệnh trên khi chuyển từ mô hình E5 sang Jina. Thông tin tin tuyển dụng và rubric đã lưu thuộc các bảng riêng.

### Tạo vector từ nguồn JSON

Chuẩn bị nguồn được phép dùng chung cho nhà tuyển dụng dưới dạng JSON UTF-8. Dùng tên ngành như trên form, mã JD duy nhất và một mã chung cho cùng một tiêu chí. Lệnh nạp gửi nội dung kỹ năng và mô tả công việc trong tệp đến Jina để tính vector.

```json
{
  "criteria": [
    {
      "id": "react",
      "text": "Xây dựng giao diện với React",
      "skillName": "React",
      "category": "skills",
      "full": "CV nêu dự án React và phần giao diện ứng viên trực tiếp triển khai.",
      "partial": "CV nhắc đến React nhưng chưa mô tả phần việc cụ thể."
    }
  ],
  "jobs": [
    {"id": "jd-001", "category": "Công nghệ thông tin", "title": "Frontend React", "description": ["Xây dựng các thành phần giao diện với React."], "criterionIds": ["react"]},
    {"id": "jd-002", "category": "Công nghệ thông tin", "description": ["Triển khai và kiểm tra giao diện web."], "criterionIds": []}
  ]
}
```

`category` của tiêu chí nhận `skills`, `experience`, `projects` hoặc `general`. Hai danh sách khi đăng tin lấy các mục `skills` và dùng `skillName` làm tên hiển thị, với `text` làm tên mặc định cho nguồn cũ. Mỗi kỹ năng dùng một mã chung. JD cần có `description` để được đưa vào nhóm tin tương tự. Có thể bỏ `full` và `partial` để dùng quy tắc nháp. Nếu bỏ `importance`, mục gợi ý có mức **Ưu tiên**. Với nguồn minh họa trên, React xuất hiện ở 1/2 tin. Mỗi JD được tính một lần trong mẫu số, kể cả khi chưa gắn tiêu chí.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.criteria import "D:\DuLieu\criteria-corpus.json"
```

Hai lệnh nạp thay toàn bộ bộ dữ liệu gợi ý trong cơ sở dữ liệu của `DATABASE_URL`. Để bổ sung dữ liệu vào nguồn, chuẩn bị một tệp đã gộp trước khi nạp.

Khi có nguồn thật, dùng một tập JD tiếng Việt độc lập đã được HR gắn nhãn để đo Precision@5 và tỷ lệ JD nhận được gợi ý, so với cách chỉ xếp theo tần suất. Dùng `CRITERIA_MIN_SIMILARITY` để hiệu chỉnh ngưỡng khởi đầu 0,40 ở luồng **Sửa tin**. Đo bộ nhớ và thời gian phản hồi trên môi trường chạy thực tế trước khi mở cho HR.

## Đối chiếu CV theo rubric

Cập nhật ngày 12/11/2026. Đây là hướng dẫn sử dụng bản cv-match-v3. Báo cáo/PDF ngày 11/11 mô tả bản trước khi có rubric theo từng yêu cầu; ba điểm AI thật trong báo cáo cũ không được coi là kết quả đo của v3.

## 1 Dùng trên website

Đăng nhập nhà tuyển dụng → Quản lý tuyển dụng → Đăng tin hoặc Sửa tin → Rubric theo từng yêu cầu JD.

Thêm từng yêu cầu hoặc tạo bản nháp từ các dòng yêu cầu hiện có. Mỗi mục nên là một yêu cầu đơn, tránh gộp React, TypeScript và ba năm kinh nghiệm vào một câu. Chọn nhóm kỹ năng/kinh nghiệm/dự án, mức bắt buộc/ưu tiên, trọng số nguyên dương, quy tắc đầy đủ và quy tắc một phần. Tối đa 15 yêu cầu, tổng trọng số 100%.

Ví dụ: “Ít nhất hai năm kinh nghiệm React”. Đầy đủ khi có công việc React cụ thể với thời gian ít nhất hai năm; một phần khi có công việc React nhưng dưới hai năm hoặc chưa rõ thời gian. Chỉ nhắc React không chứng minh số năm; câu phủ định “chưa từng làm React” là thông tin trái yêu cầu. Không có thông tin là chưa có bằng chứng, không phải chứng minh ứng viên không có năng lực.

Đọc lại JD, sửa bản nháp và tích xác nhận trước khi lưu. Giao diện bỏ xác nhận khi sửa JD hoặc rubric để bạn kiểm tra lại. API từ chối rubric chưa xác nhận, trọng số không đủ 100%, ID trùng hoặc thiếu quy tắc. Mức bắt buộc dùng để cảnh báo cần xác minh; hệ thống không tự động loại ứng viên.

Sau khi phân tích, mở Xem giải thích → Đối chiếu từng yêu cầu JD. Mỗi mục có trạng thái, trích dẫn, giải thích, thông tin cần xác minh và quy tắc đã xác nhận. Ứng viên cũng xem được rubric trên trang chi tiết tin.

## 2 Điểm và kiểm tra đầu ra

Quy tắc requirement-status-v1: met = 100, partial = 50, not_evidenced = 0, contradicted = 0. Điểm tổng bằng tổng điểm trạng thái nhân trọng số từng yêu cầu chia 100. Ví dụ yêu cầu A trọng số 60% được met, B trọng số 40% được partial thì tổng là 80. Đây là quy tắc ban đầu của sản phẩm, cần đánh giá/hiệu chuẩn bằng nhãn con người; không phải chuẩn tuyển dụng bên ngoài.

Ba điểm nhóm được backend tổng hợp trong từng nhóm để giải thích, không nhân thêm trọng số ba nhóm. Tin chưa có rubric tiếp tục dùng cơ chế cũ ba nhóm. Khi chuyển sang rubric, điểm thay đổi cách tính và không so sánh trực tiếp với điểm cũ.

Backend kiểm tra đủ và đúng một kết quả cho mỗi ID; không chấp nhận bỏ sót, ID mới hoặc ID trùng. met/partial/contradicted phải có trích dẫn xuất hiện trong CV; not_evidenced không có trích dẫn và phải nêu thông tin cần xác minh. Mọi trạng thái khác met phải nêu missing. Backend tự tính lại điểm, không tin điểm nhóm do model tự đưa ra trong chế độ rubric.

Những kiểm tra này không xác nhận trích dẫn đã được hiểu đúng ngữ nghĩa. Hệ thống chưa tự xác minh CV là sự thật và chưa chứng nhận độ chính xác. Prompt v3, snapshot rubric và cách tính điểm đều tham gia nhận diện phiên bản/cache. Đổi rubric tạo revision mới; kết quả cũ được giữ trong lịch sử, cần yêu cầu phân tích lại nếu muốn dùng bảng xếp hạng mới.

## 3 Bộ nhãn khởi đầu đã chuẩn bị

Thư mục artifacts/benchmark-v1 chứa manifest.json, 15 CV DOCX giả lập, hai file labels-reviewer-A.csv và labels-reviewer-B.csv. Mỗi CV có 4 yêu cầu, tổng cộng 60 ô nhãn/người. Tập khởi đầu chỉ có CV tiếng Anh tổng hợp, chưa đại diện CV tiếng Việt, OCR hoặc tuyển dụng thực tế.

Hai CSV không có điểm hoặc nhãn AI được điền sẵn. Metadata heuristic expectedRank của demo cũ đã được bỏ khỏi gói chấm nhãn. Đây là chuẩn bị dữ liệu, chưa phải bộ nhãn chuyên gia. Rubric mẫu ở trạng thái chưa xác nhận; nhóm phải xem/sửa trước khi chấm. Các file được tạo bằng lệnh sau, chỉ dùng thư mục mới để tránh đè công sức chấm nhãn:

```powershell
.\.venv\Scripts\python.exe -m backend.benchmark prepare --out artifacts/benchmark-v2
```

## 4 Việc hai người chấm cần làm

1. Cùng xem và thống nhất rubric trong manifest.json; sửa những yêu cầu gộp/mơ hồ trước khi chấm. Người phụ trách ghi nhận xác nhận bằng lệnh dưới. Sau đó giữ cố định manifest trong suốt đợt chấm.
2. Mỗi người đọc CV và rubric, không xem dự đoán AI, điền file CSV riêng. Giữ caseId và requirementId, không thêm/xóa dòng. Cột status dùng đúng một trong met, partial, not_evidenced, contradicted. Cột evidence chứa một đoạn nguyên văn CV với mọi trạng thái trừ not_evidenced; not_evidenced để evidence trống. Cột note ghi lý do cho mọi nhãn đã hoàn thành. Lưu CSV UTF-8.
3. So sánh hai file. JSON kết quả ghi tỷ lệ đồng thuận, độ bao phủ và từng mục bất đồng; đây là tỷ lệ đồng thuận thô, chưa phải Cohen kappa. Hai người thảo luận các bất đồng, tạo bản labels-consensus.csv riêng với cùng cấu trúc. Không lấy nhãn AI thay cho người chấm. Không sửa nhãn chỉ để khớp kết quả model.

```powershell
.\.venv\Scripts\python.exe -m backend.benchmark confirm --manifest artifacts/benchmark-v1/manifest.json --reviewer "Nguoi phu trach rubric"
.\.venv\Scripts\python.exe -m backend.benchmark compare --manifest artifacts/benchmark-v1/manifest.json --reviewer-a artifacts/benchmark-v1/labels-reviewer-A.csv --reviewer-b artifacts/benchmark-v1/labels-reviewer-B.csv --output artifacts/benchmark-v1/annotation-agreement.json
Copy-Item artifacts/benchmark-v1/labels-reviewer-A.csv artifacts/benchmark-v1/labels-consensus.csv
```

Lệnh confirm là thao tác xác nhận của người phụ trách sau khi đã đọc rubric; công cụ chỉ ghi lại tên/thời gian xác nhận, không thể chứng minh chuyên môn hay tính độc lập của người chấm. Copy-Item chỉ tạo bản làm việc ban đầu khi chưa có consensus; người chấm phải giải quyết bất đồng trong bản đó. Không chép đè bản đã chỉnh sửa.

## 5 Gọi AI và đo kết quả

Tập chuẩn bị có 9 CV dev và 6 CV test. Dùng dev để sửa rubric/prompt; chỉ dùng test sau khi chốt phiên bản. Đây là cách chia minh họa trên tập nhỏ, chưa đủ bảo đảm tổng quát. Dùng file output riêng cho mỗi split; không chạy nhiều tiến trình đánh giá đồng thời.

```powershell
.\.venv\Scripts\python.exe -m backend.benchmark run --manifest artifacts/benchmark-v1/manifest.json --split dev --output artifacts/benchmark-v1/predictions-dev.json
.\.venv\Scripts\python.exe -m backend.benchmark run --manifest artifacts/benchmark-v1/manifest.json --split test --output artifacts/benchmark-v1/predictions-test.json
.\.venv\Scripts\python.exe -m backend.benchmark report --manifest artifacts/benchmark-v1/manifest.json --labels artifacts/benchmark-v1/labels-consensus.csv --predictions artifacts/benchmark-v1/predictions-test.json --split test --output artifacts/benchmark-v1/metrics-test.json
```

Chỉ run gọi provider và dùng chung quota của ứng dụng. Hạn mức 20 lượt/ngày được giữ nguyên. Công cụ dừng gọi ở lỗi đầu tiên để kiểm tra trước khi tiêu thêm lượt; có thể chạy lại, dùng cache thành công có fingerprint đúng CV/JD/model/prompt/cách tính điểm. Lượt fallback định dạng cũng tính quota. Các lệnh prepare, confirm, compare, report không gọi AI.

report kiểm tra dữ liệu và phiên bản dự đoán; tính accuracy trên các mục đã có cả nhãn và dự đoán, coverage trên toàn bộ mục dự kiến, precision/recall/F1 theo trạng thái, macro-F1 trên các lớp có support, MAE tổng điểm trên CV có đủ nhãn, confusion matrix và danh sách yêu cầu AI khác người chấm. Không có nhãn/kết quả thì chỉ số liên quan là null, không phải 0 hay 100% giả.

File nhãn rỗng vẫn giữ dòng để thấy coverage thực tế. Một bản dự đoán lỗi hoặc thiếu không được tính là đã kiểm tra thành công. MAE được tính lại từ trạng thái và trọng số, không tin điểm tổng trong file dự đoán. Nhãn so với AI chỉ đo mức đồng thuận với bộ tham chiếu đã tạo, chưa phải sự thật tuyệt đối.

## 6 Tiếp tục cải thiện để bảo vệ đồ án

Mở rộng 60–100 CV/JD được phép sử dụng, thêm tiếng Việt, nhiều cách diễn đạt, phủ định, kỹ năng nhồi, kinh nghiệm chồng thời gian, chỉ dẫn đánh lừa model và OCR sai. Đây là đề xuất quy mô tiếp theo, chưa được tạo/gán nhãn trong bản này. Tách các biến thể của cùng ứng viên về cùng một split để tránh rò dữ liệu.

Đánh giá bằng chứng đúng ngữ nghĩa cần người kiểm tra đọc dự đoán riêng sau khi đã chốt nhãn; công cụ hiện chỉ kiểm tra trích dẫn tồn tại trong văn bản, chưa tự tính tỷ lệ hỗ trợ đúng ngữ nghĩa. Đánh giá ổn định nhiều lần, công bằng đối chứng, p50/p95 và chất lượng xếp hạng độc lập là các phép đo tiếp theo; chưa được công bố là đã đạt.

Khi thuyết trình, trình bày rubric đã chốt, cách tạo nhãn, đồng thuận giữa người chấm, coverage, các chỉ số trên tập test và từng ca sai. Chỉ kết luận trong phạm vi dữ liệu thực sự đã đo. Kiểm thử đơn vị với phản hồi mẫu chỉ chứng minh pipeline, không chứng minh chất lượng AI.
