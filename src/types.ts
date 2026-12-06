export type Role = "candidate" | "recruiter";
export type User = {
  id: string;
  email: string;
  role: Role;
  name: string;
  phone: string;
  careerOnboardingPending?: boolean;
  headline?: string;
  location?: string;
  bio?: string;
};
export type Company = {
  id: string;
  name: string;
  info: string;
  location: string;
  industry?: string;
  size?: string;
  website?: string;
  address?: string;
  contactEmail?: string;
  contactPhone?: string;
};
export type Weights = { skills: number; experience: number; projects: number };
export type ScreeningRecommendation = "interview" | "clarify" | "hold";
export type ScreeningCriterion = {
  id: string;
  text: string;
  category: "skills" | "experience" | "projects" | "general";
  importance: "required" | "preferred";
  full: string;
  partial: string;
};
export type RubricRequirement = ScreeningCriterion;
export type CriterionSuggestion = ScreeningCriterion & {
  similarity: number;
  jobCount: number;
};
export type CriterionSuggestionResult = {
  status: "ok" | "no_data" | "no_matches";
  totalJobs: number;
  items: CriterionSuggestion[];
};
export type SkillSuggestion = {
  criterion: ScreeningCriterion;
  skillName: string;
  similarity: number;
  totalJobCount: number;
  similarJobCount: number;
  mentionedInDescription: boolean;
};
export type SkillSuggestionResult = {
  semantic: SkillSuggestion[];
  popular: SkillSuggestion[];
  similarJobs: number;
};
export type JobRequirementExamples = {
  items: {
    skillName: string;
    example: { jobId: string; jobTitle: string; excerpt: string } | null;
  }[];
};
export type JobDraft = {
  title: string;
  description: string[];
  requirements: string[];
  skills: string[];
  sources: { jobId: string; jobTitle: string }[];
};
export type RequirementMatch = {
  requirementId: string;
  status: "met" | "partial" | "not_evidenced" | "contradicted";
  evidence: string[];
  explanation: string;
  missing: string[];
};
export type CriterionCounts = {
  total: number;
  met: number;
  partial: number;
  notEvidenced: number;
  contradicted: number;
};
export type ScreeningSummary = {
  required: CriterionCounts;
  preferred: CriterionCounts;
  ruleVersion: string;
  reason: string;
};
export type InterviewQuestion = {
  requirementId: string;
  question: string;
  purpose: string;
};
export type WorkMode = "onsite" | "hybrid" | "remote";
export type CareerProfile = {
  skills: string[];
  targetRole: string;
  industry: string;
  location: string;
  workMode: WorkMode | null;
  salaryExpectation: number | null;
  experienceYears: number | null;
  experience: string;
  education: string;
  certifications: string;
  projects: string;
  embeddingAllowed: boolean;
};
export type RecommendationFeed = {
  personalized: boolean;
  items: {
    job: JobCardData;
    reason: string;
    skillCoverage: number | null;
    matchedSkills: string[];
    unconfirmedSkills: string[];
    exploration: boolean;
  }[];
};
export type Job = {
  id: string;
  title: string;
  company: string;
  companyInfo: string;
  companyProfile?: Company;
  category: string;
  location: string;
  salary: string;
  workMode?: WorkMode | null;
  salaryMin?: number | null;
  salaryMax?: number | null;
  expiresOn?: string | null;
  isExpired?: boolean;
  acceptingApplications?: boolean;
  mark: string;
  color: string;
  description: string[];
  requirements: string[];
  benefits: string[];
  skills: string[];
  experience: string;
  workingHours: string;
  weights: Weights;
  rubric?: ScreeningCriterion[];
  rubricConfirmed?: boolean;
  criteria?: ScreeningCriterion[];
  criteriaSource?: "recruiter_confirmed" | "auto_from_jd";
  revision: number;
  isOpen: boolean;
  createdAt: string;
};
export type JobCardData = Pick<Job,
  "id" | "title" | "company" | "category" | "location" | "salary" | "mark" | "color" | "skills" | "isOpen" | "workMode" | "salaryMin" | "salaryMax" | "expiresOn" | "isExpired" | "acceptingApplications"
>;
export type JobInput = Omit<
  Job,
  "id" | "company" | "companyInfo" | "companyProfile" | "mark" | "color" | "revision" | "createdAt" | "weights" | "criteria" | "criteriaSource" | "isExpired" | "acceptingApplications"
> & { weights?: Weights };
export type CriterionSuggestionContext = Pick<JobInput,
  "category" | "title" | "description" | "requirements" | "skills" | "experience"
>;
export type Page<T> = {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
};
export type CV = { id: string; filename: string; createdAt: string; discoverable: boolean };
export type AIResult = {
  extractedSkills: string[];
  requirementMatches: RequirementMatch[];
  strengths: string[];
  concerns: string[];
  interviewQuestions: InterviewQuestion[];
  summary: string;
};
export type Analysis = {
  rubric?: ScreeningCriterion[];
  criteria?: ScreeningCriterion[];
  criteriaSource?: "recruiter_confirmed" | "auto_from_jd";
  id: string;
  applicationId: string;
  candidateName?: string;
  applicationStatus?: ApplicationStatus;
  cvId?: string;
  status: "pending" | "running" | "completed" | "failed";
  revision: number;
  stale: boolean;
  recommendation: ScreeningRecommendation | null;
  screeningSummary: ScreeningSummary | null;
  result: AIResult | null;
  error: string | null;
  manualReview?: { message: string } | null;
  debugOutput?: string | null;
  model: string;
  provider: "gemini" | "nine_router";
  promptVersion: string;
  updatedAt: string;
};
export type ApplicationStatus =
  "received" | "reviewing" | "shortlisted" | "hired" | "rejected";
export type Application = {
  id: string;
  jobId: string;
  jobTitle: string;
  candidateName: string;
  source: "website" | "recruiter_upload";
  cover: string;
  aiConsent: boolean;
  status: ApplicationStatus;
  reachedStatuses?: ApplicationStatus[];
  createdAt: string;
  cv: CV;
  analysis: Analysis | null;
};
export type AnalysisPage = Page<Analysis> & {
  unfilteredTotal?: number;
  counts: Record<Analysis["status"], number>;
  recommendationCounts: Record<ScreeningRecommendation, number>;
  revision: number;
};

export type CandidateSearchResult = {
  cvId: string;
  candidateName: string;
  filename: string;
  score: number;
  createdAt: string;
  imported: boolean;
};

export type CandidateSearchPage = {
  items: CandidateSearchResult[];
  total: number;
  limit: number;
  threshold: number;
  embeddingFailures?: number;
  model: string;
};
