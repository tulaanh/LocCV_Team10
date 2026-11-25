export type Role = "candidate" | "recruiter";
export type User = {
  id: string;
  email: string;
  role: Role;
  name: string;
  phone: string;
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
export type RubricRequirement = {
  id: string; text: string; category: keyof Weights; importance: "required" | "preferred";
  weight: number; full: string; partial: string;
};
export type RequirementMatch = { requirementId: string; status: "met" | "partial" | "not_evidenced" | "contradicted";
  evidence: string[]; explanation: string; missing: string[] };
export type Job = {
  id: string;
  title: string;
  company: string;
  companyInfo: string;
  companyProfile?: Company;
  category: string;
  location: string;
  salary: string;
  mark: string;
  color: string;
  description: string[];
  requirements: string[];
  benefits: string[];
  skills: string[];
  experience: string;
  workingHours: string;
  weights: Weights;
  rubric?: RubricRequirement[];
  rubricConfirmed?: boolean;
  revision: number;
  isOpen: boolean;
  createdAt: string;
};
export type JobInput = Omit<
  Job,
  "id" | "company" | "companyInfo" | "companyProfile" | "mark" | "color" | "revision" | "createdAt"
>;
export type Page<T> = {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
};
export type CV = { id: string; filename: string; createdAt: string };
export type Criterion = {
  score: number;
  evidence: string[];
  missing: string[];
  explanation: string;
};
export type AIResult = {
  requirementMatches?: RequirementMatch[];
  skills: Criterion;
  experience: Criterion;
  projects: Criterion;
  extractedSkills: string[];
  summary: string;
};
export type Analysis = {
  rubric?: RubricRequirement[];
  id: string;
  applicationId: string;
  candidateName?: string;
  status: "pending" | "running" | "completed" | "failed";
  revision: number;
  stale: boolean;
  score: number | null;
  result: AIResult | null;
  error: string | null;
  debugOutput?: string | null;
  model: string;
  promptVersion: string;
  updatedAt: string;
};
export type ApplicationStatus =
  "received" | "reviewing" | "shortlisted" | "rejected";
export type Application = {
  id: string;
  jobId: string;
  jobTitle: string;
  candidateName: string;
  source: "website" | "recruiter_upload";
  cover: string;
  aiConsent: boolean;
  status: ApplicationStatus;
  createdAt: string;
  cv: CV;
  analysis: Analysis | null;
};
export type AnalysisPage = Page<Analysis> & {
  counts: Record<Analysis["status"], number>;
  revision: number;
};
