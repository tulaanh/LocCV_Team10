# LOCCV — Tuyển dụng và lọc CV bằng AI

React/TypeScript + FastAPI, Supabase Auth/PostgreSQL/Storage, Gemini API (sàng lọc CV & tạo JD nháp) và Jina Embeddings v3 (gợi ý kỹ năng & gợi ý việc làm) với kết quả JSON được xác minh. Hai luồng: ứng viên tìm việc/nhận gợi ý/ứng tuyển và nhà tuyển dụng đăng tin có AI/nhận & nhập CV để sàng lọc, đối chiếu bằng chứng và quản lý tiến độ.

Kết luận rà soát hiện hành: [SYSTEM_AUDIT.md](docs/SYSTEM_AUDIT.md). Bộ kiểm thử hiện tại đạt **175 ca backend (`pytest`)**, **17 ca frontend (`vitest`)** và **38 ca E2E trình duyệt (`playwright`, `LOCCV_E2E_FAKE_AI=1`)**; đã xác minh kết nối Gemini thật (`gemini-3.5-flash-lite`) qua `backend.check_services --test-ai`, nhưng chưa hoàn tất chấm nhãn độc lập và đo độ chính xác AI thật cho prompt `hr-screening-v2` trên `artifacts/benchmark-v2`. Trạng thái hồ sơ do nhà tuyển dụng đặt và được lưu ở backend (`Chờ sàng lọc`, `Đang rà soát`, `Hồ sơ tiềm năng`, `Mời phỏng vấn`, `Chưa phù hợp`); AI không tự quyết định trạng thái.

## Chạy local trên Windows

Cần Python 3.13 và Node.js 22.12 trở lên. Trong PowerShell tại thư mục dự án, cài các thư viện lần đầu.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
npm ci
```

Chạy backend bằng script sau. Script dùng SQLite `loccv.db`, tự áp dụng migration và nạp tin mẫu. Tài khoản local và CV được lưu trong `artifacts/local-data/`.

```powershell
./scripts/start_backend.ps1
```

Mở PowerShell thứ hai và chạy giao diện.

```powershell
npm run dev
```

Mở http://127.0.0.1:5173, chọn **Đăng ký** và tạo tài khoản ứng viên hoặc nhà tuyển dụng để thử. Tài khoản được lưu trên máy và có thể dùng lại sau khi khởi động lại. Chế độ này không cần Supabase và chỉ dành cho máy local. Không dùng CV thật cho dữ liệu thử.

Nếu backend đã chạy trước khi cập nhật mã, dùng `./scripts/start_backend.ps1 -Restart`. Khi chạy local thủ công, đặt `APP_ENV=development`, `LOCCV_LOCAL_MODE=true`, `DATABASE_URL=sqlite:///./loccv.db` và chỉ bind backend vào `127.0.0.1`.

Gemini và Jina là các dịch vụ tùy chọn, cần mạng và khóa riêng trong `.env`. Khi chưa cấu hình, ứng tuyển thủ công và xếp hạng gợi ý dựa trên thông tin hồ sơ vẫn hoạt động. Production tiếp tục dùng PostgreSQL, Supabase Auth và Storage theo [hướng dẫn triển khai](docs/DEPLOYMENT.md).

## Chức năng

### Sàng lọc HR theo tiêu chí Bắt buộc / Ưu tiên và bộ nhãn độc lập

Phiên bản hiện hành dùng prompt `hr-screening-v2` với quy tắc phân loại `hr-screening-v1`. Trong form Đăng/Sửa tin, nhà tuyển dụng có thể chọn **Đăng tin truyền thống** hoặc **Đăng tin có AI** (gợi ý kỹ năng từ kho JD qua Jina v3, xem mẫu yêu cầu TopCV và tạo JD nháp bằng Gemini khi cấu hình `GEMINI_JOB_DRAFT_MODEL`), cấu hình tiêu chí **Bắt buộc (Must-have)** / **Ưu tiên (Nice-to-have)** cùng quy tắc đáp ứng đầy đủ/một phần (không cần chia trọng số `%`), rồi xác nhận. Kết quả AI đối chiếu từng tiêu chí kèm trích dẫn nguyên văn, điểm mạnh/rủi ro và câu hỏi phỏng vấn; backend phân loại tất định thành **Đề xuất phỏng vấn**, **Cân nhắc · Cần làm rõ** hoặc **Chưa phù hợp hiện tại** và không tự loại ứng viên. Tin chưa có rubric riêng tiếp tục được tách tiêu chí tất định từ JD. Chạy `python -m alembic upgrade head` để cập nhật schema mới nhất (`20261206_candidate_embeddings`); kết quả prompt trước đó cần phân tích lại.

Đã chuẩn bị 15 CV–JD giả lập, 60 ô nhãn mỗi người tương thích `hr-screening-v1` trong `artifacts/benchmark-v2`. Rubric mẫu chưa được xác nhận và nhãn đang trống. Nhóm cần xác nhận rubric, hai người chấm độc lập và thống nhất nhãn trước khi đo. Hướng dẫn/lệnh chuẩn bị, so sánh người chấm, chạy AI và báo cáo coverage, accuracy, F1, độ ổn định cùng từng ca sai: [RUBRIC_AND_BENCHMARK](docs/RUBRIC_AND_BENCHMARK.md). Chỉ lệnh `benchmark run` / `stability` gọi AI thật, hạn mức 20/ngày giữ nguyên. Chưa có kết quả đo độ chính xác AI thật cho `hr-screening-v2`; điểm trong báo cáo 11/11 thuộc bản cũ.

- Ứng viên: đăng ký/đăng nhập, hồ sơ nghề nghiệp, tìm/lưu việc, ứng tuyển (cho phép nộp lại nhiều lần/nhiều CV cho cùng một tin), chủ động bật/tắt quyền để CV xuất hiện trong tìm kiếm nhà tuyển dụng, rút hồ sơ đã nộp (`DELETE /api/applications/{id}`), theo dõi trạng thái và nhận thông báo.
- Career Lab: nhập kỹ năng để xem tỷ lệ khớp và kỹ năng còn thiếu ở từng tin, hỗ trợ tên tương đương như JS/JavaScript, TS/TypeScript, ReactJS/React. Đây là đối chiếu từ khóa, không phải điểm AI; không lưu kỹ năng nhập vào tài khoản.
- Chọn tối đa 3 việc làm để so sánh lương, địa điểm, kinh nghiệm, thời gian làm việc và kỹ năng; giữ lựa chọn khi tìm kiếm/chuyển trang trong danh sách hiện tại.
- Nhà tuyển dụng: doanh nghiệp, tạo/sửa/đóng tin, gợi ý kỹ năng/tiêu chí và tạo JD nháp, tìm CV đã bật quyền bằng embedding Gemini, nhận hồ sơ, nhập tối đa 10 CV mỗi đợt hoặc nhập CV văn bản, lọc/tìm kiếm bảng kết quả AI (`Đề xuất phỏng vấn` / `Cân nhắc · Cần làm rõ` / `Chưa phù hợp hiện tại` / `Chờ xử lý / Lỗi` và theo từ khóa), xem giải thích kèm bằng chứng, cập nhật trạng thái và xuất CSV.
- File PDF/DOCX tối đa 5 MB, PDF tối đa 50 trang và tối đa 30.000 ký tự; không hỗ trợ DOC hoặc PDF mã hóa. PDF thiếu lớp chữ được thử bộ đọc thứ hai và OCR local tối đa 5 trang, giới hạn 45 giây/file. OCR có thể sai ký tự/dấu tiếng Việt; có thể dùng Nhập nội dung CV khi cần văn bản chính xác.
- AI theo đồng ý của người dùng; đối chiếu theo tiêu chí Bắt buộc / Ưu tiên (không chấm điểm `/100`). Yêu cầu mới tách kết quả mới, lỗi AI không thành điểm 0.
- Dữ liệu và hàng đợi lưu DB, CV private, URL tải 60 giây. Một process/worker; chưa hỗ trợ scale nhiều replica.

## Kiểm thử

Kết quả rà soát mới nhất, các lỗi đã sửa và các hạng mục còn thiếu: [SYSTEM_REVIEW](docs/SYSTEM_REVIEW.md). Ngày 11/11/2026, khóa NineRouter mới đã xác thực và có 3 kết quả AI thật hợp lệ. Đánh giá chưa đủ mẫu do hạn mức 20 lượt/ngày; chưa đủ cơ sở kết luận độ chính xác. Không đưa khóa vào file mẫu hoặc frontend.

```powershell
python -m pytest -q
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Playwright chạy frontend đã build với SQLite tạm, xác thực và lưu file giả lập **chỉ trong test server**. AI trong test server dùng Gemini thật theo `GEMINI_API_KEY` và `GEMINI_MODEL` trong `.env`; các ca có phân tích CV cần mạng, khóa hợp lệ và có thể tiêu hạn mức hoặc phát sinh phí. Hạn mức trong cơ sở dữ liệu tạm tách khỏi hạn mức của ứng dụng chính. Kết quả AI có thể thay đổi giữa các lần chạy. Không deploy `backend.tests.e2e_server`. Video/screenshot nằm trong `test-results/` và `artifacts/`.

Để kiểm thử giao diện bằng phản hồi AI cố định, đặt `$env:LOCCV_E2E_FAKE_AI = "1"` trước khi chạy Playwright.

Tạo dữ liệu và đo AI thật:

```powershell
python -m backend.demo_data
python -m backend.evaluate
```

Lệnh đầu tạo 15 CV DOCX giả lập + 3 yêu cầu tuyển dụng + nhãn kỳ vọng trong `artifacts/synthetic`. Lệnh sau cần API key của provider đã chọn, gọi AI thật và ghi `artifacts/evaluation.json`; hỗ trợ chạy lại bằng kết quả cache, tách riêng provider/endpoint/model. Mục tiêu xếp hạng ≥80% cặp so sánh và đủ độ bao phủ; không báo đạt nếu chưa chạy thực tế.

Worker, preflight và evaluation dùng chung hạn mức AI trong DB; fallback định dạng cũng tính lượt. Evaluation dùng cùng cách che thông tin liên hệ với worker và bỏ qua các CV chưa gọi khi gặp lỗi xác thực/quota. Dashboard tuyển dụng hiển thị hạn mức chung theo ngày UTC; trạng thái đã bật chỉ phản ánh cấu hình, không bảo đảm provider đang kết nối được.

Nếu máy khác chạy được nhưng máy bạn báo AI từ chối truy cập, đối chiếu `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_JOB_DRAFT_MODEL` và `JINA_API_KEY` trong `.env`. Mỗi máy có `.env` riêng; sau khi đổi cấu hình phải khởi động lại backend. Kiểm tra kết nối DB, private CV bucket và gọi thử 1 lượt Gemini thật với dữ liệu giả lập:

```powershell
./.venv/Scripts/python.exe -m backend.check_services --setup-storage
./.venv/Scripts/python.exe -m backend.check_services --test-ai
```

HTTP 401/403 ở lệnh `--test-ai` là lỗi xác thực hoặc quyền truy cập model. Không đưa API key vào chat hoặc file Git. OCR dùng thư viện trong `backend/requirements.txt`; nếu đã cài backend từ trước, chạy lại lệnh cài dependencies. Dockerfile đã thêm thư viện hệ thống cần cho OCR, chưa xác minh Docker build trong môi trường hiện tại.

## Build và triển khai

Sau khi cập nhật mã nguồn, chạy `python -m alembic upgrade head` để tạo bảng đối chiếu `analysis_reviews` và áp dụng ràng buộc email duy nhất (bỏ qua chữ hoa/thường và khoảng trắng hai đầu). Migration mới nối hai nhánh migration CV dạng text và debug AI. Nếu dữ liệu cũ có email trùng, migration dừng và giữ nguyên các tài khoản để người quản lý đối chiếu trước khi chạy lại; không tự xóa hồ sơ.

`npm run build` tạo `dist`. Backend phục vụ `dist` và API cùng origin. Dockerfile/`render.yaml` chuẩn bị deploy Render với Supabase PostgreSQL + private Storage; xem [DEPLOYMENT](docs/DEPLOYMENT.md).

Tài liệu: [kế hoạch](PLAN.md), [kiến trúc và sơ đồ dữ liệu](docs/ARCHITECTURE.md), [báo cáo xác minh](docs/VERIFICATION.md), [kịch bản demo](docs/DEMO.md).

## Bộ bàn giao sản phẩm

- [Bản đọc trước kiến trúc](docs/ARCHITECTURE_BRIEF.md).
- [Sản phẩm 2 – Báo cáo sản phẩm](docs/PRODUCT_REPORT.md).
- [Quy trình xác thực chất lượng AI](docs/AI_VALIDATION.md).
- [Hướng dẫn sử dụng và bàn giao](docs/HANDOVER.md).

Nhà tuyển dụng mở **Xem phiếu sàng lọc → Đối chiếu trước khi quyết định** để xem văn bản CV, yêu cầu đã chụp tại thời điểm sàng lọc và lưu nhận định (đồng ý/không đồng ý/cần xác minh), kết luận sàng lọc độc lập cùng cơ sở đối chiếu của người kiểm tra. Dashboard thống kê toàn bộ hồ sơ của vị trí, trạng thái xử lý và **tỷ lệ đồng thuận AI–HR** (`agreementRate`) trên các phản hồi đã kết luận. Trang **Về AI** giải thích quy trình sàng lọc HR và giới hạn cho người dùng.

## Giao diện lựa chọn và đối chiếu AI

Phần đối chiếu gồm ba bước: đọc nguồn/bằng chứng, chọn nhận định bằng thẻ có mô tả, chọn kết luận sàng lọc của HR và ghi cơ sở. Đồng ý/không đồng ý là nhận định về kết quả AI, khác với mức đáp ứng từng tiêu chí và trạng thái tuyển dụng. Cần xác minh thêm cho phép lưu mà chưa chốt kết luận sàng lọc; chỉ các phản hồi đồng ý/không đồng ý mới tham gia tính `agreementRate` trên dashboard. Menu địa điểm, ngành nghề, nhóm tiêu chí, mức độ và tiến độ xử lý hồ sơ dùng chung giao diện có mô tả phù hợp, hỗ trợ bàn phím.

## Hồ sơ và trải nghiệm sử dụng

Tải CV dùng vùng chọn/kéo thả thống nhất trên trang ứng tuyển, phần lấy kỹ năng và nhập CV theo đợt. Phân trang chỉ hiện khi có hơn một trang. Hồ sơ ứng viên lưu chuyên môn, khu vực và giới thiệu. Hồ sơ nhà tuyển dụng lưu vai trò người phụ trách và doanh nghiệp. Doanh nghiệp có lĩnh vực, quy mô, website, địa chỉ và kênh tuyển dụng công khai trên tin. Trang Về AI giải thích phân loại tất định Bắt buộc / Ưu tiên kèm ví dụ minh họa. Migration hiện hành: `20261204_job_recommendations`; chạy `python -m alembic upgrade head`, `npm run build` và `.\scripts\start_backend.ps1 -Restart` sau cập nhật.

## Tối ưu tải dữ liệu và nộp CV

Trang việc làm công khai không chờ khởi tạo Supabase Auth. Các GET công khai được gộp khi trùng và làm mới sau 15 giây. Khi quay lại danh sách hoặc chi tiết tin, dữ liệu công khai đã tải gần đây có thể hiển thị tối đa 60 giây trong lúc làm mới. Thao tác ghi thành công xóa bộ nhớ đệm công khai. Trang chi tiết tải tin cùng các tin liên quan trong một yêu cầu và ưu tiên tin đang mở của cùng doanh nghiệp. Dữ liệu tổng quan, hồ sơ và kết quả phân tích vừa tải có thể hiển thị từ bộ nhớ đệm trong 15 giây khi nhà tuyển dụng chuyển giữa các tin và các tab của LOCCV. Bộ nhớ đệm riêng tư gắn với tài khoản đăng nhập hiện tại và được xóa khi đổi tài khoản hoặc khi thao tác làm thay đổi dữ liệu. Backend tải doanh nghiệp và kết quả phân tích theo lô, phân trang bảng xếp hạng bằng SQL; dùng chung HTTP connection pool cho Auth/Storage và gzip cho phản hồi lớn. Mỗi yêu cầu riêng tư vẫn xác minh token. Dashboard dùng endpoint tổng quan gộp và polling không chồng, dừng tải khi tab ẩn, cập nhật nhanh khi có AI đang xử lý.

Ứng viên tải tệp hoặc nhập nội dung CV khi ứng tuyển. Hồ sơ nghề nghiệp có thể đọc tệp CV để gợi ý kỹ năng mà không lưu tệp. Form hiển thị đang tải/đọc CV hoặc đang gửi hồ sơ thay vì phần trăm tiến độ giả. PDF scan vẫn cần OCR, thời gian còn phụ thuộc file, mạng và dịch vụ bên ngoài. Tiêu chí rubric trong JD được thu gọn mặc định, mở Cách hồ sơ được đánh giá để xem chi tiết.

Đo truy vấn với `python -m scripts.measure_queries` trên SQLite giả lập 20 bản ghi: việc làm 22 → 1 SELECT, hồ sơ 65 → 7 SELECT. Đây là số lượt truy vấn, không phải tỷ lệ tăng tốc thực tế; số đo thời gian cục bộ/mạng biến động và không bảo đảm độ trễ production.

### Hồ sơ nghề nghiệp và gợi ý việc làm

Chạy `python -m alembic upgrade head` trước khi khởi động phiên bản này. Migration thêm hồ sơ nghề nghiệp riêng tư, dữ liệu gợi ý và các trường tùy chọn trên tin tuyển dụng. Hạn nộp tính đến hết ngày đã chọn theo giờ Việt Nam.

Tab và API gợi ý luôn bật trên production sau khi chạy migration. Ở môi trường phát triển và kiểm thử, dùng `JOB_RECOMMENDATIONS_ENABLED=false` nếu cần tắt gợi ý. Để tạo vector, bật worker và cấu hình `JINA_API_KEY`. Worker bổ sung vector theo lô cho cả tin cũ và tin mới. Ứng viên phải đồng ý riêng trước khi tạo vector hồ sơ. Nếu thiếu key hoặc dịch vụ gián đoạn, thứ hạng vẫn dùng kỹ năng, vị trí, ngành nghề và sở thích trong LOCCV.

Các log `recommendations_served`, `recommendation_embedding_batch_failed` và `recommendation_conversion` ghi độ trễ, lần dùng xếp hạng dự phòng, danh sách trống, lỗi lô và lượt lưu/ứng tuyển từ thẻ gợi ý. Log này dùng bộ đếm tổng hợp và không chứa dữ liệu hồ sơ hay mã ứng viên.
