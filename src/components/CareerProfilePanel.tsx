import { useEffect, useState, type FormEvent } from "react";
import { api, json } from "../lib/api";
import { categories, lines, validateCV, workModes } from "../lib/format";
import { normalizeSkill } from "../lib/skills";
import type { CareerProfile, WorkMode } from "../types";
import { ErrorNotice, Loading } from "./Common";
import { FilePicker } from "./FilePicker";

export function CareerProfilePanel({ recommendationsEnabled }: { recommendationsEnabled: boolean }) {
  const [draft, setDraft] = useState<CareerProfile | null>(null);
  const [skillInput, setSkillInput] = useState("");
  const [cvFile, setCVFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string[] | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api<CareerProfile>("/me/career-profile", { signal: controller.signal })
      .then(profile => {
        if (controller.signal.aborted) return;
        setDraft(profile);
        setSkillInput(profile.skills.join(", "));
      })
      .catch(reason => { if (!controller.signal.aborted) setError(reason.message); });
    return () => controller.abort();
  }, [attempt]);

  function field<K extends keyof CareerProfile>(name: K, value: CareerProfile[K]) {
    setDraft(current => current && ({ ...current, [name]: value }));
    setMessage("");
  }

  function parseSkills(value: string) {
    const unique = new Map<string, string>();
    for (const label of lines(value.replace(/[,;]/g, "\n"))) {
      const key = normalizeSkill(label);
      if (!unique.has(key)) unique.set(key, label);
    }
    return [...unique.values()];
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!draft) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await api<CareerProfile>("/me/career-profile", json("PUT", {
        ...draft, skills: parseSkills(skillInput),
      }));
      setDraft(result);
      setSkillInput(result.skills.join(", "));
      setMessage("Đã lưu hồ sơ nghề nghiệp.");
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function getPreview() {
    if (!cvFile) return;
    const invalid = validateCV(cvFile);
    if (invalid) { setError(invalid); return; }
    setBusy(true);
    setError("");
    setMessage("");
    setPreview(null);
    setSelected([]);
    try {
      const form = new FormData();
      form.append("file", cvFile);
      const result = await api<{ skills: string[] }>("/me/career-profile/cv-preview", { method: "POST", body: form });
      setPreview(result.skills);
      setSelected(result.skills);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function addSkills() {
    const unique = new Map<string, string>();
    for (const label of parseSkills(skillInput)) unique.set(normalizeSkill(label), label);
    for (const label of selected) unique.set(normalizeSkill(label), label);
    setSkillInput([...unique.values()].join(", "));
    setMessage("Đã thêm vào bản nháp. Bấm Lưu hồ sơ nghề nghiệp để xác nhận.");
    setPreview(null);
  }

  const setNumeric = (key: "salaryExpectation" | "experienceYears", value: string) =>
    field(key, value === "" ? null : Number(value));

  return <section className="panel career-profile">
    <div className="panel-heading">
      <div><h2>Hồ sơ nghề nghiệp</h2><p className="muted">Chỉ bạn có thể xem hồ sơ này. Bạn có thể lưu từng phần để nhận gợi ý việc làm.</p></div>
      {recommendationsEnabled && <a className="secondary" href="#/for-you">Xem việc dành cho bạn</a>}
    </div>
    <ErrorNotice message={error} />
    {message && <p className="success-note" role="status">{message}</p>}
    {!draft ? (error ? <button className="secondary" onClick={() => {
      setError(""); setAttempt(value => value + 1);
    }}>Thử tải lại hồ sơ</button> : <Loading />) :
      <form className="stack-form" onSubmit={save} aria-busy={busy}>
        <div className="form-grid">
          <label>Vị trí mong muốn<input maxLength={160} value={draft.targetRole} onChange={event => field("targetRole", event.target.value)} placeholder="Ví dụ: Frontend Developer" /></label>
          <label>Ngành quan tâm<select value={draft.industry} onChange={event => field("industry", event.target.value)}>
            <option value="">Chưa chọn</option>
            {draft.industry && !categories.includes(draft.industry) && <option>{draft.industry}</option>}
            {categories.slice(1).map(category => <option key={category}>{category}</option>)}
          </select></label>
        </div>
        <label>Kỹ năng nghề nghiệp
          <textarea rows={2} maxLength={5200} value={skillInput} onChange={event => {
            setSkillInput(event.target.value); setMessage("");
          }} placeholder="Ví dụ: React, TypeScript, Figma" />
          <small>Phân cách kỹ năng bằng dấu phẩy hoặc xuống dòng.</small>
        </label>
        <details className="career-more">
          <summary>Lấy kỹ năng từ CV</summary>
          <div className="stack-form">
            <p className="muted">Tệp chỉ được đọc để tìm kỹ năng. Bạn chọn kỹ năng muốn đưa vào hồ sơ.</p>
            <FilePicker label="Chọn tệp CV để lấy kỹ năng" disabled={busy} onFiles={files => {
              setCVFile(files[0] ?? null); setPreview(null); setSelected([]); setError("");
            }} />
            <button className="secondary" type="button" disabled={busy || !cvFile}
              onClick={() => void getPreview()}>Lấy kỹ năng từ CV</button>
          </div>
        </details>
        {preview && (preview.length ?
          <fieldset className="career-preview">
            <legend>Duyệt kỹ năng tìm thấy trong CV</legend>
            <div className="chips">{preview.map(skill => <label className="inline" key={skill}>
              <input type="checkbox" checked={selected.includes(skill)} onChange={event => {
                setSelected(event.target.checked ? [...selected, skill] : selected.filter(item => item !== skill));
              }} /> {skill}
            </label>)}</div>
            <button className="secondary" type="button" disabled={!selected.length} onClick={addSkills}>Thêm kỹ năng đã chọn</button>
          </fieldset> : <p className="muted" role="status">Chưa nhận diện được kỹ năng từ CV. Bạn có thể tự nhập ở trên.</p>)}
        <div className="form-grid">
          <label>Khu vực mong muốn<input maxLength={120} value={draft.location} onChange={event => field("location", event.target.value)} placeholder="Ví dụ: Hà Nội" /></label>
          <label>Hình thức làm việc<select value={draft.workMode ?? ""} onChange={event => field("workMode", (event.target.value || null) as WorkMode | null)}>
            <option value="">Linh hoạt</option>
            {Object.entries(workModes).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select></label>
          <label>Lương kỳ vọng (VND/tháng)<input type="number" min={1} max={2000000000} value={draft.salaryExpectation ?? ""} onChange={event => setNumeric("salaryExpectation", event.target.value)} /></label>
        </div>
        <details className="career-more">
          <summary>Kinh nghiệm, học vấn, chứng chỉ và dự án</summary>
          <div className="stack-form">
            <label>Số năm kinh nghiệm<input type="number" min={0} max={60} value={draft.experienceYears ?? ""} onChange={event => setNumeric("experienceYears", event.target.value)} /></label>
            <label>Kinh nghiệm<textarea rows={3} maxLength={3000} value={draft.experience} onChange={event => field("experience", event.target.value)} /></label>
            <label>Học vấn<textarea rows={2} maxLength={2000} value={draft.education} onChange={event => field("education", event.target.value)} /></label>
            <label>Chứng chỉ<textarea rows={2} maxLength={2000} value={draft.certifications} onChange={event => field("certifications", event.target.value)} /></label>
            <label>Dự án<textarea rows={3} maxLength={3000} value={draft.projects} onChange={event => field("projects", event.target.value)} /></label>
          </div>
        </details>
        <label className="inline career-consent">
          <input type="checkbox" checked={draft.embeddingAllowed} onChange={event => field("embeddingAllowed", event.target.checked)} />
          <span>Cho phép Jina tạo embedding từ kỹ năng thuộc danh mục, ngành quan tâm và nhóm kinh nghiệm đã lưu. Bỏ chọn và lưu để xóa embedding.</span>
        </label>
        <button type="submit" className="primary" disabled={busy}>{busy ? "Đang xử lý…" : "Lưu hồ sơ nghề nghiệp"}</button>
      </form>}
  </section>;
}
