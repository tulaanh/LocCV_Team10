from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator
from urllib.parse import urlsplit


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProfileInput(Input):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(default="", max_length=40)
    headline: str = Field(default="", max_length=160)
    location: str = Field(default="", max_length=120)
    bio: str = Field(default="", max_length=1500)


class CompanyInput(Input):
    name: str = Field(min_length=1, max_length=200)
    info: str = Field(default="", max_length=3000)
    location: str = Field(default="", max_length=120)
    industry: str = Field(default="", max_length=120)
    size: Literal["", "1–10", "11–50", "51–200", "201–500", "501–1000", "Trên 1000"] = ""
    website: str = Field(default="", max_length=500)
    address: str = Field(default="", max_length=300)
    contactEmail: str = Field(default="", max_length=254)
    contactPhone: str = Field(default="", max_length=40)

    @field_validator("website")
    @classmethod
    def valid_website(cls, value):
        if value:
            try:
                parsed = urlsplit(value)
                if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password or any(char.isspace() for char in value):
                    raise ValueError()
            except ValueError:
                raise ValueError("Website phải là địa chỉ http/https hợp lệ, không chứa thông tin đăng nhập.") from None
        return value

    @field_validator("contactEmail")
    @classmethod
    def valid_contact_email(cls, value):
        import re
        if value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Email liên hệ không hợp lệ.")
        return value


class Weights(Input):
    skills: int = Field(default=50, ge=0, le=100)
    experience: int = Field(default=30, ge=0, le=100)
    projects: int = Field(default=20, ge=0, le=100)

    @model_validator(mode="after")
    def total(self):
        if self.skills + self.experience + self.projects != 100:
            raise ValueError("Tổng trọng số phải bằng 100%.")
        return self


CriterionId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
CriterionImportance = Literal["required", "preferred"]


class RubricRequirement(Input):
    id: CriterionId
    text: str = Field(min_length=3, max_length=1000)
    category: Literal["skills", "experience", "projects", "general"] = "skills"
    importance: CriterionImportance = "required"
    full: str = Field(min_length=10, max_length=1000)
    partial: str = Field(min_length=10, max_length=1000)


WorkMode = Literal["onsite", "hybrid", "remote"]
SalaryAmount = Annotated[int, Field(strict=True, gt=0, le=2_000_000_000)]


class JobInput(Input):
    title: str = Field(min_length=3, max_length=200)
    category: str = Field(min_length=1, max_length=120)
    location: str = Field(min_length=1, max_length=120)
    salary: str = Field(min_length=1, max_length=120)
    workMode: WorkMode | None = None
    salaryMin: SalaryAmount | None = None
    salaryMax: SalaryAmount | None = None
    expiresOn: date | None = None
    description: list[str] = Field(min_length=1, max_length=30)
    requirements: list[str] = Field(min_length=1, max_length=30)
    benefits: list[str] = Field(default_factory=list, max_length=30)
    skills: list[str] = Field(default_factory=list, max_length=50)
    experience: str = Field(default="", max_length=500)
    workingHours: str = Field(default="Toàn thời gian", max_length=200)
    weights: Weights = Field(default_factory=Weights)
    isOpen: bool = True
    rubric: list[RubricRequirement] = Field(default_factory=list, max_length=15)
    rubricConfirmed: bool = False

    @model_validator(mode="after")
    def content_size(self):
        if self.salaryMin is not None and self.salaryMax is not None and self.salaryMin > self.salaryMax:
            raise ValueError("Lương tối thiểu cần nhỏ hơn hoặc bằng lương tối đa.")
        if self.rubric:
            if not self.rubricConfirmed:
                raise ValueError("Cần xác nhận bộ tiêu chí trước khi lưu.")
            if len({item.id for item in self.rubric}) != len(self.rubric):
                raise ValueError("Mã tiêu chí không được trùng.")
        for values in [self.description, self.requirements, self.benefits, self.skills]:
            if any(not value.strip() or len(value) > 2000 for value in values):
                raise ValueError("Mỗi mục phải có nội dung và tối đa 2000 ký tự.")
        return self


JDLine = Annotated[str, Field(min_length=1, max_length=2000)]


class CareerProfileInput(Input):
    skills: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(default_factory=list, max_length=50)
    targetRole: str = Field(default="", max_length=160)
    industry: str = Field(default="", max_length=120)
    location: str = Field(default="", max_length=120)
    workMode: WorkMode | None = None
    salaryExpectation: SalaryAmount | None = None
    experienceYears: Annotated[int, Field(strict=True, ge=0, le=60)] | None = None
    experience: str = Field(default="", max_length=3000)
    education: str = Field(default="", max_length=2000)
    certifications: str = Field(default="", max_length=2000)
    projects: str = Field(default="", max_length=3000)
    embeddingAllowed: bool = False


class CriterionSuggestionInput(Input):
    category: str = Field(min_length=1, max_length=120)
    description: list[JDLine] = Field(min_length=1, max_length=30)
    title: str = Field(default="", max_length=200)
    requirements: list[JDLine] = Field(default_factory=list, max_length=30)
    skills: list[JDLine] = Field(default_factory=list, max_length=50)
    experience: str = Field(default="", max_length=500)
    existingTexts: list[Annotated[str, Field(max_length=1000)]] = Field(default_factory=list, max_length=15)


class CriterionSuggestion(RubricRequirement):
    similarity: float = Field(ge=0, le=1)
    jobCount: int = Field(ge=1)


class CriterionSuggestionResult(BaseModel):
    status: Literal["ok", "no_data", "no_matches"]
    totalJobs: int = 0
    items: list[CriterionSuggestion] = Field(default_factory=list)


class SkillSuggestionInput(Input):
    description: list[JDLine] = Field(min_length=1, max_length=30)


class SkillSuggestion(BaseModel):
    criterion: RubricRequirement
    skillName: str
    similarity: float = Field(ge=-1, le=1)
    totalJobCount: int = Field(ge=1)
    similarJobCount: int = Field(ge=0)
    mentionedInDescription: bool = False


class SkillSuggestionResult(BaseModel):
    semantic: list[SkillSuggestion] = Field(default_factory=list)
    popular: list[SkillSuggestion] = Field(default_factory=list)
    similarJobs: int = Field(default=0, ge=0)


class JobDraftCriterion(Input):
    skillName: str = Field(min_length=1, max_length=1000)
    text: str = Field(min_length=3, max_length=1000)
    importance: CriterionImportance


class JobDraftInput(SkillSuggestionInput):
    criteria: list[JobDraftCriterion] = Field(default_factory=list, max_length=15)


class JobDraftSource(BaseModel):
    jobId: str
    jobTitle: str


class JobDraftReference(JobDraftSource):
    description: str
    requirements: str


class JobRequirementExample(JobDraftSource):
    excerpt: str


class SkillRequirementExample(BaseModel):
    skillName: str
    example: JobRequirementExample | None = None


class JobRequirementExamples(BaseModel):
    items: list[SkillRequirementExample]


class JobDraft(Input):
    title: str = Field(min_length=3, max_length=200)
    description: list[JDLine] = Field(min_length=1, max_length=30)
    requirements: list[JDLine] = Field(max_length=30)
    skills: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(default_factory=list, max_length=35)


class JobDraftResult(JobDraft):
    sources: list[JobDraftSource]


class ApplicationInput(Input):
    cvId: str
    cover: str = Field(default="", max_length=1000)
    agreed: bool
    aiConsent: bool = False


class CVTextInput(Input):
    text: str = Field(min_length=30, max_length=30000)
    discoverable: bool = False


class CVDiscoverabilityInput(Input):
    discoverable: bool


class RecruiterCVTextInput(CVTextInput):
    name: str = Field(min_length=1, max_length=200)
    authorized: bool


class StatusInput(Input):
    status: Literal["received", "reviewing", "shortlisted", "hired", "rejected"]


class AnalysisInput(Input):
    applicationIds: list[str] = Field(default_factory=list, max_length=100)


class ReviewInput(Input):
    verdict: Literal["agree", "disagree", "uncertain"]
    humanRecommendation: Literal["interview", "clarify", "hold"] | None = None
    note: str = Field(min_length=10, max_length=2000)

    @model_validator(mode="after")
    def recommendation_for_conclusion(self):
        if self.verdict != "uncertain" and self.humanRecommendation is None:
            raise ValueError("Cần chọn kết luận sàng lọc khi đã kết luận đồng ý hoặc không đồng ý.")
        return self


class AIOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, str_strip_whitespace=True)


EvidenceText = Annotated[str, Field(min_length=1, max_length=2000)]
SkillText = Annotated[str, Field(min_length=1, max_length=120)]


class CitationRepair(AIOutput):
    requirementId: str = Field(min_length=1, max_length=64)
    evidence: list[EvidenceText] = Field(max_length=3)


class VerificationRepair(AIOutput):
    requirementId: str = Field(min_length=1, max_length=64)
    missing: list[EvidenceText] = Field(min_length=1, max_length=3)


class EvidenceRepair(AIOutput):
    citations: list[CitationRepair] = Field(max_length=15)
    verificationDetails: list[VerificationRepair] = Field(max_length=15)


class RequirementMatch(AIOutput):
    requirementId: str = Field(min_length=1, max_length=64)
    evidence: list[EvidenceText] = Field(max_length=3)
    missing: list[EvidenceText] = Field(max_length=3, description=(
        "Required and nonempty if status is partial, not_evidenced, or contradicted. "
        "State what still needs verification even if already mentioned in explanation."
    ))
    explanation: str = Field(min_length=1, max_length=1000)
    status: Literal["met", "partial", "not_evidenced", "contradicted"]


class InterviewQuestion(AIOutput):
    requirementId: str = Field(default="", max_length=64)
    question: str = Field(min_length=5, max_length=500)
    purpose: str = Field(min_length=5, max_length=500)


class AIResult(AIOutput):
    extractedSkills: list[SkillText] = Field(max_length=100)
    requirementMatches: list[RequirementMatch] = Field(min_length=1, max_length=15)
    strengths: list[EvidenceText] = Field(max_length=5)
    concerns: list[EvidenceText] = Field(max_length=5)
    interviewQuestions: list[InterviewQuestion] = Field(max_length=5)
    summary: str = Field(min_length=1, max_length=3000)
