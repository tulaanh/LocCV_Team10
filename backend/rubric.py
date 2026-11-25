"""Deterministic, versioned scoring policy; never a hiring decision."""
STATUS_POINTS = {"met": 100, "partial": 50, "not_evidenced": 0, "contradicted": 0}
SCORING_VERSION = "requirement-status-v1"


def score_matches(matches, rubric):
    by_id = {row.requirementId: row for row in matches}
    if len(by_id) != len(matches) or set(by_id) != {row["id"] for row in rubric}:
        raise ValueError("Every rubric requirement must be evaluated exactly once")
    return round(sum(STATUS_POINTS[by_id[row["id"]].status] * row["weight"] / 100 for row in rubric), 2)


def apply_rubric(result, rubric):
    score_matches(result.requirementMatches, rubric)
    by_id = {row.requirementId: row for row in result.requirementMatches}
    for category in ("skills", "experience", "projects"):
        requirements = [row for row in rubric if row["category"] == category]
        criterion = getattr(result, category)
        weight = sum(row["weight"] for row in requirements)
        criterion.score = round(sum(STATUS_POINTS[by_id[row["id"]].status] * row["weight"]
                                    for row in requirements) / weight, 2) if weight else 0
        criterion.evidence = list(dict.fromkeys(quote for row in requirements for quote in by_id[row["id"]].evidence))[:10]
        criterion.missing = list(dict.fromkeys(value for row in requirements for value in by_id[row["id"]].missing))[:10]
        criterion.explanation = "Điểm nhóm được backend tổng hợp từ các yêu cầu rubric; " + ("xem đối chiếu từng yêu cầu bên dưới." if weight else "không có yêu cầu trong nhóm này.")
    return result
