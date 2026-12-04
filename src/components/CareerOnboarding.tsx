import { useMemo, useState } from "react";
import { api, json } from "../lib/api";
import { locations } from "../lib/format";
import { parseSkills } from "../lib/skills";
import type { CareerProfile, WorkMode } from "../types";
import { ErrorNotice, Logo } from "./Common";

type CareerStage = "student" | "worker";
type ExperienceItem = { title: string; duration: string };

const TOTAL_STEPS = 6;

const SUGGESTED_ROLES = [
  "Frontend React",
  "Backend Developer",
  "Fullstack Developer",
  "UI/UX Designer",
  "Data Analyst",
  "QA / Tester",
  "Digital Marketing",
  "Content Marketing",
  "Content Creator",
  "Tư vấn tuyển sinh/khoá học",
  "Sales Admin/Sales Support/Sales Associate",
  "Chăm sóc khách hàng",
  "Vận hành sàn thương mại điện tử",
  "Tuyển dụng",
  "Kế toán tổng hợp",
  "Kiểm soát chất lượng (QC)",
  "Giáo viên tiếng Anh",
];

const SUGGESTED_LOCATIONS = [
  ...new Set([
    ...locations.slice(1),
    "Hải Phòng",
    "Cần Thơ",
    "Huế",
    "Đồng Nai",
    "Bình Dương",
    "Quảng Ninh",
    "Bắc Ninh",
    "Nghệ An",
  ]),
];

const WORK_TYPE_OPTIONS = [
  "Toàn thời gian",
  "Bán thời gian",
  "Thời vụ",
  "Làm tại nhà",
  "Thực tập",
  "Khác",
] as const;

const DURATION_OPTIONS = [
  "Dưới 1 năm",
  "1 năm",
  "2 năm",
  "3–5 năm",
  "Trên 5 năm",
] as const;

const SUGGESTED_SKILLS = [
  "React",
  "TypeScript",
  "Python",
  "SQL",
  "Figma",
  "Node.js",
  "Digital Marketing",
  "Excel",
];

function joinWithinLimit(items: string[], limit: number): string {
  const result: string[] = [];
  let length = 0;
  for (const item of items) {
    const trimmed = item.trim();
    if (!trimmed) continue;
    const added = result.length === 0 ? trimmed.length : trimmed.length + 2;
    if (length + added > limit) break;
    result.push(trimmed);
    length += added;
  }
  return result.join(", ");
}

function inferWorkMode(workTypes: string[]): WorkMode | undefined {
  if (workTypes.length === 0) return undefined;
  const hasRemote = workTypes.includes("Làm tại nhà");
  const hasInPerson = workTypes.some((item) => item !== "Làm tại nhà");
  if (hasRemote && hasInPerson) return "hybrid";
  if (hasRemote) return "remote";
  return "onsite";
}

function CheckIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
      <path
        d="M2.2 6.2L4.8 8.8L9.8 3.2"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function StudentIllustration() {
  return (
    <svg width="88" height="88" viewBox="0 0 96 96" fill="none" aria-hidden="true">
      <circle cx="48" cy="48" r="42" fill="#EAF8F0" />
      <path d="M24 75C24 62 34.7 54 48 54C61.3 54 72 62 72 75" fill="#F97316" />
      <rect x="33" y="61" width="30" height="18" rx="4" fill="#FBBF24" />
      <circle cx="48" cy="39" r="13" fill="#FCD5B5" />
      <path d="M35 37C35 28 40.5 23 48 23C55.5 23 61 28 61 37C57 33 52 31 48 31C44 31 39 33 35 37Z" fill="#1E293B" />
      <path d="M44 45C46.3 46.8 49.7 46.8 52 45" stroke="#B45309" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

function WorkerIllustration() {
  return (
    <svg width="88" height="88" viewBox="0 0 96 96" fill="none" aria-hidden="true">
      <circle cx="48" cy="48" r="42" fill="#EAF8F0" />
      <path d="M24 75C24 62 34.7 54 48 54C61.3 54 72 62 72 75" fill="#1E293B" />
      <path d="M42 54L48 68L54 54" fill="#FFFFFF" />
      <path d="M46.5 58L48 68L49.5 58L48 55Z" fill="#00B14F" />
      <circle cx="48" cy="39" r="13" fill="#FCD5B5" />
      <path d="M35 36C35 27.5 40.5 22.5 48 22.5C55.5 22.5 61 27.5 61 36C57 32 52 30 48 30C44 30 39 32 35 36Z" fill="#0F172A" />
      <path d="M44 45C46.3 46.8 49.7 46.8 52 45" stroke="#B45309" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function CareerOnboarding({ refresh }: { refresh: () => Promise<void> }) {
  const [step, setStep] = useState(1);
  const [careerStage, setCareerStage] = useState<CareerStage>("worker");
  const [selectedRoles, setSelectedRoles] = useState<string[]>([]);
  const [roleSearch, setRoleSearch] = useState("");
  const [selectedLocations, setSelectedLocations] = useState<string[]>([]);
  const [locationSearch, setLocationSearch] = useState("");
  const [selectedWorkTypes, setSelectedWorkTypes] = useState<string[]>([]);
  const [experiences, setExperiences] = useState<ExperienceItem[]>([{ title: "", duration: "" }]);
  const [noExperience, setNoExperience] = useState(false);
  const [openExpDropdown, setOpenExpDropdown] = useState<number | null>(null);
  const [skills, setSkills] = useState("");
  const [years, setYears] = useState("");
  const [salary, setSalary] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const filteredRoles = useMemo(() => {
    const query = roleSearch.trim().toLowerCase();
    const allRoles = [...new Set([...selectedRoles, ...SUGGESTED_ROLES])];
    if (!query) return allRoles;
    return allRoles.filter((item) => item.toLowerCase().includes(query));
  }, [roleSearch, selectedRoles]);

  const filteredLocations = useMemo(() => {
    const query = locationSearch.trim().toLowerCase();
    if (!query) return SUGGESTED_LOCATIONS;
    return SUGGESTED_LOCATIONS.filter((item) => item.toLowerCase().includes(query));
  }, [locationSearch]);

  const roleChoicesForExp = useMemo(
    () => [...new Set([...selectedRoles, ...SUGGESTED_ROLES])],
    [selectedRoles],
  );

  const parsedSkillKeys = useMemo(
    () => new Set(parseSkills(skills).map((item) => item.toLowerCase())),
    [skills],
  );

  const canAddCustomRole =
    roleSearch.trim().length > 0 &&
    selectedRoles.length < 10 &&
    !roleChoicesForExp.some(
      (item) => item.toLowerCase() === roleSearch.trim().toLowerCase(),
    );

  function toggleRole(role: string) {
    setSelectedRoles((prev) => {
      if (prev.includes(role)) return prev.filter((item) => item !== role);
      if (prev.length >= 10) return prev;
      return [...prev, role];
    });
  }

  function addCustomRole() {
    const trimmed = roleSearch.trim().slice(0, 160);
    if (!trimmed || selectedRoles.length >= 10) return;
    if (!selectedRoles.some((item) => item.toLowerCase() === trimmed.toLowerCase())) {
      setSelectedRoles((prev) => [...prev, trimmed]);
    }
    setRoleSearch("");
  }

  function toggleLocation(loc: string) {
    setSelectedLocations((prev) =>
      prev.includes(loc) ? prev.filter((item) => item !== loc) : [...prev, loc],
    );
  }

  function toggleWorkType(type: string) {
    setSelectedWorkTypes((prev) =>
      prev.includes(type) ? prev.filter((item) => item !== type) : [...prev, type],
    );
  }

  function toggleSuggestedSkill(skill: string) {
    const existing = skills
      .split(/[,;\n]/)
      .map((item) => item.trim())
      .filter(Boolean);
    const exists = existing.some((item) => item.toLowerCase() === skill.toLowerCase());
    const next = exists
      ? existing.filter((item) => item.toLowerCase() !== skill.toLowerCase())
      : [...existing, skill];
    setSkills(next.join(", "));
  }

  async function finish(save: boolean) {
    if (busy) return;
    if (
      save &&
      ((years !== "" &&
        (!Number.isInteger(Number(years)) || Number(years) < 0 || Number(years) > 60)) ||
        (salary !== "" &&
          (!Number.isInteger(Number(salary)) ||
            Number(salary) < 1 ||
            Number(salary) > 2000000000)))
    ) {
      setError("Vui lòng kiểm tra số năm kinh nghiệm và mức lương mong muốn.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      if (save) {
        const current = await api<CareerProfile>("/me/career-profile");
        const targetRole = joinWithinLimit(selectedRoles, 160);
        const location = joinWithinLimit(selectedLocations, 120);
        const workMode = inferWorkMode(selectedWorkTypes);
        const entries = noExperience
          ? []
          : experiences.filter((item) => item.title.trim());
        const experienceText = entries
          .map((item) =>
            `${item.title.trim()}${item.duration ? ` · ${item.duration}` : ""}`,
          )
          .join("\n");
        const parsedSkills = parseSkills(skills);

        await api(
          "/me/career-profile",
          json("PUT", {
            ...current,
            ...(targetRole && { targetRole }),
            ...(parsedSkills.length > 0 && {
              skills: [...new Set([...current.skills, ...parsedSkills])],
            }),
            ...(location && { location }),
            ...(workMode && { workMode }),
            ...(years !== ""
              ? { experienceYears: Number(years) }
              : noExperience || careerStage === "student"
                ? { experienceYears: 0 }
                : {}),
            ...(experienceText && {
              experience: [current.experience, experienceText]
                .filter(Boolean)
                .join("\n"),
            }),
            ...(salary !== "" && { salaryExpectation: Number(salary) }),
          }),
        );
      }
      await api("/me/career-onboarding/complete", { method: "POST" });
      await refresh();
      if (save) window.location.hash = "#/for-you";
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const headings: Record<number, string> = {
    1: "Bạn đang ở giai đoạn nào của sự nghiệp?",
    2: "Bạn đang tìm kiếm vị trí công việc nào?",
    3: "Đâu là địa điểm làm việc mong muốn của bạn?",
    4: "Đâu là loại hình làm việc phù hợp với bạn?",
    5: "Bạn đã có kinh nghiệm ở các vị trí này chưa?",
    6: "Kỹ năng và mức lương mong muốn của bạn?",
  };

  const progressPct = Math.round((step / TOTAL_STEPS) * 100);
  const expIncomplete =
    step === 5 && experiences.some((item) => !item.title.trim());

  return (
    <div className="topcv-onboarding-screen">
      <header className="topcv-onboarding-topbar">
        <div className="topcv-onboarding-brand">
          <Logo />
          <span className="topcv-onboarding-tagline">
            Kết nối đúng việc - Sàng lọc minh bạch
          </span>
        </div>
        <button
          type="button"
          className="topcv-onboarding-skip"
          disabled={busy}
          onClick={() => void finish(false)}
        >
          Để sau
        </button>
      </header>

      <main className="topcv-onboarding-stage">
        <section
          className="topcv-onboarding-card"
          aria-label="Cá nhân hoá gợi ý việc làm"
        >
          <div className="topcv-card-header">
            {step > 1 && (
              <button
                type="button"
                className="topcv-back-btn"
                aria-label="Quay lại"
                disabled={busy}
                onClick={() => {
                  setError("");
                  setStep(step - 1);
                }}
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <path
                    d="M15 18L9 12L15 6"
                    stroke="currentColor"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </button>
            )}
            <h1 className="topcv-card-title">Cá nhân hoá gợi ý việc làm</h1>
          </div>

          <div
            className="topcv-progress-wrap"
            role="progressbar"
            aria-label={`Bước ${step} trên ${TOTAL_STEPS}`}
            aria-valuemin={1}
            aria-valuemax={TOTAL_STEPS}
            aria-valuenow={step}
          >
            <div className="topcv-progress-track">
              <div
                className="topcv-progress-fill"
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>

          <div className="topcv-card-body">
            <h2
              className={`topcv-question${step === 1 ? " topcv-question--accent" : ""}`}
            >
              {headings[step]}
            </h2>

            {step === 1 && (
              <div
                className="topcv-stage-grid"
                role="radiogroup"
                aria-label="Giai đoạn sự nghiệp"
              >
                <label
                  className={`topcv-stage-card${careerStage === "student" ? " is-selected" : ""}`}
                >
                  <input
                    type="radio"
                    name="careerStage"
                    value="student"
                    className="sr-only"
                    checked={careerStage === "student"}
                    onChange={() => setCareerStage("student")}
                  />
                  <div className="topcv-stage-illustration">
                    <StudentIllustration />
                  </div>
                  <span className="topcv-stage-label">Sinh viên</span>
                </label>

                <label
                  className={`topcv-stage-card${careerStage === "worker" ? " is-selected" : ""}`}
                >
                  <input
                    type="radio"
                    name="careerStage"
                    value="worker"
                    className="sr-only"
                    checked={careerStage === "worker"}
                    onChange={() => setCareerStage("worker")}
                  />
                  <div className="topcv-stage-illustration">
                    <WorkerIllustration />
                  </div>
                  <span className="topcv-stage-label">Người đi làm</span>
                </label>
              </div>
            )}

            {step === 2 && (
              <>
                <div className="topcv-search-box">
                  <span className="topcv-search-icon" aria-hidden="true">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                      <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="2" />
                      <path d="M20 20L16.5 16.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                    </svg>
                  </span>
                  <input
                    type="search"
                    className="topcv-search-input"
                    aria-label="Tìm kiếm công việc"
                    placeholder="Tìm kiếm công việc..."
                    value={roleSearch}
                    onChange={(event) => setRoleSearch(event.target.value)}
                  />
                </div>

                <p className="topcv-list-label">Việc làm gợi ý</p>
                <div className="topcv-option-list">
                  {canAddCustomRole && (
                    <button
                      type="button"
                      className="topcv-add-custom-btn"
                      onClick={addCustomRole}
                    >
                      + Thêm vị trí “{roleSearch.trim()}”
                    </button>
                  )}
                  {filteredRoles.map((roleName) => {
                    const checked = selectedRoles.includes(roleName);
                    const disabled = !checked && selectedRoles.length >= 10;
                    return (
                      <label
                        key={roleName}
                        className={`topcv-option-row${checked ? " is-selected" : ""}${disabled ? " is-disabled" : ""}`}
                      >
                        <span className="topcv-option-text">{roleName}</span>
                        <input
                          type="checkbox"
                          className="sr-only"
                          checked={checked}
                          disabled={disabled}
                          onChange={() => toggleRole(roleName)}
                        />
                        <span className="topcv-checkbox-visual" aria-hidden="true">
                          {checked && <CheckIcon />}
                        </span>
                      </label>
                    );
                  })}
                  {filteredRoles.length === 0 && !canAddCustomRole && (
                    <p className="topcv-empty-search">
                      Không tìm thấy vị trí phù hợp.
                    </p>
                  )}
                </div>
              </>
            )}

            {step === 3 && (
              <>
                <div className="topcv-search-box">
                  <span className="topcv-search-icon" aria-hidden="true">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                      <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="2" />
                      <path d="M20 20L16.5 16.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                    </svg>
                  </span>
                  <input
                    type="search"
                    className="topcv-search-input"
                    aria-label="Nhập địa điểm"
                    placeholder="Nhập địa điểm..."
                    value={locationSearch}
                    onChange={(event) => setLocationSearch(event.target.value)}
                  />
                </div>

                <p className="topcv-list-label">Địa điểm gợi ý</p>
                <div className="topcv-option-list">
                  {filteredLocations.map((loc) => {
                    const checked = selectedLocations.includes(loc);
                    return (
                      <label
                        key={loc}
                        className={`topcv-option-row${checked ? " is-selected" : ""}`}
                      >
                        <span className="topcv-option-text">{loc}</span>
                        <input
                          type="checkbox"
                          className="sr-only"
                          checked={checked}
                          onChange={() => toggleLocation(loc)}
                        />
                        <span className="topcv-checkbox-visual" aria-hidden="true">
                          {checked && <CheckIcon />}
                        </span>
                      </label>
                    );
                  })}
                  {filteredLocations.length === 0 && (
                    <p className="topcv-empty-search">
                      Không tìm thấy địa điểm phù hợp.
                    </p>
                  )}
                </div>
              </>
            )}

            {step === 4 && (
              <div className="topcv-option-list">
                {WORK_TYPE_OPTIONS.map((workType) => {
                  const checked = selectedWorkTypes.includes(workType);
                  return (
                    <label
                      key={workType}
                      className={`topcv-option-row${checked ? " is-selected" : ""}`}
                    >
                      <span className="topcv-option-text">{workType}</span>
                      <input
                        type="checkbox"
                        className="sr-only"
                        checked={checked}
                        onChange={() => toggleWorkType(workType)}
                      />
                      <span className="topcv-checkbox-visual" aria-hidden="true">
                        {checked && <CheckIcon />}
                      </span>
                    </label>
                  );
                })}
              </div>
            )}

            {step === 5 && (
              <div className="topcv-exp-list">
                {experiences.map((item, index) => {
                  const trimmedTitle = item.title.trim().toLowerCase();
                  const expFilteredRoles = roleChoicesForExp.filter((role) =>
                    !trimmedTitle ? true : role.toLowerCase().includes(trimmedTitle),
                  );
                  const hasExactMatch = roleChoicesForExp.some(
                    (role) => role.toLowerCase() === trimmedTitle,
                  );
                  return (
                    <fieldset className="topcv-exp-block" key={index}>
                      <div className="topcv-exp-heading-row">
                        <legend className="topcv-exp-heading">
                          <span className="topcv-exp-icon" aria-hidden="true">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                              <path d="M9 3C7.9 3 7 3.9 7 5V6H4C2.9 6 2 6.9 2 8V19C2 20.1 2.9 21 4 21H20C21.1 21 22 20.1 22 19V8C22 6.9 21.1 6 20 6H17V5C17 3.9 16.1 3 15 3H9ZM9 5H15V6H9V5Z" />
                            </svg>
                          </span>
                          Kinh nghiệm {index + 1}
                        </legend>
                        {experiences.length > 1 && (
                          <button
                            type="button"
                            className="topcv-exp-remove"
                            onClick={() =>
                              setExperiences((prev) =>
                                prev.filter((_, idx) => idx !== index),
                              )
                            }
                          >
                            Xóa
                          </button>
                        )}
                      </div>

                      <label className="topcv-field-label">
                        <span>
                          Tên công việc <span className="required-star">*</span>
                        </span>
                        <div className="topcv-control-wrap">
                          <input
                            type="text"
                            className="topcv-input"
                            maxLength={160}
                            placeholder="Chọn công việc"
                            value={item.title}
                            onFocus={() => setOpenExpDropdown(index)}
                            onBlur={() =>
                              setTimeout(
                                () =>
                                  setOpenExpDropdown((curr) =>
                                    curr === index ? null : curr,
                                  ),
                                150,
                              )
                            }
                            onChange={(event) => {
                              setNoExperience(false);
                              const value = event.target.value;
                              setExperiences((prev) =>
                                prev.map((entry, idx) =>
                                  idx === index ? { ...entry, title: value } : entry,
                                ),
                              );
                            }}
                          />
                          {openExpDropdown === index && !hasExactMatch && expFilteredRoles.length > 0 && (
                            <div className="topcv-suggestions-dropdown" role="listbox">
                              {expFilteredRoles.slice(0, 8).map((roleOption) => (
                                <button
                                  key={roleOption}
                                  type="button"
                                  className="topcv-suggestion-item"
                                  onMouseDown={(event) => {
                                    event.preventDefault();
                                    setNoExperience(false);
                                    setExperiences((prev) =>
                                      prev.map((entry, idx) =>
                                        idx === index
                                          ? { ...entry, title: roleOption }
                                          : entry,
                                      ),
                                    );
                                    setOpenExpDropdown(null);
                                  }}
                                >
                                  {roleOption}
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      </label>

                      <label className="topcv-field-label">
                        <span>Kinh nghiệm</span>
                        <select
                          className="topcv-select"
                          value={item.duration}
                          onChange={(event) => {
                            const value = event.target.value;
                            setExperiences((prev) =>
                              prev.map((entry, idx) =>
                                idx === index ? { ...entry, duration: value } : entry,
                              ),
                            );
                          }}
                        >
                          <option value="">Chọn kinh nghiệm</option>
                          {DURATION_OPTIONS.map((duration) => (
                            <option key={duration} value={duration}>
                              {duration}
                            </option>
                          ))}
                        </select>
                      </label>
                    </fieldset>
                  );
                })}

                <button
                  type="button"
                  className="topcv-add-exp-btn"
                  disabled={experiences.length >= 10}
                  onClick={() => {
                    setNoExperience(false);
                    setExperiences((prev) => [...prev, { title: "", duration: "" }]);
                  }}
                >
                  + Thêm kinh nghiệm
                </button>
              </div>
            )}

            {step === 6 && (
              <div className="topcv-exp-list">
                <p className="topcv-question-sub">
                  Thông tin này giúp AI gợi ý việc làm sát với năng lực và kỳ vọng của bạn (có thể bỏ trống).
                </p>

                <div className="topcv-field-label">
                  <span>Kỹ năng gợi ý</span>
                  <div className="topcv-skill-chips">
                    {SUGGESTED_SKILLS.map((skill) => {
                      const active = parsedSkillKeys.has(skill.toLowerCase());
                      return (
                        <button
                          key={skill}
                          type="button"
                          className={`topcv-skill-chip${active ? " is-active" : ""}`}
                          onClick={() => toggleSuggestedSkill(skill)}
                        >
                          {active ? `✓ ${skill}` : `+ ${skill}`}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <label className="topcv-field-label">
                  <span>Kỹ năng của bạn</span>
                  <textarea
                    className="topcv-textarea"
                    maxLength={2000}
                    placeholder="Ví dụ: React, TypeScript, Figma (phân cách bằng dấu phẩy)"
                    value={skills}
                    onChange={(event) => setSkills(event.target.value)}
                  />
                </label>

                <label className="topcv-field-label">
                  <span>Tổng số năm kinh nghiệm</span>
                  <input
                    type="number"
                    min="0"
                    max="60"
                    step="1"
                    className="topcv-input"
                    placeholder={noExperience ? "0" : "Ví dụ: 2"}
                    value={years}
                    onChange={(event) => setYears(event.target.value)}
                  />
                </label>

                <label className="topcv-field-label">
                  <span>Lương kỳ vọng (VND/tháng)</span>
                  <input
                    type="number"
                    min="1"
                    max="2000000000"
                    step="100000"
                    className="topcv-input"
                    placeholder="Ví dụ: 15000000"
                    value={salary}
                    onChange={(event) => setSalary(event.target.value)}
                  />
                </label>
              </div>
            )}

            <ErrorNotice message={error} />
          </div>

          <div className="topcv-card-footer">
            {step === 2 && (
              <span className="topcv-footer-count">
                Đã chọn {selectedRoles.length}/10 công việc
              </span>
            )}
            {step === 3 && (
              <span className="topcv-footer-count">
                Đã chọn {selectedLocations.length} địa điểm
              </span>
            )}
            {step === 4 && (
              <span className="topcv-footer-count">
                Đã chọn {selectedWorkTypes.length} loại hình
              </span>
            )}

            <div className="topcv-footer-actions">
              {step === 2 && (
                <button
                  type="button"
                  className="topcv-btn-secondary"
                  disabled={busy}
                  onClick={() => {
                    setSelectedRoles([]);
                    setStep(3);
                  }}
                >
                  Tôi chưa rõ công việc cần tìm
                </button>
              )}

              {step === 5 && (
                <button
                  type="button"
                  className="topcv-btn-secondary"
                  disabled={busy}
                  onClick={() => {
                    setNoExperience(true);
                    setExperiences([{ title: "", duration: "" }]);
                    setYears("0");
                    setStep(6);
                  }}
                >
                  Tôi chưa có kinh nghiệm
                </button>
              )}

              {step < TOTAL_STEPS ? (
                <button
                  type="button"
                  className="topcv-btn-primary"
                  disabled={busy || expIncomplete}
                  onClick={() => {
                    setError("");
                    if (step === 5 && noExperience) {
                      setNoExperience(false);
                      setYears("");
                    }
                    setStep(step + 1);
                  }}
                >
                  Tiếp tục →
                </button>
              ) : (
                <button
                  type="button"
                  className="topcv-btn-primary"
                  disabled={busy}
                  onClick={() => void finish(true)}
                >
                  {busy ? "Đang lưu…" : "Hoàn thành →"}
                </button>
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
