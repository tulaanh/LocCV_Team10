import { Modal } from "./Common";
import { skillMatch } from "../lib/skills";
import type { Job } from "../types";

export function SkillExplorer({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return <section className="skill-explorer" aria-labelledby="skill-heading">
    <h2 id="skill-heading">Đối chiếu kỹ năng</h2>
    <div className="skill-input">
      <label htmlFor="discovery-skills">Kỹ năng của bạn</label>
      <input id="discovery-skills" aria-describedby="discovery-skills-help" value={value} maxLength={500}
        onChange={event => onChange(event.target.value)} placeholder="Ví dụ: React, TypeScript, SQL" />
      <span id="discovery-skills-help">Nhập kỹ năng cách nhau bằng dấu phẩy. Kết quả so khớp dựa trên từ khóa trong tin.</span>
      {value && <button className="text-button" onClick={() => onChange("")}>Xóa kỹ năng</button>}
    </div>
  </section>;
}

export function SkillCoverage({ job, skills }: { job: Job; skills: string[] }) {
  const match = skillMatch(job.skills, skills);
  return <div className="skill-coverage">
    <div className="coverage-heading"><strong>{match.percent === null ? "Chưa có tiêu chí kỹ năng" : `Khớp ${match.matched.length}/${match.total} kỹ năng`}</strong>
      {match.percent !== null && <span>{match.percent}%</span>}</div>
    {match.percent !== null && <meter min={0} max={100} value={match.percent} aria-label={`Độ khớp kỹ năng ${job.title}`}>{match.percent}%</meter>}
    {!!match.matched.length && <p className="matched-skills">Đã có: {match.matched.join(", ")}</p>}
    {!!match.missing.length && <p>Cần bổ sung: {match.missing.join(", ")}</p>}
  </div>;
}

export function JobComparison({ jobs, skills, onClose, onRemove }: {
  jobs: Job[]; skills: string[]; onClose: () => void; onRemove: (id: string) => void;
}) {
  return <Modal title="So sánh cơ hội của bạn" onClose={onClose} wide>
    <div className="comparison-grid">
      {jobs.map(job => <article className="comparison-card" key={job.id}>
        <span className="section-kicker">{job.category}</span>
        <h3>{job.title}</h3><p>{job.company}</p>
        <dl>
          <div><dt>Mức lương</dt><dd>{job.salary || "Thỏa thuận"}</dd></div>
          <div><dt>Địa điểm</dt><dd>{job.location}</dd></div>
          <div><dt>Kinh nghiệm</dt><dd>{job.experience || "Chưa nêu"}</dd></div>
          <div><dt>Thời gian làm việc</dt><dd>{job.workingHours || "Chưa nêu"}</dd></div>
          <div><dt>Kỹ năng yêu cầu</dt><dd>{job.skills.join(", ") || "Chưa nêu"}</dd></div>
        </dl>
        {skills.length > 0 && <SkillCoverage job={job} skills={skills} />}
        <a className="primary" href={`#/jobs/${job.id}`}>Xem công việc ↗</a>
        <button className="text-button" onClick={() => onRemove(job.id)} aria-label={`Bỏ so sánh ${job.title}`}>Bỏ khỏi so sánh</button>
      </article>)}
    </div>
  </Modal>;
}
