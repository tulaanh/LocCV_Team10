from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProfileInput(Input):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(default="", max_length=40)


class CompanyInput(Input):
    name: str = Field(min_length=1, max_length=200)
    info: str = Field(default="", max_length=3000)
    location: str = Field(default="", max_length=120)


class Weights(Input):
    skills: int = Field(default=50, ge=0, le=100)
    experience: int = Field(default=30, ge=0, le=100)
    projects: int = Field(default=20, ge=0, le=100)

    @model_validator(mode="after")
    def total(self):
        if self.skills + self.experience + self.projects != 100:
            raise ValueError("Tổng trọng số phải bằng 100%.")
        return self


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

    @model_validator(mode="after")
    def content_size(self):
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


class Criterion(BaseModel):
    score: float = Field(ge=0, le=100)
    evidence: list[str] = Field(max_length=10)
    missing: list[str] = Field(max_length=10)
    explanation: str = Field(max_length=2000)


class AIResult(BaseModel):
    skills: Criterion
    experience: Criterion
    projects: Criterion
    extractedSkills: list[str] = Field(max_length=100)
    summary: str = Field(max_length=3000)
