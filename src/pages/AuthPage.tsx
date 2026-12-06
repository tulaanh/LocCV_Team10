import { useState, type FormEvent } from "react";
import { ChoiceCards } from "../components/Choices";
import { useAuth } from "../auth";
import { api, authClient, connectionMessage, json, publicConfig } from "../lib/api";
import { ErrorNotice } from "../components/Common";
import type { Role } from "../types";
import { validateSignup } from "../lib/registration";

export function AuthPage({ register }: { register: boolean }) {
  const { user, refresh } = useAuth();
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
    if (busy) return;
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
      const config = await publicConfig();
      if (config.localMode) {
        await api(register ? "/local-auth/register" : "/local-auth/login", json("POST", {
          email: email.trim().toLowerCase(), password, ...(register ? { name: name.trim(), role } : {}),
        }));
        await refresh();
        window.location.hash = "#/";
        return;
      }
      const client = await authClient();
      if (!client)
        throw new Error(
          "Website chưa được cấu hình Supabase Auth. Liên hệ người quản lý dự án.",
        );
      if (register) {
        const response = await client.auth.signUp({
          email: email.trim().toLowerCase(),
          password,
          options: {
            data: { role, name: name.trim() },
            emailRedirectTo: window.location.origin,
          },
        });
        validateSignup(response);
        if (response.data.session) window.location.hash = "#/";
        else
          setMessage(
            "Đăng ký đã được tiếp nhận. Hãy kiểm tra email để xác nhận tài khoản, sau đó đăng nhập.",
          );
      } else {
        const response = await client.auth.signInWithPassword({
          email: email.trim().toLowerCase(),
          password,
        });
        if (response.error) {
          if (response.error.name === "AuthRetryableFetchError" || !response.error.status || response.error.status >= 500)
            throw new Error("Không kết nối được dịch vụ đăng nhập. Kiểm tra mạng và cấu hình Supabase, rồi thử lại.");
          throw new Error("Email hoặc mật khẩu không đúng, hoặc tài khoản chưa xác nhận email.");
        }
        window.location.hash = "#/";
      }
    } catch (reason) {
      setError(connectionMessage(reason, "Không thể đăng nhập. Vui lòng thử lại."));
    } finally {
      setBusy(false);
    }
  }
  if (user)
    return (
      <main className="workspace container"><section className="page-notice">
        <h1>Bạn đã đăng nhập</h1>
        <p>Tài khoản {user.email}</p>
        <a
          href={user.role === "recruiter" ? "#/recruiter" : "#/"}
          className="primary"
        >
          Tiếp tục
        </a>
      </section></main>
    );
  return (
    <main className="auth-page">
      <div className="auth-layout container">
        <header className="auth-intro">
          <a href="#/" className="hero-link"><span aria-hidden="true">←</span> Về trang việc làm</a>
          <h1>{register ? "Tạo tài khoản LOCCV" : "Đăng nhập vào LOCCV"}</h1>
          <p>{register ? "Chọn vai trò phù hợp để bắt đầu tìm việc hoặc đăng tin tuyển dụng." : "Truy cập lại hồ sơ ứng tuyển hoặc không gian quản lý tuyển dụng của bạn."}</p>
        </header>
      <section className="auth-card" aria-label={register ? "Thông tin đăng ký" : "Thông tin đăng nhập"}>
        <form onSubmit={submit} aria-busy={busy}>
          {register && (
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
              <ChoiceCards label="Bạn là" value={role} onChange={value => setRole(value as Role)} options={[
                { value: "candidate", label: "Ứng viên", description: "Khám phá việc làm, gửi CV và theo dõi ứng tuyển." },
                { value: "recruiter", label: "Nhà tuyển dụng", description: "Đăng tin, tiếp nhận hồ sơ và đối chiếu với AI." },
              ]} />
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
      </div>
    </main>
  );
}
