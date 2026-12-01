import type { ReactNode } from "react";
import type { ScreeningCriterion } from "../types";
import { ChoiceSelect } from "./Choices";

export const matchLabels = {
  met: "Đáp ứng",
  partial: "Đáp ứng một phần",
  not_evidenced: "Chưa có bằng chứng",
  contradicted: "Có thông tin trái yêu cầu",
};

export function RubricEditor({
  value,
  confirmed,
  requirements,
  suggestions,
  onChange,
}: {
  value: ScreeningCriterion[];
  confirmed: boolean;
  requirements: string[];
  suggestions?: ReactNode;
  onChange: (value: ScreeningCriterion[], confirmed: boolean) => void;
}) {
  function update(index: number, patch: Partial<ScreeningCriterion>) {
    onChange(value.map((row, i) => (i === index ? { ...row, ...patch } : row)), false);
  }
  function add(text = "") {
    if (value.length >= 15) return;
    onChange(
      [
        ...value,
        {
          id: crypto.randomUUID(),
          text,
          category: "skills",
          importance: "required",
          full: "",
          partial: "",
        },
      ],
      false,
    );
  }
  const requiredCount = value.filter((row) => row.importance === "required").length;
  const preferredCount = value.length - requiredCount;
  return (
    <fieldset className="rubric-editor">
      <legend>Bộ tiêu chí sàng lọc HR (Bắt buộc / Ưu tiên)</legend>
      <p>
        Tách từng yêu cầu tuyển dụng thành tiêu chí <strong>Bắt buộc (Must-have)</strong> hoặc{" "}
        <strong>Ưu tiên (Nice-to-have)</strong>, không cần chia trọng số %. Nếu để trống, hệ thống tự
        trích tiêu chí từ các dòng Yêu cầu ứng viên và Kỹ năng trong JD.
      </p>
      {!value.length && (
        <p className="notice">
          Tin này sẽ tự động tạo bộ tiêu chí sàng lọc từ JD. Bạn có thể tự cấu hình chi tiết hơn bên dưới.
        </p>
      )}
      <div className="button-row">
        <button type="button" className="secondary" disabled={value.length >= 15} onClick={() => add()}>
          + Thêm tiêu chí sàng lọc
        </button>
        {!value.length && requirements.length > 0 && (
          <button
            type="button"
            className="text-button"
            onClick={() => {
              const rows = requirements.slice(0, 15);
              onChange(
                rows.map((text) => ({
                  id: crypto.randomUUID(),
                  text,
                  category: "general",
                  importance: "required",
                  full: `CV có bằng chứng cụ thể đáp ứng: ${text}`,
                  partial: `CV có đề cập liên quan đến '${text}' nhưng chưa rõ thời gian hoặc phạm vi.`,
                })),
                false,
              );
            }}
          >
            Tạo danh sách tiêu chí từ JD
          </button>
        )}
      </div>
      {suggestions}
      {value.map((row, index) => (
        <section className="rubric-row" key={row.id}>
          <div className="panel-heading">
            <strong>Tiêu chí {index + 1}</strong>
            <button
              type="button"
              className="danger-button"
              onClick={() => onChange(value.filter((_, i) => i !== index), false)}
            >
              Xóa tiêu chí {index + 1}
            </button>
          </div>
          <label>
            Nội dung tiêu chí {index + 1}
            <input
              required
              minLength={3}
              maxLength={1000}
              value={row.text}
              onChange={(e) => update(index, { text: e.target.value })}
            />
          </label>
          <div className="form-grid">
            <ChoiceSelect
              label={`Nhóm tiêu chí ${index + 1}`}
              value={row.category}
              onChange={(val) => update(index, { category: val as ScreeningCriterion["category"] })}
              options={[
                { value: "skills", label: "Kỹ năng", description: "Công nghệ, công cụ hoặc nghiệp vụ có bằng chứng áp dụng." },
                { value: "experience", label: "Kinh nghiệm", description: "Thời gian, vai trò và phạm vi công việc đã thực hiện." },
                { value: "projects", label: "Dự án", description: "Sản phẩm, phần việc cá nhân và kết quả đạt được." },
                { value: "general", label: "Yêu cầu chung", description: "Yêu cầu tổng hợp hoặc điều kiện công việc." },
              ]}
            />
            <ChoiceSelect
              label={`Mức độ ${index + 1}`}
              value={row.importance}
              onChange={(val) => update(index, { importance: val as ScreeningCriterion["importance"] })}
              options={[
                {
                  value: "required",
                  label: "Bắt buộc (Must-have)",
                  description: "Thiếu tiêu chí bắt buộc sẽ chuyển sang Cần làm rõ hoặc Chưa phù hợp.",
                },
                {
                  value: "preferred",
                  label: "Ưu tiên (Nice-to-have)",
                  description: "Điểm cộng bổ sung khi xem xét thứ tự ưu tiên phỏng vấn.",
                },
              ]}
            />
          </div>
          <label>
            Đáp ứng đầy đủ khi {index + 1}
            <textarea
              required
              minLength={10}
              maxLength={1000}
              rows={2}
              value={row.full}
              onChange={(e) => update(index, { full: e.target.value })}
              placeholder="Ví dụ: CV ghi rõ ít nhất 2 năm trực tiếp phát triển ứng dụng React."
            />
          </label>
          <label>
            Đáp ứng một phần khi {index + 1}
            <textarea
              required
              minLength={10}
              maxLength={1000}
              rows={2}
              value={row.partial}
              onChange={(e) => update(index, { partial: e.target.value })}
              placeholder="Ví dụ: Có công việc React cụ thể nhưng dưới 2 năm hoặc chưa rõ thời gian."
            />
          </label>
        </section>
      ))}
      {!!value.length && (
        <>
          <p className="muted">
            Tổng {value.length} tiêu chí: {requiredCount} Bắt buộc · {preferredCount} Ưu tiên.
            Đạt 100% tiêu chí bắt buộc → Đề xuất phỏng vấn; thiếu một phần → Cần làm rõ; thiếu trên 50% hoặc trái yêu cầu bắt buộc → Chưa phù hợp hiện tại.
          </p>
          <label className="check-row">
            <input
              type="checkbox"
              required
              checked={confirmed}
              onChange={(e) => onChange(value, e.target.checked)}
            />
            Tôi xác nhận bộ tiêu chí sàng lọc phù hợp với JD hiện tại.
          </label>
        </>
      )}
    </fieldset>
  );
}
