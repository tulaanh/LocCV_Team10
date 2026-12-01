import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { api, json } from "../lib/api";
import { lines } from "../lib/format";
import type { SkillSuggestion, SkillSuggestionResult } from "../types";
import { ErrorNotice } from "./Common";

const MAX_SELECTED = 15;
const percent = new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: 1 });

export function SkillSuggestionStep({ description, onDescriptionChange, onContinue }: {
  description: string;
  onDescriptionChange: (value: string) => void;
  onContinue: (skills: SkillSuggestion[]) => void;
}) {
  const [result, setResult] = useState<SkillSuggestionResult>();
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  const headingId = useId();
  const descriptionLines = lines(description);

  useEffect(() => () => request.current?.abort(), []);

  function updateDescription(value: string) {
    request.current?.abort();
    setLoading(false);
    setResult(undefined);
    setSelected(new Set());
    setError("");
    onDescriptionChange(value);
  }

  async function search(event: FormEvent) {
    event.preventDefault();
    if (loading || !descriptionLines.length) return;
    const controller = new AbortController();
    request.current?.abort();
    request.current = controller;
    setLoading(true);
    setError("");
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
      detail: "Xếp theo độ tương đồng với mô tả công việc.",
      empty: "Chưa có dữ liệu kỹ năng để so sánh.",
    },
    {
      key: "popular",
      title: "Kỹ năng phổ biến trong JD tương tự",
      detail: "Xếp theo số lần xuất hiện trong tối đa 20 JD gần nhất.",
      empty: result?.similarJobs ? "Các JD tương tự chưa có kỹ năng để hiển thị." : "Chưa có dữ liệu mô tả JD để so sánh.",
    },
  ] as const;

  function continuePosting() {
    const options = new Map(result ? [...result.semantic, ...result.popular].map((item) => [item.criterion.id, item]) : []);
    const skills = [...selected].map((id) => options.get(id)).filter((item): item is SkillSuggestion => !!item);
    onContinue(skills);
  }

  return (
    <form className="stack-form" onSubmit={search}>
      <label>
        Mô tả công việc (mỗi dòng một mục)
        <textarea required rows={6} value={description} onChange={(event) => updateDescription(event.target.value)} />
      </label>
      <button className="primary" type="submit" disabled={loading || !descriptionLines.length}>Xem gợi ý</button>
      {loading && <p role="status">Đang tìm kỹ năng phù hợp…</p>}
      <ErrorNotice message={error} />
      {result && (
        <div className="skill-suggestion-grid">
          {lists.map(({ key, title, detail, empty }) => (
            <section className="skill-suggestion-list" key={key} aria-labelledby={`${headingId}-${key}`}>
              <h3 id={`${headingId}-${key}`}>{title}</h3>
              <p className="muted">{detail}</p>
              {result[key].length ? (
                <ul>
                  {result[key].map(({ criterion, skillName, similarity, totalJobCount, similarJobCount }) => {
                    const checked = selected.has(criterion.id);
                    return (
                      <li key={criterion.id}>
                        <label className="skill-suggestion-row" data-selected={checked}>
                          <input type="checkbox" aria-label={skillName} checked={checked}
                            disabled={!checked && selected.size >= MAX_SELECTED} onChange={() => toggle(criterion.id)} />
                          <strong>{skillName}</strong>
                          <span className="skill-suggestion-metrics">
                            {key === "popular" && <span className="skill-frequency">{similarJobCount}/{result.similarJobs} JD</span>}
                            <span className="skill-similarity">Tương đồng {percent.format(similarity)}</span>
                            <span>Tổng {totalJobCount} JD</span>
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
          <button type="button" className="primary" onClick={continuePosting}>Tiếp tục</button>
          {result && <span className="muted" role="status">Đã chọn {selected.size}/{MAX_SELECTED} kỹ năng</span>}
        </div>
      )}
    </form>
  );
}
