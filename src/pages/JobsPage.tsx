import { useEffect, useState, type FormEvent } from "react";
import { api, cachedPublicJob } from "../lib/api";
import { categories, locations } from "../lib/format";
import { ErrorNotice, JobCard, Loading, Pager } from "../components/Common";
import type { Job, Page } from "../types";
import { JobComparison, SkillCoverage, SkillExplorer } from "../components/JobDiscovery";
import { parseSkills } from "../lib/skills";
import { ChoiceSelect } from "../components/Choices";

export function JobsPage({ saved = false }: { saved?: boolean }) {
  const [skillInput, setSkillInput] = useState("");
  const [compared, setCompared] = useState<Job[]>([]);
  const [showComparison, setShowComparison] = useState(false);
  const skills = parseSkills(skillInput);
  function removeComparison(id: string) {
    setCompared(previous => previous.filter(job => job.id !== id));
  }
  const [query, setQuery] = useState(""),
    [location, setLocation] = useState("Tất cả địa điểm");
  const [filters, setFilters] = useState({
    q: "",
    location: "Tất cả địa điểm",
    category: "Tất cả",
  });
  const [page, setPage] = useState(1);
  // The default query matches the homepage preload in index.html.
  const params = new URLSearchParams({ pageSize: "9" });
  if (filters.q) params.set("q", filters.q);
  if (filters.location !== "Tất cả địa điểm") params.set("location", filters.location);
  if (filters.category !== "Tất cả") params.set("category", filters.category);
  if (page > 1) params.set("page", String(page));
  const path = `${saved ? "/me/saved-jobs" : "/jobs"}?${params}`;
  const [data, setData] = useState<Page<Job> | null>(() => cachedPublicJob<Page<Job>>(path) ?? null);
  const [loading, setLoading] = useState(true),
    [error, setError] = useState("");
  const [resultQuery, setResultQuery] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    const cached = cachedPublicJob<Page<Job>>(path);
    if (cached) {
      setData(cached);
      setResultQuery(filters.q);
    }
    api<Page<Job>>(path, {
      signal: controller.signal,
    })
      .then(value => { setData(value); setResultQuery(filters.q); })
      .catch((reason) => {
        if (reason.name !== "AbortError") setError(reason.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [filters, path]);
  function search(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setFilters({ ...filters, q: query.trim(), location });
  }
  return (
    <main>
      <section className={`hero ${saved ? "hero-saved" : ""}`}>
        <div className="container hero-content">
          <div className="hero-layout">
          <div className="hero-copy">
            <span className="hero-kicker">CƠ HỘI MỚI, HÀNH TRÌNH MỚI</span>
            <h1>
              {saved ? (
                "Cơ hội bạn đã lưu."
              ) : (
                <>
                  Tìm việc phù hợp,
                  <br />
                  <em>vững bước tương lai.</em>
                </>
              )}
            </h1>
            <p>Khám phá công việc và gửi hồ sơ trực tiếp đến nhà tuyển dụng.</p>
            {!saved && <div className="hero-actions">
              <a href="#opportunities" className="hero-link" onClick={event => {
                event.preventDefault();
                document.getElementById("opportunities")?.scrollIntoView({ behavior: "smooth" });
              }}>Khám phá cơ hội <span aria-hidden="true">↓</span></a>
              <a href="#/recruiter">Bạn đang tìm nhân tài? ↗</a>
            </div>}
          </div>
          {!saved && <aside className="journey-card" aria-label="Cách LOCCV hỗ trợ bạn">
            <div className="journey-heading"><span className="journey-icon" aria-hidden="true">↗</span><div><span>YOUR NEXT CHAPTER</span><h2>Một bước gần hơn<br />đến công việc phù hợp.</h2></div></div>
            <ol className="journey-steps">
              <li><span>01</span><div><strong>Khám phá thế mạnh</strong><p>Đối chiếu kỹ năng với từng vị trí.</p></div></li>
              <li><span>02</span><div><strong>Chọn cơ hội của bạn</strong><p>So sánh công việc trước khi ứng tuyển.</p></div></li>
              <li><span>03</span><div><strong>Để hồ sơ lên tiếng</strong><p>Gửi CV và theo dõi hành trình ứng tuyển.</p></div></li>
            </ol>
            <div className="journey-note"><span aria-hidden="true">✳</span> AI hỗ trợ đối chiếu. Con người quyết định.</div>
          </aside>}
          </div>
          {!saved && (
            <form className="searchbar" onSubmit={search}>
              <label className="search-field">
                <span aria-hidden="true">⌕</span>
                <span className="sr-only">Tìm kiếm việc làm</span>
                <input
                  maxLength={100}
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Vị trí, công ty hoặc ngành nghề"
                />
              </label>
              <div className="location-field"><ChoiceSelect compact label="Địa điểm" value={location} onChange={setLocation} options={locations.map(value => ({ value, label: value }))} /></div>
              <button className="primary">Tìm kiếm ↗</button>
            </form>
          )}
        </div>
      </section>
      {!saved && <section className="trust-strip container" aria-label="Cách LOCCV hỗ trợ tuyển dụng"><div><span>01 / KHÁM PHÁ</span><strong>Cơ hội theo thế mạnh</strong><p>So sánh yêu cầu, chọn bước đi tiếp theo.</p></div><div><span>02 / THẤU HIỂU</span><strong>Sàng lọc đi cùng bằng chứng</strong><p>Tiêu chí bắt buộc và ưu tiên được đối chiếu kèm trích dẫn từ CV.</p></div><a href="#/ai-guide"><span>03 / KIỂM CHỨNG</span><strong>Con người giữ quyền quyết định ↗</strong><p>Tìm hiểu cách đọc và xác minh kết quả AI.</p></a></section>}
      <section className="jobs-section" id="opportunities">
        <div className="container">
          <SkillExplorer value={skillInput} onChange={setSkillInput} />
          <div className="section-heading">
            <div>
              <span className="section-kicker">CƠ HỘI DÀNH CHO BẠN</span>
              <h2>
                {saved ? "Tin đã lưu" : "Khám phá việc làm"}{" "}
                <span className="heading-dot">.</span>
              </h2>
            </div>
            <span className="demo-badge">LOCCV · Kết nối tương lai</span>
          </div>
          {!saved && (
            <div className="filter-row">
              <span className="filter-label">Ngành nghề</span>
              <div className="chips">
                {categories.map((item) => (
                  <button
                    className={filters.category === item ? "active" : ""}
                    aria-pressed={filters.category === item}
                    key={item}
                    onClick={() => {
                      setFilters({ ...filters, category: item });
                      setPage(1);
                    }}
                  >
                    {item}
                  </button>
                ))}
              </div>
              <button
                className="text-button"
                onClick={() => {
                  setQuery("");
                  setLocation("Tất cả địa điểm");
                  setFilters({
                    q: "",
                    location: "Tất cả địa điểm",
                    category: "Tất cả",
                  });
                  setPage(1);
                }}
              >
                Xóa bộ lọc
              </button>
            </div>
          )}
          <ErrorNotice message={error} />
          {error && !loading && <button className="secondary" onClick={() => setFilters(previous => ({ ...previous }))}>Thử tải lại việc làm</button>}
          {loading && !data ? (
            <Loading />
          ) : data && (
            data && (
              <div aria-busy={loading}>
                {(loading || error) && <p className="muted" role="status">{loading ? "Đang tải kết quả mới; hiển thị kết quả trước đó." : "Đang hiển thị kết quả trước đó."}</p>}
                <div className="results-line" role="status"><span><strong>{data.total}</strong> việc làm{resultQuery && ` cho “${resultQuery}”`}</span><span>Khám phá · So sánh · Ứng tuyển</span></div>
                {data.items.length ? (
                  <div className="job-grid">
                    {data.items.map((job) => (
                      <div className="discovery-card" key={job.id}>
                        <JobCard job={job} />
                        {!!skills.length && <SkillCoverage job={job} skills={skills} />}
                        <label className="compare-choice">
                          <input type="checkbox" checked={compared.some(item => item.id === job.id)}
                            disabled={compared.length >= 3 && !compared.some(item => item.id === job.id)}
                            onChange={event => {
                              if (event.target.checked) setCompared(previous => previous.length < 3 && !previous.some(item => item.id === job.id) ? [...previous, job] : previous);
                              else removeComparison(job.id);
                            }} />
                          So sánh {job.title}
                        </label>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="empty"><h3>{saved ? "Danh sách của bạn đang trống" : "Chưa có việc làm phù hợp"}</h3><p>{saved ? "Lưu những vị trí bạn quan tâm để xem lại ở đây." : "Thử từ khóa ngắn hơn hoặc chọn ngành nghề, địa điểm khác."}</p>{saved && <a className="secondary" href="#/">Khám phá việc làm ↗</a>}</div>
                )}
                <Pager data={data} onPage={setPage} />
              </div>
            )
          )}
        </div>
      </section>
      {!!compared.length && <aside className="compare-tray" aria-label="Danh sách so sánh">
        <div><strong aria-live="polite">{compared.length}/3 cơ hội được chọn</strong>
          <span>Chọn ít nhất 2 để so sánh lương, kỹ năng và kinh nghiệm.</span>
          <div className="compare-selected">{compared.map(job => <button key={job.id} onClick={() => removeComparison(job.id)} aria-label={`Bỏ chọn ${job.title}`}>{job.title} ×</button>)}</div>
        </div>
        <button className="primary" disabled={compared.length < 2} onClick={() => setShowComparison(true)}>So sánh ngay</button>
        <button className="text-button" onClick={() => { setCompared([]); setShowComparison(false); }}>Xóa lựa chọn</button>
      </aside>}
      {showComparison && compared.length > 0 && <JobComparison jobs={compared} skills={skills}
        onClose={() => setShowComparison(false)} onRemove={id => {
          if (compared.length <= 1) setShowComparison(false);
          removeComparison(id);
        }} />}
      {!saved && (
        <section className="tools-section">
          <div className="container">
            <div className="feature-grid">
              <div className="feature feature-dark">
                <span>DÀNH CHO ỨNG VIÊN</span>
                <h3>
                  Cơ hội mới bắt đầu
                  <br />
                  từ hồ sơ của bạn.
                </h3>
                <p>Ứng tuyển, lưu việc và theo dõi hồ sơ ở một nơi.</p>
                <a href="#/history">Hồ sơ đã nộp ↗</a>
              </div>
              <div className="feature feature-light">
                <span>DÀNH CHO NHÀ TUYỂN DỤNG</span>
                <h3>
                  Tìm người phù hợp
                  <br />
                  với AI.
                </h3>
                <p>Đối chiếu kỹ năng, kinh nghiệm và bằng chứng từ CV.</p>
                <a href="#/recruiter">Quản lý tuyển dụng ↗</a>
              </div>
            </div>
          </div>
        </section>
      )}
    </main>
  );
}
