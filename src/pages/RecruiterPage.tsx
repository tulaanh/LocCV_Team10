import { useEffect, useState, type FormEvent } from "react";
import { ErrorNotice, Loading, Modal, Pager } from "../components/Common";
import {useAuth} from "../auth";
import { api, downloadCSV, downloadCV, json } from "../lib/api";
import {
  analysisStatuses,
  categories,
  dateLabel,
  lines,
  statuses,
  validateCV,
} from "../lib/format";
import type {
  Analysis,
  AnalysisPage,
  Application,
  ApplicationStatus,
  CandidateSearchPage,
  Company,
  Job,
  JobInput,
  Page,
} from "../types";

const emptyJob: JobInput = {
  title: "",
  category: "Công nghệ thông tin",
  location: "Hà Nội",
  salary: "Thỏa thuận",
  description: [],
  requirements: [],
  benefits: [],
  skills: [],
  experience: "",
  workingHours: "Toàn thời gian",
  weights: { skills: 50, experience: 30, projects: 20 },
  isOpen: true,
};

export function RecruiterPage() {
  const [company, setCompany] = useState<Company | null>(null),
    [jobs, setJobs] = useState<Page<Job> | null>(null);
  const [page, setPage] = useState(1),
    [version, setVersion] = useState(0),
    [selected, setSelected] = useState<Job | null>(null);
  const [error, setError] = useState(""),
    [editing, setEditing] = useState<Job | "new" | null>(null),
    [showCompany, setShowCompany] = useState(false);
  useEffect(() => {
    let alive = true;
    setError("");
    Promise.all([
      api<Company | null>("/me/company"),
      api<Page<Job>>(`/me/jobs?page=${page}`),
    ])
      .then(([nextCompany, nextJobs]) => {
        if (alive) {
          setCompany(nextCompany);
          setJobs(nextJobs);
          setSelected(
            (old) =>
              nextJobs.items.find((item) => item.id === old?.id) ||
              nextJobs.items[0] ||
              null,
          );
        }
      })
      .catch((reason) => {
        if (alive) setError(reason.message);
      });
    return () => {
      alive = false;
    };
  }, [version, page]);
  async function close(job: Job) {
    try {
      await api(`/jobs/${job.id}/close`, { method: "POST" });
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    }
  }
  return (
    <main className="workspace container">
      <div className="workspace-heading">
        <div>
          <span className="section-kicker">KHÔNG GIAN NHÀ TUYỂN DỤNG</span>
          <h1>Quản lý tuyển dụng</h1>
          <p className="muted">Từ yêu cầu công việc đến ứng viên phù hợp.</p>
        </div>
        <div className="button-row">
          <button className="secondary" onClick={() => setShowCompany(true)}>
            Thông tin doanh nghiệp
          </button>
          <button
            className="primary"
            onClick={() => (company ? setEditing("new") : setShowCompany(true))}
          >
            + Đăng tin
          </button>
        </div>
      </div>
      <ErrorNotice message={error} />
      {!jobs && !error && <Loading />}
      {jobs && !company && (
        <div className="panel">
          <h2>Bắt đầu với doanh nghiệp của bạn</h2>
          <p>Cập nhật thông tin doanh nghiệp trước khi đăng tin tuyển dụng.</p>
          <button className="primary" onClick={() => setShowCompany(true)}>
            Thiết lập doanh nghiệp
          </button>
        </div>
      )}
      {jobs && company && (
        <>
          <div className="recruiter-layout">
            <aside className="panel job-selector">
              <h2>{company.name}</h2>
              {jobs.items.length ? (
                jobs.items.map((job) => (
                  <div
                    className={`selector-item ${selected?.id === job.id ? "selected" : ""}`}
                    key={job.id}
                  >
                    <button
                      className="selector-title"
                      onClick={() => setSelected(job)}
                    >
                      <strong>{job.title}</strong>
                      <small>
                        {job.isOpen ? "Đang tuyển" : "Đã đóng"} · v
                        {job.revision}
                      </small>
                    </button>
                    <div className="button-row">
                      <button
                        className="text-button"
                        onClick={() => setEditing(job)}
                      >
                        Sửa tin
                      </button>
                      {job.isOpen && (
                        <button
                          className="danger-button"
                          onClick={() => void close(job)}
                        >
                          Đóng tin
                        </button>
                      )}
                      <a className="text-button" href={`#/jobs/${job.id}`}>
                        Xem ↗
                      </a>
                    </div>
                  </div>
                ))
              ) : (
                <p className="muted">Bạn chưa có tin tuyển dụng.</p>
              )}
              <Pager data={jobs} onPage={setPage} />
            </aside>
            <div>
              {selected ? (
                <RecruiterWorkspace
                  key={`${selected.id}-${selected.revision}`}
                  job={selected}
                />
              ) : (
                <div className="empty">
                  Đăng tin để bắt đầu nhận và đánh giá CV.
                </div>
              )}
            </div>
          </div>
        </>
      )}
      {showCompany && (
        <Modal
          title="Thông tin doanh nghiệp"
          onClose={() => setShowCompany(false)}
        >
          <CompanyForm
            initial={company}
            onDone={() => {
              setShowCompany(false);
              setVersion((value) => value + 1);
            }}
          />
        </Modal>
      )}
      {editing && (
        <Modal
          title={
            editing === "new" ? "Đăng tin tuyển dụng" : "Sửa tin tuyển dụng"
          }
          onClose={() => setEditing(null)}
        >
          <JobForm
            initial={editing === "new" ? null : editing}
            onDone={() => {
              setEditing(null);
              setVersion((value) => value + 1);
            }}
          />
        </Modal>
      )}
    </main>
  );
}

function CompanyForm({
  initial,
  onDone,
}: {
  initial: Company | null;
  onDone: () => void;
}) {
  const [name, setName] = useState(initial?.name || ""),
    [info, setInfo] = useState(initial?.info || ""),
    [location, setLocation] = useState(initial?.location || "");
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/me/company", json("PUT", { name, info, location }));
      onDone();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="stack-form" onSubmit={submit}>
      <label>
        Tên doanh nghiệp
        <input
          required
          maxLength={200}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <label>
        Giới thiệu
        <textarea
          maxLength={3000}
          value={info}
          onChange={(event) => setInfo(event.target.value)}
        />
      </label>
      <label>
        Địa điểm doanh nghiệp
        <input
          maxLength={120}
          value={location}
          onChange={(event) => setLocation(event.target.value)}
        />
      </label>
      <ErrorNotice message={error} />
      <button className="primary" disabled={busy}>
        {busy ? "Đang lưu…" : "Lưu doanh nghiệp"}
      </button>
    </form>
  );
}

function JobForm({
  initial,
  onDone,
}: {
  initial: Job | null;
  onDone: () => void;
}) {
  const [draft, setDraft] = useState<JobInput>(initial || emptyJob);
  const [description, setDescription] = useState(draft.description.join("\n")),
    [requirements, setRequirements] = useState(draft.requirements.join("\n"));
  const [benefits, setBenefits] = useState(draft.benefits.join("\n")),
    [skills, setSkills] = useState(draft.skills.join(", "));
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const weightTotal = Object.values(draft.weights).reduce(
    (sum, value) => sum + value,
    0,
  );
  function field(key: keyof JobInput, value: unknown) {
    setDraft((previous) => ({ ...previous, [key]: value }));
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (weightTotal !== 100) {
      setError("Tổng trọng số phải bằng 100%.");
      return;
    }
    // Select fields explicitly: Job details include read-only server properties.
    const body: JobInput = {
      title: draft.title,
      category: draft.category,
      location: draft.location,
      salary: draft.salary,
      description: lines(description),
      requirements: lines(requirements),
      benefits: lines(benefits),
      skills: skills
        .split(",")
        .map((value) => value.trim())
        .filter(Boolean),
      experience: draft.experience,
      workingHours: draft.workingHours,
      weights: draft.weights,
      isOpen: draft.isOpen,
    };
    setBusy(true);
    try {
      await api(
        initial ? `/jobs/${initial.id}` : "/jobs",
        json(initial ? "PUT" : "POST", body),
      );
      onDone();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="stack-form" onSubmit={submit}>
      {initial && (
        <p className="notice">
          Sửa yêu cầu hoặc trọng số sẽ tạo phiên bản mới; kết quả AI cũ cần được
          phân tích lại.
        </p>
      )}
      <label>
        Vị trí tuyển dụng
        <input
          required
          minLength={3}
          maxLength={200}
          value={draft.title}
          onChange={(event) => field("title", event.target.value)}
        />
      </label>
      <div className="form-grid">
        <label>
          Ngành nghề
          <select
            value={draft.category}
            onChange={(event) => field("category", event.target.value)}
          >
            {categories.slice(1).map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          Địa điểm
          <input
            required
            maxLength={120}
            value={draft.location}
            onChange={(event) => field("location", event.target.value)}
          />
        </label>
        <label>
          Mức lương
          <input
            required
            maxLength={120}
            value={draft.salary}
            onChange={(event) => field("salary", event.target.value)}
          />
        </label>
        <label>
          Thời gian làm việc
          <input
            maxLength={200}
            value={draft.workingHours}
            onChange={(event) => field("workingHours", event.target.value)}
          />
        </label>
      </div>
      <label>
        Mô tả công việc (mỗi dòng một mục)
        <textarea
          required
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
      </label>
      <label>
        Yêu cầu ứng viên (mỗi dòng một mục)
        <textarea
          required
          value={requirements}
          onChange={(event) => setRequirements(event.target.value)}
        />
      </label>
      <label>
        Kỹ năng (ngăn cách bằng dấu phẩy)
        <input
          value={skills}
          onChange={(event) => setSkills(event.target.value)}
        />
      </label>
      <label>
        Kinh nghiệm yêu cầu
        <input
          maxLength={500}
          value={draft.experience}
          onChange={(event) => field("experience", event.target.value)}
        />
      </label>
      <label>
        Quyền lợi (mỗi dòng một mục)
        <textarea
          value={benefits}
          onChange={(event) => setBenefits(event.target.value)}
        />
      </label>
      <fieldset>
        <legend>Trọng số đánh giá · Tổng {weightTotal}%</legend>
        <div className="form-grid">
          {(
            [
              ["skills", "Kỹ năng"],
              ["experience", "Kinh nghiệm"],
              ["projects", "Dự án / thành tích"],
            ] as const
          ).map(([key, label]) => (
            <label key={key}>
              {label} (%)
              <input
                type="number"
                required
                min={0}
                max={100}
                value={draft.weights[key]}
                onChange={(event) =>
                  field("weights", {
                    ...draft.weights,
                    [key]: Number(event.target.value),
                  })
                }
              />
            </label>
          ))}
        </div>
      </fieldset>
      <label className="check-row">
        <input
          type="checkbox"
          checked={draft.isOpen}
          onChange={(event) => field("isOpen", event.target.checked)}
        />
        Đang nhận hồ sơ
      </label>
      <ErrorNotice message={error} />
      <button className="primary" disabled={busy}>
        {busy ? "Đang lưu…" : "Lưu tin tuyển dụng"}
      </button>
    </form>
  );
}

function RecruiterWorkspace({ job }: { job: Job }) {
  const {aiService} = useAuth();
  const [applications, setApplications] = useState<Page<Application> | null>(
      null,
    ),
    [analyses, setAnalyses] = useState<AnalysisPage | null>(null),
    [candidateSearch, setCandidateSearch] =
      useState<CandidateSearchPage | null>(null);
  const [searchThreshold, setSearchThreshold] = useState(0.25);
  const [page, setPage] = useState(1),
    [rankPage, setRankPage] = useState(1),
    [version, setVersion] = useState(0);
  const [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [files, setFiles] = useState<File[]>([]),
    [authorized, setAuthorized] = useState(false),
    [result, setResult] = useState<Analysis | null>(null);
  const [textCV, setTextCV] = useState(""),
    [candidateName, setCandidateName] = useState(""),
    [textAuthorized, setTextAuthorized] = useState(false);
  const [names, setNames] = useState<Record<string, string>>({});
  useEffect(() => {
    let alive = true;
    const load = () =>
      Promise.all([
        api<Page<Application>>(`/jobs/${job.id}/applications?page=${page}`),
        api<AnalysisPage>(`/jobs/${job.id}/analyses?page=${rankPage}`),
      ])
        .then(async ([nextApplications, nextAnalyses]) => {
          if (!alive) return;
          setApplications(nextApplications);
          setAnalyses(nextAnalyses);
          setLoadError("");
          const nextNames = Object.fromEntries(
            nextApplications.items.map((item) => [item.id, item.candidateName]),
          );
          // Ranking and application pages are independent; names come with analysis rows.
          setNames((previous) => ({ ...previous, ...nextNames }));
        })
        .catch((reason) => {
          if (alive) setLoadError(reason.message);
        });
    void load();
    const timer = setInterval(() => void load(), 4000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [job.id, page, rankPage, version]);
  async function importFiles(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (!files.length || files.length > 10) {
      setError("Chọn từ 1 đến 10 CV mỗi đợt.");
      return;
    }
    // Let the backend reject individual files without losing valid files in the batch.
    const total = files.reduce((sum, file) => sum + file.size, 0);
    if (total > 51 * 1024 * 1024) {
      setError("Tổng dung lượng vượt giới hạn một đợt.");
      return;
    }
    setBusy(true);
    try {
      const form = new FormData();
      files.forEach((file) => form.append("files", file));
      form.append("authorized", String(authorized));
      const response = await api<{
        accepted: number;
        total: number;
        items: { filename: string; accepted: boolean; error?: string }[];
      }>(`/jobs/${job.id}/cv-imports`, { method: "POST", body: form });
      setMessage(`Đã nhận ${response.accepted}/${response.total} CV.`);
      setError(
        response.items
          .filter((item) => !item.accepted)
          .map((item) => `${item.filename}: ${item.error}`)
          .join("\n"),
      );
      setFiles([]);
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function importText(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (Array.from(textCV.replace(/\0/g, "").trim()).length < 30) {
      setError("Nội dung CV phải có từ 30 đến 30.000 ký tự.");
      return;
    }
    setBusy(true);
    try {
      await api(`/jobs/${job.id}/cv-imports/text`, json("POST", { text: textCV, name: candidateName, authorized: textAuthorized }));
      setTextCV("");
      setCandidateName("");
      setTextAuthorized(false);
      setMessage("Đã nhận CV và đưa vào hàng đợi phân tích.");
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function analyze(applicationIds: string[] = []) {
    setBusy(true);
    setError("");
    try {
      const response = await api<{ skipped: number }>(
        `/jobs/${job.id}/analyses`,
        json("POST", { applicationIds }),
      );
      setMessage(
        `Đã tiếp nhận yêu cầu. ${response.skipped} hồ sơ không đồng ý AI được giữ để xem thủ công.`,
      );
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function searchCandidates() {
    setBusy(true);
    setError("");
    try {
      const response = await api<CandidateSearchPage>(
        `/jobs/${job.id}/candidate-search?limit=20&threshold=${searchThreshold}`,
      );
      setCandidateSearch(response);
      setMessage(`Tìm thấy ${response.total} CV phù hợp.`);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function importCandidate(cvId: string) {
    setBusy(true);
    setError("");
    try {
      await api<Application>(
        `/jobs/${job.id}/candidate-search/${cvId}/import`,
        json("POST", {}),
      );
      setMessage("Đã thêm ứng viên vào tin tuyển dụng.");
      setCandidateSearch((previous) =>
        previous
          ? {
              ...previous,
              items: previous.items.map((item) =>
                item.cvId === cvId ? { ...item, imported: true } : item,
              ),
            }
          : previous,
      );
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function status(id: string, value: ApplicationStatus) {
    try {
      await api(`/applications/${id}/status`, json("PATCH", { status: value }));
      setVersion((previous) => previous + 1);
    } catch (reason) {
      setError((reason as Error).message);
    }
  }
  return (
    <div className="workspace-stack">
      <ErrorNotice message={loadError} />
      <section className="panel">
        <span className="section-kicker">
          {job.isOpen ? "ĐANG TUYỂN" : "ĐÃ ĐÓNG"} · YÊU CẦU V{job.revision}
        </span>
        <h2>{job.title}</h2>
        <p className="muted">
          Kỹ năng {job.weights.skills}% · Kinh nghiệm {job.weights.experience}%
          · Dự án {job.weights.projects}%
        </p>
        <p className="muted">
          Điểm AI hỗ trợ xem xét và luôn kèm bằng chứng. Nhà tuyển dụng quyết
          định trạng thái hồ sơ.
        </p>
        <form className="stack-form" onSubmit={importFiles}>
          <label>
            Nhập CV từ máy tính (tối đa 10 file)
            <input
              type="file"
              multiple
              accept=".pdf,.docx"
              disabled={busy}
              onChange={(event) =>
                setFiles(Array.from(event.target.files || []))
              }
            />
          </label>
          {files.length > 0 && (
            <ul className="file-list">
              {files.map((file, index) => (
                <li key={index}>
                  {file.name}
                  {validateCV(file) ? " — file sẽ được kiểm tra riêng" : ""}
                </li>
              ))}
            </ul>
          )}
          <label className="check-row">
            <input
              type="checkbox"
              checked={authorized}
              required
              onChange={(event) => setAuthorized(event.target.checked)}
            />
            <span>
              Tôi có quyền sử dụng các CV này và được phép gửi nội dung đến
              {aiService} để đánh giá.
            </span>
          </label>
          <button className="secondary" disabled={busy || !files.length}>
            {busy ? "Đang xử lý…" : "Tải lên và phân tích"}
          </button>
        </form>
        <form className="stack-form" onSubmit={importText}>
          <h3>Nhập trực tiếp nội dung CV</h3>
          <label>
            Tên ứng viên
            <input type="text" required maxLength={200} value={candidateName} disabled={busy} onChange={(event) => setCandidateName(event.target.value)} />
          </label>
          <label>
            Nội dung CV
            <textarea required rows={8} value={textCV} disabled={busy} onChange={(event) => setTextCV(Array.from(event.target.value).slice(0, 30000).join(""))} placeholder="Dán hoặc nhập nội dung CV tại đây" />
            <small>{Array.from(textCV).length}/30.000 ký tự · Tối thiểu 30 ký tự</small>
          </label>
          <label className="check-row">
            <input type="checkbox" required checked={textAuthorized} disabled={busy} onChange={(event) => setTextAuthorized(event.target.checked)} />
            <span>Tôi có quyền sử dụng CV này và được phép gửi nội dung đến {aiService} để đánh giá.</span>
          </label>
          <button className="secondary" disabled={busy}>{busy ? "Đang xử lý…" : "Gửi nội dung CV để phân tích"}</button>
        </form>
      </section>
      <ErrorNotice message={error} />
      {message && (
        <p className="success-note" role="status">
          {message}
        </p>
      )}
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Tìm ứng viên bằng embedding</h2>
            <p className="muted">
              Tìm các CV có nội dung gần nhất với yêu cầu tuyển dụng.
            </p>
          </div>
          <div className="button-row">
            <label>
              Ngưỡng
              <input
                type="number"
                min="-1"
                max="1"
                step="0.05"
                value={searchThreshold}
                disabled={busy}
                onChange={(event) =>
                  setSearchThreshold(Number(event.target.value))
                }
              />
            </label>
            <button
              className="secondary"
              disabled={busy}
              onClick={() => void searchCandidates()}
            >
              {busy ? "Đang tìm…" : "Tìm top 20 CV"}
            </button>
          </div>
        </div>
        {candidateSearch && (
          <>
            {candidateSearch.items.map((item) => (
              <article className="applicant-row" key={item.cvId}>
                <div className="panel-heading">
                  <div>
                    <h3>{item.candidateName}</h3>
                    <p className="muted">
                      {item.filename} · {dateLabel(item.createdAt)}
                    </p>
                  </div>
                  <strong className="score">
                    {Math.round(item.score * 100)}% tương đồng
                  </strong>
                </div>
                <button
                  className="text-button"
                  disabled={busy || item.imported}
                  onClick={() => void importCandidate(item.cvId)}
                >
                  {item.imported
                    ? "Đã có trong tin tuyển dụng"
                    : "Thêm vào tin tuyển dụng"}
                </button>
              </article>
            ))}
            {!candidateSearch.items.length && (
              <p className="muted">
                Không tìm thấy CV đạt ngưỡng tương đồng.
              </p>
            )}
          </>
        )}
      </section>
      <section className="panel">
        <div className="panel-heading">
          <h2>Kết quả phân tích AI</h2>
          <div className="button-row">
            <button
              className="secondary"
              disabled={busy}
              onClick={() => void analyze()}
            >
              Phân tích / thử lại
            </button>
            <button
              className="text-button"
              onClick={() =>
                void downloadCSV(job.id).catch((reason) =>
                  setError(reason.message),
                )
              }
            >
              Xuất CSV
            </button>
          </div>
        </div>
        {analyses && (
          <>
            <div className="stats-grid">
              {(["completed", "pending", "running", "failed"] as const).map(
                (key) => (
                  <div className="stat" key={key}>
                    <strong>{analyses.counts[key]}</strong>
                    <span>{analysisStatuses[key]}</span>
                  </div>
                ),
              )}
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Hồ sơ</th>
                    <th>Trạng thái AI</th>
                    <th>Điểm /100</th>
                    <th>Ngữ nghĩa</th>
                    <th>Chi tiết</th>
                  </tr>
                </thead>
                <tbody>
                  {analyses.items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        {item.candidateName ||
                          names[item.applicationId] ||
                          "Hồ sơ"}
                      </td>
                      <td>
                        <span className={`pill ${item.status}`}>
                          {analysisStatuses[item.status]}
                        </span>
                        <small className="muted">
                          {item.provider === "nine_router"
                            ? "NineRouter"
                            : "Gemini"}{" "}
                          · {item.model}
                          {item.configStale && " · cấu hình AI cũ"}
                        </small>
                        {item.error && (
                          <small className="error-inline">{item.error}</small>
                        )}
                      </td>
                      <td className="score">
                        {item.score === null ? "—" : item.score}
                      </td>
                      <td>
                        {item.semanticScore === null
                          ? "—"
                          : `${Math.round(item.semanticScore * 100)}%`}
                      </td>
                      <td>
                        <button
                          className="text-button"
                          onClick={() => setResult(item)}
                        >
                          Xem giải thích
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {!analyses.items.length && (
              <p className="muted">
                Chưa có phân tích cho phiên bản yêu cầu hiện tại.
              </p>
            )}
            <Pager data={analyses} onPage={setRankPage} />
          </>
        )}
      </section>
      <section className="panel">
        <h2>Hồ sơ nhận được</h2>
        {applications && (
          <>
            {applications.items.map((item) => (
              <article className="applicant-row" key={item.id}>
                <div className="panel-heading">
                  <div>
                    <h3>{item.candidateName}</h3>
                    <p className="muted">
                      {item.source === "website"
                        ? "Ứng tuyển qua website"
                        : "Nhà tuyển dụng tải lên"}{" "}
                      · {dateLabel(item.createdAt)}
                    </p>
                  </div>
                  <label>
                    <span className="sr-only">
                      Trạng thái {item.candidateName}
                    </span>
                    <select
                      value={item.status}
                      onChange={(event) =>
                        void status(
                          item.id,
                          event.target.value as ApplicationStatus,
                        )
                      }
                    >
                      {Object.entries(statuses).map(([key, label]) => (
                        <option key={key} value={key}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                {item.cover && <p className="cover-text">{item.cover}</p>}
                <div className="button-row">
                  <button
                    className="text-button"
                    onClick={() =>
                      void downloadCV(item.cv.id).catch((reason) =>
                        setError(reason.message),
                      )
                    }
                  >
                    Tải CV
                  </button>
                  {item.aiConsent ? (
                    <button
                      className="text-button"
                      disabled={busy}
                      onClick={() => void analyze([item.id])}
                    >
                      {item.analysis?.stale
                        ? "Phân tích lại yêu cầu mới"
                        : "Phân tích / thử lại"}
                    </button>
                  ) : (
                    <span className="muted">
                      Không đồng ý AI · xem xét thủ công
                    </span>
                  )}
                </div>
                {item.analysis?.stale && (
                  <p className="notice">
                    Kết quả cũ thuộc yêu cầu v{item.analysis.revision}; không
                    dùng trong bảng xếp hạng hiện tại.
                  </p>
                )}
              </article>
            ))}
            {!applications.items.length && (
              <p className="muted">
                Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.
              </p>
            )}
            <Pager data={applications} onPage={setPage} />
          </>
        )}
      </section>
      {result && (
        <Modal title="Giải thích đánh giá CV" onClose={() => setResult(null)}>
          <AnalysisDetail item={result} />
        </Modal>
      )}
    </div>
  );
}

function AnalysisDetail({ item }: { item: Analysis }) {
  return (
    <div className="analysis-detail">
      <p className="muted">
        {item.model} · {item.promptVersion} · Yêu cầu v{item.revision} ·{" "}
        {dateLabel(item.updatedAt)}
      </p>
      <ErrorNotice message={item.error || ""} />
      {item.result ? (
        <>
          <h3 className="score">{item.score}/100</h3>
          <p>{item.result.summary}</p>
          <p>
            <strong>Kỹ năng trích xuất:</strong>{" "}
            {item.result.extractedSkills.join(", ") || "Chưa xác định"}
          </p>
          {(
            [
              ["skills", "Kỹ năng"],
              ["experience", "Kinh nghiệm"],
              ["projects", "Dự án / thành tích"],
            ] as const
          ).map(([key, label]) => (
            <section key={key}>
              <h3>
                {label} · {item.result![key].score}/100
              </h3>
              <p>{item.result![key].explanation}</p>
              <strong>Bằng chứng trong CV</strong>
              <ul>
                {item.result![key].evidence.map((value, index) => (
                  <li key={index}>{value}</li>
                ))}
              </ul>
              <strong>Thông tin thiếu</strong>
              <ul>
                {item.result![key].missing.map((value, index) => (
                  <li key={index}>{value}</li>
                ))}
              </ul>
            </section>
          ))}
        </>
      ) : (
        <p>
          {analysisStatuses[item.status]}. Kết quả sẽ xuất hiện sau khi xử lý
          hoàn tất.
        </p>
      )}
    </div>
  );
}
