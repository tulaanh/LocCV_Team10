import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../lib/api";
import { statuses } from "../lib/format";
import type { ApplicationStatus, Page } from "../types";
import { ErrorNotice, Loading, Modal, Pager } from "./Common";

type Notice = {
  id: number;
  applicationId: string;
  jobTitle: string;
  status?: ApplicationStatus;
  kind?: "application_received" | "analysis_completed" | "analysis_failed";
  jobId?: string;
  candidateName?: string;
  createdAt: string;
  readAt: string | null;
};
type Inbox = Page<Notice> & { unreadCount: number };

function message(item: Notice) {
  if (item.kind === "application_received") return `${item.candidateName} đã ứng tuyển vị trí ${item.jobTitle}.`;
  if (item.kind === "analysis_completed") return `Đã phân tích CV của ${item.candidateName} cho vị trí ${item.jobTitle}.`;
  if (item.kind === "analysis_failed") return `CV của ${item.candidateName} cho vị trí ${item.jobTitle} cần xem xét thủ công.`;
  if (item.status === "hired") return `Hồ sơ của bạn được mời phỏng vấn vị trí ${item.jobTitle}.`;
  if (item.status === "rejected") return `Hồ sơ ứng tuyển vị trí ${item.jobTitle} hiện chưa phù hợp.`;
  return `${item.jobTitle} · ${item.status ? statuses[item.status] : "Cập nhật hồ sơ"}`;
}

export function NotificationBell({ role }: { role: "candidate" | "recruiter" }) {
  const [open, setOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Inbox | null>(null);
  const [toast, setToast] = useState("");
  const [error, setError] = useState("");
  const [reading, setReading] = useState(false);
  const [version, setVersion] = useState(0);
  const latestId = useRef<number | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let busy = false;
    const fetchPage = (number: number) => api<Inbox>(`/me/notifications?page=${number}`, { signal: controller.signal });
    async function load() {
      if (busy || document.hidden) return;
      busy = true;
      try {
        const first = await fetchPage(1);
        const list = page === 1 ? first : await fetchPage(page);
        if (controller.signal.aborted) return;
        const newest = first.items[0]?.id ?? 0;
        if (latestId.current !== null && newest > latestId.current) {
          const fresh = first.items.filter(item => item.id > latestId.current! && !item.readAt);
          if (fresh.length) setToast(fresh.length === 1 ? message(fresh[0]) : "Bạn có nhiều cập nhật mới về hồ sơ ứng tuyển.");
        }
        latestId.current = newest;
        setData(list);
        setError("");
      } catch (reason) {
        if (!controller.signal.aborted) setError((reason as Error).message);
      } finally {
        busy = false;
      }
    }
    void load();
    const timer = window.setInterval(load, 15000);
    document.addEventListener("visibilitychange", load);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", load);
    };
  }, [page, version, open]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 6500);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function close() {
    setOpen(false);
    setPage(1);
  }
  async function view(item: Notice) {
    setReading(true);
    try {
      if (!item.readAt) await api(`/me/notifications/${item.id}/read`, { method: "PUT" });
      setVersion(n => n + 1);
      close();
      window.location.hash = role === "recruiter"
        ? `#/recruiter/${encodeURIComponent(item.jobId!)}/${encodeURIComponent(item.applicationId)}`
        : `#/history/${item.applicationId}`;
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setReading(false);
    }
  }
  const count = data?.unreadCount ?? 0;
  return <>
    <button type="button" className="notification-bell" aria-label={`Thông báo, ${count} chưa đọc`} aria-haspopup="dialog" aria-expanded={open}
      onClick={() => { setOpen(true); setToast(""); }}>
      <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4" /></svg>
      {count > 0 && <span className="notification-count" aria-hidden="true">{count > 99 ? "99+" : count}</span>}
    </button>
    {createPortal(<>
      {toast && <div className="notification-toast" role="status">{toast}</div>}
      {open && <Modal title="Thông báo" onClose={close}>
        <ErrorNotice message={error} />
        {error && <button type="button" className="secondary" onClick={() => {
          setError("");
          setVersion(current => current + 1);
        }}>Tải lại thông báo</button>}
        {(!data || data.page !== page) && !error && <Loading />}
        {data?.page === page && <>
          {data.items.length === 0 ? <p className="empty">Bạn chưa có thông báo.</p> : (
            <ul className="notification-list">
              {data.items.map(item => <li key={item.id}>
                <button type="button" className="notice-item" data-unread={!item.readAt} disabled={reading} onClick={() => void view(item)}>
                  <strong>{message(item)}</strong>
                  <small><time dateTime={item.createdAt}>{new Date(item.createdAt).toLocaleString("vi-VN")}</time><span>{item.readAt ? "Đã đọc" : "Chưa đọc"}</span></small>
                </button>
              </li>)}
            </ul>
          )}
          <Pager data={data} onPage={setPage} />
        </>}
      </Modal>}
    </>, document.body)}
  </>;
}
