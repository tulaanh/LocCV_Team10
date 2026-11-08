import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "./auth";
import { api, json } from "./lib/api";
import { validateCV } from "./lib/format";
import { ErrorNotice, JobCard, Loading, Modal } from "./components/Common";
import type { Application, CV, Job, Page } from "./types";

export function JobDetail({ id }: { id: string }) {
  const { user } = useAuth();
  const [job, setJob] = useState<Job | null>(null),
    [related, setRelated] = useState<Job[]>([]);
  const [error, setError] = useState(""),
    [saved, setSaved] = useState(false),
    [saving, setSaving] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setJob(null);
    setError("");
    api<Job>(`/jobs/${encodeURIComponent(id)}`, { signal: controller.signal })
      .then(async (data) => {
        setJob(data);
        const result = await api<Page<Job>>(
          `/jobs?category=${encodeURIComponent(data.category)}&pageSize=4`,
          { signal: controller.signal },
        );
        setRelated(result.items.filter((item) => item.id !== id).slice(0, 3));
      })
      .catch((reason) => {
        if (reason.name !== "AbortError") setError(reason.message);
      });
    return () => controller.abort();
  }, [id]);
  useEffect(() => {
    setSaved(false);
    if (user?.role !== "candidate") return;
    const controller = new AbortController();
    api<{ saved: boolean }>(`/me/saved-jobs/${id}`, {
      signal: controller.signal,
    })
      .then((result) => setSaved(result.saved))
      .catch((reason) => {
        if (reason.name !== "AbortError") setError(reason.message);
      });
    return () => controller.abort();
  }, [id, user?.id]);
  async function toggleSave() {
    setSaving(true);
    setError("");
    try {
      await api(`/me/saved-jobs/${id}`, { method: saved ? "DELETE" : "PUT" });
      setSaved(!saved);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <main className="detail-page">
      <div className="detail-wrap">
        <div className="breadcrumbs">
          <a href="#/">Việc làm</a> / Chi tiết tuyển dụng
        </div>
        <ErrorNotice message={error} />
        {!job && !error && <Loading />}
        {job && (
          <div className="detail-layout">
            <div className="detail-main">
              <section className="detail-card detail-heading">
                <span className="detail-label">
                  {job.isOpen ? "ĐANG TUYỂN DỤNG" : "ĐÃ ĐÓNG TUYỂN DỤNG"}
                </span>
                <h1>{job.title}</h1>
                <p className="detail-salary">{job.salary}</p>
                <div className="detail-facts">
                  <div>
                    <span>Địa điểm</span>
                    <strong>{job.location}</strong>
                  </div>
                  <div>
                    <span>Kinh nghiệm</span>
                    <strong>{job.experience || "Theo yêu cầu vị trí"}</strong>
                  </div>
                  <div>
                    <span>Thời gian</span>
                    <strong>{job.workingHours}</strong>
                  </div>
                </div>
                <div className="detail-actions">
                  {user?.role === "candidate" ? (
                    <>
                      <button
                        className="primary"
                        disabled={!job.isOpen}
                        onClick={() => setOpen(true)}
                      >
                        Ứng tuyển ngay
                      </button>
                      <button
                        className="save-job"
                        disabled={saving}
                        aria-pressed={saved}
                        onClick={() => void toggleSave()}
                      >
                        {saved ? "♥ Đã lưu tin" : "♡ Lưu tin"}
                      </button>
                    </>
                  ) : !user ? (
                    <a className="primary" href="#/login">
                      Đăng nhập để ứng tuyển
                    </a>
                  ) : (
                    <a className="primary" href="#/recruiter">
                      Quản lý tuyển dụng
                    </a>
                  )}
                </div>
              </section>
              <section className="detail-card detail-content">
                <h2>Chi tiết việc làm</h2>
                <DetailList title="Mô tả công việc" items={job.description} />
                <DetailList title="Yêu cầu ứng viên" items={job.requirements} />
                <DetailList title="Kỹ năng" items={job.skills} />
                <DetailList title="Quyền lợi" items={job.benefits} />
              </section>
            </div>
            <aside className="detail-sidebar">
              <section className="detail-card">
                <div className="company-heading">
                  <div className="company-mark">{job.mark}</div>
                  <h2>{job.company}</h2>
                </div>
                <p>{job.companyInfo}</p>
                <p>{job.location}</p>
              </section>
              <section className="detail-card">
                <h2>Việc làm liên quan</h2>
                <div className="related-list">
                  {related.map((item) => (
                    <JobCard key={item.id} job={item} />
                  ))}
                </div>
              </section>
            </aside>
          </div>
        )}
      </div>
      {open && job && (
        <Modal
          title={`Ứng tuyển — ${job.title}`}
          onClose={() => setOpen(false)}
        >
          <ApplyForm job={job} />
        </Modal>
      )}
    </main>
  );
}

function DetailList({ title, items }: { title: string; items: string[] }) {
  return items.length ? (
    <section>
      <h3>{title}</h3>
      <ul>
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ul>
    </section>
  ) : null;
}

function ApplyForm({ job }: { job: Job }) {
  const {aiService} = useAuth();
  const [file, setFile] = useState<File | null>(null),
    [cv, setCV] = useState<CV | null>(null);
  const [cvMethod, setCVMethod] = useState<"file" | "text">("file"),
    [cvText, setCVText] = useState("");
  const [cover, setCover] = useState(""),
    [agreed, setAgreed] = useState(false),
    [ai, setAI] = useState(false);
  const [busy, setBusy] = useState(false),
    [success, setSuccess] = useState(false),
    [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (!cv) {
      if (cvMethod === "file") {
        if (!file) {
          setError("Vui lòng chọn CV.");
          return;
        }
        const invalid = validateCV(file);
        if (invalid) {
          setError(invalid);
          return;
        }
      } else if (Array.from(cvText.replace(/\0/g, "").trim()).length < 30) {
        setError("Nội dung CV phải có từ 30 đến 30.000 ký tự.");
        return;
      }
    }
    if (!agreed) {
      setError("Cần đồng ý gửi hồ sơ cho nhà tuyển dụng.");
      return;
    }
    setBusy(true);
    try {
      let uploaded = cv;
      if (!uploaded) {
        if (cvMethod === "text") {
          uploaded = await api<CV>("/cvs/text", json("POST", { text: cvText }));
        } else {
          const form = new FormData();
          form.append("file", file!);
          uploaded = await api<CV>("/cvs", { method: "POST", body: form });
        }
        setCV(uploaded);
      }
      await api<Application>(
        `/jobs/${job.id}/applications`,
        json("POST", { cvId: uploaded.id, cover, agreed, aiConsent: ai }),
      );
      setSuccess(true);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (success)
    return (
      <div className="apply-success" role="status">
        <div className="success-mark">✓</div>
        <h3>Đã gửi hồ sơ ứng tuyển</h3>
        <p>
          {ai
            ? `Hồ sơ đang chờ ${aiService} phân tích.`
            : "Hồ sơ sẽ được nhà tuyển dụng xem xét thủ công."}
        </p>
        <a className="primary" href="#/history">
          Theo dõi hồ sơ
        </a>
      </div>
    );
  return (
    <form className="stack-form" onSubmit={submit}>
      <fieldset disabled={busy || !!cv}>
        <legend>Phương thức nhập CV</legend>
        <label className="check-row">
          <input type="radio" name="cvMethod" checked={cvMethod === "file"} onChange={() => { setCVMethod("file"); setError(""); }} />
          Tải file CV
        </label>
        <label className="check-row">
          <input type="radio" name="cvMethod" checked={cvMethod === "text"} onChange={() => { setCVMethod("text"); setError(""); }} />
          Nhập nội dung CV
        </label>
      </fieldset>
      {cvMethod === "file" ? (
        <>
          <p className="muted">PDF có văn bản hoặc DOCX · tối đa 5 MB, 50 trang PDF và 30.000 ký tự. Chưa hỗ trợ DOC hoặc PDF scan.</p>
          <label>
            Chọn CV
            <input type="file" accept=".pdf,.docx" required disabled={busy || !!cv}
              onChange={(event) => { setFile(event.target.files?.[0] || null); setError(""); }} />
          </label>
        </>
      ) : (
        <label>
          Nội dung CV
          <textarea required disabled={busy || !!cv} value={cvText} rows={8}
            onChange={(event) => { setCVText(Array.from(event.target.value).slice(0, 30000).join("")); setError(""); }}
            placeholder="Nhập kinh nghiệm, kỹ năng và học vấn của bạn" />
          <small>{Array.from(cvText).length}/30.000 ký tự · Tối thiểu 30 ký tự</small>
        </label>
      )}
      {cv && (
        <p className="muted">
          CV đã được lưu. Nếu gửi chưa thành công, bạn có thể thử lại.
        </p>
      )}
      <label>
        Thư giới thiệu
        <textarea
          maxLength={1000}
          value={cover}
          onChange={(event) => setCover(event.target.value)}
          placeholder="Giới thiệu kinh nghiệm phù hợp của bạn…"
        />
        <small>{cover.length}/1000 ký tự</small>
      </label>
      <label className="check-row">
        <input
          type="checkbox"
          checked={ai}
          onChange={(event) => setAI(event.target.checked)}
        />
        <span>
          Tôi cho phép gửi nội dung CV đến {aiService} để đối chiếu với yêu cầu tuyển
          dụng.
        </span>
      </label>
      <label className="check-row">
        <input
          type="checkbox"
          checked={agreed}
          onChange={(event) => setAgreed(event.target.checked)}
          required
        />
        <span>
          Tôi đồng ý gửi CV và thư giới thiệu cho nhà tuyển dụng.{" "}
          <a href="#/privacy" target="_blank" rel="noreferrer">
            Xem điều khoản dữ liệu
          </a>
          .
        </span>
      </label>
      <p className="muted">
        Website đồ án: ưu tiên sử dụng CV giả lập. Điểm AI hỗ trợ xem xét, không
        tự quyết định tuyển dụng.
      </p>
      <ErrorNotice message={error} />
      <button className="primary" disabled={busy}>
        {busy ? "Đang gửi hồ sơ…" : "Nộp hồ sơ ứng tuyển"}
      </button>
    </form>
  );
}
