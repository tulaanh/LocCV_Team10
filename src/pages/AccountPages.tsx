import { CareerProfilePanel } from "../components/CareerProfilePanel";
import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "../auth";
import { ErrorNotice, Loading, Pager, Modal } from "../components/Common";
import { api, downloadCV, json } from "../lib/api";
import {
  analysisStatuses,
  dateLabel,
} from "../lib/format";
import { CompanyEditor } from "../components/CompanyEditor";
import type { Application, Page, Company, CV } from "../types";

function ApplicationProgress({ item }: { item: Application }) {
  const steps = [
    ["received", "Chờ sàng lọc"], ["reviewing", "Đang rà soát"],
    ["shortlisted", "Hồ sơ tiềm năng"],
    item.status === "rejected" ? ["rejected", "Chưa phù hợp"] : ["hired", "Mời phỏng vấn"],
  ];
  return <ol className="application-progress" aria-label="Tiến độ xét duyệt">
    {steps.map(([step, label]) => {
      const current = item.status === step;
      const reached = current || item.reachedStatuses?.some(status => status === step);
      return <li key={step} aria-current={current ? "step" : undefined}
        className={reached ? step === "rejected" ? "declined" : "reached" : undefined}>
        <span aria-hidden="true">{current ? step === "rejected" ? "×" : "●" : reached ? "✓" : "○"}</span>
        {label}
      </li>;
    })}
  </ol>;
}

export function HistoryPage({ applicationId }: { applicationId?: string }) {
  const { aiEnabled } = useAuth();
  const [data, setData] = useState<Page<Application> | null>(null),
    [page, setPage] = useState(1),
    [version, setVersion] = useState(0),
    [withdrawing, setWithdrawing] = useState<Application | null>(null),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState(""),
    [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    let inFlight = false;
    let timer: ReturnType<typeof setTimeout>;
    let delay = 15000;
    const load = () => {
      if (inFlight || controller.signal.aborted) return;
      if (document.visibilityState === "hidden") { timer = setTimeout(load, 3000); return; }
      inFlight = true;
      return api<Page<Application>>(`/me/applications?page=${page}${applicationId ? "&applicationId=" + encodeURIComponent(applicationId) : ""}`, { signal: controller.signal })
        .then((result) => {
          if (!controller.signal.aborted) {
            setData(result);
            setError("");
            delay = aiEnabled !== false && result.items.some(item => item.analysis && ["pending", "running"].includes(item.analysis.status)) ? 2000 : 15000;
          }
        })
        .catch((reason) => {
          if (!controller.signal.aborted && reason.name !== "AbortError") setError(reason.message);
        }).finally(() => { inFlight = false; if (!controller.signal.aborted) timer = setTimeout(load, delay); });
    };
    void load();
    const visible = () => { if (document.visibilityState === "visible") { clearTimeout(timer); void load(); } };
    document.addEventListener("visibilitychange", visible);
    return () => {
      controller.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [page, aiEnabled, applicationId, version]);
  async function withdraw(item: Application) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api(`/applications/${item.id}`, { method: "DELETE" });
      setWithdrawing(null);
      setData((old) => old ? {
        ...old,
        items: old.items.filter((row) => row.id !== item.id),
        total: Math.max(0, old.total - 1),
      } : old);
      setMessage("Đã rút hồ sơ ứng tuyển.");
      if (applicationId === item.id) {
        window.location.hash = "#/history";
      } else {
        if (data?.items.length === 1 && page > 1) setPage(page - 1);
        setVersion((value) => value + 1);
      }
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="workspace container history-page">
      <header className="workspace-heading">
        <div><h1>Hồ sơ đã nộp</h1><p className="muted">Theo dõi tiến độ xét duyệt và kết quả phân tích của từng hồ sơ.</p></div>
        <a className="secondary" href={applicationId ? "#/history" : "#/"}>{applicationId ? "Xem tất cả hồ sơ đã nộp" : "Tìm việc làm"}</a>
      </header>
      <ErrorNotice message={error} />
      {message && <p className="success-note" role="status">{message}</p>}
      {!data && !error && <Loading />}
      {data && (
        <>
          <div className="application-list">
            {data.items.map((item) => (
              <article className="panel history-card" key={item.id}>
                <div className="panel-heading">
                  <div>
                    <a href={`#/jobs/${item.jobId}`}>
                      <h2>{item.jobTitle}</h2>
                    </a>
                    <p className="muted">Đã nộp {dateLabel(item.createdAt)}</p>
                  </div>

                </div>
                <ApplicationProgress item={item} />
                <div className="history-file">
                <p><span className="cv-document-icon" aria-hidden="true">CV</span> <span>{item.cv.filename}</span></p>
                <div className="button-row">
                  <button
                    type="button"
                    className="secondary"
                    onClick={() =>
                      void downloadCV(item.cv.id).catch((reason) =>
                        setError(reason.message),
                      )
                    }
                  >
                    Tải CV
                  </button>
                  <button
                    type="button"
                    className="danger-secondary"
                    disabled={busy}
                    onClick={() => {
                      setError("");
                      setMessage("");
                      setWithdrawing(item);
                    }}
                  >
                    Rút hồ sơ
                  </button>
                </div>
                </div>
                <p className="muted">
                  {!item.aiConsent
                    ? "Bạn đã chọn xem xét thủ công."
                    : item.analysis?.stale
                      ? "Yêu cầu hoặc cấu hình AI đã thay đổi, kết quả cũ cần đánh giá lại."
                      : item.analysis?.status === "failed"
                        ? "Hồ sơ đã gửi và cần nhà tuyển dụng xem xét thủ công."
                      : item.analysis
                        ? `AI: ${analysisStatuses[item.analysis.status]}`
                        : "Chưa có kết quả AI."}
                </p>
                {item.analysis?.status !== "failed" && item.analysis?.error && (
                  <ErrorNotice message={item.analysis.error} />
                )}
              </article>
            ))}
          </div>
          {!data.items.length && (
            <div className="empty">
              <h2>{applicationId ? "Không tìm thấy hồ sơ" : "Bạn chưa nộp hồ sơ"}</h2>
              <p>{applicationId ? "Quay lại danh sách để xem các hồ sơ hiện có." : "Tìm việc làm phù hợp rồi gửi CV trực tiếp đến nhà tuyển dụng."}</p>
            </div>
          )}
          <Pager data={data} onPage={setPage} />
        </>
      )}
      {withdrawing && (
        <Modal
          title="Xác nhận rút hồ sơ"
          onClose={() => {
            if (!busy) setWithdrawing(null);
          }}
        >
          <p>
            Bạn có chắc muốn rút hồ sơ ứng tuyển vị trí <strong>{withdrawing.jobTitle}</strong> ({withdrawing.cv.filename})?
          </p>
          <p className="muted">
            Hồ sơ và kết quả sàng lọc AI gắn với lần nộp này sẽ bị xóa khỏi danh sách của nhà tuyển dụng. File CV đã tải vẫn được lưu riêng tư.
          </p>
          <div className="button-row modal-actions">
            <button
              type="button"
              className="secondary"
              disabled={busy}
              onClick={() => setWithdrawing(null)}
            >
              Hủy
            </button>
            <button
              type="button"
              className="danger-primary"
              disabled={busy}
              onClick={() => void withdraw(withdrawing)}
            >
              {busy ? "Đang rút…" : "Xác nhận rút hồ sơ"}
            </button>
          </div>
        </Modal>
      )}
    </main>
  );
}

export function ProfilePage({ onCompanyChange, careerFocus = false }: { onCompanyChange: () => void; careerFocus?: boolean }) {
  const { user, refresh, recommendationsEnabled } = useAuth();
  const candidate = user?.role === "candidate";
  const [draft, setDraft] = useState({ name: user?.name || "", phone: user?.phone || "", headline: user?.headline || "", location: user?.location || "", bio: user?.bio || "" });
  const [error, setError] = useState(""), [message, setMessage] = useState(""), [busy, setBusy] = useState(false);
  const [company, setCompany] = useState<Company | null>(null), [companyLoaded, setCompanyLoaded] = useState(false), [editingCompany, setEditingCompany] = useState(false);
  const [cvs, setCVs] = useState<CV[]>([]);
  const [cvBusy, setCVBusy] = useState<string | null>(null);
  useEffect(() => {
    setDraft({ name: user?.name || "", phone: user?.phone || "", headline: user?.headline || "", location: user?.location || "", bio: user?.bio || "" });
  }, [user?.id]);
  useEffect(() => {
    if (user?.role !== "recruiter") return;
    const controller = new AbortController();
    void api<Company | null>("/me/company", { signal: controller.signal }).then(value => { setCompany(value); setCompanyLoaded(true); }).catch(reason => { if (reason.name !== "AbortError") setError(reason.message); });
    return () => controller.abort();
  }, [user?.role, user?.id]);
  useEffect(() => {
    if (user?.role !== "candidate") return;
    const controller = new AbortController();
    void api<{ items: CV[] }>("/cvs", { signal: controller.signal })
      .then(result => setCVs(result.items))
      .catch(reason => { if (reason.name !== "AbortError") setError(reason.message); });
    return () => controller.abort();
  }, [user?.role, user?.id]);
  function field(key: keyof typeof draft, value: string) { setDraft(old => ({ ...old, [key]: value })); setMessage(""); }
  async function save(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    try { await api("/me", json("PATCH", draft)); await refresh(); setMessage("Đã cập nhật hồ sơ."); }
    catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }
  async function toggleCVDiscoverability(cv: CV) {
    setCVBusy(cv.id);
    setError("");
    setMessage("");
    try {
      const updated = await api<CV>(`/cvs/${encodeURIComponent(cv.id)}/discoverability`,
        json("PATCH", { discoverable: !cv.discoverable }));
      setCVs(old => old.map(item => item.id === updated.id ? updated : item));
      setMessage(updated.discoverable ? "Nhà tuyển dụng có thể tìm thấy CV này." : "Đã tắt khả năng tìm thấy CV.");
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setCVBusy(null);
    }
  }
  return <main className="workspace container account-profile">
    <header className="profile-hero">
      <span className="profile-avatar" aria-hidden="true">{(user?.name || user?.email || "CV").split(/\s+/).slice(0, 2).map(word => word[0]).join("").toUpperCase()}</span>
      <div><h1>{candidate ? "Hồ sơ ứng viên" : "Hồ sơ nhà tuyển dụng"}</h1><p>{candidate ? "Cập nhật chuyên môn và thông tin liên hệ của bạn." : "Quản lý thông tin người phụ trách và doanh nghiệp."}</p></div>
      <a className="secondary" href={candidate ? "#/history" : "#/recruiter"}>{candidate ? "Theo dõi ứng tuyển ↗" : "Đến không gian tuyển dụng ↗"}</a>
    </header>
    <ErrorNotice message={error} />{message && <p className="success-note" role="status">{message}</p>}
    <div className="account-layout">
    <aside className="profile-sidebar panel">
      <h2>{user?.name || "Tài khoản của bạn"}</h2>
      <p className="profile-email">{user?.email}</p>
      <span className="profile-role">{candidate ? "Ứng viên" : "Nhà tuyển dụng"}</span>
      <nav aria-label="Lối tắt tài khoản">
        {candidate ? <><a href="#/">Khám phá việc làm ↗</a><a href="#/saved">Việc làm đã lưu ↗</a></> : <>
          <a href="#/recruiter">Quản lý tin và hồ sơ ↗</a>
          <button type="button" className="text-button" disabled={!companyLoaded} onClick={() => setEditingCompany(true)}>Cập nhật doanh nghiệp ↗</button>
        </>}
        <a href="#/privacy">Quyền riêng tư và dữ liệu ↗</a>
      </nav>
    </aside>
    <div className="profile-main">
    {candidate && careerFocus && <CareerProfilePanel recommendationsEnabled={recommendationsEnabled} />}
    <section className="panel">
      <h2>{candidate ? "Thông tin và chuyên môn" : "Thông tin người phụ trách"}</h2>
      <form className="stack-form" onSubmit={save} aria-busy={busy}>
        <div className="form-grid">
          <label>Họ và tên<input required maxLength={120} autoComplete="name" value={draft.name} onChange={e => field("name", e.target.value)} /></label>
          <label>Số điện thoại<input type="tel" maxLength={40} autoComplete="tel" value={draft.phone} onChange={e => field("phone", e.target.value)} /></label>
        </div>
        <label>{candidate ? "Vị trí mong muốn / chuyên môn" : "Chức danh / bộ phận"}<input maxLength={160} value={draft.headline} onChange={e => field("headline", e.target.value)} placeholder={candidate ? "Ví dụ: Frontend Developer · React, TypeScript" : "Ví dụ: Chuyên viên tuyển dụng · Phòng nhân sự"} /></label>
        <label>{candidate ? "Khu vực làm việc mong muốn" : "Khu vực phụ trách"}<input maxLength={120} value={draft.location} onChange={e => field("location", e.target.value)} placeholder="Ví dụ: Hà Nội" /></label>
        <label>{candidate ? "Giới thiệu ngắn" : "Giới thiệu vai trò"}<textarea rows={4} maxLength={1500} value={draft.bio} onChange={e => field("bio", e.target.value)} placeholder={candidate ? "Tóm tắt kinh nghiệm, thế mạnh và định hướng nghề nghiệp của bạn…" : "Giới thiệu lĩnh vực tuyển dụng và vai trò của bạn trong doanh nghiệp…"} /><small>{draft.bio.length}/1.500 ký tự · Thông tin này không tự thay nội dung CV hoặc yêu cầu công việc.</small></label>
        <button className="primary" disabled={busy}>{busy ? "Đang lưu…" : "Lưu thông tin"}</button>
      </form>
    </section>
    {candidate && !careerFocus && <CareerProfilePanel recommendationsEnabled={recommendationsEnabled} />}
    {candidate && <section className="panel">
      <h2>CV và quyền tìm kiếm</h2>
      <p className="muted">Khi bật, nội dung CV được gửi đến Gemini để tạo embedding và CV có thể xuất hiện trong tìm kiếm nhà tuyển dụng. Khi được thêm vào tin tuyển dụng, CV được chia sẻ với nhà tuyển dụng đó; phân tích AI vẫn cần đồng ý riêng. Tắt quyền không thu hồi CV đã chia sẻ trong hồ sơ ứng tuyển.</p>
      {cvs.length ? <ul>{cvs.map(cv => <li key={cv.id} className="panel-heading">
        <span>{cv.filename}</span>
        <label className="check-row"><input type="checkbox" checked={cv.discoverable} disabled={cvBusy === cv.id} onChange={() => void toggleCVDiscoverability(cv)} />
          <span>{cv.discoverable ? "Cho phép tìm thấy" : "Không cho phép tìm thấy"}</span>
        </label>
      </li>)}</ul> : <p className="muted">CV sẽ xuất hiện ở đây sau khi bạn ứng tuyển một công việc.</p>}
    </section>}
    {!candidate && <section className="panel"><div className="panel-heading"><h2>Doanh nghiệp của bạn</h2><button className="secondary" disabled={!companyLoaded} onClick={() => setEditingCompany(true)}>{company ? "Chỉnh sửa doanh nghiệp" : "Thiết lập doanh nghiệp"}</button></div>
      {!companyLoaded && !error && <Loading />}
      {companyLoaded && (company ? <><h3>{company.name}</h3><p className="company-description">{company.info || "Bổ sung giới thiệu để ứng viên hiểu về doanh nghiệp."}</p><dl className="company-facts">{company.industry && <div><dt>Lĩnh vực</dt><dd>{company.industry}</dd></div>}{company.size && <div><dt>Quy mô</dt><dd>{company.size} nhân sự</dd></div>}{company.location && <div><dt>Địa điểm</dt><dd>{company.location}</dd></div>}{company.website && <div><dt>Website</dt><dd><a href={company.website} target="_blank" rel="noopener noreferrer">Truy cập website ↗</a></dd></div>}</dl></> : <p className="muted">Tạo hồ sơ doanh nghiệp để bắt đầu đăng tin. CV ứng viên được quản lý theo từng tin trong không gian tuyển dụng.</p>)}
    </section>}
    </div></div>
    {editingCompany && <Modal title="Thông tin doanh nghiệp" onClose={() => setEditingCompany(false)}><CompanyEditor initial={company} onDone={value => { onCompanyChange(); setCompany(value); setCompanyLoaded(true); setEditingCompany(false); setMessage("Đã cập nhật thông tin doanh nghiệp."); }} /></Modal>}
  </main>;
}
