import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "../auth";
import { ErrorNotice, Loading, Pager } from "../components/Common";
import { api, downloadCV, json } from "../lib/api";
import {
  analysisStatuses,
  dateLabel,
  statuses,
  validateCV,
} from "../lib/format";
import type { Application, CV, Page } from "../types";

export function HistoryPage() {
  const [data, setData] = useState<Page<Application> | null>(null),
    [page, setPage] = useState(1),
    [error, setError] = useState("");
  useEffect(() => {
    let alive = true;
    const load = () =>
      api<Page<Application>>(`/me/applications?page=${page}`)
        .then((result) => {
          if (alive) {
            setData(result);
            setError("");
          }
        })
        .catch((reason) => {
          if (alive) setError(reason.message);
        });
    void load();
    const timer = setInterval(() => void load(), 5000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [page]);
  return (
    <main className="workspace container">
      <h1>Hồ sơ đã nộp</h1>
      <p className="muted">
        Theo dõi trạng thái xét duyệt và kết quả phân tích của từng hồ sơ.
      </p>
      <ErrorNotice message={error} />
      {!data && !error && <Loading />}
      {data && (
        <>
          <div className="application-list">
            {data.items.map((item) => (
              <article className="panel" key={item.id}>
                <div className="panel-heading">
                  <div>
                    <a href={`#/jobs/${item.jobId}`}>
                      <h2>{item.jobTitle}</h2>
                    </a>
                    <p className="muted">{dateLabel(item.createdAt)}</p>
                  </div>
                  <span className="pill">{statuses[item.status]}</span>
                </div>
                <p>{item.cv.filename}</p>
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
                <p className="muted">
                  {!item.aiConsent
                    ? "Bạn đã chọn xem xét thủ công."
                    : item.analysis?.stale
                      ? "Yêu cầu tuyển dụng đã thay đổi, kết quả AI cũ cần đánh giá lại."
                      : item.analysis
                        ? `AI: ${analysisStatuses[item.analysis.status]}${item.analysis.score !== null ? ` · ${item.analysis.score}/100` : ""}`
                        : "Chưa có kết quả AI."}
                </p>
                {item.analysis?.error && (
                  <ErrorNotice message={item.analysis.error} />
                )}
              </article>
            ))}
          </div>
          {!data.items.length && (
            <div className="empty">
              Bạn chưa nộp hồ sơ.{" "}
              <a className="text-button" href="#/">
                Khám phá việc làm
              </a>
            </div>
          )}
          <Pager data={data} onPage={setPage} />
        </>
      )}
    </main>
  );
}

export function ProfilePage() {
  const { user, refresh } = useAuth();
  const [name, setName] = useState(user?.name || ""),
    [phone, setPhone] = useState(user?.phone || "");
  const [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  const [cvs, setCVs] = useState<Page<CV> | null>(null),
    [page, setPage] = useState(1),
    [version, setVersion] = useState(0);
  useEffect(() => {
    setName(user?.name || "");
    setPhone(user?.phone || "");
  }, [user?.id]);
  useEffect(() => {
    api<Page<CV>>(`/cvs?page=${page}`)
      .then(setCVs)
      .catch((reason) => setError(reason.message));
  }, [page, version]);
  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api("/me", json("PATCH", { name, phone }));
      await refresh();
      setMessage("Đã cập nhật hồ sơ.");
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function upload(file: File | undefined) {
    if (!file) return;
    const invalid = validateCV(file);
    if (invalid) {
      setError(invalid);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      await api("/cvs", { method: "POST", body: form });
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function remove(id: string) {
    setError("");
    try {
      await api(`/cvs/${id}`, { method: "DELETE" });
      setVersion((value) => value + 1);
    } catch (reason) {
      setError((reason as Error).message);
    }
  }
  return (
    <main className="workspace container">
      <h1>Hồ sơ tài khoản</h1>
      <ErrorNotice message={error} />
      {message && (
        <p className="success-note" role="status">
          {message}
        </p>
      )}
      <section className="panel">
        <p className="muted">
          {user?.email} ·{" "}
          {user?.role === "candidate" ? "Ứng viên" : "Nhà tuyển dụng"}
        </p>
        <form className="stack-form" onSubmit={save}>
          <label>
            Họ và tên
            <input
              required
              maxLength={120}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </label>
          <label>
            Số điện thoại
            <input
              type="tel"
              maxLength={40}
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
            />
          </label>
          <button className="primary" disabled={busy}>
            Lưu thông tin
          </button>
        </form>
      </section>
      <section className="panel">
        <h2>CV đã tải lên</h2>
        <p className="muted">
          Chỉ xóa được CV chưa gắn với hồ sơ ứng tuyển. PDF có văn bản hoặc
          DOCX, tối đa 5 MB.
        </p>
        <label className="upload-label">
          Tải thêm CV
          <input
            type="file"
            accept=".pdf,.docx"
            disabled={busy}
            onChange={(event) => {
              void upload(event.target.files?.[0]);
              event.target.value = "";
            }}
          />
        </label>
        {cvs && (
          <>
            <ul className="cv-library">
              {cvs.items.map((cv) => (
                <li key={cv.id}>
                  <span>{cv.filename}</span>
                  <button
                    className="text-button"
                    onClick={() =>
                      void downloadCV(cv.id).catch((reason) =>
                        setError(reason.message),
                      )
                    }
                  >
                    Tải xuống
                  </button>
                  <button
                    className="danger-button"
                    onClick={() => void remove(cv.id)}
                  >
                    Xóa
                  </button>
                </li>
              ))}
            </ul>
            <Pager data={cvs} onPage={setPage} />
          </>
        )}
      </section>
    </main>
  );
}
