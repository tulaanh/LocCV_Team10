"""Evaluate real provider responses with production redaction and daily budget."""
import asyncio
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations

from .ai import (AnalysisFailure, PROMPT_VERSION, error_code, make_analyzer, redact_contacts,
                 reserve_ai_request, safe_error, validate_evidence)
from .config import ROOT, Settings
from .demo_data import generate
from .database import make_database
from .files import extract_text
from .rubric import SCREENING_VERSION, derive_criteria, evaluate_screening


def metrics(records):
    cohorts = defaultdict(list)
    for row in records:
        cohorts[row["job"]].append(row["expectedRank"])
    complete = len(cohorts) == 3 and all(sorted(ranks) == [1, 1, 2, 3, 4] for ranks in cohorts.values())
    ids = [(row["job"], row["cv"]) for row in records if "cv" in row]
    complete = complete and len(ids) == len(set(ids))
    expected, compared, correct = 0, 0, 0
    for left, right in combinations(records, 2):
        if left["job"] != right["job"] or left["expectedRank"] == right["expectedRank"]:
            continue
        expected += 1
        if (left.get("score") is None or right.get("score") is None
                or not math.isfinite(left["score"]) or not math.isfinite(right["score"])):
            continue
        compared += 1
        if (left["expectedRank"] - right["expectedRank"]) * (left["score"] - right["score"]) < 0:
            correct += 1
    accuracy = correct / compared if compared else None
    return {"expectedPairs": expected, "evaluatedPairs": compared, "correctPairs": correct,
            "pairwiseAccuracy": accuracy, "coverage": compared / expected if expected else 0,
            "processedCVs": len(records),
            "targetMet": bool(complete and len(records) == 15 and all(row.get("score") is not None for row in records)
                              and expected and expected == compared and accuracy is not None and accuracy >= 0.8)}


async def evaluate():
    settings = Settings()
    settings.validate()
    if not settings.ai_configured:
        raise SystemExit("AI provider configuration is missing. Live evaluation has NOT been run; no scores were fabricated.")
    directory = ROOT / "artifacts" / "synthetic"
    jobs = generate(directory)
    output = ROOT / "artifacts" / "evaluation.json"
    previous = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {"records": []}
    records = []
    engine, sessions = make_database(settings.database_url)
    analyzer = make_analyzer(settings, lambda: reserve_ai_request(sessions, settings))
    blocked, called = None, False
    try:
        for job in jobs:
            criteria, criteria_source = derive_criteria(job["snapshot"])
            snapshot = {**job["snapshot"], "criteria": criteria, "criteriaSource": criteria_source, "screeningVersion": SCREENING_VERSION}
            for cv in job["cvs"]:
                text = redact_contacts(extract_text((directory / cv["filename"]).read_bytes(), cv["filename"]))
                key = hashlib.sha256(json.dumps([text, snapshot, settings.analysis_model, PROMPT_VERSION], sort_keys=True).encode()).hexdigest()
                cached = next((row for row in previous["records"] if row.get("cacheKey") == key and row.get("score") is not None), None)
                row = cached or {"job": job["id"], "cv": cv["id"], "expectedRank": cv["expectedRank"], "cacheKey": key}
                if not cached:
                    if blocked:
                        row.update(score=None, skipped=True, error="Chưa gọi AI: " + blocked)
                    else:
                        try:
                            if called:
                                await asyncio.sleep(settings.ai_interval)
                            reserve_ai_request(sessions, settings)
                            called = True
                            async with asyncio.timeout(settings.ai_timeout):
                                result = validate_evidence(await analyzer.analyze(text, snapshot, settings.analysis_model), text, snapshot)
                            screening = evaluate_screening(result.requirementMatches, criteria)
                            row.update(score=screening["priority"], recommendation=screening["recommendation"],
                                       screeningSummary=screening["summary"], result=result.model_dump())
                        except Exception as error:
                            row.update(score=None, error=safe_error(error))
                            if error_code(error) in (401, 403, 429) or isinstance(error, AnalysisFailure):
                                blocked = safe_error(error)
                records.append(row)
                report = {"mode": f"live-{settings.ai_provider}", "synthetic": True, "model": settings.ai_model, "providerIdentity": settings.analysis_model, "promptVersion": PROMPT_VERSION,
                          "updatedAt": datetime.now(timezone.utc).isoformat(), "records": records, "metrics": metrics(records)}
                output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(metrics(records), indent=2))
        print(f"Saved real evaluation results: {output}")
        if blocked:
            print("Evaluation stopped calling the provider: " + blocked.encode("ascii", "backslashreplace").decode())
    finally:
        engine.dispose()


if __name__ == "__main__":
    asyncio.run(evaluate())
