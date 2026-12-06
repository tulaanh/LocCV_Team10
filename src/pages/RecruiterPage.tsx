import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { ErrorNotice, Loading, Modal, Pager } from "../components/Common";
import { AIVerification, RecruitmentInsights } from "../components/AIQuality";
import { RubricEditor } from "../components/RubricEditor";
import { CriterionSuggestions } from "../components/CriterionSuggestions";
import { SkillSuggestionStep } from "../components/SkillSuggestionStep";
import { RequirementResults } from "../components/RequirementResults";
import { ChoiceSelect } from "../components/Choices";
import { CompanyEditor } from "../components/CompanyEditor";
import { FilePicker } from "../components/FilePicker";
import {useAuth} from "../auth";
import { api, ApiError, downloadCSV, downloadCV, json } from "../lib/api";
import type { RecruiterCache } from "../lib/recruiterCache";
import {
  analysisStatuses,
  categories,
  dateLabel,
  lines,
  manualReviewMessage,
  recommendationLabels,
  statuses,
  validateCV,
  workModes,
  jobStatus,
} from "../lib/format";
import type {
  Analysis,
  AnalysisPage,
  Application,
  ApplicationStatus,
  CandidateSearchPage,
  Company,
  Job,
  JobDraft,
  JobInput,
  Page,
  WorkMode,
  ScreeningRecommendation,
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
  isOpen: true,
};

const postingModeLabels = {
  traditional: "Đăng tin truyền thống",
  ai: "Đăng tin có AI",
};
type PostingMode = keyof typeof postingModeLabels;
type JobEditor =
  | { kind: "choose" }
  | { kind: "create"; mode: PostingMode }
  | { kind: "edit"; job: Job };

type RecruiterOverview = { company: Company | null; jobs: Page<Job> };
type RecruiterSelection = { page: number; jobId: string };
const selectionKey = "recruiter-selection";

export function RecruiterPage({ cache, focusedJobId, focusedApplicationId }: {
  cache: RecruiterCache;
  focusedJobId?: string;
  focusedApplicationId?: string;
}) {
  const remembered = focusedJobId ? null : cache.get<RecruiterSelection>(selectionKey);
  const [page, setPage] = useState(remembered?.page ?? 1), [version, setVersion] = useState(0);
  const overviewPath = `/me/recruiter-overview?page=${page}`;
  const [overview, setOverview] = useState<RecruiterOverview | null>(
    () => focusedJobId ? null : cache.get<RecruiterOverview>(overviewPath),
  );
  const company = overview?.company ?? null;
  const jobs = overview?.jobs ?? null;
  const [selected, setSelected] = useState<Job | null>(
    () => jobs?.items.find(job => job.id === remembered?.jobId) ?? jobs?.items[0] ?? null,
  );
  const [error, setError] = useState(""),
    [editing, setEditing] = useState<JobEditor | null>(null),
    [showCompany, setShowCompany] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const request = { signal: controller.signal };
    const generation = cache.currentGeneration();
    setError("");
    api<RecruiterOverview>(overviewPath, request)
      .then(async (next) => {
        const focused = focusedJobId
          ? await api<Job>(`/me/jobs/${encodeURIComponent(focusedJobId)}`, request)
          : null;
        if (controller.signal.aborted) return;
        cache.set(overviewPath, next, generation);
        setOverview(next);
        setSelected(old => focused ?? next.jobs.items.find(item => item.id === old?.id) ?? next.jobs.items[0] ?? null);
      })
      .catch(reason => {
        if (controller.signal.aborted) return;
        if (reason instanceof ApiError && [401, 403, 404].includes(reason.status)) {
          cache.clear();
          setOverview(null);
          setSelected(null);
        }
        setError(reason.message);
      });
    return () => controller.abort();
  }, [cache, focusedJobId, overviewPath, version]);
  useEffect(() => {
    if (!focusedJobId && selected && jobs?.page === page) {
      cache.set(selectionKey, { page, jobId: selected.id }, cache.currentGeneration());
    }
  }, [cache, focusedJobId, jobs, page, selected]);
  async function close(job: Job) {
    try {
      await api(`/jobs/${job.id}/close`, { method: "POST" });
      cache.clear();
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    }
  }
  return (
    <main className="workspace container recruiter-page">
      <header className="workspace-heading">
        <div>
          <h1>Quản lý tuyển dụng</h1>
          <p className="muted">Đăng tin, tiếp nhận CV và theo dõi tiến độ tuyển dụng.</p>
        </div>
        <div className="button-row">
          <button className="secondary" disabled={!jobs} onClick={() => setShowCompany(true)}>
            Thông tin doanh nghiệp
          </button>
          <button
            className="primary"
            disabled={!jobs}
            onClick={() => (company ? setEditing({ kind: "choose" }) : setShowCompany(true))}
          >
            + Đăng tin
          </button>
        </div>
      </header>
      <ErrorNotice message={error} />
      <AIServiceStatus />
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
            <aside className="panel job-selector" aria-labelledby="job-selector-heading">
              <div className="job-selector-heading"><h2 id="job-selector-heading">Tin tuyển dụng</h2><p className="muted">{company.name}</p></div>
              {jobs.items.length ? (
                (selected && !jobs.items.some(item => item.id === selected.id) ? [selected, ...jobs.items] : jobs.items).map((job) => (
                  <div
                    className={`selector-item ${selected?.id === job.id ? "selected" : ""}`}
                    key={job.id}
                  >
                    <button
                      className="selector-title"
                      aria-pressed={selected?.id === job.id}
                      onClick={() => { if (focusedJobId) window.location.hash = "#/recruiter"; setSelected(job); }}
                    >
                      <strong>{job.title}</strong>
                      <small>
                        {jobStatus(job)} · v
                        {job.revision}
                      </small>
                    </button>
                    <div className="button-row">
                      <button
                        className="text-button"
                        onClick={() => setEditing({ kind: "edit", job })}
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
            <div className="recruiter-content">
              {selected ? (
                <RecruiterWorkspace
                  key={`${selected.id}-${selected.revision}`}
                  job={selected}
                  focusedApplicationId={focusedApplicationId}
                  cache={cache}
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
          <CompanyEditor
            initial={company}
            onDone={() => {
              cache.clear();
              setShowCompany(false);
              setVersion((value) => value + 1);
            }}
          />
        </Modal>
      )}
      {editing?.kind === "choose" && (
        <Modal title="Chọn cách đăng tin" onClose={() => setEditing(null)}>
          <div className="choice-card-grid">
            <button type="button" className="posting-mode-option"
              aria-labelledby="posting-traditional-label" aria-describedby="posting-traditional-description"
              onClick={() => setEditing({ kind: "create", mode: "traditional" })}>
              <strong id="posting-traditional-label">{postingModeLabels.traditional}</strong>
              <span id="posting-traditional-description">Tự nhập thông tin công việc và bộ tiêu chí sàng lọc.</span>
            </button>
            <button type="button" className="posting-mode-option"
              aria-labelledby="posting-ai-label" aria-describedby="posting-ai-description"
              onClick={() => setEditing({ kind: "create", mode: "ai" })}>
              <strong id="posting-ai-label">{postingModeLabels.ai}</strong>
              <span id="posting-ai-description">Nhập mô tả công việc và chọn kỹ năng do AI gợi ý.</span>
            </button>
          </div>
        </Modal>
      )}
      {editing && editing.kind !== "choose" && (
        <Modal
          key={editing.kind === "create" ? editing.mode : editing.job.id}
          title={editing.kind === "create" ? postingModeLabels[editing.mode] : "Sửa tin tuyển dụng"}
          onClose={() => setEditing(null)}
          wide={editing.kind === "create" && editing.mode === "ai"}
        >
          <JobForm
            initial={editing.kind === "edit" ? editing.job : null}
            postingMode={editing.kind === "create" ? editing.mode : undefined}
            onDone={() => {
              cache.clear();
              setEditing(null);
              setVersion((value) => value + 1);
            }}
          />
        </Modal>
      )}
    </main>
  );
}

function JobForm({
  initial,
  postingMode,
  onDone,
}: {
  initial: Job | null;
  postingMode?: PostingMode;
  onDone: () => void;
}) {
  const [draft, setDraft] = useState<JobInput>(initial || emptyJob);
  const [description, setDescription] = useState(draft.description.join("\n")),
    [requirements, setRequirements] = useState(draft.requirements.join("\n"));
  const [benefits, setBenefits] = useState(draft.benefits.join("\n")),
    [skills, setSkills] = useState(draft.skills.join(", "));
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const [draftSources, setDraftSources] = useState<JobDraft["sources"] | null>();
  const descriptionOnly = postingMode === "ai" && draftSources === undefined;
  const rubric = draft.rubric ?? [];
  const hintId = useId();
  const criteriaContext = {
    title: draft.title,
    category: draft.category,
    description: lines(description),
    requirements: lines(requirements),
    skills: skills === draft.skills.join(", ") ? draft.skills : skills.split(",").map((value) => value.trim()).filter(Boolean),
    experience: draft.experience,
  };
  function field(key: keyof JobInput, value: unknown) {
    setDraft(previous => ({
      ...previous, [key]: value,
      rubricConfirmed: ["workMode", "salaryMin", "salaryMax", "expiresOn"].includes(key) ? previous.rubricConfirmed : false,
    }));
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    // Select fields explicitly: Job details include read-only server properties.
    const body: JobInput = {
      ...criteriaContext,
      location: draft.location,
      salary: draft.salary,
      workMode: draft.workMode ?? null,
      salaryMin: draft.salaryMin ?? null,
      salaryMax: draft.salaryMax ?? null,
      expiresOn: draft.expiresOn ?? null,
      benefits: lines(benefits),
      workingHours: draft.workingHours,
      isOpen: draft.isOpen,
      rubric,
      rubricConfirmed: !!draft.rubricConfirmed,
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
  if (descriptionOnly) {
    return (
      <SkillSuggestionStep
        description={description}
        onDescriptionChange={setDescription}
        onContinue={(items, generated) => {
          const skillNames = new Map<string, string>();
          for (const name of [...items.map(({ skillName }) => skillName), ...(generated?.skills ?? [])]) {
            const key = name.toLocaleLowerCase("vi");
            if (!skillNames.has(key)) skillNames.set(key, name);
          }
          const selectedSkills = [...skillNames.values()];
          const selectedCriteria = items.map(({ criterion }) => ({ ...criterion, id: crypto.randomUUID() }));
          setSkills(selectedSkills.join(", "));
          setDraft((previous) => ({
            ...previous,
            title: generated?.title ?? previous.title,
            skills: selectedSkills,
            rubric: selectedCriteria,
            rubricConfirmed: false,
          }));
          if (generated) {
            setDescription(generated.description.join("\n"));
            setRequirements(generated.requirements.join("\n"));
          }
          setDraftSources(generated?.sources ?? null);
        }}
      />
    );
  }
  const suggestions = initial ? (
    <CriterionSuggestions
      key={JSON.stringify(criteriaContext)}
      context={criteriaContext}
      rubric={rubric}
      disabled={busy}
      onAdd={(criterion) => setDraft((previous) => {
        const items = previous.rubric ?? [];
        if (items.length >= 15) return previous;
        return { ...previous, rubric: [...items, criterion], rubricConfirmed: false };
      })}
    />
  ) : undefined;
  return (
    <form className="stack-form job-form" onSubmit={submit}>
      {draftSources && (
        <div className="notice">
          <p>Kiểm tra và chỉnh sửa bản JD do AI tạo trước khi lưu tin tuyển dụng.</p>
          {draftSources.length ? (
            <details>
              <summary>{draftSources.length} JD tham khảo từ TopCV</summary>
              <ul>
                {draftSources.map((source) => (
                  <li key={source.jobId}>{source.jobTitle} · Mã JD {source.jobId}</li>
                ))}
              </ul>
            </details>
          ) : <p>Bản nháp được tạo từ mô tả và các tiêu chí bạn cung cấp.</p>}
        </div>
      )}
      {initial && (
        <p className="notice">
          Sửa yêu cầu hoặc bộ tiêu chí sẽ tạo phiên bản mới; kết quả sàng lọc AI cũ cần được
          phân tích lại.
        </p>
      )}
      <fieldset className="job-form-group">
        <legend>Thông tin tuyển dụng</legend>
        <label>
          Vị trí tuyển dụng
          <input
            required
            autoFocus={postingMode === "ai"}
            minLength={3}
            maxLength={200}
            value={draft.title}
            onChange={(event) => field("title", event.target.value)}
          />
        </label>
        <div className="form-grid">
          <ChoiceSelect label="Ngành nghề" value={draft.category} onChange={value => field("category", value)} options={categories.slice(1).map(value => ({ value, label: value }))} />
          <label>
            Địa điểm làm việc
            <input
              required
              maxLength={120}
              value={draft.location}
              onChange={(event) => field("location", event.target.value)}
            />
          </label>
          <ChoiceSelect
            label="Hình thức làm việc"
            value={draft.workMode ?? ""}
            onChange={(value) => field("workMode", value ? (value as WorkMode) : null)}
            options={[
              { value: "", label: "Chưa xác định" },
              ...Object.entries(workModes).map(([value, label]) => ({ value, label })),
            ]}
          />
          <label>
            Lịch làm việc
            <input
              maxLength={200}
              value={draft.workingHours}
              onChange={(event) => field("workingHours", event.target.value)}
            />
          </label>
          <label>Hạn nộp hồ sơ
            <input type="date" value={draft.expiresOn ?? ""} onChange={event => field("expiresOn", event.target.value || null)} />
          </label>
        </div>
      </fieldset>
      <fieldset className="job-form-group">
        <legend>Mức lương</legend>
        <div className="job-field">
          <label htmlFor={`${hintId}-salary-input`}>Mức lương hiển thị trên tin</label>
          <input
            id={`${hintId}-salary-input`}
            required
            aria-describedby={`${hintId}-salary`}
            maxLength={120}
            value={draft.salary}
            onChange={(event) => field("salary", event.target.value)}
          />
          <small id={`${hintId}-salary`}>Ví dụ 18–25 triệu/tháng hoặc Thỏa thuận</small>
        </div>
        <div className="form-grid">
          <div className="job-field">
            <label htmlFor={`${hintId}-salary-min`}>Lương tối thiểu (VND/tháng)</label>
            <small id={`${hintId}-salary-min-hint`}>Tùy chọn</small>
            <input id={`${hintId}-salary-min`} aria-describedby={`${hintId}-salary-min-hint`} type="number" min={1} max={2000000000} value={draft.salaryMin ?? ""} onChange={event => field("salaryMin", event.target.value === "" ? null : Number(event.target.value))} />
          </div>
          <div className="job-field">
            <label htmlFor={`${hintId}-salary-max`}>Lương tối đa (VND/tháng)</label>
            <small id={`${hintId}-salary-max-hint`}>Tùy chọn</small>
            <input id={`${hintId}-salary-max`} aria-describedby={`${hintId}-salary-max-hint`} type="number" min={draft.salaryMin ?? 1} max={2000000000} value={draft.salaryMax ?? ""} onChange={event => field("salaryMax", event.target.value === "" ? null : Number(event.target.value))} />
          </div>
        </div>
      </fieldset>
      <fieldset className="job-form-group">
        <legend>Nội dung công việc</legend>
        <div className="job-field">
          <label htmlFor={`${hintId}-description`}>Mô tả công việc</label>
          <small id={`${hintId}-description-hint`}>Mỗi dòng một mục</small>
          <textarea
            id={`${hintId}-description`}
            aria-describedby={`${hintId}-description-hint`}
            required
            value={description}
            onChange={(event) => { setDescription(event.target.value); field("rubricConfirmed", false); }}
          />
        </div>
        <div className="job-field">
          <label htmlFor={`${hintId}-requirements`}>Yêu cầu ứng viên</label>
          <small id={`${hintId}-requirements-hint`}>Mỗi dòng một mục</small>
          <textarea
            id={`${hintId}-requirements`}
            aria-describedby={`${hintId}-requirements-hint`}
            required
            value={requirements}
            onChange={(event) => { setRequirements(event.target.value); field("rubricConfirmed", false); }}
          />
        </div>
        <label>
          Kinh nghiệm yêu cầu
          <input
            maxLength={500}
            value={draft.experience}
            onChange={(event) => field("experience", event.target.value)}
          />
        </label>
        <div className="job-field">
          <label htmlFor={`${hintId}-skills`}>Kỹ năng</label>
          <small id={`${hintId}-skills-hint`}>Phân cách các kỹ năng bằng dấu phẩy</small>
          <input
            id={`${hintId}-skills`}
            aria-describedby={`${hintId}-skills-hint`}
            value={skills}
            onChange={(event) => { setSkills(event.target.value); field("rubricConfirmed", false); }}
          />
        </div>
        <div className="job-field">
          <label htmlFor={`${hintId}-benefits`}>Quyền lợi</label>
          <small id={`${hintId}-benefits-hint`}>Mỗi dòng một mục</small>
          <textarea
            id={`${hintId}-benefits`}
            aria-describedby={`${hintId}-benefits-hint`}
            value={benefits}
            onChange={(event) => setBenefits(event.target.value)}
          />
        </div>
      </fieldset>
      <RubricEditor
        value={rubric}
        confirmed={!!draft.rubricConfirmed}
        requirements={criteriaContext.requirements}
        suggestions={suggestions}
        onChange={(items, rubricConfirmed) => setDraft(previous => ({ ...previous, rubric: items, rubricConfirmed }))}
      />
      <ErrorNotice message={error} />
      <label className="check-row">
        <input
          type="checkbox"
          checked={draft.isOpen}
          onChange={(event) => field("isOpen", event.target.checked)}
        />
        Đang nhận hồ sơ
      </label>
      <button className="primary" disabled={busy}>
        {busy ? "Đang lưu…" : "Lưu tin tuyển dụng"}
      </button>
    </form>
  );
}

const statusDescriptions: Record<ApplicationStatus, string> = {
  received: "Hồ sơ mới tiếp nhận, chờ HR sàng lọc.",
  reviewing: "HR đang đọc CV và đối chiếu bằng chứng.",
  shortlisted: "CV có triển vọng, cần trao đổi làm rõ hoặc lưu dự phòng.",
  hired: "Đạt yêu cầu vòng lọc CV, chuyển sang mời phỏng vấn.",
  rejected: "Chưa đáp ứng yêu cầu vị trí trong đợt tuyển này.",
};

const statusOptions = (Object.entries(statuses) as [ApplicationStatus, string][]).map(([value, label]) => ({
  value,
  label,
  description: statusDescriptions[value],
}));

type AnalysisFilter = "all" | ScreeningRecommendation | "processing";

function unmetRequiredCriteria(item: Analysis) {
  const criteria = item.criteria?.length ? item.criteria : item.rubric || [];
  const matches = item.result?.requirementMatches;
  if (!criteria.length || !matches?.length) return [];
  const byId = new Map(matches.map((row) => [row.requirementId, row]));
  return criteria
    .filter((row) => row.importance !== "preferred")
    .map((row) => ({ criterion: row, match: byId.get(row.id) }))
    .filter((entry): entry is { criterion: (typeof criteria)[number]; match: NonNullable<typeof entry.match> } =>
      !!entry.match && entry.match.status !== "met",
    );
}

function RecruiterWorkspace({ job, focusedApplicationId, cache }: { job: Job; focusedApplicationId?: string; cache: RecruiterCache }) {
  const {aiService, aiEnabled} = useAuth();
  const cachePrefix = `${job.id}:${job.revision}:`;
  const applicationPath = (page: number) => `/jobs/${job.id}/applications?page=${page}${focusedApplicationId ? "&applicationId=" + encodeURIComponent(focusedApplicationId) : ""}`;
  const [applications, setApplications] = useState<Page<Application> | null>(
      () => cache.get<Page<Application>>(cachePrefix + applicationPath(1)),
    ),
    [analyses, setAnalyses] = useState<AnalysisPage | null>(() => cache.get<AnalysisPage>(cachePrefix + `/jobs/${job.id}/analyses?page=1&bucket=all`));
  const [page, setPage] = useState(1),
    [rankPage, setRankPage] = useState(1),
    [version, setVersion] = useState(0);
  const [analysisFilter, setAnalysisFilter] = useState<AnalysisFilter>("all"),
    [analysisQuery, setAnalysisQuery] = useState(""),
    [debouncedQuery, setDebouncedQuery] = useState("");
  const [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  const [analysisFeedback, setAnalysisFeedback] = useState<{
    applicationId: string | null;
    state: "sending" | "error" | "done";
    message: string;
  } | null>(null);
  const [applicationLoadError, setApplicationLoadError] = useState("");
  const [analysisLoadError, setAnalysisLoadError] = useState("");
  const [accessDenied, setAccessDenied] = useState("");
  const [refreshingApplications, setRefreshingApplications] = useState(() => !!cache.get<Page<Application>>(cachePrefix + applicationPath(1)));
  const [refreshingAnalyses, setRefreshingAnalyses] = useState(() => !!cache.get<AnalysisPage>(cachePrefix + `/jobs/${job.id}/analyses?page=1&bucket=all`));
  const [files, setFiles] = useState<File[]>([]),
    [authorized, setAuthorized] = useState(false),
    [result, setResult] = useState<Analysis | null>(null);
  const [candidateSearch, setCandidateSearch] = useState<CandidateSearchPage | null>(null);
  const [searchThreshold, setSearchThreshold] = useState("0");
  const candidateSearchId = useId();
  const [textCV, setTextCV] = useState(""),
    [candidateName, setCandidateName] = useState(""),
    [textAuthorized, setTextAuthorized] = useState(false);
  const [names, setNames] = useState<Record<string, string>>({});
  const pendingStatuses = useRef(new Map<string, ApplicationStatus>());
  const statusGeneration = useRef(0);
  const focusedRow = useRef<HTMLElement>(null);
  const scrolledToFocus = useRef(false);
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(analysisQuery.trim());
    }, 200);
    return () => clearTimeout(timer);
  }, [analysisQuery]);
  useEffect(() => {
    if (focusedApplicationId && applications?.items.some(item => item.id === focusedApplicationId) && !scrolledToFocus.current) {
      focusedRow.current?.scrollIntoView({ block: "center" });
      scrolledToFocus.current = true;
    }
  }, [applications, focusedApplicationId]);
  const [savingStatuses, setSavingStatuses] = useState<Record<string, boolean>>({});
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let inFlight = false;
    let delay = 15000;
    const load = async () => {
      if (inFlight || controller.signal.aborted || accessDenied) return;
      if (busy || document.visibilityState === "hidden") { timer = setTimeout(load, 3000); return; }
      inFlight = true;
      const generation = statusGeneration.current;
      const cacheGeneration = cache.currentGeneration();
      const queryParams = new URLSearchParams({ page: String(rankPage), bucket: analysisFilter });
      if (debouncedQuery) queryParams.set("q", debouncedQuery);
      const appsPath = applicationPath(page);
      const analysisPath = `/jobs/${job.id}/analyses?${queryParams.toString()}`;
      try {
        await Promise.allSettled([
          api<Page<Application>>(appsPath, { signal: controller.signal }).then(nextApplications => {
            if (controller.signal.aborted || cacheGeneration !== cache.currentGeneration() || generation !== statusGeneration.current) return;
            const value = { ...nextApplications, items: nextApplications.items.map(item => pendingStatuses.current.has(item.id) ? { ...item, status: pendingStatuses.current.get(item.id)! } : item) };
            cache.set(cachePrefix + appsPath, value, cacheGeneration);
            setApplications(value);
            setRefreshingApplications(false);
            setApplicationLoadError("");
            setNames(previous => ({ ...previous, ...Object.fromEntries(nextApplications.items.map(item => [item.id, item.candidateName])) }));
          }).catch(reason => {
            if (!controller.signal.aborted) { if (reason.status === 401 || reason.status === 403) { cache.clear(); setAccessDenied(reason.message); } setApplicationLoadError(reason.message); setRefreshingApplications(false); }
          }),
          api<AnalysisPage>(analysisPath, { signal: controller.signal }).then(nextAnalyses => {
            if (controller.signal.aborted || cacheGeneration !== cache.currentGeneration() || generation !== statusGeneration.current) return;
            const value = { ...nextAnalyses, items: nextAnalyses.items.map(item => pendingStatuses.current.has(item.applicationId) ? { ...item, applicationStatus: pendingStatuses.current.get(item.applicationId)! } : item) };
            cache.set(cachePrefix + analysisPath, value, cacheGeneration);
            setAnalyses(value);
            setRefreshingAnalyses(false);
            setAnalysisLoadError("");
            delay = aiEnabled !== false && nextAnalyses.counts.pending + nextAnalyses.counts.running > 0 ? 2000 : 15000;
          }).catch(reason => {
            if (!controller.signal.aborted) { if (reason.status === 401 || reason.status === 403) { cache.clear(); setAccessDenied(reason.message); } setAnalysisLoadError(reason.message); setRefreshingAnalyses(false); }
          }),
        ]);
      } finally {
        inFlight = false;
        if (!controller.signal.aborted) timer = setTimeout(load, delay);
      }
    };
    const visible = () => { if (document.visibilityState === "visible") { clearTimeout(timer); void load(); } };
    void load(); document.addEventListener("visibilitychange", visible);
    return () => { controller.abort(); clearTimeout(timer); document.removeEventListener("visibilitychange", visible); };
  }, [job.id, job.revision, page, rankPage, analysisFilter, debouncedQuery, version, busy, aiEnabled, focusedApplicationId, cache, accessDenied]);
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
    cache.clear();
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
      cache.clear();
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
    cache.clear();
    try {
      const application = await api<Application>(
        `/jobs/${job.id}/cv-imports/text`,
        json("POST", { text: textCV, name: candidateName, authorized: textAuthorized }),
      );
      setTextCV("");
      setCandidateName("");
      setTextAuthorized(false);
      setMessage(application.analysis?.status === "completed"
        ? "Đã lưu CV. Kết quả đánh giá đã có ở bên dưới."
        : "Đã lưu CV. Hệ thống sẽ tự gửi nội dung cho AI đánh giá.");
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      cache.clear();
      setBusy(false);
    }
  }
  function renderAnalysisFeedback(applicationId: string | null) {
    if (analysisFeedback?.applicationId !== applicationId) return null;
    if (analysisFeedback.state === "error") return <ErrorNotice message={analysisFeedback.message} />;
    return <p className="muted" role="status">{analysisFeedback.message}</p>;
  }
  async function searchCandidates() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const params = new URLSearchParams({ limit: "20", threshold: String(Number(searchThreshold)) });
      const result = await api<CandidateSearchPage>(
        `/jobs/${encodeURIComponent(job.id)}/candidate-search?${params.toString()}`,
      );
      setCandidateSearch(result);
      if (result.embeddingFailures) {
        setMessage(`${result.embeddingFailures} CV đã đồng ý không thể tạo embedding và đã bị bỏ qua. Kiểm tra cấu hình Jina.`);
      }
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function importCandidate(cvId: string) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api(`/jobs/${encodeURIComponent(job.id)}/candidate-search/${encodeURIComponent(cvId)}/import`,
        { method: "POST" });
      setCandidateSearch(old => old ? {
        ...old,
        items: old.items.map(item => item.cvId === cvId ? { ...item, imported: true } : item),
      } : old);
      setMessage("Đã thêm CV. Phân tích AI chưa được bật vì ứng viên chưa đồng ý.");
      setVersion(value => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function analyze(applicationId: string | null = null) {
    if (aiEnabled === false) {
      setAnalysisFeedback({ applicationId, state: "error", message: "Phân tích AI đang tạm dừng. Hãy kiểm tra cấu hình AI ở máy chủ." });
      return;
    }
    setBusy(true);
    cache.clear();
    setError("");
    setMessage("");
    setAnalysisFeedback({ applicationId, state: "sending", message: "Đang gửi yêu cầu phân tích…" });
    const signal = AbortSignal.timeout(20000);
    try {
      const response = await api<{ skipped: number; items: Analysis[] }>(
        `/jobs/${job.id}/analyses`,
        { ...json("POST", { applicationIds: applicationId ? [applicationId] : [] }), signal },
      );
      const completed = response.items.filter(item => item.status === "completed").length;
      const processing = response.items.filter(item => item.status === "pending" || item.status === "running").length;
      const details = [
        processing ? `Đã xác nhận yêu cầu phân tích cho ${processing} hồ sơ. Tiến độ được cập nhật tự động.` : "",
        completed ? `${completed} hồ sơ dùng lại kết quả đã có. Bạn có thể mở phiếu sàng lọc để xem.` : "",
        response.skipped ? `${response.skipped} hồ sơ chưa đồng ý dùng AI và cần xem thủ công.` : "",
      ].filter(Boolean);
      setAnalysisFeedback({ applicationId, state: "done", message: details.join(" ") || "Không có hồ sơ để phân tích." });
      setVersion((value) => value + 1);
    } catch (reason) {
      const message = signal.aborted
        ? "Máy chủ chưa phản hồi. Hãy kiểm tra trạng thái hồ sơ trước khi thử lại."
        : reason instanceof TypeError
          ? "Không kết nối được máy chủ. Hãy kiểm tra kết nối rồi thử lại."
          : (reason as Error).message;
      setAnalysisFeedback({ applicationId, state: "error", message });
    } finally {
      cache.clear();
      setBusy(false);
    }
  }
  function applyApplicationStatus(id: string, nextStatus: ApplicationStatus) {
    setApplications(old => old ? { ...old, items: old.items.map(item => item.id === id ? { ...item, status: nextStatus } : item) } : old);
    setAnalyses(old => old ? { ...old, items: old.items.map(item => item.applicationId === id ? { ...item, applicationStatus: nextStatus } : item) } : old);
  }
  async function status(id: string, value: ApplicationStatus) {
    const previous = applications?.items.find(item => item.id === id)?.status
      ?? analyses?.items.find(item => item.applicationId === id)?.applicationStatus;
    if (!previous || previous === value || pendingStatuses.current.has(id)) return;
    cache.clear();
    pendingStatuses.current.set(id, value); statusGeneration.current++;
    setSavingStatuses(old => ({ ...old, [id]: true })); setError(""); setMessage("");
    applyApplicationStatus(id, value);
    try {
      const saved = await api<Application>(`/applications/${id}/status`, { ...json("PATCH", { status: value }), signal: AbortSignal.timeout(20000) });
      applyApplicationStatus(id, saved.status);
      setMessage("Đã lưu trạng thái hồ sơ.");
    } catch (reason) {
      applyApplicationStatus(id, previous);
      setError(`Chưa xác nhận được thay đổi trạng thái: ${(reason as Error).message}`);
    } finally {
      cache.clear();
      pendingStatuses.current.delete(id); statusGeneration.current++;
      setSavingStatuses(old => ({ ...old, [id]: false }));
      setVersion(old => old + 1);
    }
  }
  const activeResult = result
    ? (analyses?.items.find(item => item.id === result.id)
      || applications?.items.find(item => item.analysis?.id === result.id)?.analysis
      || result)
    : null;
  const activeApp = activeResult ? applications?.items.find(item => item.id === activeResult.applicationId) : undefined;
  const activeStatus = activeResult?.applicationStatus ?? activeApp?.status;
  const activeCvId = activeResult?.cvId ?? activeApp?.cv.id;
  const activeCandidateName = activeResult
    ? (activeResult.candidateName || activeApp?.candidateName || names[activeResult.applicationId] || "Hồ sơ")
    : "";
  if (accessDenied) return <ErrorNotice message={accessDenied} />;
  return (
    <div className="workspace-stack">
      <header className="panel job-context">
        <div className="job-context-meta">
          <span className="job-status" data-open={job.isOpen}>{jobStatus(job)}</span>
          <span className="muted">Phiên bản yêu cầu {job.revision}</span>
        </div>
        <h2>{job.title}</h2>
        <p className="muted">
          {job.rubric?.length
            ? `Bộ tiêu chí HR đã xác nhận · ${job.rubric.length} tiêu chí (${job.rubric.filter(r => r.importance !== "preferred").length} bắt buộc, ${job.rubric.filter(r => r.importance === "preferred").length} ưu tiên)`
            : `Sàng lọc tự động từ JD · ${job.criteria?.length || job.requirements.length} tiêu chí`}
        </p>
      </header>
      <RecruitmentInsights jobId={job.id} revision={job.revision} version={version} cache={cache} onAccessDenied={setAccessDenied} />
      <section className="panel" aria-labelledby="recruiter-intake-heading">
        <h2 id="recruiter-intake-heading">Nhập CV</h2>
        {!job.isOpen && <p className="notice">Tin đã đóng nên không nhận thêm CV. Bạn vẫn có thể phân tích, xem xét và cập nhật trạng thái các hồ sơ hiện có.</p>}
        <div className="recruiter-intake">
        <form className="stack-form" onSubmit={importFiles} aria-busy={busy}>
          <h3>Tải tệp CV</h3>
          <FilePicker label="Nhập CV từ máy tính (tối đa 10 file)" multiple disabled={busy || !job.isOpen} onFiles={setFiles} files={files} />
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
              disabled={busy || !job.isOpen}
              onChange={(event) => setAuthorized(event.target.checked)}
            />
            <span>
              Tôi có quyền sử dụng các CV này và được phép gửi nội dung đến AI để đánh giá.
            </span>
          </label>
          <button className="secondary" disabled={busy || !job.isOpen || !files.length}>
            {busy ? "Đang xử lý…" : "Tải lên và phân tích"}
          </button>
        </form>
        <form className="stack-form" onSubmit={importText} aria-busy={busy}>
          <h3>Nhập trực tiếp nội dung CV</h3>
          <label>
            Tên ứng viên
            <input type="text" required maxLength={200} value={candidateName} disabled={busy || !job.isOpen} onChange={(event) => setCandidateName(event.target.value)} />
          </label>
          <label>
            Nội dung CV
            <textarea required rows={8} value={textCV} disabled={busy || !job.isOpen} onChange={(event) => setTextCV(Array.from(event.target.value).slice(0, 30000).join(""))} placeholder="Dán hoặc nhập nội dung CV tại đây" />
            <small>{Array.from(textCV).length}/30.000 ký tự · Tối thiểu 30 ký tự</small>
          </label>
          <label className="check-row">
            <input type="checkbox" required checked={textAuthorized} disabled={busy || !job.isOpen} onChange={(event) => setTextAuthorized(event.target.checked)} />
            <span>Tôi có quyền sử dụng CV này và được phép gửi nội dung đến {aiService} để đánh giá.</span>
          </label>
          <button className="secondary" disabled={busy || !job.isOpen}>{busy ? "Đang xử lý…" : "Gửi nội dung CV để phân tích"}</button>
        </form>
        </div>
      </section>
      <ErrorNotice message={error} />
      {message && (
        <p className="success-note" role="status">
          {message}
        </p>
      )}
      <section className="panel candidate-search" aria-labelledby={`${candidateSearchId}-title`}>
        <div className="candidate-search-header">
          <div className="candidate-search-copy">
            <h2 id={`${candidateSearchId}-title`}>Tìm CV tương đồng</h2>
            <p className="muted">
              Tìm tối đa 20 CV có nội dung sát với yêu cầu tuyển dụng.
            </p>
          </div>
          <form
            className="candidate-search-form"
            onSubmit={(event) => {
              event.preventDefault();
              if (!busy) void searchCandidates();
            }}
          >
            <label htmlFor={`${candidateSearchId}-threshold`}>
              Ngưỡng tương đồng
            </label>
            <input
              id={`${candidateSearchId}-threshold`}
              type="number"
              min="-1"
              max="1"
              step="any"
              placeholder="0"
              value={searchThreshold}
              disabled={busy}
              aria-describedby={`${candidateSearchId}-hint`}
              onChange={(event) => setSearchThreshold(event.target.value)}
            />
            <button type="submit" className="secondary" disabled={busy}>
              {busy ? "Đang tìm…" : "Tìm CV"}
            </button>
            <small id={`${candidateSearchId}-hint`}>
              Từ −1 đến 1. Ngưỡng cao hơn lọc chặt hơn.
            </small>
          </form>
        </div>
        {candidateSearch && (
          <div className="candidate-search-results">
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
          </div>
        )}
      </section>
      <section className="panel">
        <div className="panel-heading">
          <h2>Kết quả phân tích AI</h2>
          <div className="button-row">
            <button
              className="secondary"
              disabled={busy || !applications?.total}
              onClick={() => void analyze()}
            >
              {analysisFeedback?.applicationId === null && analysisFeedback.state === "sending" ? "Đang gửi…" : "Phân tích / thử lại"}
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
        {renderAnalysisFeedback(null)}
        {applications?.total === 0 && <p className="muted">Thêm hoặc nhận hồ sơ trước khi phân tích.</p>}
        <p className="muted">Phân tích/thử lại xử lý hồ sơ được phép dùng AI. Kết quả cùng CV, JD, model và phiên bản sàng lọc được dùng lại để tiết kiệm lượt.</p>
        {refreshingAnalyses && <p className="muted" role="status">Đang cập nhật kết quả đã tải…</p>}
        <ErrorNotice message={analysisLoadError} />
        {!analyses && !analysisLoadError && <div className="section-loading analysis-loading" role="status">Đang tải kết quả phân tích…</div>}
        {analyses && (
          <>
            <div className="stats-grid" role="group" aria-label="Lọc theo kết quả sàng lọc">
              {(["interview", "clarify", "hold"] as ScreeningRecommendation[]).map((key) => (
                <button
                  type="button"
                  className="stat stat-filter"
                  key={key}
                  aria-pressed={analysisFilter === key}
                  onClick={() => {
                    setAnalysisFilter(old => old === key ? "all" : key);
                    setRankPage(1);
                  }}
                >
                  <strong>{analyses.recommendationCounts?.[key] ?? 0}</strong>
                  <span>{recommendationLabels[key]}</span>
                </button>
              ))}
              <button
                type="button"
                className="stat stat-filter"
                aria-pressed={analysisFilter === "processing"}
                onClick={() => {
                  setAnalysisFilter(old => old === "processing" ? "all" : "processing");
                  setRankPage(1);
                }}
              >
                <strong>{analyses.counts.pending + analyses.counts.running + analyses.counts.failed}</strong>
                <span>Chờ xử lý / Xem thủ công</span>
              </button>
            </div>
            <div className="ai-filter-bar">
              <input
                type="search"
                aria-label="Tìm ứng viên hoặc kỹ năng trong kết quả AI"
                placeholder="Tìm theo tên hồ sơ, kỹ năng hoặc tóm tắt…"
                value={analysisQuery}
                onChange={(event) => {
                  setAnalysisQuery(event.target.value);
                  setRankPage(1);
                }}
              />
              {(analysisFilter !== "all" || analysisQuery.trim() !== "") && (
                <button
                  type="button"
                  className="text-button"
                  onClick={() => {
                    setAnalysisFilter("all");
                    setAnalysisQuery("");
                    setRankPage(1);
                  }}
                >
                  Xem tất cả ({analyses.unfilteredTotal ?? analyses.total})
                </button>
              )}
            </div>
            <div className="table-wrap">
              <table className="ai-results-table">
                <colgroup>
                  <col style={{ width: "40%" }} />
                  <col style={{ width: "20%" }} />
                  <col style={{ width: "18%" }} />
                  <col style={{ width: "22%" }} />
                </colgroup>
                <thead>
                  <tr>
                    <th>Hồ sơ &amp; Tóm tắt</th>
                    <th>Đề xuất của AI</th>
                    <th>Tiêu chí đạt</th>
                    <th>Tiến độ hồ sơ</th>
                  </tr>
                </thead>
                <tbody>
                  {analyses.items.map((item) => {
                    const req = item.screeningSummary?.required;
                    const pref = item.screeningSummary?.preferred;
                    const ratio = item.screeningSummary
                      ? [
                          req && req.total ? `${req.met}/${req.total} bắt buộc` : "",
                          pref && pref.total ? `${pref.met}/${pref.total} ưu tiên` : "",
                        ].filter(Boolean).join(" · ")
                      : "—";
                    const candidateLabel = item.candidateName || names[item.applicationId] || "Hồ sơ";
                    const gaps = unmetRequiredCriteria(item);
                    const appStatus = item.applicationStatus
                      ?? applications?.items.find(app => app.id === item.applicationId)?.status;
                    return (
                      <tr key={item.id}>
                        <td className="ai-summary-cell">
                          <button
                            type="button"
                            className="ai-summary-trigger"
                            onClick={() => setResult(item)}
                            title="Bấm để xem phiếu sàng lọc chi tiết"
                          >
                            <strong>{candidateLabel}</strong>
                            {item.result?.summary && (
                              <p className="ai-row-summary">{item.result.summary}</p>
                            )}
                            {!!item.result?.extractedSkills?.length && (
                              <div className="ai-row-skills">
                                {item.result.extractedSkills.slice(0, 3).map((skill, idx) => (
                                  <span key={idx}>{skill}</span>
                                ))}
                                {item.result.extractedSkills.length > 3 && (
                                  <span>+{item.result.extractedSkills.length - 3}</span>
                                )}
                              </div>
                            )}
                          </button>
                        </td>
                        <td>
                          <div className="ai-status-stack">
                            {item.status === "completed" && item.recommendation ? (
                              <span className={`pill ${item.recommendation}`}>
                                {recommendationLabels[item.recommendation]}
                              </span>
                            ) : (
                              <span className={`pill ${item.status}`}>
                                {analysisStatuses[item.status]}
                              </span>
                            )}
                            {item.status !== "failed" && item.error && (
                              <small className="error-inline">{item.error}</small>
                            )}
                          </div>
                        </td>
                        <td>
                          <span>{ratio || "—"}</span>
                          {gaps.length > 0 && (
                            <div className="ai-row-gaps" aria-label="Tiêu chí bắt buộc chưa đáp ứng">
                              {gaps.slice(0, 2).map(({ criterion, match }) => (
                                <span
                                  key={criterion.id}
                                  className={`gap-chip ${match.status}`}
                                  title={`${criterion.text} (${match.status})`}
                                >
                                  {criterion.text}
                                </span>
                              ))}
                              {gaps.length > 2 && <span className="gap-more">+{gaps.length - 2}</span>}
                            </div>
                          )}
                        </td>
                        <td>
                          {appStatus ? (
                            <div className="application-status-control">
                              <ChoiceSelect
                                compact
                                menuTitle="Tiến độ xử lý hồ sơ"
                                disabled={!!savingStatuses[item.applicationId]}
                                label={`Tiến độ ${candidateLabel} (bảng AI)`}
                                value={appStatus}
                                onChange={value => void status(item.applicationId, value as ApplicationStatus)}
                                options={statusOptions}
                              />
                              {savingStatuses[item.applicationId] && <small aria-live="polite">Đang lưu thay đổi…</small>}
                            </div>
                          ) : (
                            "—"
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {!analyses.items.length && (
              <p className="muted">
                {analysisFilter !== "all" || debouncedQuery
                  ? "Không có hồ sơ phù hợp bộ lọc hiện tại."
                  : "Chưa có phân tích cho phiên bản yêu cầu hiện tại."}
              </p>
            )}
            <Pager data={analyses} onPage={setRankPage} />
          </>
        )}
      </section>
      <section className="panel recruiter-applications">
        <h2>Hồ sơ nhận được</h2>
        {focusedApplicationId && <a className="text-button" href="#/recruiter">Xem tất cả hồ sơ</a>}
        <p className="muted">Tiến độ sàng lọc do nhà tuyển dụng cập nhật: chờ sàng lọc → đang rà soát → hồ sơ tiềm năng → mời phỏng vấn hoặc chưa phù hợp. Lựa chọn này được lưu vào hồ sơ và ứng viên xem được trong lịch sử; AI không tự thay đổi trạng thái.</p>
        {refreshingApplications && <p className="muted" role="status">Đang cập nhật hồ sơ đã tải…</p>}
        <ErrorNotice message={applicationLoadError} />
        {!applications && !applicationLoadError && <div className="section-loading applications-loading" role="status">Đang tải hồ sơ…</div>}
        {applications && (
          <>
            {focusedApplicationId && applications.items.length === 0 && <p>Không tìm thấy hồ sơ.</p>}
            {applications.items.map((item) => (
              <article className="applicant-row" key={item.id} ref={item.id === focusedApplicationId ? focusedRow : undefined}>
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
                  <div className="application-status-control"><ChoiceSelect compact menuTitle="Tiến độ xử lý hồ sơ" disabled={!!savingStatuses[item.id]} label={`Trạng thái ${item.candidateName}`} value={item.status} onChange={value => void status(item.id, value as ApplicationStatus)} options={statusOptions} />{savingStatuses[item.id] && <small aria-live="polite">Đang lưu thay đổi…</small>}</div>
                </div>
                {item.cover && <p className="cover-text">{item.cover}</p>}
                <div className="button-row">
                  {item.analysis && <button className="text-button" onClick={() => setResult(item.analysis)}>Xem phiếu sàng lọc</button>}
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
                      onClick={() => void analyze(item.id)}
                    >
                      {analysisFeedback?.applicationId === item.id && analysisFeedback.state === "sending"
                        ? "Đang gửi…"
                        : item.analysis?.stale
                        ? "Phân tích lại yêu cầu mới"
                        : "Phân tích / thử lại"}
                    </button>
                  ) : (
                    <span className="muted">
                      Không đồng ý AI · xem xét thủ công
                    </span>
                  )}
                </div>
                {renderAnalysisFeedback(item.id)}
                {item.analysis && !item.analysis.stale && item.analysis.status === "failed" && (
                  <p className="notice"><strong>{analysisStatuses.failed}.</strong> {item.analysis.manualReview?.message || manualReviewMessage}</p>
                )}
                {item.analysis && !item.analysis.stale && (item.analysis.status === "pending" || item.analysis.status === "running") && (
                  <p className="muted">{analysisStatuses[item.analysis.status]}</p>
                )}
                {item.analysis?.stale && (
                  <p className="notice">
                    Kết quả cũ thuộc yêu cầu v{item.analysis.revision} hoặc cấu hình AI trước đó;
                    cần đánh giá lại để dùng trong bảng xếp hạng hiện tại.
                  </p>
                )}
              </article>
            ))}
            {!focusedApplicationId && !applications.items.length && (
              <p className="muted">
                Chưa có hồ sơ. Bạn có thể nhập CV hoặc chia sẻ tin tuyển dụng.
              </p>
            )}
            <Pager data={applications} onPage={setPage} />
          </>
        )}
      </section>
      {activeResult && (
        <Modal title="Phiếu sàng lọc CV" onClose={() => setResult(null)}>
          <div className="modal-quick-actions">
            <div>
              <span className="section-kicker">ỨNG VIÊN</span>
              <strong>{activeCandidateName}</strong>
            </div>
            <div className="button-row">
              {activeStatus && (
                <div className="application-status-control">
                  <ChoiceSelect
                    compact
                    menuTitle="Tiến độ xử lý hồ sơ"
                    disabled={!!savingStatuses[activeResult.applicationId]}
                    label="Tiến độ hồ sơ"
                    value={activeStatus}
                    onChange={value => void status(activeResult.applicationId, value as ApplicationStatus)}
                    options={statusOptions}
                  />
                </div>
              )}
              {activeCvId && (
                <button
                  type="button"
                  className="secondary"
                  onClick={() =>
                    void downloadCV(activeCvId).catch((reason) =>
                      setError(reason.message),
                    )
                  }
                >
                  Tải CV
                </button>
              )}
            </div>
          </div>
          <AnalysisDetail item={activeResult} />
          <AIVerification key={activeResult.id} item={activeResult} onSaved={() => { cache.clear(); setVersion(value => value + 1); }} />
        </Modal>
      )}
    </div>
  );
}

function AIServiceStatus() {
  const { aiService } = useAuth();
  const [status, setStatus] = useState<{ enabled: boolean; used: number; limit: number; remaining: number } | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    const load = () => {
      if (document.visibilityState === "hidden") return;
      void api<NonNullable<typeof status>>("/me/ai-status", { signal: controller.signal })
        .then(value => { setStatus(value); setError(""); })
        .catch(reason => { if (reason.name !== "AbortError") setError(reason.message); });
    };
    load();
    const timer = setInterval(load, 15_000);
    return () => { controller.abort(); clearInterval(timer); };
  }, []);
  if (!status) return <aside className="service-status" aria-label="Trạng thái phân tích AI" aria-busy={!error}>
    {error ? <ErrorNotice message={`Không tải được hạn mức AI: ${error}`} /> : <><div><strong>Đang tải trạng thái phân tích AI…</strong><p><span className="loading-bar" aria-hidden="true">{aiService} đối chiếu tiêu chí bắt buộc, ưu tiên và gợi ý câu hỏi phỏng vấn. Xem bằng chứng trước khi chọn ứng viên.</span></p></div><div className="quota" aria-hidden="true"><strong><span className="loading-bar">0/0</span></strong> lượt còn lại<p>Hạn mức chung · đặt lại lúc 00:00 UTC</p></div></>}
  </aside>;
  return <aside className="service-status" data-paused={!status.enabled || !status.remaining} aria-label="Trạng thái phân tích AI">
    <div><strong>{status.enabled ? (status.remaining ? "Đã bật phân tích AI" : "Đã dùng hết hạn mức AI hôm nay") : "Phân tích AI đang tạm dừng"}</strong>
      <p>{status.enabled ? `${aiService} đối chiếu tiêu chí bắt buộc, ưu tiên và gợi ý câu hỏi phỏng vấn. Xem bằng chứng trước khi chọn ứng viên.` : "Hồ sơ vẫn được lưu để xem xét thủ công. Cần cấu hình dịch vụ và bật worker để xử lý AI."}</p>
      {error && <ErrorNotice message={`Không tải được hạn mức AI: ${error}`} />}
    </div>
    <div className="quota"><strong>{status.remaining}/{status.limit}</strong> lượt còn lại<p>Hạn mức chung · đặt lại lúc 00:00 UTC</p></div>
  </aside>;
}

function AnalysisDetail({ item }: { item: Analysis }) {
  const criteria = item.criteria?.length ? item.criteria : item.rubric || [];
  const criteriaById = new Map(criteria.map((c) => [c.id, c.text]));
  const req = item.screeningSummary?.required;
  const pref = item.screeningSummary?.preferred;
  return (
    <div className="analysis-detail">
      <p className="muted">
        {item.model} · {item.promptVersion} · Yêu cầu v{item.revision} ·{" "}
        {dateLabel(item.updatedAt)}
      </p>
      {item.status !== "failed" && <ErrorNotice message={item.error || ""} />}
      {item.status === "failed" && (item.error || item.debugOutput) && (
        <details>
          <summary>Chi tiết kỹ thuật</summary>
          {item.error && <p>{item.error}</p>}
          {item.debugOutput && <pre className="analysis-debug-output">{item.debugOutput}</pre>}
        </details>
      )}
      {item.result ? (
        <>
          <div className={`screening-banner ${item.recommendation || "clarify"}`}>
            <div className="screening-banner-top">
              <span className="section-kicker">ĐỀ XUẤT SÀNG LỌC</span>
              {item.recommendation && (
                <span className={`pill ${item.recommendation}`}>
                  {recommendationLabels[item.recommendation]}
                </span>
              )}
            </div>
            {item.screeningSummary?.reason && (
              <p className="screening-reason">{item.screeningSummary.reason}</p>
            )}
            {item.screeningSummary && (
              <div className="rec-summary-strip">
                {req && req.total > 0 && (
                  <span>Bắt buộc: {req.met}/{req.total} đạt · {req.partial} một phần</span>
                )}
                {pref && pref.total > 0 && (
                  <span>Ưu tiên: {pref.met}/{pref.total} đạt · {pref.partial} một phần</span>
                )}
              </div>
            )}
            <p className="review-note">
              Kết quả sàng lọc được tổng hợp theo quy tắc cố định từ bằng chứng trong CV. Quyết định tuyển dụng luôn thuộc về HR.
            </p>
          </div>
          <section>
            <h3>Tóm tắt nhanh cho HR</h3>
            <p>{item.result.summary}</p>
            <p>
              <strong>Kỹ năng trích xuất từ CV:</strong>{" "}
              {item.result.extractedSkills.join(", ") || "Chưa xác định"}
            </p>
          </section>
          <div className="screening-scan-grid">
            <section className="screening-card strengths">
              <h3>Điểm mạnh nổi bật</h3>
              {item.result.strengths?.length ? (
                <ul>
                  {item.result.strengths.map((value, index) => (
                    <li key={index}>{value}</li>
                  ))}
                </ul>
              ) : (
                <p className="muted">Chưa ghi nhận điểm mạnh nổi bật.</p>
              )}
            </section>
            <section className="screening-card concerns">
              <h3>Điểm cần lưu ý / Rủi ro</h3>
              {item.result.concerns?.length ? (
                <ul>
                  {item.result.concerns.map((value, index) => (
                    <li key={index}>{value}</li>
                  ))}
                </ul>
              ) : (
                <p className="muted">Chưa ghi nhận rủi ro cần lưu ý.</p>
              )}
            </section>
          </div>
          <RequirementResults item={item} />
          <section className="interview-questions">
            <span className="section-kicker">GỢI Ý TRAO ĐỔI</span>
            <h3>Câu hỏi phỏng vấn / Phone-screen</h3>
            {item.result.interviewQuestions?.length ? (
              <ol>
                {item.result.interviewQuestions.map((q, index) => (
                  <li key={index}>
                    <strong>{q.question}</strong>
                    <p className="muted">
                      Mục đích: {q.purpose}
                      {q.requirementId && criteriaById.has(q.requirementId)
                        ? ` · Liên quan: ${criteriaById.get(q.requirementId)}`
                        : ""}
                    </p>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="muted">Không có câu hỏi xác minh bổ sung.</p>
            )}
          </section>
        </>
      ) : item.status === "failed" ? (
        <section>
          <h3>{analysisStatuses.failed}</h3>
          <p>{item.manualReview?.message || manualReviewMessage}</p>
          {criteria.length > 0 && <ul>{criteria.map(criterion => <li key={criterion.id}>{criterion.text}</li>)}</ul>}
        </section>
      ) : (
        <p className="muted">{analysisStatuses[item.status]}. Kết quả sẽ xuất hiện sau khi xử lý hoàn tất.</p>
      )}
    </div>
  );
}
