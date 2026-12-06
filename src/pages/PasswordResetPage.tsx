import { useState, type FormEvent } from "react";
import { ErrorNotice, Logo } from "../components/Common";
import { authClient } from "../lib/api";

export function PasswordResetPage() {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [complete, setComplete] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (password !== confirm) {
      setError("Mật khẩu xác nhận chưa khớp.");
      return;
    }
    setBusy(true);
    try {
      const client = await authClient();
      if (!client)
        throw new Error(
          "Website chưa được cấu hình Supabase Auth. Liên hệ người quản lý dự án.",
        );
      const response = await client.auth.updateUser({ password });
      if (response.error) throw response.error;
      setComplete(true);
      setMessage("Mật khẩu đã được cập nhật. Bạn có thể đăng nhập.");
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function goToLogin() {
    window.history.replaceState(null, "", window.location.pathname);
    window.location.hash = "#/login";
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <a href="#/" className="auth-brand">
          <Logo />
        </a>
        <div className="auth-heading">
          <span className="eyebrow">BẢO MẬT TÀI KHOẢN</span>
          <h1>Đặt mật khẩu mới</h1>
          <p>Chọn mật khẩu có ít nhất 8 ký tự.</p>
        </div>
        {complete ? (
          <>
            <p className="success-note" role="status">
              {message}
            </p>
            <button className="primary auth-submit" onClick={goToLogin}>
              Đến đăng nhập
            </button>
          </>
        ) : (
          <form onSubmit={submit}>
            <label>
              Mật khẩu mới
              <input
                type="password"
                autoComplete="new-password"
                minLength={8}
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>
            <label>
              Xác nhận mật khẩu mới
              <input
                type="password"
                autoComplete="new-password"
                minLength={8}
                required
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
              />
            </label>
            <ErrorNotice message={error} />
            <button className="primary auth-submit" disabled={busy}>
              {busy ? "Đang cập nhật…" : "Cập nhật mật khẩu"}
            </button>
          </form>
        )}
        {!complete && (
          <p className="auth-switch">
            <button className="text-button" type="button" onClick={goToLogin}>
              Quay lại đăng nhập
            </button>
          </p>
        )}
      </section>
    </main>
  );
}
