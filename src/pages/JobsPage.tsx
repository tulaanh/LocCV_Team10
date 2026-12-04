import { useEffect, useState, type FormEvent } from "react";
import { api, cachedPublicJob } from "../lib/api";
import { categories, locations } from "../lib/format";
import { ErrorNotice, JobCard, Loading, Pager } from "../components/Common";
import type { Job, Page } from "../types";
import { JobComparison, SkillCoverage, SkillExplorer } from "../components/JobDiscovery";
import { parseSkills } from "../lib/skills";
import { ChoiceSelect } from "../components/Choices";
import { JobRecommendations } from "../components/JobRecommendations";
import { useAuth } from "../auth";

export function JobsPage({ saved = false, recommended = false }: { saved?: boolean; recommended?: boolean }) {
  const { user, recommendationsEnabled } = useAuth();
  const showTabs = !saved && user?.role === "candidate" && recommendationsEnabled;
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
    if (recommended) return;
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
  }, [filters, path, recommended]);
  function search(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setFilters({ ...filters, q: query.trim(), location });
  }
  function chooseCategory(category: string) {
    setFilters(previous => ({ ...previous, category }));
    setPage(1);
  }
  return (
    <main className="jobs-page">
      <section className={`hero ${saved ? "hero-saved" : ""}`}>
        <div className="container hero-content">
          <div className="hero-copy">
            <div>
              <h1>{saved ? "Tin đã lưu" : <>Tìm việc <em>phù hợp với bạn</em></>}</h1>
              <p>{saved ? "Xem lại và so sánh những vị trí bạn quan tâm." : "Tìm theo vị trí và địa điểm, so sánh yêu cầu rồi ứng tuyển trực tiếp."}</p>
            </div>
            <a className="hero-link" href={saved ? "#/" : "#/recruiter"}>
              {saved ? "Khám phá việc làm" : "Dành cho nhà tuyển dụng"} <span aria-hidden="true">↗</span>
            </a>
          </div>
          {!saved && !recommended && (
            <form className="searchbar" onSubmit={search}>
              <label className="search-field">
                <span className="search-label">Tìm kiếm việc làm</span>
                <input
                  maxLength={100}
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Vị trí, công ty hoặc ngành nghề"
                />
              </label>
              <div className="location-field"><ChoiceSelect label="Địa điểm" value={location} onChange={setLocation} options={locations.map(value => ({ value, label: value }))} /></div>
              <button className="primary">Tìm kiếm <span aria-hidden="true">↗</span></button>
            </form>
          )}
        </div>
      </section>
      <section className="jobs-section" id="opportunities">
        <div className="container">
          {showTabs && <nav className="job-view-nav" aria-label="Danh sách việc làm">
            <a href="#/" aria-current={recommended ? undefined : "page"}>Khám phá</a>
            <a href="#/for-you" aria-current={recommended ? "page" : undefined}>Dành cho bạn</a>
          </nav>}
          {recommended ? <JobRecommendations /> : <div className="job-board">
            <aside className="job-filters" aria-label="Tìm và đối chiếu việc làm">
              {!saved && (
                <div className="filter-row">
                  <div className="filter-heading">
                    <h2>Ngành nghề</h2>
                    <button className="text-button" onClick={() => {
                      setQuery("");
                      setLocation("Tất cả địa điểm");
                      setFilters({ q: "", location: "Tất cả địa điểm", category: "Tất cả" });
                      setPage(1);
                    }}>Xóa bộ lọc</button>
                  </div>
                  <div className="chips">
                    {categories.map(item => <button key={item}
                      className={filters.category === item ? "active" : ""}
                      aria-pressed={filters.category === item}
                      onClick={() => chooseCategory(item)}>{item}</button>)}
                  </div>
                  <div className="category-choice">
                    <ChoiceSelect compact label="Ngành nghề" value={filters.category} onChange={chooseCategory}
                      options={categories.map(value => ({ value, label: value }))} />
                  </div>
                </div>
              )}
              <SkillExplorer value={skillInput} onChange={setSkillInput} />
            </aside>
            <div className="job-feed">
              <div className="section-heading"><h2>{saved ? "Danh sách việc làm" : "Khám phá việc làm"}</h2></div>
              <ErrorNotice message={error} />
              {error && !loading && <button className="secondary" onClick={() => setFilters(previous => ({ ...previous }))}>Thử tải lại việc làm</button>}
              {loading && !data ? <Loading /> : data && (
              <div aria-busy={loading}>
                {(loading || error) && <p className="muted" role="status">{loading ? "Đang tải kết quả mới; hiển thị kết quả trước đó." : "Đang hiển thị kết quả trước đó."}</p>}
                <p className="results-line" role="status"><span><strong>{data.total}</strong> việc làm{resultQuery && ` cho “${resultQuery}”`}</span></p>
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
                          So sánh<span className="sr-only"> {job.title}</span>
                        </label>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="empty"><h3>{saved ? "Danh sách của bạn đang trống" : "Chưa có việc làm phù hợp"}</h3><p>{saved ? "Lưu những vị trí bạn quan tâm để xem lại ở đây." : "Thử từ khóa ngắn hơn hoặc chọn ngành nghề, địa điểm khác."}</p>{saved && <a className="secondary" href="#/">Khám phá việc làm ↗</a>}</div>
                )}
                <Pager data={data} onPage={setPage} />
              </div>
              )}
            </div>
          </div>}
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
    </main>
  );
}
