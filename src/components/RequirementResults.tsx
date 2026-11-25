import type { Analysis, ScreeningCriterion } from "../types";
import { matchLabels } from "./RubricEditor";

export function RequirementResults({ item }: { item: Analysis }) {
  const criteria = item.criteria?.length ? item.criteria : item.rubric;
  if (!criteria?.length || !item.result) return null;
  const byId = new Map(item.result.requirementMatches?.map((row) => [row.requirementId, row]) || []);
  const required = criteria.filter((row) => row.importance !== "preferred");
  const preferred = criteria.filter((row) => row.importance === "preferred");
  const verify = required.filter((row) => byId.get(row.id)?.status !== "met");

  function renderGroup(title: string, rows: ScreeningCriterion[]) {
    if (!rows.length) return null;
    const metCount = rows.filter((row) => byId.get(row.id)?.status === "met").length;
    return (
      <div className="criteria-group">
        <div className="criteria-group-header">
          <h4>{title}</h4>
          <span>{metCount}/{rows.length} đáp ứng</span>
        </div>
        {rows.map((row) => {
          const match = byId.get(row.id);
          return (
            <article className="requirement-result" key={row.id}>
              <div className="panel-heading">
                <strong>{row.text}</strong>
                <span className={`pill ${match?.status === "met" ? "completed" : match?.status === "contradicted" ? "failed" : "pending"}`}>
                  {match ? matchLabels[match.status] : "Chưa có kết quả"}
                </span>
              </div>
              {match && (
                <>
                  <p>{match.explanation}</p>
                  <strong>Trích dẫn nguyên văn trong CV</strong>
                  {match.evidence.length ? (
                    match.evidence.map((text, i) => <blockquote key={i}>{text}</blockquote>)
                  ) : (
                    <p className="muted">Chưa có bằng chứng để kết luận.</p>
                  )}
                  {!!match.missing.length && (
                    <>
                      <strong>Cần xác minh</strong>
                      <ul>
                        {match.missing.map((value, i) => (
                          <li key={i}>{value}</li>
                        ))}
                      </ul>
                    </>
                  )}
                </>
              )}
              <details>
                <summary>Quy tắc đối chiếu</summary>
                <p><strong>Đầy đủ:</strong> {row.full}</p>
                <p><strong>Một phần:</strong> {row.partial}</p>
              </details>
            </article>
          );
        })}
      </div>
    );
  }

  return (
    <section className="requirement-results">
      <span className="section-kicker">CHECKLIST TIÊU CHÍ JD</span>
      <h3>Đối chiếu bằng chứng từng yêu cầu</h3>
      <p className="score-formula">
        {item.criteriaSource === "recruiter_confirmed"
          ? "Sử dụng bộ tiêu chí HR đã xác nhận."
          : "Tự động tách từ yêu cầu và kỹ năng trong JD."}
      </p>
      {verify.length > 0 && (
        <p className="notice">
          Có {verify.length} tiêu chí bắt buộc cần xác minh. Hệ thống không tự động từ chối hồ sơ.
        </p>
      )}
      {renderGroup("Tiêu chí Bắt buộc (Must-have)", required)}
      {renderGroup("Tiêu chí Ưu tiên (Nice-to-have)", preferred)}
    </section>
  );
}
