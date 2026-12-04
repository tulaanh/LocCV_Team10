import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "./auth";
import { api, ApiError, cachedPublicJob, json } from "./lib/api";
import { jobStatus, salaryRange, validateCV, workModes } from "./lib/format";
import { ErrorNotice, JobCard, Loading, Modal } from "./components/Common";
import { FilePicker } from "./components/FilePicker";
import { ChoiceCards, ChoiceSelect } from "./components/Choices";
import type { Application, CV, Job, JobCardData, Page } from "./types";

type JobWithRelated = Job & { relatedJobs?: JobCardData[] };

export function JobDetail({ id, fromRecommendations = false }: { id: string; fromRecommendations?: boolean }) {
  const source = fromRecommendations ? "?from_recommendations=true" : "";
  const { user } = useAuth();
  const jobPath = `/jobs/${encodeURIComponent(id)}?includeRelated=true`;
  const [job, setJob] = useState<JobWithRelated | null>(() => cachedPublicJob<JobWithRelated>(jobPath) ?? null);
  const [jobVerified, setJobVerified] = useState(false);
  const related = job?.relatedJobs ?? [];
  const [error, setError] = useState(""),
    [saved, setSaved] = useState(false),
    [saving, setSaving] = useState(false);
  const [open, setOpen] = useState(false);
  const [savedCVs, setSavedCVs] = useState<CV[]>([]);
  const [savedCVsLoaded, setSavedCVsLoaded] = useState(false);
  const [appliedApp, setAppliedApp] = useState<Application | null>(null);
  const [appliedChecked, setAppliedChecked] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    setJobVerified(false);
    setError("");
    api<JobWithRelated>(jobPath, { signal: controller.signal })
      .then(data => {
        setJob(data);
        setJobVerified(true);
      })
      .catch(reason => {
        if (reason.name === "AbortError") return;
        if (reason instanceof ApiError && reason.status === 404) setJob(null);
        setError(reason.message);
      });
    return () => controller.abort();
  }, [jobPath]);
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
  useEffect(() => {
    setAppliedApp(null);
    if (user?.role !== "candidate") {
      setAppliedChecked(true);
      return;
    }
    setAppliedChecked(false);
    const controller = new AbortController();
    api<Page<Application>>(
      `/me/applications?jobId=${encodeURIComponent(id)}&pageSize=1`,
      { signal: controller.signal },
    )
      .then((result) => {
        if (!controller.signal.aborted) {
          setAppliedApp(result.items.find((item) => item.jobId === id) ?? null);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!controller.signal.aborted) setAppliedChecked(true);
      });
    return () => controller.abort();
  }, [id, user?.id, user?.role]);
  useEffect(() => {
    setSavedCVs([]);
    if (user?.role !== "candidate") {
      setSavedCVsLoaded(true);
      return;
    }
    setSavedCVsLoaded(false);
    const controller = new AbortController();
    void api<Page<CV>>("/cvs?pageSize=20", { signal: controller.signal })
      .then((value) => {
        if (!controller.signal.aborted) setSavedCVs(value.items);
      })
      .catch(() => {}) // Upload/text submission remains available if the optional library cannot load.
      .finally(() => {
        if (!controller.signal.aborted) setSavedCVsLoaded(true);
      });
    return () => controller.abort();
  }, [user?.id, user?.role]);
  async function toggleSave() {
    setSaving(true);
    setError("");
    try {
      await api(`/me/saved-jobs/${encodeURIComponent(id)}${source}`, { method: saved ? "DELETE" : "PUT" });
      setSaved(!saved);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }
  const accepting = job?.acceptingApplications ?? job?.isOpen;
  const checkingJob = !jobVerified || !appliedChecked;
  return (
    <main className="detail-page">
      <div className="detail-wrap">
        <nav className="breadcrumbs" aria-label="Vị trí trong trang">
          <a href={fromRecommendations ? "#/for-you" : "#/"}>{fromRecommendations ? "Dành cho bạn" : "Việc làm"}</a><span aria-hidden="true">/</span><span aria-current="page">Chi tiết tuyển dụng</span>
        </nav>
        <ErrorNotice message={error} />
        {!job && !error && <Loading />}
        {job && (
          <div className="detail-layout">
            <div className="detail-main">
              <section className="detail-card detail-heading">
                <div className="detail-heading-meta">
                  <span className="detail-company">{job.company}</span>
                  <span className="job-status" data-open={accepting}>{jobStatus(job)}</span>
                </div>
                <h1>{job.title}</h1>
                <p className="detail-salary">{salaryRange(job.salaryMin, job.salaryMax) || job.salary}</p>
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
                  {job.workMode && <div><span>Hình thức</span><strong>{workModes[job.workMode]}</strong></div>}
                  {job.expiresOn && <div><span>Hạn nộp</span><strong>{job.expiresOn.split("-").reverse().join("/")}</strong></div>}
                </div>
                <div className="detail-actions">
                  {user?.role === "candidate" ? (
                    <>
                      {appliedApp ? (
                        <a
                          className="primary"
                          href={`#/history/${encodeURIComponent(appliedApp.id)}`}
                        >
                          Đã ứng tuyển · Xem hồ sơ
                        </a>
                      ) : (
                        <button
                          className="primary"
                          disabled={!accepting || checkingJob}
                          onClick={() => setOpen(true)}
                        >
                          {!accepting ? (job.isExpired && job.isOpen ? "Tin đã hết hạn" : "Tin đã đóng") : checkingJob && !error ? "Đang kiểm tra…" : "Ứng tuyển ngay"}
                        </button>
                      )}
                      <button
                        className="save-job"
                        disabled={saving}
                        aria-pressed={saved}
                        onClick={() => void toggleSave()}
                      >
                        <span aria-hidden="true">{saved ? "♥" : "♡"}</span> {saved ? "Đã lưu tin" : "Lưu tin"}
                      </button>
                    </>
                  ) : !user ? (
                    accepting ? <a className="primary" href="#/login">Đăng nhập để ứng tuyển</a>
                      : <p className="muted">Tin này đã ngừng nhận hồ sơ.</p>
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
                {!!(job.rubric?.length || job.criteria?.length) && (
                  <details className="jd-rubric-disclosure">
                    <summary>
                      <span>Cách hồ sơ được đánh giá</span>
                      <small>{(job.rubric?.length ? job.rubric : job.criteria)!.length} tiêu chí · Xem chi tiết</small>
                    </summary>
                    <p className="muted">
                      Các tiêu chí sàng lọc được phân nhóm Bắt buộc (Must-have) và Ưu tiên (Nice-to-have). Chưa có bằng chứng trong CV không đồng nghĩa bạn không có năng lực.
                    </p>
                    {(job.rubric?.length ? job.rubric : job.criteria)!.map((row) => (
                      <details className="requirement-result" key={row.id}>
                        <summary>
                          {row.text} · {row.importance === "required" ? "Bắt buộc" : "Ưu tiên"}
                        </summary>
                        <p><strong>Đáp ứng đầy đủ:</strong> {row.full}</p>
                        <p><strong>Đáp ứng một phần:</strong> {row.partial}</p>
                      </details>
                    ))}
                  </details>
                )}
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
                <p className="company-description">{job.companyInfo || "Doanh nghiệp chưa bổ sung giới thiệu."}</p>
                <dl className="company-facts">
                  {job.companyProfile?.industry && <div><dt>Lĩnh vực</dt><dd>{job.companyProfile.industry}</dd></div>}
                  {job.companyProfile?.size && <div><dt>Quy mô</dt><dd>{job.companyProfile.size} nhân sự</dd></div>}
                  {(job.companyProfile?.location || job.location) && <div><dt>Địa điểm</dt><dd>{job.companyProfile?.location || job.location}</dd></div>}
                  {job.companyProfile?.address && <div><dt>Văn phòng</dt><dd>{job.companyProfile.address}</dd></div>}
                  {job.companyProfile?.website && <div><dt>Website</dt><dd><a href={job.companyProfile.website} target="_blank" rel="noopener noreferrer">Truy cập website ↗</a></dd></div>}
                  {job.companyProfile?.contactEmail && <div><dt>Email tuyển dụng</dt><dd>{job.companyProfile.contactEmail}</dd></div>}
                  {job.companyProfile?.contactPhone && <div><dt>Điện thoại</dt><dd>{job.companyProfile.contactPhone}</dd></div>}
                </dl>
              </section>
              <section className="detail-card">
                <h2>Việc làm liên quan</h2>
                <div className="related-list">
                  {related.map(item => <JobCard key={item.id} job={item} />)}
                  {related.length === 0 && <p>Chưa có việc làm liên quan.</p>}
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
          <ApplyForm
            job={job}
            source={source}
            savedCVs={savedCVs}
            savedCVsLoaded={savedCVsLoaded}
            onSubmitted={(created) => setAppliedApp(created)}
          />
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

function ApplyForm({
  job,
  source,
  savedCVs,
  savedCVsLoaded,
  onSubmitted,
}: {
  job: Job;
  source: string;
  savedCVs: CV[];
  savedCVsLoaded: boolean;
  onSubmitted?: (application: Application) => void;
}) {
  const {aiService, aiEnabled} = useAuth();
  const [file, setFile] = useState<File | null>(null),
    [cv, setCV] = useState<CV | null>(null);
  const [cvMethod, setCVMethod] = useState<"file" | "text" | "saved">("file"),
    [cvText, setCVText] = useState("");
  const [savedId, setSavedId] = useState(() => savedCVs[0]?.id || "");
  const [stage, setStage] = useState<"upload" | "submit" | null>(null);
  useEffect(() => {
    setSavedId((current) =>
      current && savedCVs.some((item) => item.id === current)
        ? current
        : savedCVs[0]?.id || "",
    );
  }, [savedCVs]);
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
      } else if (cvMethod === "saved" && !savedCVs.some(item => item.id === savedId)) {
        setError("Chọn CV đã lưu để ứng tuyển.");
        return;
      } else if (cvMethod === "text" && Array.from(cvText.replace(/\0/g, "").trim()).length < 30) {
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
      let uploaded = cv || (cvMethod === "saved" ? savedCVs.find(item => item.id === savedId) || null : null);
      if (!uploaded) {
        setStage("upload");
        if (cvMethod === "text") {
          uploaded = await api<CV>("/cvs/text", json("POST", { text: cvText }));
        } else {
          const form = new FormData();
          form.append("file", file!);
          uploaded = await api<CV>("/cvs", { method: "POST", body: form });
        }
      }
      setCV(uploaded);
      setStage("submit");
      const created = await api<Application>(
        `/jobs/${encodeURIComponent(job.id)}/applications${source}`,
        json("POST", { cvId: uploaded.id, cover, agreed, aiConsent: ai }),
      );
      setSuccess(true);
      onSubmitted?.(created);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
      setStage(null);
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
    <form className="stack-form apply-form" onSubmit={submit} aria-busy={busy}>
      {!savedCVsLoaded ? (
        <Loading />
      ) : (
        <>
          <ChoiceCards label="Phương thức nhập CV" value={cvMethod} disabled={busy || !!cv} onChange={value => { setCVMethod(value as "file" | "text" | "saved"); setError(""); }} options={[
            {value: "file", label: "Tải file CV", description: "Dùng CV có sẵn ở định dạng PDF hoặc DOCX."},
            {value: "text", label: "Nhập nội dung CV", description: "Dán văn bản khi chưa có file hoặc muốn tránh lỗi OCR."},
            ...(savedCVs.length ? [{value: "saved", label: "Dùng CV đã lưu", description: "Chọn từ thư viện của bạn, không cần tải lên và đọc lại file."}] : []),
          ]} />
          {cvMethod === "file" ? (
            <>
              <p className="muted">Ưu tiên file có chữ rõ nét; với PDF scan, bạn nên chọn Nhập nội dung CV.</p>
              <FilePicker label="Chọn CV" required disabled={busy || !!cv} onFiles={files => { setFile(files[0] || null); setError(""); }} />
            </>
          ) : cvMethod === "saved" ? (
            <><ChoiceSelect label="CV trong thư viện" value={savedId} disabled={busy || !!cv} onChange={setSavedId} options={savedCVs.map(item => ({value: item.id, label: item.filename}))} /><p className="muted">Hiển thị tối đa 20 CV gần nhất. <a href="#/profile">Quản lý thư viện CV ↗</a></p></>
          ) : (
            <label>
              Nội dung CV
              <textarea required disabled={busy || !!cv} value={cvText} rows={8}
                onChange={(event) => { setCVText(Array.from(event.target.value).slice(0, 30000).join("")); setError(""); }}
                placeholder="Nhập kinh nghiệm, kỹ năng và học vấn của bạn" />
              <small>{Array.from(cvText).length}/30.000 ký tự · Tối thiểu 30 ký tự</small>
            </label>
          )}
        </>
      )}
      {cv && (
        <p className="muted">
          CV đã được lưu. Nếu gửi chưa thành công, bạn có thể thử lại.
        </p>
      )}
      <label>
        Thư giới thiệu <span className="field-optional">(không bắt buộc)</span>
        <textarea
          maxLength={1000}
          value={cover}
          onChange={(event) => setCover(event.target.value)}
          placeholder="Giới thiệu kinh nghiệm phù hợp của bạn…"
        />
        <small>{cover.length}/1000 ký tự</small>
      </label>
      <fieldset className="consent-fields">
      <legend>Chia sẻ dữ liệu</legend>
      <label className="check-row">
        <input
          type="checkbox"
          checked={ai}
          onChange={(event) => setAI(event.target.checked)}
        />
        <span>
          Tôi cho phép gửi nội dung CV đến {aiService} để đối chiếu với yêu cầu tuyển dụng (không bắt buộc).
        </span>
      </label>
      {aiEnabled === false && <p className="notice">Phân tích AI đang tạm dừng. Bạn vẫn có thể gửi hồ sơ để nhà tuyển dụng xem xét thủ công; hồ sơ có đồng ý AI sẽ chờ khi dịch vụ được bật lại.</p>}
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
        Ưu tiên dùng CV giả lập trên website đồ án. Nhà tuyển dụng quyết định kết quả ứng tuyển.
      </p>
      </fieldset>
      <ErrorNotice message={error} />
      {busy && <p className="submit-progress" role="status"><span className="loading-dot" aria-hidden="true" />{stage === "upload" ? "Đang tải và đọc CV. File scan có thể cần thêm thời gian để nhận dạng chữ." : "Đang gửi hồ sơ đến nhà tuyển dụng…"}</p>}
      <button className="primary" disabled={busy}>
        {busy ? "Đang gửi hồ sơ…" : "Nộp hồ sơ ứng tuyển"}
      </button>
    </form>
  );
}
