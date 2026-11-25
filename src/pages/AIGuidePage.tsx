export function AIGuidePage() {
  return (
    <main className="workspace container ai-guide">
      <header className="guide-hero">
        <span className="section-kicker">HIỂU CÁCH HỒ SƠ ĐƯỢC SÀNG LỌC</span>
        <h1>
          AI trích bằng chứng.
          <br />
          <em>Quyết định thuộc về HR.</em>
        </h1>
        <p>
          Không chấm điểm cảm tính. Mỗi hồ sơ được đối chiếu theo tiêu chí Bắt buộc và Ưu tiên giống quy trình của bộ phận tuyển dụng thực tế.
        </p>
        <a className="secondary" href="#/">
          Khám phá việc làm ↗
        </a>
      </header>
      <section className="guide-process">
        <div>
          <span className="section-kicker">QUY TRÌNH SÀNG LỌC HR</span>
          <h2>
            Tiêu chí rõ ràng,
            <br />
            đối chiếu có cơ sở.
          </h2>
          <p>
            Nhà tuyển dụng phân tách yêu cầu thành nhóm <strong>Bắt buộc (Must-have)</strong> và{" "}
            <strong>Ưu tiên (Nice-to-have)</strong> (hoặc hệ thống tự tách từ JD).
          </p>
          <p>Bạn vẫn có thể ứng tuyển mà không đồng ý AI; hồ sơ sẽ được nhà tuyển dụng xem xét thủ công.</p>
        </div>
        <ol>
          <li>
            <span>01</span>
            <div>
              <h3>Xác định Must-have &amp; Nice-to-have</h3>
              <p>Tách từng yêu cầu cụ thể, định nghĩa rõ thế nào là đáp ứng đầy đủ và đáp ứng một phần, không cần chia trọng số %.</p>
            </div>
          </li>
          <li>
            <span>02</span>
            <div>
              <h3>Đọc và chuẩn hóa nội dung CV</h3>
              <p>Trích xuất PDF, DOCX hoặc văn bản nhập, chuẩn hóa tiếng Việt và che email, số điện thoại trước khi gửi sang AI.</p>
            </div>
          </li>
          <li>
            <span>03</span>
            <div>
              <h3>Trích bằng chứng &amp; gợi ý câu hỏi</h3>
              <p>AI đối chiếu từng tiêu chí với trích dẫn nguyên văn từ CV, tóm tắt điểm mạnh, rủi ro và gợi ý câu hỏi phone-screen cho phần còn thiếu.</p>
            </div>
          </li>
          <li>
            <span>04</span>
            <div>
              <h3>Phân loại tất định &amp; HR kiểm chứng</h3>
              <p>Backend tự phân nhóm đề xuất phỏng vấn / cần làm rõ / chưa phù hợp. HR đọc lại bằng chứng và tự quyết định trạng thái hồ sơ.</p>
            </div>
          </li>
        </ol>
      </section>
      <section className="guide-explainer">
        <div>
          <span className="section-kicker">PHÂN LOẠI TẤT ĐỊNH</span>
          <h2>
            Đạt đủ Must-have →
            <br />
            Đề xuất phỏng vấn.
          </h2>
          <p>
            Hệ thống phân loại hoàn toàn theo quy tắc cố định dựa trên kết quả đối chiếu tiêu chí:
            đạt 100% tiêu chí bắt buộc → <strong>Đề xuất phỏng vấn</strong>;
            đạt một phần hoặc cần xác minh thêm → <strong>Cân nhắc · Cần làm rõ</strong>;
            thiếu trên 50% hoặc trái yêu cầu bắt buộc → <strong>Chưa phù hợp hiện tại</strong>.
          </p>
          <p>
            Chưa có bằng chứng không đồng nghĩa thiếu năng lực, và hệ thống không bao giờ tự động loại ứng viên.
          </p>
        </div>
        <div className="example-calculation">
          <span>VÍ DỤ SÀNG LỌC · KHÔNG PHẢI KẾT QUẢ THỰC</span>
          <dl>
            <div>
              <dt>React thực tế (Bắt buộc)</dt>
              <dd>Đáp ứng</dd>
            </div>
            <div>
              <dt>2 năm kinh nghiệm (Bắt buộc)</dt>
              <dd>Đáp ứng một phần</dd>
            </div>
            <div>
              <dt>TypeScript (Ưu tiên)</dt>
              <dd>Chưa có bằng chứng</dd>
            </div>
            <div>
              <dt>Kiểm thử giao diện (Ưu tiên)</dt>
              <dd>Đáp ứng</dd>
            </div>
            <div>
              <dt>Kết luận sàng lọc</dt>
              <dd>Cân nhắc · Cần làm rõ</dd>
            </div>
          </dl>
        </div>
      </section>
      <section className="guide-faq">
        <span className="section-kicker">NHỮNG ĐIỀU CẦN BIẾT</span>
        <h2>Kiểm chứng, không phỏng đoán</h2>
        <details>
          <summary>Vì sao hệ thống bỏ chấm điểm /100?</summary>
          <p>
            Điểm số /100 và trọng số % thường tạo cảm giác chính xác giả tạo nhưng dễ dao động giữa các lần chạy.
            Quy trình sàng lọc theo tiêu chí Bắt buộc / Ưu tiên kèm trích dẫn nguyên văn và câu hỏi phỏng vấn giúp HR đọc nhanh, nhất quán và minh bạch hơn.
          </p>
        </details>
        <details open>
          <summary>Kiểm tra một phiếu sàng lọc AI ở đâu?</summary>
          <p>
            Nhà tuyển dụng mở Quản lý tuyển dụng → Xem phiếu sàng lọc → Đối chiếu trước khi quyết định.
            Đọc CV gốc, đối chiếu từng trích dẫn, chọn nhận định đồng ý/không đồng ý/cần xác minh và kết luận sàng lọc độc lập của bạn.
          </p>
        </details>
        <details>
          <summary>Trích dẫn có trong CV nghĩa là AI đã đúng?</summary>
          <p>
            Chưa. Hệ thống xác minh trích dẫn xuất hiện trong văn bản, nhưng người kiểm tra vẫn phải xem trích dẫn có liên quan,
            có bị phủ định hoặc bị hiểu sai hay không. CV tự khai cũng chưa chứng minh kinh nghiệm là có thật.
          </p>
        </details>
        <details>
          <summary>Thông tin thiếu có nghĩa ứng viên không có kỹ năng?</summary>
          <p>
            Không. “Chưa có bằng chứng” nghĩa là CV chưa cung cấp đủ thông tin. Hãy dùng các câu hỏi gợi ý để xác minh qua phỏng vấn hoặc trao đổi ngắn.
          </p>
        </details>
        <details>
          <summary>Dữ liệu CV được xử lý thế nào?</summary>
          <p>
            File gốc được lưu riêng tư. Khi bạn cho phép AI, hệ thống che email, số điện thoại trong văn bản trước khi gửi tới dịch vụ AI được cấu hình.
            Việc này không ẩn danh hoàn toàn. <a href="#/privacy">Xem điều khoản dữ liệu.</a>
          </p>
        </details>
        <details>
          <summary>Công cụ đối chiếu kỹ năng trên trang tìm việc có dùng AI không?</summary>
          <p>
            Không. Công cụ đó chuẩn hóa tên kỹ năng và đối chiếu từ khóa ngay trong trình duyệt. Nó giúp khám phá việc làm, không thay thế sàng lọc CV bằng AI.
          </p>
        </details>
      </section>
    </main>
  );
}
