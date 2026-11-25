import { useEffect, useState, type FormEvent } from "react";
import { api, json } from "../lib/api";
import { statuses } from "../lib/format";
import type { Analysis, ApplicationStatus, Weights, RubricRequirement } from "../types";
import { ErrorNotice, Loading } from "./Common";
import { ChoiceCards } from "./Choices";

type Insights = { total: number; statuses: Record<ApplicationStatus, number>; manualOnly: number;
  completed: number; reviewed: number; scoredReviews: number; meanAbsoluteError: number | null; disagreements: number };

export function RecruitmentInsights({ jobId, version }: { jobId: string; version: number }) {
  const [data, setData] = useState<Insights | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    const load = () => {
      if (document.visibilityState === "hidden") return;
      void api<Insights>(`/jobs/${jobId}/insights`, { signal: controller.signal })
        .then(value => { setData(value); setError(""); })
        .catch(reason => { if (reason.name !== "AbortError") setError(reason.message); });
    };
    load();
    const timer = setInterval(load, 15000);
    return () => { controller.abort(); clearInterval(timer); };
  }, [jobId, version]);
  if (error) return <ErrorNotice message={error} />;
  if (!data) return null;
  return <section className="recruitment-overview" aria-label="Tổng quan vị trí tuyển dụng">
    <div className="overview-header"><div><span className="section-kicker">TỔNG QUAN VỊ TRÍ</span><h2>Hành trình của từng hồ sơ</h2></div><span className="live-label">Dữ liệu từ hệ thống</span></div>
    <div className="overview-numbers">
      <div><span>Hồ sơ tiếp nhận</span><strong>{data.total.toLocaleString("vi-VN")}</strong><small>{data.manualOnly} hồ sơ chỉ xem thủ công</small></div>
      <div><span>Đã phân tích AI</span><strong>{data.completed}</strong><small>Theo yêu cầu hiện tại</small></div>
      <div><span>Con người đã đối chiếu</span><strong>{data.reviewed}<em> / {data.completed}</em></strong><small>{data.disagreements} phản hồi không đồng ý</small></div>
      <div><span>Độ lệch điểm trung bình</span><strong>{data.meanAbsoluteError ?? "—"}<em> / 100</em></strong><small>{data.scoredReviews ? `Từ ${data.scoredReviews} đối chiếu có điểm` : "Cần phản hồi có điểm để tính"}</small></div>
    </div>
    <div className="pipeline" aria-label="Trạng thái hồ sơ">
      {Object.entries(data.statuses).map(([key, value]) => <div key={key}><span>{statuses[key as ApplicationStatus]}</span><strong>{value}</strong><progress max={Math.max(1, data.total)} value={value} aria-label={statuses[key as ApplicationStatus]} /></div>)}
    </div>
    <p className="insight-footnote">Phản hồi vận hành giúp phát hiện sai lệch; chưa thay thế đánh giá độc lập trên tập CV được gán nhãn.</p>
  </section>;
}

type Review = { verdict: "agree" | "disagree" | "uncertain"; humanScore: number | null; note: string; updatedAt: string };
type Verification = { cvText: string; snapshot: { title: string; requirements: string[]; weights: Weights; rubric?: RubricRequirement[] }; review: Review | null };

export function AIVerification({ item, onSaved }: { item: Analysis; onSaved: () => void }) {
  const [data, setData] = useState<Verification | null>(null);
  const [verdict, setVerdict] = useState<Review["verdict"]>("uncertain");
  const [score, setScore] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    void api<Verification>(`/analyses/${item.id}/verification`, { signal: controller.signal }).then(value => {
      setData(value);
      if (value.review) { setVerdict(value.review.verdict); setScore(value.review.humanScore === null ? "" : String(value.review.humanScore)); setNote(value.review.note); }
    }).catch(reason => { if (reason.name !== "AbortError") setError(reason.message); });
    return () => controller.abort();
  }, [item.id]);
  async function save(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try {
      await api(`/analyses/${item.id}/review`, json("PUT", { verdict, humanScore: score === "" ? null : Number(score), note }));
      setMessage("Đã lưu đối chiếu. Điểm AI được giữ nguyên."); onSaved();
    } catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }
  return <section className="verification-panel">
    <div className="review-section-heading"><span className="review-emblem" aria-hidden="true">✓</span><div><span className="section-kicker">GÓC NHÌN CỦA NGƯỜI ĐÁNH GIÁ</span>
    <h3>Đối chiếu trước khi quyết định</h3></div></div>
    <ErrorNotice message={error} />
    {!data && !error && <Loading />}
    {data && <>
      <p className="review-intro">Bạn đang kiểm tra <strong>đánh giá của AI</strong>: bằng chứng có đúng nghĩa, mức đáp ứng có hợp lý và điểm có phản ánh JD hay chưa. Trạng thái tuyển dụng được cập nhật riêng ở danh sách hồ sơ.</p>
      <div className="review-step-heading"><span>01</span><div><h4>Kiểm tra nguồn và bằng chứng</h4><p>Đọc CV cùng yêu cầu đã dùng để chấm trước khi ghi nhận xét.</p></div></div>
      <details className="source-disclosure"><summary>Xem CV và yêu cầu dùng để đánh giá</summary>
        <h4>{data.snapshot.title}</h4>
        <ul>{data.snapshot.requirements.map((value, i) => <li key={i}>{value}</li>)}</ul>
        {data.snapshot.rubric?.length ? <p className="score-formula">Điểm tổng dùng trọng số từng yêu cầu rubric đã lưu: đáp ứng = 100, một phần = 50, chưa có bằng chứng hoặc trái yêu cầu = 0. Không nhân thêm trọng số ba nhóm.</p> : <p className="score-formula">Điểm tổng = kỹ năng × {data.snapshot.weights.skills}% + kinh nghiệm × {data.snapshot.weights.experience}% + dự án × {data.snapshot.weights.projects}%.</p>}
        <h4>Văn bản CV đã trích xuất</h4>
        <p className="muted">Email và số điện thoại được che. Đối chiếu thêm file gốc nếu OCR nhận dạng chưa đúng.</p>
        <pre className="cv-source">{data.cvText}</pre>
      </details>
      {item.status === "completed" && <form className="stack-form human-review-form" onSubmit={save}>
        <div className="review-step-heading"><span>02</span><div><h4>Chọn nhận định phù hợp</h4><p>Nhận định phản ánh mức đồng ý của bạn với AI, không phải kết luận nhận hay loại ứng viên.</p></div></div>
        <ChoiceCards label="Nhận định của người kiểm tra" value={verdict} disabled={busy} onChange={value => { setVerdict(value as Review["verdict"]); setMessage(""); }} options={[
          { value: "agree", label: "Đồng ý với đánh giá", description: "Bằng chứng và mức đáp ứng hợp lý. Bạn có thể cho điểm khác AI nhưng vẫn đồng ý về nhận xét chính." },
          { value: "disagree", label: "Không đồng ý với đánh giá", description: "AI hiểu sai bằng chứng, bỏ sót nội dung hoặc đánh giá chưa phù hợp. Ghi rõ yêu cầu cần điều chỉnh." },
          { value: "uncertain", label: "Cần xác minh thêm", description: "CV hoặc bằng chứng chưa đủ để kết luận. Ghi thông tin cần hỏi thêm; có thể lưu mà chưa chấm điểm." },
        ]} />
        <div className="review-step-heading"><span>03</span><div><h4>{verdict === "uncertain" ? "Ghi điều cần xác minh" : "Ghi điểm và cơ sở đối chiếu"}</h4><p>{verdict === "uncertain" ? "Không cần đoán điểm khi chưa đủ thông tin." : "Dùng cùng rubric và trọng số với JD để đưa ra điểm của bạn."}</p></div></div>
        <div className="review-score-row"><label>Điểm đối chiếu của bạn (0–100)<input aria-label="Điểm đối chiếu của bạn (0–100)" type="number" required={verdict !== "uncertain"} disabled={busy} min="0" max="100" step="0.01" value={score} placeholder={verdict === "uncertain" ? "Chưa có điểm" : "Nhập điểm của bạn"} onChange={event => { setScore(event.target.value); setMessage(""); }} /><small>{verdict === "uncertain" ? "Không bắt buộc khi cần xác minh thêm" : "Bắt buộc khi đã có nhận định"}</small></label>
          <div className="review-score-context"><span>Điểm AI để tham chiếu</span><strong>{item.score ?? "—"}<small>/100</small></strong><p>{score !== "" && Number.isFinite(Number(score)) && Number(score) >= 0 && Number(score) <= 100 && item.score !== null ? `Chênh lệch hiện tại: ${Math.abs(Number(score) - item.score).toLocaleString("vi-VN", {maximumFractionDigits: 2})} điểm` : "Điểm AI được giữ nguyên khi lưu đối chiếu."}</p></div>
        </div>
        <label>Cơ sở đối chiếu<textarea aria-label="Cơ sở đối chiếu" required disabled={busy} minLength={10} maxLength={2000} rows={4} value={note} onChange={event => { setNote(event.target.value); setMessage(""); }} placeholder={verdict === "uncertain" ? "Ví dụ: CV chưa ghi thời gian làm React. Cần hỏi ứng viên về số năm và phần việc đã thực hiện." : verdict === "disagree" ? "Ví dụ: AI nhận định đủ 2 năm React nhưng CV chỉ ghi 1 năm. Cần điều chỉnh mức đáp ứng yêu cầu kinh nghiệm." : "Ví dụ: CV mô tả rõ dự án và vai trò React. Các trích dẫn hỗ trợ mức đáp ứng của AI."} /><small>{note.length}/2.000 ký tự · Nêu yêu cầu, bằng chứng và lý do; tối thiểu 10 ký tự.</small></label>
        <div className="review-save-row"><p>Lưu cập nhật lần đối chiếu gần nhất. Phản hồi không tự huấn luyện model hoặc đổi trạng thái tuyển dụng.</p><button className="primary" disabled={busy}>{busy ? "Đang lưu…" : "Lưu đối chiếu"}<span aria-hidden="true"> ↗</span></button></div>
        {message && <p className="success-note" role="status">{message}</p>}
      </form>}
    </>}
  </section>;
}
