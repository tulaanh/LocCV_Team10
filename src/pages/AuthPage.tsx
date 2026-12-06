import { useState, type FormEvent } from "react";
import { useAuth } from "../auth";
import { authClient } from "../lib/api";
import { ErrorNotice, Logo } from "../components/Common";
import type { Role } from "../types";

export function AuthPage({ register }: { register: boolean }) {
  const { user } = useAuth();
  const [email, setEmail] = useState(""),
    [password, setPassword] = useState("");
  const [name, setName] = useState(""),
    [confirm, setConfirm] = useState("");
  const [forgotPassword, setForgotPassword] = useState(false);
  const [role, setRole] = useState<Role>("candidate");
  const [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (forgotPassword) {
      setBusy(true);
      try {
        const client = await authClient();
        if (!client)
          throw new Error(
            "Website chưa được cấu hình Supabase Auth. Liên hệ người quản lý dự án.",
          );
        const response = await client.auth.resetPasswordForEmail(email.trim(), {
          redirectTo: `${window.location.origin}/?auth=reset`,
        });
        if (response.error) throw response.error;
        setMessage(
          "Nếu email này có tài khoản, hướng dẫn đặt lại mật khẩu sẽ được gửi đến hộp thư của bạn.",
        );
      } catch (reason) {
        setError((reason as Error).message);
      } finally {
        setBusy(false);
      }
      return;
    }
    if (register && password !== confirm) {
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
      if (register) {
        const response = await client.auth.signUp({
          email: email.trim(),
          password,
          options: {
            data: { role, name },
            emailRedirectTo: window.location.origin,
          },
        });
        if (response.error) throw response.error;
        if (response.data.session) window.location.hash = "#/";
        else
          setMessage(
            "Đăng ký đã được tiếp nhận. Hãy kiểm tra email để xác nhận tài khoản, sau đó đăng nhập.",
          );
      } else {
        const response = await client.auth.signInWithPassword({
          email: email.trim(),
          password,
        });
        if (response.error)
          throw new Error(
            "Email hoặc mật khẩu không đúng, hoặc tài khoản chưa xác nhận email.",
          );
        window.location.hash = "#/";
      }
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (user)
    return (
      <div className="empty">
        <p>Bạn đang đăng nhập với {user.email}.</p>
        <a
          href={user.role === "recruiter" ? "#/recruiter" : "#/"}
          className="primary"
        >
          Tiếp tục
        </a>
      </div>
    );
  return (
    <main className="auth-page">
      <section className="auth-card">
        <a href="#/" className="auth-brand">
          <Logo />
        </a>
        <div className="auth-heading">
          <span className="eyebrow">HÀNH TRÌNH MỚI BẮT ĐẦU TẠI ĐÂY</span>
          <h1>
            {forgotPassword
              ? "Đặt lại mật khẩu"
              : register
                ? "Tạo tài khoản LOCCV"
                : "Chào mừng bạn trở lại"}
          </h1>
          <p>
            {forgotPassword
              ? "Nhập email để nhận liên kết đặt mật khẩu mới."
              : "Kết nối cơ hội, tìm người phù hợp."}
          </p>
        </div>
        <form onSubmit={submit}>
          {!forgotPassword && register && (
            <>
              <label>
                Họ và tên
                <input
                  required
                  maxLength={120}
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  autoComplete="name"
                />
              </label>
              <label>
                Bạn là
                <select
                  value={role}
                  onChange={(event) => setRole(event.target.value as Role)}
                >
                  <option value="candidate">Ứng viên</option>
                  <option value="recruiter">Nhà tuyển dụng</option>
                </select>
              </label>
            </>
          )}
          <label>
            Email
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>
          {!forgotPassword && (
            <label>
              Mật khẩu
              <input
                type="password"
                autoComplete={register ? "new-password" : "current-password"}
                minLength={8}
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>
          )}
          {!forgotPassword && register && (
            <label>
              Xác nhận mật khẩu
              <input
                type="password"
                autoComplete="new-password"
                minLength={8}
                required
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
              />
            </label>
          )}
          <ErrorNotice message={error} />
          {message && (
            <p className="success-note" role="status">
              {message}
            </p>
          )}
          <button className="primary auth-submit" disabled={busy}>
            {busy
              ? "Đang xử lý…"
              : forgotPassword
                ? "Gửi liên kết đặt lại"
                : register
                  ? "Đăng ký"
                  : "Đăng nhập"}
          </button>
        </form>
        {forgotPassword ? (
          <p className="auth-switch">
            <button
              className="text-button"
              type="button"
              onClick={() => {
                setForgotPassword(false);
                setError("");
                setMessage("");
              }}
            >
              Quay lại đăng nhập
            </button>
          </p>
        ) : (
          <>
            {!register && (
              <p className="auth-switch">
                <button
                  className="text-button"
                  type="button"
                  onClick={() => {
                    setForgotPassword(true);
                    setError("");
                    setMessage("");
                  }}
                >
                  Quên mật khẩu?
                </button>
              </p>
            )}
            <p className="auth-switch">
              {register ? "Đã có tài khoản?" : "Chưa có tài khoản?"}{" "}
              <a
                className="text-button"
                href={register ? "#/login" : "#/register"}
              >
                {register ? "Đăng nhập" : "Đăng ký"}
              </a>
            </p>
          </>
        )}
      </section>
    </main>
  );
}
