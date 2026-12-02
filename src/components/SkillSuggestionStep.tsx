import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { api, json } from "../lib/api";
import { lines } from "../lib/format";
import type { JobDraft, JobRequirementExamples, SkillSuggestion, SkillSuggestionResult } from "../types";
import { ErrorNotice } from "./Common";

const MAX_SELECTED = 15;
const percent = new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: 1 });

export function SkillSuggestionStep({ description, onDescriptionChange, onContinue }: {
  description: string;
  onDescriptionChange: (value: string) => void;
  onContinue: (skills: SkillSuggestion[], draft?: JobDraft) => void;
}) {
  const [result, setResult] = useState<SkillSuggestionResult>();
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [generationError, setGenerationError] = useState("");
  const [examples, setExamples] = useState<JobRequirementExamples>();
  const [loadingExamples, setLoadingExamples] = useState(false);
  const [exampleError, setExampleError] = useState("");
  const request = useRef<AbortController | null>(null);
  const exampleRequest = useRef<AbortController | null>(null);
  const headingId = useId();
  const descriptionLines = lines(description);

  useEffect(() => () => {
    request.current?.abort();
    exampleRequest.current?.abort();
  }, []);

  function clearExamples() {
    exampleRequest.current?.abort();
    setExamples(undefined);
    setLoadingExamples(false);
    setExampleError("");
  }

  function updateDescription(value: string) {
    request.current?.abort();
    clearExamples();
    setLoading(false);
    setResult(undefined);
    setSelected(new Set());
    setError("");
    setGenerationError("");
    onDescriptionChange(value);
  }

  async function search(event: FormEvent) {
    event.preventDefault();
    if (loading || generating || !descriptionLines.length) return;
    const controller = new AbortController();
    request.current?.abort();
    request.current = controller;
    clearExamples();
    setLoading(true);
    setError("");
    setGenerationError("");
    setResult(undefined);
    setSelected(new Set());
    try {
      const response = await api<SkillSuggestionResult>("/me/skill-suggestions", {
        ...json("POST", { description: descriptionLines }),
        signal: controller.signal,
      });
      if (!controller.signal.aborted) setResult(response);
    } catch (reason) {
      if (!controller.signal.aborted) setError((reason as Error).message);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  function toggle(id: string) {
    clearExamples();
    setSelected((previous) => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else if (next.size < MAX_SELECTED) next.add(id);
      return next;
    });
  }

  const lists = [
    {
      key: "semantic",
      title: "Kỹ năng sát mô tả nhất",
      empty: "Chưa có dữ liệu kỹ năng để so sánh.",
    },
    {
      key: "popular",
      title: "Kỹ năng phổ biến trong JD tương tự",
      empty: result?.similarJobs ? "Các JD tương tự chưa có kỹ năng để hiển thị." : "Chưa tìm thấy JD đủ liên quan đến chủ đề này.",
    },
  ] as const;

  function selectedSkills() {
    const options = new Map(result ? [...result.semantic, ...result.popular].map((item) => [item.criterion.id, item]) : []);
    return [...selected].map((id) => options.get(id)).filter((item): item is SkillSuggestion => !!item);
  }

  function draftInput(skills: SkillSuggestion[]) {
    return {
      description: descriptionLines,
      criteria: skills.map(({ skillName, criterion }) => ({ skillName, text: criterion.text, importance: criterion.importance })),
    };
  }

  async function previewExamples() {
    const skills = selectedSkills();
    if (loading || generating || loadingExamples || !skills.length) return;
    const controller = new AbortController();
    exampleRequest.current = controller;
    setLoadingExamples(true);
    setExamples(undefined);
    setExampleError("");
    try {
      const preview = await api<JobRequirementExamples>("/me/job-requirement-examples", {
        ...json("POST", draftInput(skills)),
        signal: controller.signal,
      });
      if (!controller.signal.aborted) setExamples(preview);
    } catch (reason) {
      if (!controller.signal.aborted) setExampleError((reason as Error).message);
    } finally {
      if (!controller.signal.aborted) setLoadingExamples(false);
    }
  }

  async function generateDraft() {
    const skills = selectedSkills();
    if (loading || generating || loadingExamples || !skills.length) return;
    const controller = new AbortController();
    request.current = controller;
    setGenerating(true);
    setGenerationError("");
    try {
      const result = await api<JobDraft>("/me/job-drafts", {
        ...json("POST", draftInput(skills)),
        signal: controller.signal,
      });
      if (!controller.signal.aborted) onContinue(skills, result);
    } catch (reason) {
      if (!controller.signal.aborted) setGenerationError((reason as Error).message);
    } finally {
      if (!controller.signal.aborted) setGenerating(false);
    }
  }

  return (
    <form className="stack-form" onSubmit={search}>
      <label>
        Mô tả công việc (mỗi dòng một mục)
        <textarea required rows={6} value={description} disabled={generating} onChange={(event) => updateDescription(event.target.value)} />
      </label>
      <button className="primary" type="submit" disabled={loading || generating || !descriptionLines.length}>Xem gợi ý</button>
      {loading && <p role="status">Đang tìm kỹ năng phù hợp…</p>}
      <ErrorNotice message={error} />
      {result && (
        <div className="skill-suggestion-grid">
          {lists.map(({ key, title, empty }) => (
            <section className="skill-suggestion-list" key={key} aria-labelledby={`${headingId}-${key}`}>
              <h3 id={`${headingId}-${key}`}>{title}</h3>
              {key === "semantic" && (
                <p className="muted">Xếp theo độ tương đồng với mô tả công việc.</p>
              )}
              {key === "popular" && result.similarJobs > 0 && (
                <p className="muted">{result.similarJobs} JD liên quan</p>
              )}
              {result[key].length ? (
                <ul>
                  {result[key].map(({ criterion, skillName, similarity, totalJobCount, similarJobCount }) => {
                    const checked = selected.has(criterion.id);
                    return (
                      <li key={criterion.id}>
                        <label className="skill-suggestion-row" data-selected={checked}>
                          <input type="checkbox" aria-label={skillName} checked={checked}
                            disabled={generating || (!checked && selected.size >= MAX_SELECTED)} onChange={() => toggle(criterion.id)} />
                          <strong>{skillName}</strong>
                          <span className="skill-suggestion-metrics">
                            {key === "popular" && <span className="skill-frequency">{similarJobCount} JD theo chủ đề</span>}
                            <span className="skill-similarity">Tương đồng {percent.format(similarity)}</span>
                            {key === "semantic" && <span>Tổng {totalJobCount} JD</span>}
                          </span>
                        </label>
                      </li>
                    );
                  })}
                </ul>
              ) : <p role="status">{empty}</p>}
            </section>
          ))}
        </div>
      )}
      {(result || error) && (
        <div className="button-row">
          {result && (
            <>
              <button type="button" className="secondary" disabled={generating || loadingExamples || !selected.size} onClick={previewExamples}>
                {loadingExamples ? "Đang tìm mẫu TopCV…" : "Xem mẫu yêu cầu từ TopCV"}
              </button>
              <button type="button" className="primary" disabled={generating || loadingExamples || !selected.size} onClick={generateDraft}>
                {generating ? "Đang tạo JD…" : "Tạo JD bằng AI"}
              </button>
            </>
          )}
          <button type="button" className="secondary" disabled={generating} onClick={() => onContinue(selectedSkills())}>Tiếp tục</button>
          {result && <span className="muted" role="status">Đã chọn {selected.size}/{MAX_SELECTED} kỹ năng</span>}
        </div>
      )}
      {loadingExamples && <p role="status">Đang tìm mẫu TopCV…</p>}
      <ErrorNotice message={exampleError} />
      {examples && (
        <section className="skill-suggestion-list requirement-examples" aria-labelledby={`${headingId}-examples`}>
          <h3 id={`${headingId}-examples`}>Mẫu yêu cầu từ TopCV</h3>
          <ul>
            {examples.items.map(({ skillName, example }, index) => (
              <li key={`${index}-${skillName}`}>
                <strong>{skillName}</strong>
                {example ? (
                  <>
                    <blockquote>{example.excerpt}</blockquote>
                    <p className="muted">{example.jobTitle} · Mã JD {example.jobId}</p>
                  </>
                ) : <p className="muted">Chưa tìm thấy câu mẫu TopCV phù hợp</p>}
              </li>
            ))}
          </ul>
        </section>
      )}
      <ErrorNotice message={generationError} />
    </form>
  );
}
