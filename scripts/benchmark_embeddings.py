"""Empirical benchmark comparing Jina, NVIDIA, and Gemini embeddings on LocCV Vietnamese data.

Usage:
    python -m scripts.benchmark_embeddings
"""
import hashlib
import json
import math
import os
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types

from backend.ai import redact_contacts
from backend.config import ROOT
from backend.files import extract_text

CACHE_PATH = ROOT / "artifacts" / "embedding_benchmark_cache.json"
OUTPUT_PATH = ROOT / "artifacts" / "embedding_benchmark_results.json"
MANIFEST_PATH = ROOT / "artifacts" / "cv_dataset" / "manifest.json"
JOBS_PATH = ROOT / "backend" / "data" / "topcv_sample_jobs.json"

TIER_GRADE = {
    "strong_match": 3,
    "partial_match": 2,
    "entry_level": 1,
    "off_domain_or_weak": 0,
}

CATEGORIES = [
    "Công nghệ thông tin",
    "Marketing",
    "Kinh doanh",
    "Nhân sự",
    "Kế toán",
    "Thiết kế",
]


def format_jd(job: dict[str, Any]) -> str:
    """Format a TopCV sample JD into clean structured Vietnamese text."""
    parts = [
        f"Vị trí tuyển dụng: {job.get('title', '').strip()}",
        f"Ngành nghề: {job.get('category', '').strip()}",
        f"Kinh nghiệm yêu cầu: {job.get('experience', '').strip()}",
    ]
    skills = [str(s).strip() for s in job.get("skills", []) if str(s).strip()]
    if skills:
        parts.append("Kỹ năng: " + ", ".join(skills))
    desc = [str(d).strip() for d in job.get("description", []) if str(d).strip()]
    if desc:
        parts.append("Mô tả công việc:\n- " + "\n- ".join(desc))
    reqs = [str(r).strip() for r in job.get("requirements", []) if str(r).strip()]
    if reqs:
        parts.append("Yêu cầu ứng viên:\n- " + "\n- ".join(reqs))
    return "\n".join(parts)


def load_dataset() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load all 94 JDs and 120 redacted CVs."""
    jobs_raw = json.loads(JOBS_PATH.read_text(encoding="utf-8"))
    jds = [
        {
            "id": str(job["id"]),
            "title": str(job.get("title", "")),
            "category": str(job["category"]),
            "text": format_jd(job),
        }
        for job in jobs_raw
    ]

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    cvs_dir = MANIFEST_PATH.parent
    cvs = []
    for item in manifest["items"]:
        docx_path = cvs_dir / item["docxPath"]
        raw_text = extract_text(docx_path.read_bytes(), docx_path.name)
        clean_text = redact_contacts(raw_text)
        cvs.append(
            {
                "code": str(item["code"]),
                "category": str(item["category"]),
                "tier": str(item["tier"]),
                "grade": TIER_GRADE[item["tier"]],
                "targetRole": str(item.get("targetRole", "")),
                "text": clean_text,
            }
        )
    return jds, cvs


def _text_hash(texts: list[str], extra: str) -> str:
    payload = json.dumps({"extra": extra, "texts": texts}, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _load_cache() -> dict[str, Any]:
    if CACHE_PATH.exists():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    return {}


def _save_cache(cache: dict[str, Any]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")


def _retry_sleep(attempt: int, retry_after: str | None = None) -> float:
    if retry_after:
        try:
            val = float(retry_after)
            if 0 < val <= 60:
                return val
        except ValueError:
            pass
    return min(30.0, 2.0 * (2 ** attempt))


def _run_batched(
    texts: list[str],
    batch_size: int,
    pace_seconds: float,
    call_batch,
) -> dict[str, Any]:
    """Run batched embedding calls with pacing, retries, and latency tracking."""
    vectors: list[list[float]] = []
    batch_latencies_ms: list[float] = []
    total_tokens = 0
    retries_used = 0
    wall_t0 = time.perf_counter()

    total_batches = math.ceil(len(texts) / batch_size)
    for idx in range(total_batches):
        if idx > 0 and pace_seconds > 0:
            time.sleep(pace_seconds)
        batch = texts[idx * batch_size : (idx + 1) * batch_size]

        for attempt in range(6):
            t0 = time.perf_counter()
            try:
                vecs, tokens = call_batch(batch)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if len(vecs) != len(batch):
                    raise RuntimeError(f"Expected {len(batch)} vectors, got {len(vecs)}")
                vectors.extend(vecs)
                batch_latencies_ms.append(elapsed_ms)
                if tokens is not None:
                    total_tokens += int(tokens)
                break
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status in (429, 500, 502, 503, 504) and attempt < 5:
                    retries_used += 1
                    wait_s = _retry_sleep(attempt, exc.response.headers.get("Retry-After"))
                    time.sleep(wait_s)
                    continue
                raise RuntimeError(f"HTTP {status}: {exc.response.text[:300]}") from exc
            except Exception as exc:
                msg = str(exc)
                is_transient = any(
                    k in msg.lower()
                    for k in ("429", "500", "502", "503", "504", "timeout", "rate", "resource_exhausted", "unavailable")
                )
                if is_transient and attempt < 5:
                    retries_used += 1
                    time.sleep(_retry_sleep(attempt))
                    continue
                raise

    wall_ms = (time.perf_counter() - wall_t0) * 1000.0
    api_ms = sum(batch_latencies_ms)
    return {
        "vectors": vectors,
        "timing": {
            "items": len(texts),
            "batches": total_batches,
            "batchSize": batch_size,
            "apiTimeMs": round(api_ms, 2),
            "wallTimeMs": round(wall_ms, 2),
            "avgBatchMs": round(api_ms / total_batches, 2) if total_batches else 0.0,
            "avgItemApiMs": round(api_ms / len(texts), 2) if texts else 0.0,
            "p95BatchMs": round(float(np.percentile(batch_latencies_ms, 95)), 2) if batch_latencies_ms else 0.0,
            "retriesUsed": retries_used,
            "totalTokens": total_tokens if total_tokens > 0 else None,
        },
    }


def embed_jina(texts: list[str], task: str) -> dict[str, Any]:
    api_key = os.environ["JINA_API_KEY"]

    def call_batch(batch: list[str]) -> tuple[list[list[float]], int | None]:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                "https://api.jina.ai/v1/embeddings",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "jina-embeddings-v3", "task": task, "input": batch},
            )
            resp.raise_for_status()
            data = resp.json()
            items = sorted(data["data"], key=lambda x: x["index"])
            vecs = [item["embedding"] for item in items]
            tokens = (data.get("usage") or {}).get("total_tokens")
            return vecs, tokens

    return _run_batched(texts, batch_size=20, pace_seconds=0.5, call_batch=call_batch)


def embed_nvidia(texts: list[str], role: str) -> dict[str, Any]:
    api_key = os.environ["NVIDIA_API_KEY"]

    def call_batch(batch: list[str]) -> tuple[list[list[float]], int | None]:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                "https://openrouter.ai/api/v1/embeddings",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "nvidia/nemotron-3.5-embed-1b:free", "input": batch},
            )
            resp.raise_for_status()
            data = resp.json()
            items = sorted(data["data"], key=lambda x: x["index"])
            vecs = [item["embedding"] for item in items]
            tokens = (data.get("usage") or {}).get("total_tokens")
            return vecs, tokens

    return _run_batched(texts, batch_size=12, pace_seconds=1.5, call_batch=call_batch)


def embed_gemini(texts: list[str], task_type: str) -> dict[str, Any]:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def call_batch(batch: list[str]) -> tuple[list[list[float]], int | None]:
        res = client.models.embed_content(
            model="gemini-embedding-001",
            contents=batch,
            config=types.EmbedContentConfig(task_type=task_type),
        )
        vecs = [list(emb.values) for emb in res.embeddings]
        return vecs, None

    return _run_batched(texts, batch_size=20, pace_seconds=1.0, call_batch=call_batch)


def get_or_embed(
    cache: dict[str, Any],
    cache_key: str,
    texts: list[str],
    extra: str,
    embed_fn,
) -> dict[str, Any]:
    h = _text_hash(texts, extra)
    entry = cache.get(cache_key)
    if entry and entry.get("hash") == h and len(entry.get("vectors", [])) == len(texts):
        return {"vectors": entry["vectors"], "timing": entry["timing"], "fromCache": True}
    result = embed_fn()
    cache[cache_key] = {"hash": h, "vectors": result["vectors"], "timing": result["timing"]}
    _save_cache(cache)
    return {**result, "fromCache": False}


def _l2_normalize(mat: np.ndarray) -> np.ndarray:
    if not np.all(np.isfinite(mat)):
        raise ValueError("Embedding matrix contains NaN or Inf values")
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise ValueError("Zero-norm embedding vector encountered")
    return mat / norms


def _dcg(rels: list[int], k: int) -> float:
    return sum((2 ** rel - 1) / math.log2(idx + 2) for idx, rel in enumerate(rels[:k]))


def _roc_auc(pos_scores: list[float], neg_scores: list[float]) -> float:
    total = len(pos_scores) * len(neg_scores)
    if total == 0:
        return 0.0
    wins = 0.0
    for p in pos_scores:
        for n in neg_scores:
            if p > n:
                wins += 1.0
            elif p == n:
                wins += 0.5
    return wins / total


def evaluate_model(
    jd_vecs: list[list[float]],
    cv_vecs: list[list[float]],
    jds: list[dict[str, Any]],
    cvs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute retrieval, ranking, score-distribution, classification, and footprint metrics."""
    J = _l2_normalize(np.asarray(jd_vecs, dtype=np.float64))
    C = _l2_normalize(np.asarray(cv_vecs, dtype=np.float64))
    dim = int(J.shape[1])
    S = J @ C.T  # shape (94, 120)

    p5_list, p10_list, sp5_list = [], [], []
    r10_list, r20_list = [], []
    mrr_list, ndcg10_list, ndcg20_list, map_list = [], [], [], []
    pairwise_correct, pairwise_total = 0, 0
    within_auc_list, global_auc_list = [], []

    tier_scores: dict[str, list[float]] = defaultdict(list)
    cross_scores: list[float] = []

    per_cat: dict[str, dict[str, list[float]]] = {
        cat: defaultdict(list) for cat in CATEGORIES
    }
    per_cat_pairs: dict[str, list[int]] = {cat: [0, 0] for cat in CATEGORIES}

    for i, jd in enumerate(jds):
        cat = jd["category"]
        sims = S[i]
        order = np.argsort(-sims, kind="mergesort")

        grades = [
            cv["grade"] if cv["category"] == cat else 0
            for cv in cvs
        ]
        binary_rels = [1 if g >= 1 else 0 for g in grades]
        strict_rels = [1 if g == 3 else 0 for g in grades]
        total_rel = sum(binary_rels)  # 17 per category

        ranked_grades = [grades[idx] for idx in order]
        ranked_bin = [binary_rels[idx] for idx in order]
        ranked_strict = [strict_rels[idx] for idx in order]

        p5 = sum(ranked_bin[:5]) / 5.0
        p10 = sum(ranked_bin[:10]) / 10.0
        sp5 = sum(ranked_strict[:5]) / 5.0
        r10 = sum(ranked_bin[:10]) / total_rel
        r20 = sum(ranked_bin[:20]) / total_rel

        # MRR for first strong_match in the same category
        mrr = 0.0
        for rank_idx, is_strong in enumerate(ranked_strict, start=1):
            if is_strong:
                mrr = 1.0 / rank_idx
                break

        ideal_grades = sorted(grades, reverse=True)
        ndcg10 = _dcg(ranked_grades, 10) / _dcg(ideal_grades, 10)
        ndcg20 = _dcg(ranked_grades, 20) / _dcg(ideal_grades, 20)

        # Average Precision (binary relevant)
        hits = 0
        ap_sum = 0.0
        for rank_idx, rel in enumerate(ranked_bin, start=1):
            if rel:
                hits += 1
                ap_sum += hits / rank_idx
        ap = ap_sum / total_rel

        p5_list.append(p5)
        p10_list.append(p10)
        sp5_list.append(sp5)
        r10_list.append(r10)
        r20_list.append(r20)
        mrr_list.append(mrr)
        ndcg10_list.append(ndcg10)
        ndcg20_list.append(ndcg20)
        map_list.append(ap)

        per_cat[cat]["ndcg10"].append(ndcg10)
        per_cat[cat]["mrr"].append(mrr)
        per_cat[cat]["p5"].append(p5)
        per_cat[cat]["sp5"].append(sp5)

        # Score distributions & within-category pairwise ranking
        same_cat_indices = [idx for idx, cv in enumerate(cvs) if cv["category"] == cat]
        other_cat_indices = [idx for idx, cv in enumerate(cvs) if cv["category"] != cat]

        for idx in same_cat_indices:
            tier_scores[cvs[idx]["tier"]].append(float(sims[idx]))
        for idx in other_cat_indices:
            cross_scores.append(float(sims[idx]))

        strong_in_cat = [float(sims[idx]) for idx in same_cat_indices if cvs[idx]["tier"] == "strong_match"]
        off_in_cat = [float(sims[idx]) for idx in same_cat_indices if cvs[idx]["tier"] == "off_domain_or_weak"]
        within_auc_list.append(_roc_auc(strong_in_cat, off_in_cat))

        pos_global = [float(sims[idx]) for idx in range(len(cvs)) if binary_rels[idx] == 1]
        neg_global = [float(sims[idx]) for idx in range(len(cvs)) if binary_rels[idx] == 0]
        global_auc_list.append(_roc_auc(pos_global, neg_global))

        cat_ok, cat_tot = 0, 0
        for a_pos in range(len(same_cat_indices)):
            for b_pos in range(a_pos + 1, len(same_cat_indices)):
                ia, ib = same_cat_indices[a_pos], same_cat_indices[b_pos]
                ga, gb = cvs[ia]["grade"], cvs[ib]["grade"]
                if ga == gb:
                    continue
                pairwise_total += 1
                cat_tot += 1
                if (ga - gb) * (float(sims[ia]) - float(sims[ib])) > 0:
                    pairwise_correct += 1
                    cat_ok += 1
        per_cat_pairs[cat][0] += cat_ok
        per_cat_pairs[cat][1] += cat_tot

        if strong_in_cat and off_in_cat:
            per_cat[cat]["deltaStrongVsOff"].append(float(np.mean(strong_in_cat) - np.mean(off_in_cat)))
        per_cat[cat]["deltaStrongVsCross"].append(
            float(np.mean(strong_in_cat) - np.mean([float(sims[idx]) for idx in other_cat_indices]))
        )

    # CV -> Category Classification for 102 non-weak CVs (grade >= 1)
    top1_hits, top3_hits, total_non_weak = 0, 0, 0
    for j, cv in enumerate(cvs):
        if cv["grade"] == 0:
            continue
        total_non_weak += 1
        cv_sims = S[:, j]
        jd_order = np.argsort(-cv_sims, kind="mergesort")
        if jds[int(jd_order[0])]["category"] == cv["category"]:
            top1_hits += 1
        top3_cats = [jds[int(idx)]["category"] for idx in jd_order[:3]]
        majority_cat = Counter(top3_cats).most_common(1)[0][0]
        if majority_cat == cv["category"]:
            top3_hits += 1

    dist_summary = {}
    for label, vals in [
        ("strong_match", tier_scores["strong_match"]),
        ("partial_match", tier_scores["partial_match"]),
        ("entry_level", tier_scores["entry_level"]),
        ("off_domain_or_weak", tier_scores["off_domain_or_weak"]),
        ("cross_category", cross_scores),
    ]:
        arr = np.asarray(vals, dtype=np.float64)
        dist_summary[label] = {
            "count": int(arr.size),
            "mean": round(float(np.mean(arr)), 4),
            "std": round(float(np.std(arr)), 4),
            "min": round(float(np.min(arr)), 4),
            "max": round(float(np.max(arr)), 4),
        }

    delta_strong_off = round(dist_summary["strong_match"]["mean"] - dist_summary["off_domain_or_weak"]["mean"], 4)
    delta_strong_cross = round(dist_summary["strong_match"]["mean"] - dist_summary["cross_category"]["mean"], 4)

    bytes_per_vec = dim * 4
    mb_100k = round((100_000 * bytes_per_vec) / (1024 * 1024), 2)

    per_category_summary = {}
    for cat in CATEGORIES:
        ok, tot = per_cat_pairs[cat]
        per_category_summary[cat] = {
            "jdCount": len(per_cat[cat]["ndcg10"]),
            "ndcg10": round(float(np.mean(per_cat[cat]["ndcg10"])), 4),
            "mrrStrong": round(float(np.mean(per_cat[cat]["mrr"])), 4),
            "precisionAt5": round(float(np.mean(per_cat[cat]["p5"])), 4),
            "strongPrecisionAt5": round(float(np.mean(per_cat[cat]["sp5"])), 4),
            "pairwiseAccuracy": round(ok / tot, 4) if tot else 0.0,
            "deltaStrongVsOff": round(float(np.mean(per_cat[cat]["deltaStrongVsOff"])), 4),
            "deltaStrongVsCross": round(float(np.mean(per_cat[cat]["deltaStrongVsCross"])), 4),
        }

    return {
        "dimension": dim,
        "storage": {
            "bytesPerVectorFloat32": bytes_per_vec,
            "estimatedMBFor100kCVs": mb_100k,
        },
        "retrieval": {
            "precisionAt5": round(float(np.mean(p5_list)), 4),
            "precisionAt10": round(float(np.mean(p10_list)), 4),
            "strongPrecisionAt5": round(float(np.mean(sp5_list)), 4),
            "recallAt10": round(float(np.mean(r10_list)), 4),
            "recallAt20": round(float(np.mean(r20_list)), 4),
            "mrrStrong": round(float(np.mean(mrr_list)), 4),
            "ndcgAt10": round(float(np.mean(ndcg10_list)), 4),
            "ndcgAt20": round(float(np.mean(ndcg20_list)), 4),
            "map": round(float(np.mean(map_list)), 4),
        },
        "ranking": {
            "pairwiseTierAccuracy": round(pairwise_correct / pairwise_total, 4),
            "pairwiseCorrect": pairwise_correct,
            "pairwiseTotal": pairwise_total,
            "withinCategoryRocAucStrongVsOff": round(float(np.mean(within_auc_list)), 4),
            "globalRocAucRelevantVsIrrelevant": round(float(np.mean(global_auc_list)), 4),
        },
        "classification": {
            "nonWeakCVs": total_non_weak,
            "top1CategoryAccuracy": round(top1_hits / total_non_weak, 4),
            "top3MajorityCategoryAccuracy": round(top3_hits / total_non_weak, 4),
        },
        "scoreDistribution": dist_summary,
        "separation": {
            "deltaStrongVsOffDomain": delta_strong_off,
            "deltaStrongVsCrossCategory": delta_strong_cross,
        },
        "perCategory": per_category_summary,
    }


def main() -> None:
    load_dotenv(".env")
    jds, cvs = load_dataset()
    jd_texts = [jd["text"] for jd in jds]
    cv_texts = [cv["text"] for cv in cvs]
    print(f"Loaded {len(jds)} JDs and {len(cvs)} redacted CVs across {len(CATEGORIES)} categories.")

    cache = _load_cache()
    models_spec = [
        {
            "key": "jina",
            "label": "Jina Embedding (jina-embeddings-v3)",
            "modelId": "jina-embeddings-v3",
            "provider": "Jina AI API",
            "embedJDs": lambda: embed_jina(jd_texts, "retrieval.query"),
            "embedCVs": lambda: embed_jina(cv_texts, "retrieval.passage"),
            "extraJD": "jina-embeddings-v3|retrieval.query",
            "extraCV": "jina-embeddings-v3|retrieval.passage",
        },
        {
            "key": "nvidia",
            "label": "NVIDIA Embedding (nvidia/nemotron-3.5-embed-1b:free)",
            "modelId": "nvidia/nemotron-3.5-embed-1b:free",
            "provider": "OpenRouter Embeddings API",
            "embedJDs": lambda: embed_nvidia(jd_texts, "query"),
            "embedCVs": lambda: embed_nvidia(cv_texts, "passage"),
            "extraJD": "nvidia/nemotron-3.5-embed-1b:free|query",
            "extraCV": "nvidia/nemotron-3.5-embed-1b:free|passage",
        },
        {
            "key": "gemini",
            "label": "Gemini Embedding (gemini-embedding-001)",
            "modelId": "gemini-embedding-001",
            "provider": "Google Gemini API (google-genai)",
            "embedJDs": lambda: embed_gemini(jd_texts, "RETRIEVAL_QUERY"),
            "embedCVs": lambda: embed_gemini(cv_texts, "RETRIEVAL_DOCUMENT"),
            "extraJD": "gemini-embedding-001|RETRIEVAL_QUERY",
            "extraCV": "gemini-embedding-001|RETRIEVAL_DOCUMENT",
        },
    ]

    results = {}
    for spec in models_spec:
        k = spec["key"]
        print(f"\nRunning {spec['label']} ...")
        jd_res = get_or_embed(cache, f"{k}_jds", jd_texts, spec["extraJD"], spec["embedJDs"])
        cv_res = get_or_embed(cache, f"{k}_cvs", cv_texts, spec["extraCV"], spec["embedCVs"])
        print(
            f"  JDs embedded: {len(jd_res['vectors'])} (api={jd_res['timing']['apiTimeMs']} ms, cached={jd_res['fromCache']}) | "
            f"CVs embedded: {len(cv_res['vectors'])} (api={cv_res['timing']['apiTimeMs']} ms, cached={cv_res['fromCache']})"
        )
        metrics = evaluate_model(jd_res["vectors"], cv_res["vectors"], jds, cvs)
        results[k] = {
            "label": spec["label"],
            "modelId": spec["modelId"],
            "provider": spec["provider"],
            "timing": {
                "jd": jd_res["timing"],
                "cv": cv_res["timing"],
                "combinedApiTimeMs": round(jd_res["timing"]["apiTimeMs"] + cv_res["timing"]["apiTimeMs"], 2),
                "combinedAvgItemApiMs": round(
                    (jd_res["timing"]["apiTimeMs"] + cv_res["timing"]["apiTimeMs"]) / (len(jds) + len(cvs)), 2
                ),
            },
            "metrics": metrics,
        }

    report = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "jdCount": len(jds),
            "cvCount": len(cvs),
            "categories": CATEGORIES,
            "jdSource": str(JOBS_PATH.relative_to(ROOT)),
            "cvSource": str(MANIFEST_PATH.relative_to(ROOT)),
        },
        "models": results,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved benchmark results to {OUTPUT_PATH}")

    print("\n=== SUMMARY ===")
    header = (
        f"{'Model':<10} | {'Dim':>4} | {'NDCG@10':>7} | {'P@5':>6} | {'SP@5':>6} | "
        f"{'R@20':>6} | {'MRR':>6} | {'PairAcc':>7} | {'AUC_W':>6} | {'Top1Cat':>7} | {'Δ(S-O)':>7} | {'API(ms/item)':>12}"
    )
    print(header)
    print("-" * len(header))
    for k in ("jina", "nvidia", "gemini"):
        m = results[k]["metrics"]
        r = m["retrieval"]
        rk = m["ranking"]
        cl = m["classification"]
        sep = m["separation"]
        tm = results[k]["timing"]
        print(
            f"{k:<10} | {m['dimension']:>4} | {r['ndcgAt10']:>7.4f} | {r['precisionAt5']:>6.4f} | {r['strongPrecisionAt5']:>6.4f} | "
            f"{r['recallAt20']:>6.4f} | {r['mrrStrong']:>6.4f} | {rk['pairwiseTierAccuracy']:>7.4f} | "
            f"{rk['withinCategoryRocAucStrongVsOff']:>6.4f} | {cl['top1CategoryAccuracy']:>7.4f} | "
            f"{sep['deltaStrongVsOffDomain']:>7.4f} | {tm['combinedAvgItemApiMs']:>12.2f}"
        )


if __name__ == "__main__":
    main()
