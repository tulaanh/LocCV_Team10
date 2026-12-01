import { useEffect, useRef, useState } from "react";
import { api, json } from "../lib/api";
import type { CriterionSuggestionContext, CriterionSuggestionResult, ScreeningCriterion } from "../types";
import { ErrorNotice } from "./Common";

const similarityFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
const textKey = (text: string) => text.trim().replace(/\s+/g, " ").toLowerCase().normalize("NFC");

export function CriterionSuggestions({ context, rubric, disabled, onAdd }: {
  context: CriterionSuggestionContext;
  rubric: ScreeningCriterion[];
  disabled: boolean;
  onAdd: (criterion: ScreeningCriterion) => void;
}) {
  const [result, setResult] = useState<CriterionSuggestionResult>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function load() {
    const controller = new AbortController();
    request.current = controller;
    setLoading(true);
    setError("");
    setResult(undefined);
    try {
      const response = await api<CriterionSuggestionResult>("/me/criteria-suggestions", {
        ...json("POST", { ...context, existingTexts: rubric.map(({ text }) => text) }),
        signal: controller.signal,
      });
      if (!controller.signal.aborted) setResult(response);
    } catch (reason) {
      if (!controller.signal.aborted) setError((reason as Error).message);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  const existing = new Set(rubric.map(({ text }) => textKey(text)));
  const items = result?.items.filter(({ text }) => !existing.has(textKey(text))) ?? [];
  const full = rubric.length >= 15;
  return (
    <div className="criterion-suggestions">
      <button type="button" className="secondary" onClick={load}
        disabled={disabled || full || loading || !context.description.length || !context.category}>
        Gợi ý tiêu chí
      </button>
      {!context.description.length && <p className="muted">Nhập mô tả công việc để tìm tiêu chí phù hợp.</p>}
      {full && <p className="muted">Đã đạt giới hạn 15 tiêu chí.</p>}
      {loading && <p role="status">Đang tìm tiêu chí…</p>}
      <ErrorNotice message={error} />
      {result?.status === "no_data" && <p role="status">Chưa có dữ liệu tiêu chí cho ngành này.</p>}
      {result?.status === "no_matches" && <p role="status">Chưa tìm thấy tiêu chí mới phù hợp.</p>}
      {result?.status === "ok" && !items.length && <p role="status">Đã thêm tất cả gợi ý hiển thị.</p>}
      {result && !!items.length && (
        <ul aria-label="Tiêu chí gợi ý">
          {items.map(({ id, text, category, importance, full: fullRule, partial, similarity, jobCount }) => (
            <li key={id}>
              <div>
                <strong>{text}</strong>
                <p className="muted">
                  Độ tương đồng {similarityFormat.format(similarity)} · Xuất hiện ở {jobCount}/{result.totalJobs} tin cùng ngành
                </p>
              </div>
              <button type="button" className="secondary" disabled={disabled || full}
                aria-label={`Thêm tiêu chí: ${text}`}
                onClick={() => onAdd({ id: crypto.randomUUID(), text, category, importance, full: fullRule, partial })}>
                Thêm
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
