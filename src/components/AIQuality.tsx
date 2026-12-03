import { useEffect, useState, type FormEvent } from "react";
import { api, json } from "../lib/api";
import { dateLabel, recommendationDescriptions, recommendationLabels, statuses } from "../lib/format";
import type { Analysis, ApplicationStatus, ScreeningCriterion, ScreeningRecommendation } from "../types";
import { ErrorNotice, Loading } from "./Common";
import { ChoiceCards } from "./Choices";
import type { RecruiterCache } from "../lib/recruiterCache";

type Insights = {
  total: number;
  statuses: Record<ApplicationStatus, number>;
  manualOnly: number;
  completed: number;
  recommendations: Record<ScreeningRecommendation, number>;
  reviewed: number;
  agreed: number;
  disagreements: number;
  uncertain: number;
  agreementRate: number | null;
};

export function RecruitmentInsights({ jobId, revision, version, cache, onAccessDenied }: { jobId: string; revision: number; version: number; cache: RecruiterCache; onAccessDenied: (message: string) => void }) {
  const cacheKey = `${jobId}:${revision}:insights`;
  const [data, setData] = useState<Insights | null>(() => cache.get<Insights>(cacheKey));
  const [refreshing, setRefreshing] = useState(() => !!cache.get<Insights>(cacheKey));
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    const load = () => {
      if (document.visibilityState === "hidden") return;
      const generation = cache.currentGeneration();
      void api<Insights>(`/jobs/${jobId}/insights`, { signal: controller.signal })
        .then((value) => {
          if (controller.signal.aborted || generation !== cache.currentGeneration()) return;
          cache.set(cacheKey, value, generation);
          setData(value);
          setError("");
          setRefreshing(false);
        })
        .catch((reason) => {
          if (reason.name !== "AbortError") { if (reason.status === 401 || reason.status === 403) { cache.clear(); onAccessDenied(reason.message); } setError(reason.message); setRefreshing(false); }
        });
    };
    load();
    const timer = setInterval(load, 15000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [jobId, version, cache, cacheKey, onAccessDenied]);
  if (!data) return (
    <section className="recruitment-overview" aria-label="Tổng quan vị trí tuyển dụng" aria-busy={!error}>
      <div className="overview-header"><div><span className="section-kicker">TỔNG QUAN VỊ TRÍ</span><h2>Hành trình của từng hồ sơ</h2></div><span className="live-label">Dữ liệu từ hệ thống</span></div>
      {error ? <div className="overview-error"><ErrorNotice message={error} /></div> : <>
        <span className="sr-only" role="status">Đang tải tổng quan vị trí…</span>
        <div className="overview-numbers" aria-hidden="true">
          {[["Hồ sơ tiếp nhận", "0 hồ sơ chỉ xem thủ công"], ["Đã sàng lọc AI", "0 đề xuất phỏng vấn"], ["HR đã đối chiếu", "0 phản hồi không đồng ý"], ["Tỷ lệ đồng thuận AI–HR", "Cần phản hồi đồng ý/không đồng ý"]].map(([label, detail]) => <div key={label}><span>{label}</span><strong><span className="loading-bar loading-bar-number">0</span></strong><small><span className="loading-bar">{detail}</span></small></div>)}
        </div>
        <div className="pipeline" aria-hidden="true">{Object.values(statuses).map(label => <div key={label}><span>{label}</span><strong><span className="loading-bar">0</span></strong><progress max={1} value={0} /></div>)}</div>
        <p className="insight-footnote">Phản hồi vận hành giúp phát hiện sai lệch; chưa thay thế đánh giá độc lập trên tập CV được gán nhãn.</p>
      </>}
    </section>
  );
  const decided = data.agreed + data.disagreements;
  return (
    <section className="recruitment-overview" aria-label="Tổng quan vị trí tuyển dụng">
      <div className="overview-header">
        <div>
          <span className="section-kicker">TỔNG QUAN VỊ TRÍ</span>
          <h2>Hành trình của từng hồ sơ</h2>
        </div>
        <span className="live-label">{refreshing ? "Đang cập nhật dữ liệu…" : "Dữ liệu từ hệ thống"}</span>
      </div>
      {error && <div className="overview-error"><ErrorNotice message={error} /></div>}
      <div className="overview-numbers">
        <div>
          <span>Hồ sơ tiếp nhận</span>
          <strong>{data.total.toLocaleString("vi-VN")}</strong>
          <small>{data.manualOnly} hồ sơ chỉ xem thủ công</small>
        </div>
        <div>
          <span>Đã sàng lọc AI</span>
          <strong>{data.completed}</strong>
          <small>{data.recommendations.interview} đề xuất phỏng vấn</small>
        </div>
        <div>
          <span>HR đã đối chiếu</span>
          <strong>
            {data.reviewed}
            <em> / {data.completed}</em>
          </strong>
          <small>{data.disagreements} phản hồi không đồng ý</small>
        </div>
        <div>
          <span>Tỷ lệ đồng thuận AI–HR</span>
          <strong>{data.agreementRate !== null ? `${data.agreementRate}%` : "—"}</strong>
          <small>{decided ? `Từ ${decided} đối chiếu đã kết luận` : "Cần phản hồi đồng ý/không đồng ý"}</small>
        </div>
      </div>
      <div className="pipeline" aria-label="Trạng thái hồ sơ">
        {Object.entries(data.statuses).map(([key, value]) => (
          <div key={key}>
            <span>{statuses[key as ApplicationStatus]}</span>
            <strong>{value}</strong>
            <progress max={Math.max(1, data.total)} value={value} aria-label={statuses[key as ApplicationStatus]} />
          </div>
        ))}
      </div>
      <p className="insight-footnote">
        Phản hồi vận hành giúp phát hiện sai lệch; chưa thay thế đánh giá độc lập trên tập CV được gán nhãn.
      </p>
    </section>
  );
}

type Review = {
  verdict: "agree" | "disagree" | "uncertain";
  humanRecommendation: ScreeningRecommendation | null;
  note: string;
  updatedAt: string;
};
type Verification = {
  cvText: string;
  snapshot: { title: string; requirements: string[]; criteria?: ScreeningCriterion[]; rubric?: ScreeningCriterion[] };
  review: Review | null;
};

export function AIVerification({ item, onSaved }: { item: Analysis; onSaved: () => void }) {
  const [data, setData] = useState<Verification | null>(null);
  const [verdict, setVerdict] = useState<Review["verdict"]>("uncertain");
  const [humanRec, setHumanRec] = useState<ScreeningRecommendation | "">("");
  const [note, setNote] = useState("");
  const [savedAt, setSavedAt] = useState<string | null>(null);
  const [loadError, setLoadError] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    void api<Verification>(`/analyses/${item.id}/verification`, { signal: controller.signal })
      .then((value) => {
        setData(value);
        if (value.review) {
          setVerdict(value.review.verdict);
          setHumanRec(value.review.humanRecommendation || "");
          setNote(value.review.note);
          setSavedAt(value.review.updatedAt);
        } else {
          setSavedAt(null);
        }
      })
      .catch((reason) => {
        if (reason.name !== "AbortError") setLoadError(reason.message);
      });
    return () => controller.abort();
  }, [item.id]);
  function changeVerdict(next: Review["verdict"]) {
    setVerdict(next);
    setMessage("");
    setSubmitError("");
    if (next === "uncertain") {
      setHumanRec("");
    } else if (next === "agree" && !humanRec && item.recommendation) {
      setHumanRec(item.recommendation);
    }
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    setSubmitError("");
    setMessage("");
    if (verdict !== "uncertain" && !humanRec) {
      setSubmitError("Vui lòng chọn kết luận sàng lọc của bạn.");
      return;
    }
    if (note.trim().length < 10) {
      setSubmitError("Cơ sở đối chiếu cần có ít nhất 10 ký tự (không tính khoảng trắng thừa).");
      return;
    }
    setBusy(true);
    try {
      const saved = await api<Review>(
        `/analyses/${item.id}/review`,
        json("PUT", { verdict, humanRecommendation: humanRec === "" ? null : humanRec, note: note.trim() }),
      );
      setSavedAt(saved.updatedAt);
      setMessage("Đã lưu đối chiếu. Đề xuất của AI được giữ nguyên.");
      onSaved();
    } catch (reason) {
      setSubmitError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="verification-panel">
      <div className="review-section-heading">
        <span className="review-emblem" aria-hidden="true">✓</span>
        <div>
          <span className="section-kicker">GÓC NHÌN CỦA NGƯỜI ĐÁNH GIÁ</span>
          <h3>Đối chiếu trước khi quyết định</h3>
        </div>
      </div>
      <ErrorNotice message={loadError} />
      {!data && !loadError && <Loading />}
      {data && (
        <>
          <p className="review-intro">
            Bạn đang kiểm tra <strong>phiếu sàng lọc của AI</strong>: bằng chứng có đúng nghĩa, mức đáp ứng từng tiêu chí
            có hợp lý và đề xuất sàng lọc có phù hợp hay chưa. Trạng thái tuyển dụng được cập nhật riêng ở danh sách hồ sơ.
          </p>
          {savedAt && (
            <p className="review-saved-meta">
              Đã lưu đối chiếu gần nhất lúc {dateLabel(savedAt)}
            </p>
          )}
          <div className="review-step-heading">
            <span>01</span>
            <div>
              <h4>Kiểm tra nguồn và bằng chứng</h4>
              <p>Đọc CV cùng bộ tiêu chí đã dùng để sàng lọc trước khi ghi nhận xét.</p>
            </div>
          </div>
          <details className="source-disclosure">
            <summary>Xem CV và yêu cầu dùng để đánh giá</summary>
            <h4>{data.snapshot.title}</h4>
            <ul>
              {data.snapshot.requirements.map((value, i) => (
                <li key={i}>{value}</li>
              ))}
            </ul>
            <h4>Văn bản CV đã trích xuất</h4>
            <p className="muted">Email và số điện thoại được che. Đối chiếu thêm file gốc nếu OCR nhận dạng chưa đúng.</p>
            <pre className="cv-source">{data.cvText}</pre>
          </details>
          {item.status === "completed" && (
            <form className="stack-form human-review-form" onSubmit={save}>
              <div className="review-step-heading">
                <span>02</span>
                <div>
                  <h4>Chọn nhận định phù hợp</h4>
                  <p>Nhận định phản ánh mức đồng ý của bạn với AI, không tự động đổi trạng thái ứng tuyển.</p>
                </div>
              </div>
              <ChoiceCards
                label="Nhận định của người kiểm tra"
                value={verdict}
                disabled={busy}
                onChange={(value) => changeVerdict(value as Review["verdict"])}
                options={[
                  {
                    value: "agree",
                    label: "Đồng ý với đánh giá",
                    description: "Bằng chứng, mức đáp ứng và đề xuất sàng lọc hợp lý.",
                  },
                  {
                    value: "disagree",
                    label: "Không đồng ý với đánh giá",
                    description: "AI hiểu sai bằng chứng, bỏ sót nội dung hoặc phân loại chưa đúng.",
                  },
                  {
                    value: "uncertain",
                    label: "Cần xác minh thêm",
                    description: "CV chưa đủ thông tin để kết luận. Có thể lưu mà chưa chốt nhóm sàng lọc.",
                  },
                ]}
              />
              <div className="review-step-heading">
                <span>03</span>
                <div>
                  <h4>{verdict === "uncertain" ? "Ghi điều cần xác minh" : "Chọn kết luận sàng lọc của HR"}</h4>
                  <p>
                    {verdict === "uncertain"
                      ? "Không cần chốt kết luận khi chưa đủ thông tin."
                      : "Chọn đề xuất theo đánh giá độc lập của bạn khi đọc CV gốc."}
                  </p>
                </div>
              </div>
              <div className="review-score-context">
                <div className="review-context-top">
                  <span>Đề xuất của hệ thống</span>
                  {item.recommendation ? (
                    <span className={`pill ${item.recommendation}`}>{recommendationLabels[item.recommendation]}</span>
                  ) : (
                    <strong>—</strong>
                  )}
                </div>
                <p>Đề xuất của AI được giữ nguyên khi lưu đối chiếu.</p>
              </div>
              <ChoiceCards
                label="Kết luận sàng lọc của bạn"
                value={humanRec}
                disabled={busy}
                onChange={(value) => {
                  setHumanRec(value as ScreeningRecommendation);
                  setMessage("");
                  setSubmitError("");
                }}
                options={(["interview", "clarify", "hold"] as const).map((key) => ({
                  value: key,
                  label: recommendationLabels[key],
                  description: recommendationDescriptions[key],
                }))}
              />
              {verdict === "uncertain" && humanRec !== "" && (
                <div>
                  <button
                    type="button"
                    className="text-button"
                    disabled={busy}
                    onClick={() => {
                      setHumanRec("");
                      setMessage("");
                      setSubmitError("");
                    }}
                  >
                    Bỏ chọn kết luận
                  </button>
                </div>
              )}
              <label>
                Cơ sở đối chiếu
                <textarea
                  aria-label="Cơ sở đối chiếu"
                  required
                  disabled={busy}
                  minLength={10}
                  maxLength={2000}
                  rows={4}
                  value={note}
                  onChange={(event) => {
                    setNote(event.target.value);
                    setMessage("");
                    setSubmitError("");
                  }}
                  placeholder={
                    verdict === "uncertain"
                      ? "Ví dụ: CV chưa ghi thời gian làm React. Cần hỏi ứng viên về số năm và phần việc đã thực hiện."
                      : verdict === "disagree"
                        ? "Ví dụ: AI nhận định đủ 2 năm React nhưng CV chỉ ghi 1 năm. Cần chuyển sang Cần làm rõ."
                        : "Ví dụ: CV mô tả rõ dự án và vai trò React. Các trích dẫn hỗ trợ đề xuất phỏng vấn."
                  }
                />
                <small>{note.length}/2.000 ký tự · Nêu tiêu chí, bằng chứng và lý do; tối thiểu 10 ký tự.</small>
              </label>
              <ErrorNotice message={submitError} />
              <div className="review-save-row">
                <p>Lưu cập nhật lần đối chiếu gần nhất. Phản hồi không tự huấn luyện model hoặc đổi trạng thái tuyển dụng.</p>
                <button className="primary" disabled={busy}>
                  {busy ? "Đang lưu…" : "Lưu đối chiếu"}
                  <span aria-hidden="true"> ↗</span>
                </button>
              </div>
              {message && (
                <p className="success-note" role="status">
                  {message}
                </p>
              )}
            </form>
          )}
        </>
      )}
    </section>
  );
}
