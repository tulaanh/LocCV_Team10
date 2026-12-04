import { jobStatus, salaryRange, workModes } from "../lib/format";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { NotificationBell } from "./NotificationBell";
import { useAuth } from "../auth";
import type { JobCardData, Page } from "../types";

export function Logo() {
  return (
    <span className="logo">
      LOC<span>CV</span>
      <i>.</i>
    </span>
  );
}
export function Header({ path = "/" }: { path?: string }) {
  const { user, loading, headerUser, logout } = useAuth();
  const displayUser = user ?? headerUser;
  const [menuOpen, setMenuOpen] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const header = useRef<HTMLElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  useEffect(() => setMenuOpen(false), [path]);
  useEffect(() => {
    if (!menuOpen) return;
    function dismissOutside(event: PointerEvent) {
      if (event.target instanceof Node && !header.current?.contains(event.target)) setMenuOpen(false);
    }
    document.addEventListener("pointerdown", dismissOutside);
    return () => document.removeEventListener("pointerdown", dismissOutside);
  }, [menuOpen]);

  const links = [
    { href: "#/", label: "Việc làm", active: !path || path === "/" || path === "/for-you" || path.startsWith("/jobs/") },
    { href: "#/ai-guide", label: "Về AI", active: path === "/ai-guide" },
  ];
  if (displayUser?.role === "candidate") {
    links.push(
      { href: "#/history", label: "Hồ sơ đã nộp", active: path === "/history" || path.startsWith("/history/") },
      { href: "#/saved", label: "Tin đã lưu", active: path === "/saved" },
    );
  }
  if (displayUser?.role === "recruiter") {
    links.push({ href: "#/recruiter", label: "Quản lý tuyển dụng", active: path === "/recruiter" || path.startsWith("/recruiter/") });
  }
  function signOut() {
    setMenuOpen(false);
    setLogoutError("");
    void logout().catch((error: Error) => setLogoutError(error.message));
  }

  return (
    <header ref={header} className="topbar" onKeyDown={event => {
      if (event.key !== "Escape" || !menuOpen || event.defaultPrevented) return;
      setMenuOpen(false);
      menuButton.current?.focus();
    }} onBlur={event => {
      if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setMenuOpen(false);
    }}>
      <a className="skip-link" href="#main-content" onClick={event => {
        event.preventDefault();
        document.getElementById("main-content")?.focus();
      }}>Đến nội dung chính</a>
      <div className="top-inner">
        <a href="#/" className="brand-link" aria-label="LOCCV trang chủ" onClick={() => setMenuOpen(false)}>
          <Logo />
        </a>
        <button ref={menuButton} className="nav-toggle" type="button" aria-expanded={menuOpen}
          aria-controls="primary-navigation" onClick={() => setMenuOpen(open => !open)}>
          <span className="nav-toggle-icon" aria-hidden="true" /> Menu
        </button>
        <nav id="primary-navigation" className="primary-nav" aria-label="Điều hướng chính" data-open={menuOpen}>
          {links.map(link => <a key={link.href} href={link.href} aria-current={link.active ? "page" : undefined}
            onClick={() => setMenuOpen(false)}>{link.label}</a>)}
          {user && <button className="mobile-logout" type="button" onClick={signOut}>Đăng xuất</button>}
          {!loading && !user && <>
            <a className="mobile-nav-link" href="#/register" onClick={() => setMenuOpen(false)}>Đăng ký</a>
            <a className="mobile-nav-link" href="#/recruiter" onClick={() => setMenuOpen(false)}>Dành cho nhà tuyển dụng</a>
          </>}
        </nav>
        <div className="account" onFocus={() => setMenuOpen(false)}>
          {user ? (
            <>
              <NotificationBell key={user.id} role={user.role} />
              <a className="account-name" href="#/profile" aria-label="Hồ sơ tài khoản" aria-current={path === "/profile" ? "page" : undefined}>
                <span className="account-full-name">{user.name || user.email}</span><span className="account-short-name">Hồ sơ</span>
              </a>
              <button className="account-logout" type="button" onClick={signOut}>
                Đăng xuất
              </button>
            </>
          ) : loading && displayUser ? (
            <a className="account-name" href="#/profile" aria-label="Hồ sơ tài khoản" aria-current={path === "/profile" ? "page" : undefined}>
              <span className="account-full-name">{displayUser.name || displayUser.email}</span><span className="account-short-name">Hồ sơ</span>
            </a>
          ) : loading ? (
            <span className="account-skeleton" aria-hidden="true" />
          ) : (
            <>
              <a className="account-login" href="#/login">Đăng nhập</a>
              <a className="account-register" href="#/register">
                Đăng ký
              </a>
            </>
          )}
        </div>
      </div>
      {logoutError && <div className="container"><ErrorNotice message={logoutError} /></div>}
    </header>
  );
}
export function ErrorNotice({ message }: { message: string }) {
  return message ? (
    <p className="notice" role="alert">
      {message}
    </p>
  ) : null;
}
export function Loading() {
  return (
    <div className="empty" role="status">
      <span className="loading-dot" aria-hidden="true" />
      Đang tải dữ liệu…
    </div>
  );
}

export function PageNotice({ title, message }: { title: string; message: string }) {
  return <main className="workspace container">
    <section className="page-notice">
      <h1>{title}</h1>
      <p>{message}</p>
      <a className="secondary" href="#/">Về trang việc làm</a>
    </section>
  </main>;
}
export function Pager({
  data,
  onPage,
}: {
  data: Pick<Page<unknown>, "page" | "pageSize" | "total">;
  onPage: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(data.total / data.pageSize));
  if (pages <= 1) return null;
  const numbers = Array.from(new Set([1, data.page - 1, data.page, data.page + 1, pages])).filter(value => value > 0 && value <= pages).sort((a, b) => a - b);
  return (
    <nav className="pager" aria-label="Phân trang">
      <span className="pager-summary">{(data.page - 1) * data.pageSize + 1}–{Math.min(data.page * data.pageSize, data.total)} / {data.total} kết quả</span>
      <div className="pager-controls"><button aria-label="Trang trước" disabled={data.page <= 1} onClick={() => onPage(data.page - 1)}>
        ← Trước
      </button>
      {numbers.map((number, index) => <span className="pager-number-wrap" key={number}>{index > 0 && number - numbers[index - 1] > 1 && <span className="pager-gap">…</span>}<button className="pager-number" aria-label={`Trang ${number}`} aria-current={number === data.page ? "page" : undefined} onClick={() => onPage(number)}>{number}</button></span>)}
      <button aria-label="Trang sau"
        disabled={data.page >= pages}
        onClick={() => onPage(data.page + 1)}
      >
        Sau →
      </button>
      </div>
    </nav>
  );
}
export function JobCard({ job, fromRecommendations = false }: { job: JobCardData; fromRecommendations?: boolean }) {
  const source = fromRecommendations ? "?from=recommendations" : "";
  const accepting = job.acceptingApplications ?? job.isOpen;
  return (
    <a className="job-card" href={`#/jobs/${encodeURIComponent(job.id)}${source}`}>
      <div className="job-top">
        <div className="company-mark" style={{ background: job.color }}>
          {job.mark}
        </div>
        <div>
          <h3>{job.title}</h3>
          <p>{job.company}</p>
        </div>
        <span className="job-arrow">↗</span>
      </div>
      <div className="job-meta">
        <span>{salaryRange(job.salaryMin, job.salaryMax) || job.salary}</span>
        <span>{job.location}</span>
        {job.workMode && <span>{workModes[job.workMode]}</span>}
      </div>
      {job.skills.length > 0 && <div className="job-skills" aria-label="Kỹ năng yêu cầu">
        {job.skills.slice(0, 3).map((skill, index) => <span key={`${skill}-${index}`}>{skill}</span>)}
        {job.skills.length > 3 && <span>+{job.skills.length - 3}</span>}
      </div>}
      <div className="job-bottom">
        <span>{job.category}</span>
        <span className="job-status" data-open={accepting}>{jobStatus(job)}</span>
      </div>
    </a>
  );
}
export function Modal({
  title,
  onClose,
  children,
  wide = false,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  const dialog = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    dialog.current?.focus();
    const keyboard = (event: KeyboardEvent) => {
      if (event.key === "Escape") closeRef.current();
      if (event.key !== "Tab" || !dialog.current) return;
      const controls = Array.from(
        dialog.current.querySelectorAll<HTMLElement>(
          "button:not(:disabled),input:not(:disabled):not([type=hidden]),textarea:not(:disabled),select:not(:disabled),a[href],summary",
        ),
      ).filter(control => control.tabIndex >= 0 && control.getClientRects().length > 0);
      const first = controls[0],
        last = controls[controls.length - 1];
      if (!first) {
        event.preventDefault();
        return;
      }
      if (
        event.shiftKey &&
        (document.activeElement === first ||
          document.activeElement === dialog.current)
      ) {
        event.preventDefault();
        last.focus();
      } else if (
        !event.shiftKey &&
        (document.activeElement === last ||
          document.activeElement === dialog.current)
      ) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", keyboard);
    return () => {
      document.removeEventListener("keydown", keyboard);
      document.body.style.overflow = overflow;
      before?.focus();
    };
  }, []);
  return (
    <div
      className="apply-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        className={wide ? "apply-dialog apply-dialog-wide" : "apply-dialog"}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-title"
        tabIndex={-1}
        ref={dialog}
      >
        <header className="apply-header">
          <h2 id="modal-title">{title}</h2>
          <button
            className="apply-close"
            aria-label="Đóng cửa sổ"
            onClick={onClose}
          >
            ×
          </button>
        </header>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
}
