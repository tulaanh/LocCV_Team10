"""Generate reproducible fictional CVs and three labelled evaluation jobs."""
import json
from pathlib import Path

from docx import Document

from .config import ROOT

CASES = [
    {"id": "frontend", "title": "Frontend React Engineer", "skills": ["React", "TypeScript", "CSS", "Testing"],
     "description": ["Build accessible React interfaces and maintain component tests."], "requirements": ["At least two years of React and TypeScript experience; tested frontend projects."],
     "profiles": [
         ("FE01", 1, "React TypeScript engineer with 4 years of experience. Built accessible storefronts, CSS design systems and 120 component tests. Led migration to TypeScript and reduced loading time by 35%."),
         ("FE02", 1, "Frontend engineer, 3 years developing React and TypeScript applications. Built an analytics dashboard with CSS, accessibility checks and Vitest component tests. Improved test coverage to 85%."),
         ("FE03", 2, "Junior frontend developer with 1 year of React experience and JavaScript. Built a personal portfolio in CSS and a small React task tracker. Learning TypeScript; no professional testing experience yet."),
         ("FE04", 3, "Accountant with 5 years using Excel for monthly financial statements and tax reports. No experience with React, TypeScript, frontend development or software testing."),
         ("FE05", 4, "Applicant interested in technology. Education and employment history not provided. No skills, work experience or completed projects described."),
     ]},
    {"id": "marketing", "title": "Digital Marketing Specialist", "skills": ["SEO", "Content", "Google Analytics", "Campaigns"],
     "description": ["Plan digital marketing campaigns and measure organic acquisition."], "requirements": ["Two years of SEO, content and Google Analytics experience; measurable campaign results."],
     "profiles": [
         ("MK01", 1, "Digital marketing specialist with 4 years managing SEO, content calendars and Google Analytics. Ran campaigns increasing organic traffic by 60% and qualified leads by 25%."),
         ("MK02", 1, "Marketing analyst with 3 years of SEO and content experience. Built Google Analytics dashboards and optimized campaigns. Delivered 40% organic growth over six months."),
         ("MK03", 2, "Marketing intern for 6 months. Wrote content for a student club and supported one social campaign. Basic SEO knowledge; no Google Analytics experience or measured outcomes."),
         ("MK04", 3, "Mechanical technician with 7 years of equipment maintenance. Experience repairing motors and inspecting machinery. No digital marketing or campaign analytics experience."),
         ("MK05", 4, "Candidate seeking work in marketing. No skills, past employment or project details supplied."),
     ]},
    {"id": "sales", "title": "B2B Sales Executive", "skills": ["CRM", "B2B Sales", "Negotiation", "Pipeline"],
     "description": ["Develop B2B customer relationships and manage a sales pipeline."], "requirements": ["Two years in B2B sales, CRM and negotiation; evidence of meeting sales targets."],
     "profiles": [
         ("SA01", 1, "B2B sales executive with 5 years of CRM pipeline management and negotiation. Closed enterprise contracts worth 2 billion VND and achieved 125% of annual sales target."),
         ("SA02", 1, "Account executive with 3 years in B2B sales using CRM. Negotiated software contracts and maintained sales pipeline forecasts. Achieved 110% of quota and retained 90% of accounts."),
         ("SA03", 2, "Retail sales assistant for 1 year. Helped customers and supported a store promotion. No B2B negotiation experience; introductory CRM course completed."),
         ("SA04", 3, "Graphic designer with 6 years of Figma and Photoshop experience. Created brand identities and illustrations. No CRM, B2B sales or negotiation experience."),
         ("SA05", 4, "Applicant interested in sales. No employment, skill or achievement information provided."),
     ]},
]


def generate(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    jobs = []
    for case in CASES:
        cvs = []
        for code, rank, text in case["profiles"]:
            document = Document()
            document.add_paragraph(f"Fictional Candidate {code}")
            document.add_paragraph(text)
            document.save(directory / f"{code}.docx")
            cvs.append({"id": code, "filename": f"{code}.docx", "expectedRank": rank, "text": text})
        jobs.append({"id": case["id"], "snapshot": {"title": case["title"], "description": case["description"], "requirements": case["requirements"], "skills": case["skills"], "experience": "At least 2 years of relevant experience", "weights": {"skills": 50, "experience": 30, "projects": 20}}, "cvs": cvs})
    (directory / "dataset.json").write_text(json.dumps({"synthetic": True, "jobs": jobs}, ensure_ascii=False, indent=2), encoding="utf-8")
    return jobs


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "synthetic")
    args = parser.parse_args()
    generate(args.output)
    print(f"Generated 15 fictional DOCX CVs and 3 labelled jobs in {args.output}")
