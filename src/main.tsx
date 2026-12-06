import { lazy, StrictMode, Suspense, useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { AuthProvider, useAuth } from "./auth";
import { Header, ErrorNotice, Loading, Logo, PageNotice } from "./components/Common";
import { JobDetail } from "./JobDetail";
import { JobsPage } from "./pages/JobsPage";
import { RecruiterCache } from "./lib/recruiterCache";
import { CareerOnboarding } from "./components/CareerOnboarding";
import "./style.css";
import "./workspace.css";
import "./discovery.css";
import "./refinement.css";
import "./interface.css";
import "./onboarding.css";
import "./theme.css";

const AuthPage = lazy(() => import("./pages/AuthPage").then(module => ({ default: module.AuthPage })));
const HistoryPage = lazy(() => import("./pages/AccountPages").then(module => ({ default: module.HistoryPage })));
const ProfilePage = lazy(() => import("./pages/AccountPages").then(module => ({ default: module.ProfilePage })));
const RecruiterPage = lazy(() => import("./pages/RecruiterPage").then(module => ({ default: module.RecruiterPage })));
const AIGuidePage = lazy(() => import("./pages/AIGuidePage").then(module => ({ default: module.AIGuidePage })));
const PasswordResetPage = lazy(() => import("./pages/PasswordResetPage").then(module => ({ default: module.PasswordResetPage })));

function App() {
  const [hash, setHash] = useState(window.location.hash || "#/");
  const { user, loading, error, aiService, recommendationsEnabled, refresh } = useAuth();
  const recruiterCache = useMemo(() => new RecruiterCache(), [user?.id, user?.role]);
  useEffect(() => {
    const changed = () => {
      setHash(window.location.hash || "#/");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", changed);
    return () => window.removeEventListener("hashchange", changed);
  }, []);
  const path = hash.slice(1);
  const passwordReset = new URLSearchParams(window.location.search).get("auth") === "reset";
  const focusedApplication = /^\/history\/([a-zA-Z0-9-]+)$/.exec(path)?.[1];
  const focusedRecruiter = /^\/recruiter\/([^/]+)\/([a-zA-Z0-9-]+)$/.exec(path);
  const protectedPage = !!focusedApplication || !!focusedRecruiter || [
    "/history",
    "/saved",
    "/profile",
    "/profile/career",
    "/for-you",
    "/recruiter",
  ].includes(path);
  let content;
  if (passwordReset) content = <PasswordResetPage />;
  else if (protectedPage && loading) content = <Loading />;
  else if (protectedPage && !user) content = <AuthPage register={false} />;
  else if (path === "/login" || path === "/register")
    content = <AuthPage key={path} register={path === "/register"} />;
  else if (path.startsWith("/jobs/")) {
    const [encodedId, query] = path.slice(6).split("?", 2);
    const fromRecommendations = new URLSearchParams(query).get("from") === "recommendations";
    try { content = <JobDetail key={path} id={decodeURIComponent(encodedId)} fromRecommendations={fromRecommendations} />; }
    catch { content = <PageNotice title="Liên kết không hợp lệ" message="Địa chỉ tin tuyển dụng bị sai định dạng." />; }
  }
  else if (path === "/profile" || path === "/profile/career") {
    content = path === "/profile/career" && user?.role !== "candidate"
      ? <PageNotice title="Hồ sơ nghề nghiệp" message="Chức năng dành cho tài khoản ứng viên." />
      : <ProfilePage key={user?.id + path} careerFocus={path === "/profile/career"} onCompanyChange={() => recruiterCache.clear()} />;
  }
  else if (path === "/for-you") {
    content = user?.role === "candidate" && recommendationsEnabled
      ? <JobsPage key={user.id + path} recommended />
      : <PageNotice title="Việc làm dành cho bạn" message="Gợi ý hiện chưa khả dụng cho tài khoản này." />;
  }
  else if (path === "/recruiter" || focusedRecruiter) {
    if (user?.role !== "recruiter") {
      content = <PageNotice title="Chức năng dành cho nhà tuyển dụng" message="Tài khoản ứng viên có thể tìm việc và theo dõi hồ sơ đã nộp." />;
    } else {
      try {
        const focusedJobId = focusedRecruiter ? decodeURIComponent(focusedRecruiter[1]) : undefined;
        content = <RecruiterPage key={user.id} cache={recruiterCache} focusedJobId={focusedJobId} focusedApplicationId={focusedRecruiter?.[2]} />;
      } catch {
        content = <PageNotice title="Liên kết không hợp lệ" message="Địa chỉ hồ sơ tuyển dụng bị sai định dạng." />;
      }
    }
  }
  else if (path === "/history" || focusedApplication || path === "/saved")
    content =
      user?.role === "candidate" ? (
        path !== "/saved" ? (
          <HistoryPage key={user.id + path} applicationId={focusedApplication} />
        ) : (
          <JobsPage key="saved" saved />
        )
      ) : (
        <PageNotice title="Chức năng dành cho ứng viên" message="Hồ sơ đã nộp và tin đã lưu hiển thị trong tài khoản ứng viên." />
      );
  else if (path === "/ai-guide") content = <AIGuidePage />;
  else if (path === "/privacy")
    content = (
      <main className="workspace container privacy-page">
        <header className="workspace-heading"><h1>Điều khoản sử dụng dữ liệu</h1></header>
        <article className="panel reading-panel">
          <h2>Khi bạn nộp hồ sơ</h2>
          <p>
            LOCCV là website đồ án, ưu tiên CV giả lập. Khi ứng tuyển, bạn đồng
            ý cung cấp CV, thông tin liên hệ và thư giới thiệu cho chủ tin tuyển
            dụng.
          </p>
          <h2>Phân tích CV bằng AI</h2>
          <p>
            Phân tích AI là tùy chọn. Khi được cho phép, văn bản CV được gửi đến{" "}
            {aiService} để đối chiếu tiêu chí tuyển dụng và trích dẫn bằng chứng.{" "}
            Gemini free tier có thể sử dụng nội dung để cải thiện dịch vụ.{" "}<a
              href="https://ai.google.dev/gemini-api/docs/pricing"
              target="_blank"
              rel="noreferrer"
            >
              Chính sách Gemini
            </a>.
          </p>
          <h2>Hồ sơ nghề nghiệp và gợi ý</h2>
          <p>Hồ sơ nghề nghiệp chỉ hiển thị cho bạn. Khi bạn đồng ý tạo embedding, LOCCV gửi kỹ năng thuộc danh mục, ngành quan tâm và nhóm kinh nghiệm đã xác nhận đến Jina. Bạn có thể bỏ chọn và lưu để xóa vector khỏi LOCCV.</p>
          <h2>Tìm kiếm CV</h2>
          <p>CV không được đưa vào tìm kiếm nhà tuyển dụng trừ khi bạn bật quyền tìm thấy. Khi bật, nội dung CV được gửi đến Gemini để tạo embedding. Nếu nhà tuyển dụng thêm CV vào tin tuyển dụng, CV được chia sẻ với họ; việc phân tích AI vẫn yêu cầu đồng ý riêng. Tắt quyền tìm thấy sẽ không thu hồi CV đã chia sẻ qua hồ sơ ứng tuyển.</p>
          <h2>Lưu trữ và quyền truy cập</h2>
          <p>
            CV được lưu trong kho riêng tư; chủ CV và nhà tuyển dụng nhận hồ sơ
            mới có quyền tải. Liên kết tải hết hạn sau 60 giây. Kết quả AI không
            tự quyết định tuyển dụng.
          </p>
          <p>
            Bạn có thể xem lại CV đã gửi trong từng hồ sơ ứng tuyển. Để yêu cầu xóa dữ liệu hoặc tài khoản, liên hệ đơn vị vận hành website.
          </p>
        </article>
      </main>
    );
  else if (path === "/" || path === "") content = <JobsPage key="jobs" />;
  else content = <PageNotice title="Không tìm thấy trang" message="Đường dẫn này chưa có trong hệ thống." />;
  return (
    <>
      <Header path={path} />
      {user?.role === "candidate" && user.careerOnboardingPending && <CareerOnboarding key={user.id} refresh={refresh} />}
      <div className="route-content" id="main-content" tabIndex={-1}>
        {error && <div className="container"><ErrorNotice message={error} /></div>}
        <Suspense fallback={<Loading />}>{content}</Suspense>
      </div>
      <footer>
        <div className="container footer-inner">
          <a href="#/" aria-label="LOCCV về trang việc làm"><Logo /></a>
          <nav className="footer-links" aria-label="Thông tin LOCCV"><a href="#/ai-guide">Hiểu cách AI đánh giá</a><a href="#/privacy">Điều khoản dữ liệu</a></nav>
        </div>
      </footer>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthProvider>
      <App />
    </AuthProvider>
  </StrictMode>,
);
