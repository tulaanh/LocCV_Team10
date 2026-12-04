import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { RecommendationFeed } from "../types";
import { ErrorNotice, JobCard, Loading } from "./Common";

export function JobRecommendations() {
  const [feed, setFeed] = useState<RecommendationFeed | null>(null);
  const [undo, setUndo] = useState<{ id: string; title: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api<RecommendationFeed>("/me/job-recommendations", { signal: controller.signal })
      .then(value => { if (!controller.signal.aborted) setFeed(value); })
      .catch(reason => { if (!controller.signal.aborted) setError(reason.message); });
    return () => controller.abort();
  }, [attempt]);

  async function dismiss(id: string, title: string, method: "PUT" | "DELETE") {
    setError("");
    setBusy(true);
    try {
      await api(`/me/job-recommendations/${encodeURIComponent(id)}/dismissal`, { method });
      setUndo(method === "PUT" ? { id, title } : null);
      if (method === "PUT") {
        setFeed(current => current && ({ ...current, items: current.items.filter(item => item.job.id !== id) }));
      }
      setAttempt(value => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <section className="recommendation-feed" aria-labelledby="recommendation-heading">
    <div className="section-heading">
      <h2 id="recommendation-heading">Việc làm dành cho bạn</h2>
      <a className="secondary" href="#/profile/career">{feed?.personalized ? "Cập nhật hồ sơ" : "Bổ sung hồ sơ"}</a>
    </div>
    <ErrorNotice message={error} />
    {error && <button className="secondary" onClick={() => { setError(""); setAttempt(value => value + 1); }}>Thử tải lại gợi ý</button>}
    {undo && <div className="notice recommendation-undo">
      <span role="status">Đã ẩn “{undo.title}”.</span>
      <button className="text-button" disabled={busy} onClick={() => void dismiss(undo.id, undo.title, "DELETE")}>Hoàn tác</button>
    </div>}
    {!feed && !error && <Loading />}
    {feed && !feed.personalized && <p className="muted">Thêm kỹ năng và sở thích để nhận gợi ý cá nhân hóa. Dưới đây là các tin mới còn nhận hồ sơ.</p>}
    {feed && (feed.items.length ? <div className="job-grid recommendation-grid">
      {feed.items.map(item => <article className="discovery-card" key={item.job.id}>
        <JobCard job={item.job} fromRecommendations />
        <div className="recommendation-notes">
          {item.exploration && <strong className="pill">Khám phá thêm</strong>}
          <p>{item.reason}</p>
          {item.skillCoverage !== null && <p><strong>{item.skillCoverage}%</strong> độ phủ kỹ năng</p>}
          {!!item.unconfirmedSkills.length && <details>
            <summary>Kỹ năng chưa thấy trong hồ sơ</summary>
            <p>{item.unconfirmedSkills.join(", ")}. Nếu đã có kinh nghiệm, bạn có thể bổ sung minh chứng vào hồ sơ.</p>
          </details>}
          <button className="text-button" disabled={busy} aria-label={`Ẩn gợi ý ${item.job.title}`}
            onClick={() => void dismiss(item.job.id, item.job.title, "PUT")}>Ẩn gợi ý</button>
        </div>
      </article>)}
    </div> : <div className="empty"><h3>Chưa có gợi ý mới</h3><a className="secondary" href="#/">Khám phá việc làm</a></div>)}
  </section>;
}
