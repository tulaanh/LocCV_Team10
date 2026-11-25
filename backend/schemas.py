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


class RubricRequirement(Input):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    text: str = Field(min_length=3, max_length=1000)
    category: Literal["skills", "experience", "projects"]
    importance: Literal["required", "preferred"]
    weight: int = Field(ge=1, le=100, strict=True)
    full: str = Field(min_length=10, max_length=1000)
    partial: str = Field(min_length=10, max_length=1000)


class JobInput(Input):
    title: str = Field(min_length=3, max_length=200)
    category: str = Field(min_length=1, max_length=120)
    location: str = Field(min_length=1, max_length=120)
    salary: str = Field(min_length=1, max_length=120)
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
        if self.rubric:
            if not self.rubricConfirmed:
                raise ValueError("Cần xác nhận rubric trước khi lưu.")
            if sum(item.weight for item in self.rubric) != 100:
                raise ValueError("Tổng trọng số rubric phải bằng 100%.")
            if len({item.id for item in self.rubric}) != len(self.rubric):
                raise ValueError("Mã yêu cầu rubric không được trùng.")
        for values in [self.description, self.requirements, self.benefits, self.skills]:
            if any(not value.strip() or len(value) > 2000 for value in values):
                raise ValueError("Mỗi mục phải có nội dung và tối đa 2000 ký tự.")
        return self


class ApplicationInput(Input):
    cvId: str
    cover: str = Field(default="", max_length=1000)
    agreed: bool
    aiConsent: bool = False


class CVTextInput(Input):
    text: str = Field(min_length=30, max_length=30000)


class RecruiterCVTextInput(CVTextInput):
    name: str = Field(min_length=1, max_length=200)
    authorized: bool


class StatusInput(Input):
    status: Literal["received", "reviewing", "shortlisted", "rejected"]


class AnalysisInput(Input):
    applicationIds: list[str] = Field(default_factory=list, max_length=100)


class ReviewInput(Input):
    verdict: Literal["agree", "disagree", "uncertain"]
    humanScore: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False, strict=True)
    note: str = Field(min_length=10, max_length=2000)

    @model_validator(mode="after")
    def score_for_conclusion(self):
        if self.verdict != "uncertain" and self.humanScore is None:
            raise ValueError("Cần nhập điểm đối chiếu khi đã kết luận đồng ý hoặc không đồng ý.")
        return self


class AIOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, str_strip_whitespace=True)


EvidenceText = Annotated[str, Field(min_length=1, max_length=2000)]
SkillText = Annotated[str, Field(min_length=1, max_length=120)]


class Criterion(AIOutput):
    score: float = Field(ge=0, le=100)
    evidence: list[EvidenceText] = Field(max_length=10)
    missing: list[EvidenceText] = Field(max_length=10)
    explanation: str = Field(min_length=1, max_length=2000)


class RequirementMatch(AIOutput):
    requirementId: str = Field(min_length=1, max_length=64)
    status: Literal["met", "partial", "not_evidenced", "contradicted"]
    evidence: list[EvidenceText] = Field(max_length=3)
    explanation: str = Field(min_length=1, max_length=1000)
    missing: list[EvidenceText] = Field(max_length=3)


class AIResult(AIOutput):
    skills: Criterion
    experience: Criterion
    projects: Criterion
    extractedSkills: list[SkillText] = Field(max_length=100)
    summary: str = Field(min_length=1, max_length=3000)
    requirementMatches: list[RequirementMatch] = Field(default_factory=list, max_length=15)
