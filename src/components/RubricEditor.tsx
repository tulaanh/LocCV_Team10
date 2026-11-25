import type { RubricRequirement } from "../types";
import { ChoiceSelect } from "./Choices";

export const matchLabels = { met: "Đáp ứng", partial: "Đáp ứng một phần", not_evidenced: "Chưa có bằng chứng", contradicted: "Có thông tin trái yêu cầu" };

export function RubricEditor({ value, confirmed, requirements, onChange }: {
  value: RubricRequirement[]; confirmed: boolean; requirements: string[];
  onChange: (value: RubricRequirement[], confirmed: boolean) => void;
}) {
  function update(index: number, patch: Partial<RubricRequirement>) {
    onChange(value.map((row, i) => i === index ? { ...row, ...patch } : row), false);
  }
  function add(text = "") {
    if (value.length >= 15) return;
    onChange([...value, { id: crypto.randomUUID(), text, category: "skills", importance: "required", weight: 1,
      full: "", partial: "" }], false);
  }
  const total = value.reduce((sum, row) => sum + row.weight, 0);
  return <fieldset className="rubric-editor"><legend>Rubric theo từng yêu cầu JD</legend>
    <p>Mỗi mục nên có một yêu cầu đo được. Định nghĩa rõ thế nào là đáp ứng và đáp ứng một phần. Đây là tiêu chí do bạn xác nhận, không phải nhãn đánh giá do AI tự tạo.</p>
    {!value.length && <p className="notice">Tin này đang dùng cách chấm ba nhóm. Thêm rubric để đối chiếu từng yêu cầu.</p>}
    <div className="button-row"><button type="button" className="secondary" disabled={value.length >= 15} onClick={() => add()}>+ Thêm yêu cầu rubric</button>
      {!value.length && requirements.length > 0 && <button type="button" className="text-button" onClick={() => {
        const rows = requirements.slice(0, 15); const base = Math.floor(100 / rows.length);
        onChange(rows.map((text, i) => ({ id: crypto.randomUUID(), text, category: "skills", importance: "required", weight: base + (i < 100 % rows.length ? 1 : 0), full: "", partial: "" })), false);
      }}>Tạo bản nháp từ các dòng yêu cầu</button>}
    </div>
    {value.map((row, index) => <section className="rubric-row" key={row.id}>
      <div className="panel-heading"><strong>Yêu cầu {index + 1}</strong><button type="button" className="danger-button" onClick={() => onChange(value.filter((_, i) => i !== index), false)}>Xóa yêu cầu {index + 1}</button></div>
      <label>Nội dung yêu cầu {index + 1}<input required minLength={3} maxLength={1000} value={row.text} onChange={e => update(index, { text: e.target.value })} /></label>
      <div className="form-grid">
        <ChoiceSelect label={`Nhóm yêu cầu ${index + 1}`} value={row.category} onChange={value => update(index, { category: value as RubricRequirement["category"] })} options={[
          { value: "skills", label: "Kỹ năng", description: "Công nghệ, công cụ hoặc nghiệp vụ có bằng chứng áp dụng." },
          { value: "experience", label: "Kinh nghiệm", description: "Thời gian, vai trò và phạm vi công việc đã thực hiện." },
          { value: "projects", label: "Dự án", description: "Sản phẩm, phần việc cá nhân và kết quả đạt được." },
        ]} />
        <ChoiceSelect label={`Mức quan trọng ${index + 1}`} value={row.importance} onChange={value => update(index, { importance: value as RubricRequirement["importance"] })} options={[
          { value: "required", label: "Bắt buộc", description: "Cần xác minh khi chưa đáp ứng; không tự động loại hồ sơ." },
          { value: "preferred", label: "Ưu tiên", description: "Lợi thế bổ sung khi xem xét mức phù hợp với vị trí." },
        ]} />
        <label>Trọng số yêu cầu {index + 1} (%)<input type="number" required min={1} max={100} step={1} value={row.weight} onChange={e => update(index, { weight: Number(e.target.value) })} /></label>
      </div>
      <label>Đáp ứng đầy đủ khi {index + 1}<textarea required minLength={10} maxLength={1000} rows={2} value={row.full} onChange={e => update(index, { full: e.target.value })} placeholder="Ví dụ: CV ghi rõ ít nhất 2 năm trực tiếp phát triển ứng dụng React." /></label>
      <label>Đáp ứng một phần khi {index + 1}<textarea required minLength={10} maxLength={1000} rows={2} value={row.partial} onChange={e => update(index, { partial: e.target.value })} placeholder="Ví dụ: Có công việc React cụ thể nhưng dưới 2 năm hoặc chưa rõ thời gian." /></label>
    </section>)}
    {!!value.length && <><p className={total === 100 ? "muted" : "notice"}>Tổng trọng số rubric: {total}% / 100%. Điểm tổng dùng rubric thay cho trọng số ba nhóm.</p>
      <p className="muted">Đáp ứng = 100; một phần = 50; chưa có bằng chứng hoặc trái yêu cầu = 0. Thiếu bằng chứng không đồng nghĩa thiếu năng lực. Yêu cầu bắt buộc cần xác minh không tự động loại ứng viên.</p>
      <label className="check-row"><input type="checkbox" required checked={confirmed} onChange={e => onChange(value, e.target.checked)} />Tôi xác nhận rubric và trọng số phù hợp với JD hiện tại.</label></>}
  </fieldset>;
}
