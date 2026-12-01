"""Deterministic, versioned HR CV screening rules; never an automated hiring decision."""

SCREENING_VERSION = "hr-screening-v1"
SCORING_VERSION = SCREENING_VERSION
STATUS_POINTS = {"met": 100, "partial": 50, "not_evidenced": 0, "contradicted": 0}
RECOMMENDATIONS = ("interview", "clarify", "hold")
RECOMMENDATION_LABELS = {
    "interview": "Đề xuất phỏng vấn",
    "clarify": "Cân nhắc · Cần làm rõ",
    "hold": "Chưa phù hợp hiện tại",
}
RECOMMENDATION_RANK = {"hold": 0, "clarify": 1, "interview": 2}


def _get(obj, key, default=None):
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)


def requirement_rules(text: str) -> tuple[str, str]:
    return (
        f"CV có bằng chứng cụ thể đáp ứng yêu cầu: {text}",
        f"CV có đề cập liên quan đến '{text}' nhưng chưa rõ thời gian, phạm vi hoặc mức độ thực hành.",
    )


def derive_criteria(job) -> tuple[list[dict], str]:
    """Return normalized HR criteria: recruiter-confirmed rubric or deterministic JD-derived list."""
    rubric = _get(job, "rubric") or []
    if rubric:
        items = []
        for row in rubric[:15]:
            items.append({
                "id": str(_get(row, "id")),
                "text": str(_get(row, "text", "")).strip(),
                "category": str(_get(row, "category", "skills") or "skills"),
                "importance": "preferred" if _get(row, "importance") == "preferred" else "required",
                "full": str(_get(row, "full", "")).strip(),
                "partial": str(_get(row, "partial", "")).strip(),
            })
        return items, "recruiter_confirmed"

    requirements = [str(line).strip() for line in (_get(job, "requirements") or []) if str(line).strip()]
    experience = str(_get(job, "experience") or "").strip()
    skills = [str(skill).strip() for skill in (_get(job, "skills") or []) if str(skill).strip()]
    title = str(_get(job, "title") or "Vị trí tuyển dụng").strip()

    items: list[dict] = []
    for index, line in enumerate(requirements[:10], start=1):
        full, partial = requirement_rules(line)
        items.append({
            "id": f"REQ-{index}",
            "text": line,
            "category": "general",
            "importance": "required",
            "full": full,
            "partial": partial,
        })

    joined_req = " ".join(requirements).casefold()
    if experience and experience.casefold() not in joined_req and len(items) < 15:
        items.append({
            "id": "EXP-1",
            "text": f"Kinh nghiệm: {experience}",
            "category": "experience",
            "importance": "required",
            "full": f"CV ghi rõ thời gian và công việc liên quan đáp ứng mức '{experience}' (không cộng chồng thời gian).",
            "partial": f"CV có kinh nghiệm liên quan nhưng ít hơn '{experience}' hoặc chưa ghi rõ thời gian.",
        })

    skill_index = 0
    for skill in skills:
        if len(items) >= 15:
            break
        if skill.casefold() in joined_req:
            continue
        skill_index += 1
        items.append({
            "id": f"SKL-{skill_index}",
            "text": f"Kỹ năng {skill}",
            "category": "skills",
            "importance": "preferred",
            "full": f"CV thể hiện đã áp dụng {skill} trong công việc hoặc dự án cụ thể.",
            "partial": f"CV chỉ liệt kê {skill} hoặc mới ở mức học tập, chưa có ngữ cảnh áp dụng.",
        })

    if not items:
        items.append({
            "id": "REQ-1",
            "text": title,
            "category": "general",
            "importance": "required",
            "full": f"CV thể hiện năng lực phù hợp trực tiếp với vị trí {title}.",
            "partial": f"CV có một số thông tin liên quan đến vị trí {title} nhưng cần làm rõ thêm.",
        })

    return items, "auto_from_jd"


def _empty_counts():
    return {"total": 0, "met": 0, "partial": 0, "notEvidenced": 0, "contradicted": 0}


def evaluate_screening(matches, criteria) -> dict:
    """Deterministically classify CV screening outcome from verified requirementMatches."""
    if not criteria:
        raise ValueError("Screening criteria cannot be empty")
    by_id = {}
    for row in matches:
        req_id = _get(row, "requirementId")
        if req_id in by_id:
            raise ValueError("Every screening criterion must be evaluated exactly once")
        by_id[req_id] = row
    expected_ids = {_get(row, "id") for row in criteria}
    if set(by_id) != expected_ids:
        raise ValueError("Every screening criterion must be evaluated exactly once")

    req = _empty_counts()
    pref = _empty_counts()
    status_map = {
        "met": "met",
        "partial": "partial",
        "not_evidenced": "notEvidenced",
        "contradicted": "contradicted",
    }

    for criterion in criteria:
        importance = _get(criterion, "importance", "required")
        bucket = pref if importance == "preferred" else req
        status = _get(by_id[_get(criterion, "id")], "status")
        if status not in status_map:
            raise ValueError(f"Unsupported requirement status: {status}")
        bucket["total"] += 1
        bucket[status_map[status]] += 1

    if req["contradicted"] > 0:
        recommendation = "hold"
        reason = f"Có {req['contradicted']} tiêu chí bắt buộc ghi nhận thông tin trái yêu cầu trong CV."
    elif req["total"] > 0:
        if req["met"] == req["total"]:
            recommendation = "interview"
            reason = f"Đáp ứng đầy đủ {req['met']}/{req['total']} tiêu chí bắt buộc."
        elif (req["met"] + req["partial"]) * 2 < req["total"]:
            recommendation = "hold"
            reason = f"Mới có bằng chứng cho {req['met'] + req['partial']}/{req['total']} tiêu chí bắt buộc (thiếu trên 50%)."
        else:
            recommendation = "clarify"
            reason = f"Đạt {req['met']}/{req['total']} tiêu chí bắt buộc và {req['partial']} tiêu chí ở mức một phần; cần hỏi làm rõ khi trao đổi."
    else:
        if (pref["contradicted"] > 0 and pref["met"] == 0) or (pref["met"] + pref["partial"] == 0):
            recommendation = "hold"
            reason = "Chưa có bằng chứng phù hợp với các tiêu chí ưu tiên của vị trí."
        elif pref["met"] * 2 >= pref["total"] and pref["contradicted"] == 0:
            recommendation = "interview"
            reason = f"Đáp ứng rõ {pref['met']}/{pref['total']} tiêu chí ưu tiên."
        else:
            recommendation = "clarify"
            reason = f"Đáp ứng một phần các tiêu chí ưu tiên ({pref['met']} đạt, {pref['partial']} một phần); cần trao đổi thêm."

    base = {"interview": 3000, "clarify": 2000, "hold": 1000}[recommendation]
    priority = float(
        base
        + req["met"] * 20
        + req["partial"] * 8
        - req["contradicted"] * 25
        + pref["met"] * 4
        + pref["partial"] * 2
    )
    return {
        "recommendation": recommendation,
        "priority": priority,
        "summary": {
            "required": req,
            "preferred": pref,
            "ruleVersion": SCREENING_VERSION,
            "reason": reason,
        },
    }
