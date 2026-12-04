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
  const [showSuggestions, setShowSuggestions] = useState(false);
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
  const stepHeading = useRef<HTMLHeadingElement>(null);
  const descriptionInput = useRef<HTMLTextAreaElement>(null);
  const descriptionLines = lines(description);

  useEffect(() => () => {
    request.current?.abort();
    exampleRequest.current?.abort();
  }, []);

  useEffect(() => {
    if (showSuggestions) stepHeading.current?.focus();
    else descriptionInput.current?.focus();
  }, [showSuggestions]);

  function clearExamples() {
    exampleRequest.current?.abort();
    setExamples(undefined);
    setLoadingExamples(false);
    setExampleError("");
  }

  function backToDescription() {
    request.current?.abort();
    clearExamples();
    setLoading(false);
    setShowSuggestions(false);
  }

  function continueToSuggestions(event: FormEvent) {
    event.preventDefault();
    if (!descriptionLines.length) return;
    setShowSuggestions(true);
    void search();
  }

  async function search() {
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

  const hasSuggestions = !!result?.semantic.length;
  const lists = [
    {
      key: "semantic",
      title: "Kỹ năng sát mô tả nhất",
    },
    {
      key: "popular",
      title: "Kỹ năng phổ biến trong JD tương tự",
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
    if (loading || generating || loadingExamples || !descriptionLines.length) return;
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

  if (!showSuggestions) {
    return (
      <form className="stack-form" onSubmit={continueToSuggestions}>
        <label>
          Mô tả công việc (mỗi dòng một mục)
          <textarea ref={descriptionInput} required rows={6} value={description} onChange={(event) => onDescriptionChange(event.target.value)} />
        </label>
        <button type="submit" className="primary" disabled={!descriptionLines.length}>Tiếp tục</button>
      </form>
    );
  }

  return (
    <section className="stack-form" aria-labelledby={`${headingId}-step`}>
      <div className="button-row">
        <button type="button" className="secondary" disabled={generating} onClick={backToDescription}>Quay lại</button>
        <h3 id={`${headingId}-step`} ref={stepHeading} tabIndex={-1}>Chọn kỹ năng</h3>
      </div>
      {loading && <p role="status">Đang tìm kỹ năng phù hợp…</p>}
      <ErrorNotice message={error} />
      {result && !hasSuggestions && (
        <p role="status">Chưa có dữ liệu kỹ năng để so sánh. Bạn có thể tiếp tục tạo JD hoặc điền thủ công.</p>
      )}
      {result && hasSuggestions && (
        <div className="skill-suggestion-grid">
          {lists.map(({ key, title }) => (
            <section className="skill-suggestion-list" key={key} aria-labelledby={`${headingId}-${key}`}>
              <h3 id={`${headingId}-${key}`}>{title}</h3>
              {key === "semantic" && (
                <p className="muted">Ưu tiên kỹ năng có trong mô tả, sau đó xếp theo độ tương đồng.</p>
              )}
              {key === "popular" && result.similarJobs > 0 && (
                <p className="muted">{result.similarJobs} JD liên quan</p>
              )}
              {result[key].length ? (
                <ul>
                  {result[key].map(({ criterion, skillName, similarity, totalJobCount, similarJobCount, mentionedInDescription }) => {
                    const checked = selected.has(criterion.id);
                    return (
                      <li key={criterion.id}>
                        <label className="skill-suggestion-row" data-selected={checked}>
                          <input type="checkbox" aria-label={skillName} checked={checked}
                            disabled={generating || (!checked && selected.size >= MAX_SELECTED)} onChange={() => toggle(criterion.id)} />
                          <strong>{skillName}</strong>
                          <span className="skill-suggestion-metrics">
                            {mentionedInDescription && <span>Có trong mô tả</span>}
                            {key === "popular" && <span className="skill-frequency">{similarJobCount} JD theo chủ đề</span>}
                            <span className="skill-similarity">Tương đồng {percent.format(similarity)}</span>
                            {key === "semantic" && <span>Tổng {totalJobCount} JD</span>}
                          </span>
                        </label>
                      </li>
                    );
                  })}
                </ul>
              ) : <p role="status">{result.similarJobs ? "Các JD tương tự chưa có kỹ năng để hiển thị." : "Chưa tìm thấy JD đủ liên quan đến chủ đề này."}</p>}
            </section>
          ))}
        </div>
      )}
      {hasSuggestions && (
        <div className="button-row">
          <button type="button" className="secondary" disabled={generating || loadingExamples || !selected.size} onClick={previewExamples}>
            {loadingExamples ? "Đang tìm mẫu TopCV…" : "Xem mẫu yêu cầu từ TopCV"}
          </button>
          <span className="muted" role="status">Đã chọn {selected.size}/{MAX_SELECTED} kỹ năng</span>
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
      {!loading && (
        <div className="button-row">
          <button type="button" className="primary" disabled={generating || loadingExamples} onClick={generateDraft}>
            {generating ? "Đang tạo JD…" : "Tạo JD bằng AI"}
          </button>
          <button type="button" className="secondary" disabled={generating} onClick={() => onContinue(selectedSkills())}>Điền thủ công</button>
          {error && <button type="button" className="secondary" disabled={generating} onClick={search}>Thử lại</button>}
        </div>
      )}
      {generating && <p role="status">Đang tìm JD tham khảo và soạn bản nháp…</p>}
      <ErrorNotice message={generationError} />
    </section>
  );
}
