from backend.embeddings import cosine_similarity, job_text


def test_cosine_similarity():
    assert cosine_similarity([1, 0], [1, 0]) == 1
    assert cosine_similarity([1, 0], [0, 1]) == 0


def test_job_text_contains_matching_fields():
    class Job:
        title = "React developer"
        description = ["Build frontend"]
        requirements = ["Testing"]
        skills = ["React"]
        experience = "Two years"

    text = job_text(Job())
    assert "React developer" in text
    assert "Testing" in text
