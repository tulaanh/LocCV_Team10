# Báo cáo thử nghiệm và lựa chọn mô hình tìm kiếm ngữ nghĩa (Embedding) cho LocCV

Ngày thử nghiệm: 06/12/2026

## 1. Mục tiêu và cách thử nghiệm

Trong hệ thống LocCV hiện tại, việc đối chiếu CV với tin tuyển dụng dựa vào mô hình ngôn ngữ lớn để đọc từng hồ sơ và chấm theo bộ tiêu chí. Khi số lượng hồ sơ nhiều lên, nếu gửi tất cả CV qua bước này ngay từ đầu sẽ chậm và tốn lượt gọi API. Vì vậy, nhóm thử nghiệm thêm một bước lọc sơ bộ bằng mô hình tìm kiếm ngữ nghĩa (embedding): chuyển nội dung CV và tin tuyển dụng thành các chuỗi số để máy tính nhanh chóng tìm ra những hồ sơ gần nhất về mặt chuyên môn trước khi đưa vào chấm chi tiết.

Nhóm tiến hành chạy thử thực tế 3 mô hình phổ biến hiện nay trên bộ dữ liệu tiếng Việt của dự án gồm 94 tin tuyển dụng mẫu và 120 CV thuộc 6 nhóm ngành (Công nghệ thông tin, Marketing, Kinh doanh, Nhân sự, Kế toán, Thiết kế):

- Jina Embedding (`jina-embeddings-v3`)
- NVIDIA Embedding (`nvidia/nemotron-3.5-embed-1b:free` qua OpenRouter; bản cũ `llama-3.2-nv-embedqa-1b-v2` trên NVIDIA đã ngừng hoạt động)
- Gemini Embedding (`gemini-embedding-001`)

Trong mỗi ngành có 20 CV được chia sẵn 4 mức độ từ rất phù hợp, phù hợp một phần, mới vào nghề đến trái ngành hoặc thiếu thông tin. Cả 3 mô hình cùng chạy trên một bộ dữ liệu giống hệt nhau, sau đó được chấm theo độ chính xác khi lọc đúng ngành, khả năng xếp hạng ứng viên phù hợp, tốc độ phản hồi thực tế và mức tiêu tốn tài nguyên lưu trữ.

## 2. Bảng so sánh kết quả thực tế

| Tiêu chí so sánh | Jina Embedding | NVIDIA Embedding | Gemini Embedding |
| :--- | :---: | :---: | :---: |
| Tỷ lệ đúng ngành trong 5 CV gợi ý đầu tiên | 80,9% | 90,4% | 91,5% |
| Tỷ lệ nhận diện đúng ngành của CV | 96,1% | 99,0% | 100% |
| Khả năng đưa ứng viên tốt nhất lên vị trí đầu | 0,68 | 0,68 | 0,69 |
| Xếp hạng đúng ứng viên mạnh hơn ứng viên yếu cùng ngành | 58,3% | 65,6% | 63,9% |
| Độ chênh điểm giữa CV phù hợp nhất và CV khác ngành | 0,16 | 0,15 | 0,07 |
| Tổng thời gian chạy xong 214 văn bản | 21 giây | 72 giây | 119 giây |
| Số lần bị lỗi hoặc nghẽn phải gọi lại | 0 lần | 0 lần | 9 lần |
| Số chiều dữ liệu của mỗi hồ sơ | 1.024 | 2.048 | 3.072 |
| Dung lượng lưu trữ ước tính cho 100.000 CV | ~391 MB | ~781 MB | ~1.172 MB |

## 3. Nhận xét chi tiết từng mô hình

### Gemini Embedding (`gemini-embedding-001`)

Về mặt tìm kiếm thuần túy, Gemini cho kết quả ổn định nhất trên các văn bản hành chính dài như Kế toán hoặc Tin tuyển dụng nhiều chữ. Tỷ lệ nhận diện đúng ngành đạt 100% và có 91,5% số CV trong nhóm 5 gợi ý đầu tiên nằm đúng ngành tuyển dụng.

Tuy nhiên, khi đưa vào vận hành thực tế cho LocCV, mô hình này bộc lộ nhiều điểm bất tiện. Trong quá trình chạy thử chỉ với 214 văn bản, hệ thống bị giới hạn tốc độ tới 9 lần, khiến tổng thời gian hoàn thành kéo dài thành 119 giây, chậm gấp gần 6 lần so với Jina. Ngoài ra, LocCV hiện đang dùng chung tài khoản Gemini cho bước chấm điểm chi tiết, nếu dùng thêm để quét hàng loạt CV sẽ dễ bị đụng giới hạn lượt gọi. Điểm bất cập nữa là Gemini tạo ra điểm tương đồng khá cao ngay cả với CV hoàn toàn khác ngành (trung bình 0,64 so với 0,71 ở CV phù hợp nhất), nên rất khó đặt một ngưỡng điểm cố định để tự động loại hồ sơ sai ngành. Kích thước lưu trữ cũng lớn gấp 3 lần Jina và vượt mức hỗ trợ mặc định của bộ chỉ mục tìm kiếm trên PostgreSQL đang dùng.

### NVIDIA Embedding (`nvidia/nemotron-3.5-embed-1b:free`)

Điểm mạnh rõ nhất của mô hình NVIDIA là khả năng phân biệt thứ bậc ứng viên trong cùng một ngành khá tốt, đạt 65,6% số cặp so sánh đúng thứ tự, nhỉnh hơn cả Gemini và Jina, đặc biệt ở các nhóm Marketing và Kinh doanh. Khoảng cách điểm giữa hồ sơ mạnh và hồ sơ khác ngành cũng rõ ràng (0,15).

Nhược điểm lớn nhất của lựa chọn này là tốc độ phản hồi chậm nhất trong 3 mô hình (mất 72 giây cho 214 văn bản, tức chậm hơn Jina hơn 3 lần). Về mặt vận hành lâu dài, gói miễn phí đang dùng phụ thuộc vào máy chủ trung gian OpenRouter nên khó đảm bảo ổn định, trong khi một bản model embedding khác của NVIDIA mà nhóm thử trước đó đã bị nhà cung cấp ngừng hỗ trợ. Dung lượng lưu trữ cho mỗi hồ sơ cũng lớn gấp đôi Jina (2.048 chiều).

### Jina Embedding (`jina-embeddings-v3`)

Xét tổng thể khi chạy thực tế, Jina là mô hình cân bằng và dễ triển khai nhất. Toàn bộ 214 văn bản hoàn tất chỉ trong 21 giây mà không gặp bất kỳ lỗi gián đoạn nào. Dữ liệu đầu ra gọn nhất trong 3 mô hình (1.024 chiều, khoảng 391 MB cho 100.000 CV), giúp cơ sở dữ liệu hiện tại của LocCV lưu trữ và tìm kiếm trực tiếp mà không cần chỉnh sửa cấu trúc hay thuê thêm bộ nhớ lớn.

Về chất lượng tìm kiếm, khả năng đưa ứng viên phù hợp nhất lên đầu danh sách của Jina đạt 0,68, gần như ngang bằng Gemini (0,69) và NVIDIA (0,68). Đáng chú ý, Jina là mô hình tách biệt rạch ròi nhất giữa hồ sơ đúng ngành và hồ sơ sai ngành (độ chênh điểm 0,16), giúp loại nhanh các hồ sơ nộp nhầm lĩnh vực. Ở nhóm Thiết kế và Công nghệ thông tin, Jina hoạt động rất tốt. Điểm hạn chế của Jina là khi đọc nguyên một tin tuyển dụng quá dài chứa nhiều câu chữ phúc lợi, địa điểm (như một số tin ngành Kinh doanh hoặc Kế toán), tỷ lệ xếp hạng chi tiết bên trong cùng ngành giảm xuống còn 58,3%.

## 4. Đề xuất lựa chọn Jina Embedding cho LocCV

Nhóm đề xuất chọn **Jina Embedding (`jina-embeddings-v3`)** cho hệ thống LocCV vì các lý do thực tế sau:

1. Nhanh và ổn định nhất khi chạy thật (21 giây, không lỗi), không tranh chấp lượt gọi API với mô hình Gemini đang phụ trách khâu chấm điểm chi tiết.
2. Nhẹ về dung lượng lưu trữ (chỉ bằng một nửa NVIDIA và một phần ba Gemini), khớp trực tiếp với cơ sở dữ liệu PostgreSQL/Supabase mà dự án đang sử dụng.
3. Khả năng tách CV sai ngành rõ ràng nhất (chênh lệch 0,16) và đưa ứng viên nổi bật lên đầu tương đương các mô hình nặng hơn, rất phù hợp để làm bộ lọc vòng 1 và nâng cấp tính năng đối chiếu kỹ năng ở Career Lab.
4. Hỗ trợ đọc CV dài (tới 8.192 từ/mảnh từ khóa) và có sẵn mã nguồn mở, giúp dự án dễ dàng chuyển sang tự cài đặt trên máy chủ riêng sau này nếu cần bảo mật dữ liệu ứng viên tuyệt đối.

Để khắc phục điểm yếu của Jina khi gặp tin tuyển dụng dài có nhiều thông tin hành chính, LocCV chỉ cần tách riêng phần kỹ năng và yêu cầu công việc khi đưa vào Jina để lọc danh sách ứng viên tiềm năng, sau đó vẫn giữ nguyên bước chấm điểm theo từng tiêu chí bằng mô hình ngôn ngữ như hiện tại. Cách làm hai bước này giúp hệ thống vừa lọc nhanh, tiết kiệm chi phí, vừa giữ được độ chính xác và phần giải thích rõ ràng cho nhà tuyển dụng.

---

Số liệu gốc và mã nguồn chạy thử được lưu tại [embedding_benchmark_results.json](../artifacts/embedding_benchmark_results.json) và [benchmark_embeddings.py](../scripts/benchmark_embeddings.py).
