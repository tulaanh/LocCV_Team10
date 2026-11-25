import type { Analysis } from "../types";
import { matchLabels } from "./RubricEditor";

export function RequirementResults({ item }: { item: Analysis }) {
  if (!item.rubric?.length || !item.result) return null;
  const byId = new Map(item.result.requirementMatches?.map(row => [row.requirementId, row]) || []);
  const verify = item.rubric.filter(row => row.importance === "required" && byId.get(row.id)?.status !== "met");
  return <section className="requirement-results"><span className="section-kicker">ĐỐI CHIẾU TỪNG YÊU CẦU JD</span><h3>Bằng chứng quyết định mức đáp ứng</h3>
    <p className="score-formula">Điểm tổng là tổng điểm trạng thái × trọng số: đáp ứng 100, một phần 50, còn lại 0. Điểm ba nhóm bên trên được tổng hợp từ rubric, không nhân thêm trọng số ba nhóm.</p>
    {verify.length > 0 && <p className="notice">Có {verify.length} yêu cầu bắt buộc cần xác minh. Hệ thống không tự động từ chối hồ sơ.</p>}
    {item.rubric.map(row => {
      const match = byId.get(row.id);
      return <article className="requirement-result" key={row.id}><div className="panel-heading"><strong>{row.text}</strong><span className={`pill ${match?.status === "met" ? "completed" : "pending"}`}>{match ? matchLabels[match.status] : "Chưa có kết quả"}</span></div>
        <p className="muted">{row.importance === "required" ? "Bắt buộc" : "Ưu tiên"} · Trọng số {row.weight}%</p>
        {match && <><p>{match.explanation}</p><strong>Trích dẫn CV</strong>{match.evidence.length ? match.evidence.map((text, i) => <blockquote key={i}>{text}</blockquote>) : <p>Chưa có bằng chứng để kết luận.</p>}
          {!!match.missing.length && <><strong>Cần xác minh</strong><ul>{match.missing.map((value, i) => <li key={i}>{value}</li>)}</ul></>}
        </>}
        <details><summary>Quy tắc đã xác nhận</summary><p><strong>Đầy đủ:</strong> {row.full}</p><p><strong>Một phần:</strong> {row.partial}</p></details>
      </article>;
    })}
  </section>;
}
