"""Prepare blind labels, compare annotators and measure requirement matching.

Only the explicit `run` command calls a provider. Other commands are offline.
"""
import argparse
import asyncio
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .ai import (PROMPT_VERSION, make_analyzer, redact_contacts, reserve_ai_request,
                 safe_error, validate_evidence, weighted_score)
from .config import Settings
from .database import make_database
from .demo_data import generate
from .files import extract_text
from .rubric import SCORING_VERSION, STATUS_POINTS
from .schemas import AIResult, JobInput

FIELDS = ["caseId", "requirementId", "status", "evidence", "note"]


def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def prepare(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if (directory / "manifest.json").exists() or any(directory.glob("labels*.csv")):
        raise ValueError("Use a new output directory; existing benchmark/labels will not be overwritten.")
    cases, rows = [], []
    for job in generate(directory / "cvs"):
        skills = job["snapshot"]["skills"]
        rubric = []
        for index, (text, category, weight, full, partial) in enumerate([
            (f"Thực hành {skills[0]}", "skills", 35, f"Có công việc hoặc dự án cụ thể áp dụng {skills[0]}.", f"Chỉ đề cập kiến thức hoặc đang học {skills[0]}, chưa có công việc thực hành."),
            (f"Thực hành {skills[1]}", "skills", 25, f"Có công việc hoặc dự án cụ thể áp dụng {skills[1]}.", f"Chỉ đề cập kiến thức hoặc đang học {skills[1]}, chưa có công việc thực hành."),
            ("Ít nhất hai năm kinh nghiệm liên quan", "experience", 25, "CV ghi rõ ít nhất hai năm làm việc liên quan đến vị trí; không cộng chồng thời gian.", "Có kinh nghiệm liên quan dưới hai năm hoặc có công việc liên quan nhưng chưa rõ thời gian."),
            ("Dự án hoặc thành tích liên quan", "projects", 15, "Có công việc/dự án liên quan với kết quả cụ thể hoặc số liệu được ghi rõ.", "Có mô tả dự án hoặc công việc liên quan nhưng chưa có kết quả cụ thể."),
        ]):
            rubric.append({"id": f"R{index + 1}", "text": text, "category": category,
                           "importance": "preferred" if category == "projects" else "required",
                           "weight": weight, "full": full, "partial": partial})
        snapshot = {**job["snapshot"], "rubric": rubric, "rubricConfirmed": False, "scoringVersion": SCORING_VERSION}
        for index, cv in enumerate(job["cvs"]):
            case_id = f"{job['id']}-{cv['id']}"
            cases.append({"id": case_id, "job": job["id"], "split": "test" if index in (1, 3) else "dev",
                          "cvText": extract_text((directory / "cvs" / cv["filename"]).read_bytes(), cv["filename"]),
                          "snapshot": snapshot})
            rows.extend({"caseId": case_id, "requirementId": row["id"], "status": "", "evidence": "", "note": ""} for row in rubric)
    dump(directory / "manifest.json", {"version": 1, "synthetic": True, "labelled": False,
         "warning": "Rubric examples must be reviewed by humans before annotation. Small starter dataset, not a validated benchmark.",
         "cases": cases})
    # Do not expose the legacy demo's heuristic ranks to independent annotators.
    dump(directory / "cvs" / "dataset.json", {"synthetic": True, "cases": [
        {"id": case["id"], "snapshot": case["snapshot"], "cvText": case["cvText"]} for case in cases]})
    for name in ("labels-reviewer-A.csv", "labels-reviewer-B.csv"):
        write_labels(directory / name, rows)
    print(f"Prepared {len(cases)} unlabelled CV/JD cases and {len(rows)} empty requirement labels per reviewer.")


def write_labels(path, rows):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def read_pack(path, require_confirmed=False):
    pack = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = pack["cases"]
    if not cases or len({row["id"] for row in cases}) != len(cases):
        raise ValueError("Cases must have unique IDs and cannot be empty")
    for row in cases:
        if row["split"] not in ("dev", "test") or not 30 <= len(row["cvText"]) <= 30000:
            raise ValueError("Invalid split or CV length")
        snapshot = row["snapshot"]
        if snapshot.get("scoringVersion") != SCORING_VERSION:
            raise ValueError("Unsupported scoring version in benchmark manifest")
        if require_confirmed and snapshot.get("rubricConfirmed") is not True:
            raise ValueError("Review and explicitly confirm benchmark rubric before running AI or scoring")
        JobInput.model_validate({"title": snapshot["title"], "category": "Benchmark", "location": "Benchmark",
            "salary": "Benchmark", **{key: snapshot[key] for key in ("description", "requirements", "weights", "rubric")}, "rubricConfirmed": True})
        if not snapshot["rubric"]:
            raise ValueError("Requirement benchmark needs a confirmed rubric")
    return cases


def read_labels(path, cases):
    expected = {(case["id"], row["id"]): case for case in cases for row in case["snapshot"]["rubric"]}
    labels = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = (row["caseId"], row["requirementId"])
            if key not in expected or key in labels:
                raise ValueError("Unknown or duplicate label key")
            status = row["status"].strip()
            if status and status not in STATUS_POINTS:
                raise ValueError("Invalid label status")
            if status:
                quote = row["evidence"].strip()
                if not row["note"].strip():
                    raise ValueError("Each completed human label needs a note")
                if status == "not_evidenced" and quote:
                    raise ValueError("not_evidenced must leave evidence empty")
                if status != "not_evidenced" and (not quote or " ".join(quote.split()).casefold() not in " ".join(expected[key]["cvText"].split()).casefold()):
                    raise ValueError("Human evidence must be an exact CV excerpt")
            labels[key] = {**row, "status": status}
    if set(labels) != set(expected):
        raise ValueError("Label file must include every expected row, blank statuses are allowed")
    return labels


def agreement(cases, left, right):
    keys = [key for key in left if left[key]["status"] and right[key]["status"]]
    same = sum(left[key]["status"] == right[key]["status"] for key in keys)
    return {"expectedLabels": len(left), "jointlyLabelled": len(keys), "coverage": len(keys) / len(left),
            "agreement": same / len(keys) if keys else None,
            "disagreements": [{"caseId": key[0], "requirementId": key[1], "reviewerA": left[key], "reviewerB": right[key]}
                              for key in keys if left[key]["status"] != right[key]["status"]]}


def fingerprint(case, identity):
    return hashlib.sha256(json.dumps([case, identity, PROMPT_VERSION, SCORING_VERSION], sort_keys=True).encode()).hexdigest()


async def run(cases, output, split):
    settings = Settings()
    settings.validate()
    if not settings.ai_configured:
        raise ValueError("Provider is not configured")
    output = Path(output)
    previous = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {"records": []}
    records, blocked, called = [], None, False
    engine, sessions = make_database(settings.database_url)
    analyzer = make_analyzer(settings, lambda: reserve_ai_request(sessions, settings))
    try:
        for case in cases:
            if split != "all" and case["split"] != split:
                continue
            key = fingerprint(case, settings.analysis_model)
            cached = next((row for row in previous["records"] if row.get("cacheKey") == key and row.get("result")), None)
            row = {"caseId": case["id"], "cacheKey": key, "cached": False}
            text = redact_contacts(case["cvText"])
            if cached:
                try:
                    result = validate_evidence(AIResult.model_validate(cached["result"]), text, case["snapshot"])
                    row.update(result=result.model_dump(), score=weighted_score(result, case["snapshot"]["weights"], case["snapshot"]["rubric"]), cached=True)
                except ValueError:
                    cached = None
            if not cached:
                if blocked:
                    row.update(error=blocked, skipped=True)
                else:
                    try:
                        if called:
                            await asyncio.sleep(settings.ai_interval)
                        reserve_ai_request(sessions, settings)
                        called = True
                        async with asyncio.timeout(settings.ai_timeout):
                            result = validate_evidence(await analyzer.analyze(text, case["snapshot"], settings.analysis_model), text, case["snapshot"])
                        row.update(result=result.model_dump(), score=weighted_score(result, case["snapshot"]["weights"], case["snapshot"]["rubric"]))
                    except Exception as error:
                        # Stop at first failure: inspect it before consuming more of the shared quota.
                        blocked = safe_error(error)
                        row.update(error=blocked)
            records.append(row)
            dump(output, {"providerIdentity": settings.analysis_model, "promptVersion": PROMPT_VERSION,
                          "scoringVersion": SCORING_VERSION, "updatedAt": datetime.now(timezone.utc).isoformat(),
                          "records": records})
    finally:
        engine.dispose()
    print(f"Saved {len(records)} records. Successful: {sum(bool(row.get('result')) for row in records)}. Shared daily limit unchanged.")


def report(cases, labels, predictions, split):
    selected = [case for case in cases if split == "all" or case["split"] == split]
    if not selected:
        raise ValueError("Selected split is empty")
    records = predictions["records"]
    if len({row["caseId"] for row in records}) != len(records):
        raise ValueError("Duplicate prediction case")
    by_id = {row["caseId"]: row for row in records}
    expected = sum(len(case["snapshot"]["rubric"]) for case in selected)
    confusion, mismatches, errors = Counter(), [], []
    compared, labelled, predicted, correct = 0, 0, 0, 0
    for case in selected:
        reference = [labels[(case["id"], req["id"])]["status"] for req in case["snapshot"]["rubric"]]
        labelled += sum(bool(status) for status in reference)
        row = by_id.get(case["id"])
        if not row or not row.get("result"):
            continue
        if row.get("cacheKey") != fingerprint(case, predictions.get("providerIdentity")) or predictions.get("promptVersion") != PROMPT_VERSION or predictions.get("scoringVersion") != SCORING_VERSION:
            raise ValueError("Predictions do not match the current dataset, prompt or scoring version")
        result = validate_evidence(AIResult.model_validate(row["result"]), redact_contacts(case["cvText"]), case["snapshot"])
        predicted += len(case["snapshot"]["rubric"])
        matches = {match.requirementId: match.status for match in result.requirementMatches}
        for req, gold in zip(case["snapshot"]["rubric"], reference):
            if not gold:
                continue
            guess = matches[req["id"]]
            compared += 1
            confusion[(gold, guess)] += 1
            correct += gold == guess
            if gold != guess:
                mismatches.append({"caseId": case["id"], "requirementId": req["id"], "requirement": req["text"], "human": gold, "ai": guess})
        if all(reference):
            human = sum(STATUS_POINTS[status] * req["weight"] / 100 for status, req in zip(reference, case["snapshot"]["rubric"]))
            ai = weighted_score(result, case["snapshot"]["weights"], case["snapshot"]["rubric"])
            errors.append(abs(human - ai))
    per_class = {}
    for status in STATUS_POINTS:
        tp = confusion[(status, status)]
        support = sum(n for (gold, _), n in confusion.items() if gold == status)
        guesses = sum(n for (_, guess), n in confusion.items() if guess == status)
        precision, recall = tp / guesses if guesses else 0, tp / support if support else 0
        per_class[status] = {"support": support, "precision": precision if guesses else None,
                             "recall": recall if support else None, "f1": 2 * precision * recall / (precision + recall) if precision + recall else (0 if support else None)}
    return {"split": split, "cases": len(selected), "expectedLabels": expected, "labelled": labelled,
            "predicted": predicted, "compared": compared, "coverage": compared / expected,
            "accuracyOnCompared": correct / compared if compared else None,
            "meanAbsoluteScoreError": sum(errors) / len(errors) if errors else None,
            "scoreComparedCases": len(errors), "perClass": per_class,
            "macroF1OnSupportedClasses": (sum(row["f1"] for row in per_class.values() if row["support"]) / sum(bool(row["support"]) for row in per_class.values())) if compared else None,
            "confusion": [{"human": a, "ai": b, "count": n} for (a, b), n in sorted(confusion.items())],
            "mismatches": mismatches, "complete": compared == expected,
            "warning": "No overall quality claim without independent human labels, sufficient coverage and representative held-out data. Exact quote checks do not verify semantic correctness."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare_parser = sub.add_parser("prepare")
    prepare_parser.add_argument("--out", type=Path, required=True)
    confirm_parser = sub.add_parser("confirm")
    confirm_parser.add_argument("--manifest", type=Path, required=True)
    confirm_parser.add_argument("--reviewer", required=True, help="Human who reviewed the rubric before annotation")
    for command in ("compare", "run", "report"):
        child = sub.add_parser(command)
        child.add_argument("--manifest", type=Path, required=True)
        child.add_argument("--output", type=Path, required=True)
        if command == "compare":
            child.add_argument("--reviewer-a", type=Path, required=True)
            child.add_argument("--reviewer-b", type=Path, required=True)
        else:
            child.add_argument("--split", choices=["dev", "test", "all"], default="dev" if command == "run" else "test")
        if command == "report":
            child.add_argument("--labels", type=Path, required=True)
            child.add_argument("--predictions", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.out)
            return
        cases = read_pack(args.manifest, require_confirmed=args.command in ("run", "report"))
        if args.command == "confirm":
            if len(args.reviewer.strip()) < 2:
                raise ValueError("Specify the human reviewer")
            pack = json.loads(args.manifest.read_text(encoding="utf-8"))
            for case in pack["cases"]:
                case["snapshot"]["rubricConfirmed"] = True
            pack["rubricReview"] = {"reviewer": args.reviewer.strip(), "confirmedAt": datetime.now(timezone.utc).isoformat()}
            dump(args.manifest, pack)
            print("Rubric confirmation recorded. Freeze this manifest before independent annotation.")
            return
        sources = [args.manifest] + [getattr(args, name) for name in ("labels", "predictions", "reviewer_a", "reviewer_b") if hasattr(args, name)]
        if any(args.output.resolve() == source.resolve() for source in sources):
            raise ValueError("Output cannot overwrite input data or human labels")
        if args.command == "run":
            asyncio.run(run(cases, args.output, args.split))
        elif args.command == "compare":
            if args.reviewer_a.resolve() == args.reviewer_b.resolve():
                raise ValueError("Use two independently annotated files")
            dump(args.output, agreement(cases, read_labels(args.reviewer_a, cases), read_labels(args.reviewer_b, cases)))
        else:
            dump(args.output, report(cases, read_labels(args.labels, cases), json.loads(args.predictions.read_text(encoding="utf-8")), args.split))
    except (ValueError, KeyError, OSError) as error:
        # Validation text only; provider failures are sanitized inside run().
        detail = str(error) if type(error) is ValueError else "Check paths, JSON/CSV schema and field types."
        raise SystemExit(f"Benchmark input/output invalid ({type(error).__name__}): {detail}") from None


if __name__ == "__main__":
    main()
