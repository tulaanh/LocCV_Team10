# Xác minh rà soát hệ thống ngày 06/12/2026

- **Kiểm thử tự động**: Backend **175 ca đạt** (`pytest`, 6 warning deprecation/reflection SQLite), frontend **17 ca đạt** (`vitest`), Playwright **38 ca đạt** (`LOCCV_E2E_FAKE_AI=1`, gồm desktop 1440px và mobile 390px), `tsc -b && vite build` đạt 0 lỗi.
- **Sửa lỗi trong đợt xác minh**:
  - Di chuyển 22 file thử nghiệm chưa track ra khỏi repo để loại bỏ lỗi biên dịch TypeScript và lỗi tách 2 nhánh migration Alembic (`20261126_recruitment_ops`).
  - Khởi tạo lại `.venv`, sửa thiếu `import httpx` trong `backend/check_services.py`.
  - Cập nhật `src/components/CareerProfilePanel.tsx` để hợp nhất kỹ năng trích xuất từ CV theo đúng chữ hoa/thường chuẩn hóa khi hồ sơ trước đó đã lưu từ onboarding.
  - Gỡ bản ghi revision mồ côi `20261126_recruitment_ops` khỏi `alembic_version` và chạy `alembic upgrade head` thành công trên Supabase PostgreSQL.
  - Cấu hình `GEMINI_JOB_DRAFT_MODEL=gemini-3.5-flash-lite` và bổ sung `GEMINI_JOB_DRAFT_MODEL`, `JINA_API_KEY` vào `render.yaml`.
- **Dịch vụ thật & hiệu năng**: PostgreSQL Supabase ở migration `20261204_job_recommendations`, đủ **15 bảng nghiệp vụ bật RLS**; private CV bucket `cvs` đạt; `python -m backend.check_services --test-ai` gọi **Gemini thật** (`gemini-3.5-flash-lite`) thành công (đúng schema `AIResult` và vượt qua kiểm tra trích dẫn). `npm audit` báo 0 lỗ hổng; `pip check` sạch. Đo `scripts.measure_queries` trên SQLite 20 bản ghi: `/api/jobs` **1 SELECT** (giảm từ 22), `/api/jobs/{id}/applications` **7 SELECT** (giảm từ 65).
- **Benchmark AI**: Đã tạo `artifacts/benchmark-v2` tương thích `hr-screening-v1` (15 CV, 60 ô nhãn/người đang trống); chưa hoàn tất chấm nhãn độc lập 2 người và chạy đo chất lượng AI thật cho `hr-screening-v2`. Chưa chạy Docker build và chưa kiểm thử redeploy mới trên Render trong đợt này.

## Lịch sử xác minh

# Xác minh rà soát hệ thống ngày 12/11/2026

Backend 117 ca đạt (5 warning thư viện/reflection SQLite), frontend 14 ca đạt, Playwright 22 luồng đạt; production build thành công. Hai ca backend mới kiểm tra tin đóng chặn toàn bộ đầu vào CV và quyền/lưu bốn trạng thái không thay đổi kết quả AI. Hai luồng trình duyệt mới kiểm tra trạng thái phản hồi ngay, không bị polling ghi đè, rollback khi lỗi, persist qua reload/tài khoản ứng viên và liên kết sai. Dịch vụ ngoài được giả lập; các kết quả này không phải đo độ chính xác model.

PostgreSQL đang ở `20261112_profile_details`, đủ 9 bảng nghiệp vụ bật RLS; private bucket đạt; `/models` xác thực và liệt kê alias đang dùng. npm audit không báo lỗ hổng, pip check không báo dependency hỏng. Không gọi sinh nội dung mới, không đổi hạn mức 20/ngày. Xem [SYSTEM_AUDIT.md](SYSTEM_AUDIT.md) để đọc phạm vi và giới hạn.

Lệnh dừng/khởi động lại backend bị cơ chế duyệt tự động từ chối. Bản build đã tạo, nhưng chưa xác nhận tiến trình đang chạy nạp code backend mới; người vận hành chạy `.\scripts\start_backend.ps1 -Restart`. Không dùng PID cố định.

## Lịch sử xác minh

# Xác minh tối ưu tải dữ liệu

Backend 115 ca đạt, frontend 14 ca đạt, Playwright 20 luồng đạt; build production đạt. Kiểm tra cache gồm gộp GET, hủy một người chờ không hủy người khác, hết TTL, không khôi phục cache cũ sau thao tác ghi và không cache endpoint riêng tư. Kiểm tra trình duyệt chứng minh việc làm vẫn hiển thị khi /api/config đang bị giữ, dùng CV đã lưu không POST file lại, và rubric JD đóng mặc định. Đã kiểm tra lại luồng nộp hồ sơ và polling sau chỉnh nhịp cập nhật.

Dữ liệu giả lập 20 bản ghi: SELECT danh sách việc làm giảm 22 xuống 3, danh sách hồ sơ giảm 65 xuống 8. Xem artifacts/performance-before.json và performance-after.json. Đây là phép đo số truy vấn, không khẳng định thời gian SQLite nhanh hơn; đo mạng thực tế có độ biến động/cold start. Backend đã khởi động lại khi không có nhiệm vụ AI hiện hành chờ/chạy; health 200 và gzip hoạt động. Không gọi thêm model AI.

## Lịch sử xác minh

# Xác minh hồ sơ doanh nghiệp và trải nghiệm sử dụng

Backend 112 ca đạt, frontend 10 ca đạt, Playwright 17 luồng đạt; build production thành công. Sau chỉnh nhỏ về trạng thái tải/chọn file, chạy lại các luồng tuyển dụng, hồ sơ doanh nghiệp và hồ sơ ứng viên trên mobile đạt. Kiểm tra mới gồm lưu hồ sơ theo vai trò, dữ liệu doanh nghiệp xuất hiện công khai trên tin, từ chối website/email không hợp lệ, không xóa trường hồ sơ khi client cũ không gửi, ẩn phân trang một trang và chuyển trang CV thật sự. Migration 20261112_profile_details đã áp dụng. Trang Về AI đã thay quy trình/ví dụ chính bằng rubric. Không gọi thêm model AI thật trong đợt chỉnh giao diện này.

## Lịch sử xác minh

# Xác minh giao diện lựa chọn và đối chiếu

Backend 104 test đạt, frontend 10 test đạt, Playwright 14 luồng đạt, build production đạt. Kiểm tra mới gồm menu dùng bàn phím/Escape trong modal, chọn trạng thái hồ sơ, thẻ nhận định, lưu phản hồi cần xác minh mà chưa chấm điểm, loại phản hồi chưa có điểm khỏi MAE và khôi phục phản hồi trên mobile. Migration thực tế 20261112_optional_review_score đã áp dụng; dữ liệu điểm cũ được giữ nguyên. Kiểm thử dùng dịch vụ AI giả lập, không gọi thêm model thật.

## Lịch sử xác minh

# Xác minh rubric ngày 12/11/2026

Đã thêm rubric theo từng yêu cầu, prompt cv-match-v3, backend tính điểm trạng thái và công cụ benchmark/chấm nhãn độc lập. Migration 20261112_job_rubric đã áp dụng. Bộ khởi đầu 15 CV và 60 ô nhãn/người còn trống, rubric benchmark chưa được con người xác nhận. Chưa chạy đánh giá AI thật cho v3; giữ quota 20/ngày. Xem RUBRIC_AND_BENCHMARK.md.

Toàn bộ 103 kiểm thử backend đạt; 13 E2E đạt, sau cập nhật hướng dẫn/UI chạy lại các ca rubric và hướng dẫn AI đạt. Frontend 10 ca đạt, production build đạt. Các kiểm thử dùng provider giả lập không đo độ chính xác AI thật.

## Nhật ký trước bản rubric

# Xác minh bản hoàn thiện ngày 11/11/2026

- Backend: 83 passed; frontend: 10 passed; Playwright: 12 passed. Build production thành công.
- Test mới: quyền đọc CV khi kiểm chứng, lưu/cập nhật điểm con người tách điểm AI, dữ liệu thống kê theo revision, luồng đối chiếu trên trình duyệt, trang Về AI mobile.
- Migration thực tế: 20261111_analysis_reviews, bật RLS bảng mới.
- API key mới: xác thực thành công, HR-TECH được liệt kê. AI thật: 3/15 CV hợp lệ, 2/27 cặp, 2 cặp đúng; coverage 7,41%, targetMet=false vì hết hạn mức chung 20/ngày. Không kết luận chính xác 100%.
- Giữ hạn mức theo lựa chọn người vận hành. Chưa chạy Docker build/deploy public mới.
- Cảnh báo test: deprecation httpx/Starlette và SQLite không reflect được expression index; không có test thất bại trong lần chạy cuối.

## Nhật ký xác minh các lần trước

# Báo cáo triển khai và xác minh

## Cập nhật ngày 11/11/2026

Xem [rà soát và cải thiện hệ thống](SYSTEM_REVIEW.md) để biết thay đổi và bằng chứng mới nhất. Backend đạt 80 test, frontend đạt 10 test; đã mở rộng E2E lên 11 ca. Có kiểm thử OCR thật với PDF chỉ chứa ảnh và PDF trộn chữ/ảnh; giới hạn OCR 5 trang/45 giây. PostgreSQL cloud ở migration mới nhất, đủ 8 bảng bật RLS và bucket CV private.

**AI thật hiện chưa hoạt động với cấu hình xác thực đang có:** NineRouter từ chối quyền truy cập khi chạy evaluation. Kết quả hiện tại không có cặp so sánh nào có đủ điểm; không thể kết luận chất lượng AI. Các lần preflight thành công ghi trong phần lịch sử bên dưới không thay thế kết quả kiểm tra mới này. Khóa trong file mẫu đã được xóa; cần thay khóa hợp lệ ở `.env` và chạy lại đánh giá. Prompt hiện tại là `cv-match-v2`, kết quả prompt cũ cần được phân tích lại.

## Lịch sử kiểm tra ngày 08/11/2026

## Đã triển khai trong mã nguồn

- Hồ sơ và hai vai trò; xác minh token Supabase phía server; vai trò giữ trong database.
- Doanh nghiệp, tạo/sửa/đóng tin, tìm kiếm, phân trang, seed và tin đã lưu.
- Upload/list/xóa CV chưa ứng tuyển; private Storage và signed download đúng quyền.
- Ứng tuyển, chống trùng, đồng ý AI, xét thủ công và lịch sử hồ sơ.
- Nhập tối đa 10 CV/đợt, kết quả riêng từng file; không tạo tài khoản cho CV nhập.
- Gemini structured output, xác minh bằng chứng, điểm có trọng số, cache và revision.
- Hàng đợi bền vững, lease/claim, quota, timeout, retry và phục hồi khi restart.
- Dashboard xếp hạng, giải thích, trạng thái hồ sơ và CSV.
- Migration, RLS PostgreSQL, Docker/Render, CI, tài liệu, generator 15 CV/3 yêu cầu và công cụ đánh giá AI.

## Kết quả đã chạy tại workspace

| Kiểm tra | Kết quả |
|---|---|
| `python -m pytest -q` | 33 passed; SQLite thật, dịch vụ Auth/Storage/AI được thay bằng test double |
| `npm test` | 3 passed; định dạng và giới hạn đầu vào CV, chuẩn hóa yêu cầu |
| `npm run build` | TypeScript và Vite build thành công |
| `npm run test:e2e` | 3 passed; Chromium, frontend build thật + backend/SQLite thật |
| `python -m alembic upgrade head` / `check` | Thành công; không có thay đổi schema chưa đưa vào migration |
| Migration upgrade/downgrade/re-upgrade | Đạt trên DB SQLite tạm riêng |
| PostgreSQL migration SQL offline | Sinh được DDL có RLS và lease; chưa kết nối PostgreSQL thật tại workspace |
| `npm audit` | 0 lỗ hổng được báo cáo ở thời điểm kiểm tra |
| `python -m backend.demo_data` | Đã tạo 15 DOCX giả lập, 3 yêu cầu và nhãn kỳ vọng |

Các ca backend gồm quyền truy cập, token sai, vai trò không thể sửa từ metadata sau khi tạo, file hợp lệ/hỏng/scan/mã hóa/quá lớn, request streamed quá lớn, ứng tuyển trùng, xét thủ công, nhập đợt lỗi, cache, AI timeout/quota/output sai, điểm null khi lỗi, phục hồi lease, revision, CSV, signed URL, bucket public bị từ chối, DB tồn tại sau tạo lại app và metric không báo đạt khi chưa đủ mẫu.

CI được cấu hình chạy lại test backend với PostgreSQL 16 qua service container. Chưa xác minh lần chạy CI trên GitHub trong phiên làm việc này.

Ba E2E:

1. Ứng viên đăng nhập, lưu tin, tải CV, ứng tuyển, xem lịch sử.
2. Nhà tuyển dụng đăng tin, nhập file hợp lệ/hỏng, xem điểm/bằng chứng, cập nhật trạng thái và xuất CSV.
3. Tìm việc trên màn hình 390 px, không tràn ngang và yêu cầu đăng nhập cho trang riêng tư.

Ảnh: `artifacts/candidate-history.png`, `artifacts/recruiter-results.png`, `artifacts/mobile-search.png`. Video WebM nằm trong thư mục từng ca tại `test-results/`. Đây là bằng chứng test với dịch vụ ngoài giả lập, không phải video dịch vụ cloud thật.

## Chưa thể xác minh trên dịch vụ thật

Sau khi chủ dự án bổ sung cấu hình, đã xác minh PostgreSQL Supabase có đủ 8 bảng, RLS, migration mới nhất và bucket CV private. Supabase Auth đã phản hồi thành công; server local đã nhận cấu hình này.

### Cập nhật NineRouter

- Đã chuyển provider được chọn sang `nine_router`, endpoint HTTPS do chủ dự án cung cấp, alias `HR-TECH` được xác nhận qua `/v1/models`.
- Đã gọi AI thật một lần bằng CV giả lập qua NineRouter; kết quả đạt schema Pydantic và kiểm tra bằng chứng trích từ văn bản. Không gửi CV thật để chạy preflight.
- Backend, công cụ preflight/evaluate, cache/queue và nhãn đồng ý gửi dữ liệu trên UI đã hỗ trợ provider được chọn. Khóa NineRouter chỉ lưu trong `.env`, không xuất hiện trong file tracked/unignored, public config hoặc repr của Settings.
- Sau thay đổi: **45 test backend + 3 test frontend + 3 E2E đạt**, frontend build thành công.

Chưa đo mục tiêu xếp hạng ≥80% trên đủ 15 CV; một lần preflight không chứng minh chất lượng toàn bộ tập dữ liệu. Chưa deploy LOCCV lên Render HTTPS hoặc kiểm tra persistence qua redeploy thật. Chưa chạy Docker build vì môi trường hiện tại không có Docker CLI. Gemini trực tiếp không phải provider đang dùng; không suy đoán model phía sau alias NineRouter.

Để hoàn tất nghiệm thu online, làm theo [DEPLOYMENT](DEPLOYMENT.md), chạy preflight, đánh giá AI và quay lại hai luồng trên website đã deploy. Không coi 39 test đã qua là bằng chứng đạt chất lượng AI hoặc đã hoàn thành triển khai cloud.

## Giới hạn còn lại

PDF scan/DOC cũ không hỗ trợ; bộ dữ liệu nhỏ và nhân tạo; phụ thuộc quota/model. Chỉ hỗ trợ một process/instance, chưa có hàng đợi phân tán. Chưa có admin, chat, thanh toán hoặc email nghiệp vụ. CSV đã có xử lý công thức nguy hiểm; kết quả AI luôn cần người tuyển dụng xem xét.
