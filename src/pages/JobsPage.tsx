import { useEffect, useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { categories, locations } from "../lib/format";
import { ErrorNotice, JobCard, Loading, Pager } from "../components/Common";
import type { Job, Page } from "../types";

export function JobsPage({ saved = false }: { saved?: boolean }) {
  const [query, setQuery] = useState(""),
    [location, setLocation] = useState("Tất cả địa điểm");
  const [filters, setFilters] = useState({
    q: "",
    location: "Tất cả địa điểm",
    category: "Tất cả",
  });
  const [page, setPage] = useState(1),
    [data, setData] = useState<Page<Job> | null>(null);
  const [loading, setLoading] = useState(true),
    [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    const params = new URLSearchParams({
      ...filters,
      page: String(page),
      pageSize: "9",
    });
    api<Page<Job>>(`${saved ? "/me/saved-jobs" : "/jobs"}?${params}`, {
      signal: controller.signal,
    })
      .then(setData)
      .catch((reason) => {
        if (reason.name !== "AbortError") setError(reason.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [filters, page, saved]);
  function search(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setFilters({ ...filters, q: query.trim(), location });
  }
  return (
    <main>
      <section className="hero">
        <div className="container hero-content">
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
              <label className="location-field">
                <span className="sr-only">Địa điểm</span>
                <select
                  value={location}
                  onChange={(event) => setLocation(event.target.value)}
                >
                  {locations.map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </label>
              <button className="primary">Tìm kiếm ↗</button>
            </form>
          )}
        </div>
      </section>
      <section className="jobs-section">
        <div className="container">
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
          {loading ? (
            <Loading />
          ) : (
            data && (
              <>
                <div className="results-line">{data.total} việc làm</div>
                {data.items.length ? (
                  <div className="job-grid">
                    {data.items.map((job) => (
                      <JobCard key={job.id} job={job} />
                    ))}
                  </div>
                ) : (
                  <div className="empty">Chưa có việc làm phù hợp.</div>
                )}
                <Pager data={data} onPage={setPage} />
              </>
            )
          )}
        </div>
      </section>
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
                  với Gemini.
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
