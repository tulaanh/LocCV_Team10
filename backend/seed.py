"""Idempotent synthetic data; never creates an authentication bypass."""
from sqlalchemy import select

from .config import Settings
from .database import make_database
from .models import Company, Job, User

SEED_OWNER = "seed-recruiter"
JOBS = [
    ("marketing-tong-hop", "Chuyên viên Marketing tổng hợp", "Marketing", "Hà Nội", "12 - 18 triệu", ["SEO", "Content", "Google Analytics"]),
    ("frontend-react", "Lập trình viên Frontend React", "Công nghệ thông tin", "Hồ Chí Minh", "15 - 25 triệu", ["React", "TypeScript", "CSS", "Testing"]),
    ("nhan-vien-kinh-doanh", "Nhân viên kinh doanh", "Kinh doanh", "Hà Nội", "10 - 20 triệu", ["CRM", "Sales", "Negotiation"]),
    ("chuyen-vien-tuyen-dung", "Chuyên viên tuyển dụng", "Nhân sự", "Đà Nẵng", "10 - 15 triệu", ["Sourcing", "Interview", "ATS"]),
    ("ke-toan-tong-hop", "Kế toán tổng hợp", "Kế toán", "Hồ Chí Minh", "12 - 16 triệu", ["Excel", "Accounting"]),
    ("thiet-ke-do-hoa", "Thiết kế đồ họa", "Thiết kế", "Hà Nội", "12 - 18 triệu", ["Figma", "Photoshop"]),
    ("cham-soc-khach-hang", "Chuyên viên chăm sóc khách hàng", "Kinh doanh", "Đà Nẵng", "9 - 14 triệu", ["CRM", "Communication"]),
    ("hanh-chinh-nhan-su", "Nhân viên hành chính nhân sự", "Nhân sự", "Hồ Chí Minh", "10 - 14 triệu", ["Excel", "HR"]),
    ("noi-dung-so", "Chuyên viên nội dung số", "Marketing", "Hà Nội", "10 - 16 triệu", ["Content", "SEO"]),
]


def seed(sessions, owner_id=SEED_OWNER):
    with sessions() as db:
        if not db.get(User, owner_id):
            db.add(User(id=owner_id, email="seed@example.invalid", name="Nhà tuyển dụng dữ liệu mẫu", role="recruiter"))
            db.flush()
        company = db.scalar(select(Company).where(Company.owner_id == owner_id))
        if company is None:
            company = Company(owner_id=owner_id, name="LOCCV — Doanh nghiệp minh họa", info="Dữ liệu giả lập phục vụ đồ án; không phải tin tuyển dụng thực tế.", location="Việt Nam")
            db.add(company)
            db.flush()
        for job_id, title, category, location, salary, skills in JOBS:
            if not db.get(Job, job_id):
                db.add(Job(id=job_id, company_id=company.id, title=title, category=category, location=location, salary=salary,
                           description=[f"Thực hiện các công việc thuộc lĩnh vực {category}.", "Phối hợp cùng nhóm, báo cáo tiến độ và cải tiến chất lượng."],
                           requirements=[f"Có kiến thức và kinh nghiệm với {', '.join(skills)}.", "Có dự án hoặc thành tích thực tế liên quan."],
                           skills=skills, experience="Từ 1 năm kinh nghiệm liên quan", benefits=["Thu nhập theo năng lực", "Cơ hội phát triển kỹ năng"], working_hours="Thứ Hai đến thứ Sáu"))
        db.commit()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-id", default=SEED_OWNER, help="ID nhà tuyển dụng đã đăng nhập, để quản lý được các tin seed")
    args = parser.parse_args()
    engine, sessions = make_database(Settings().database_url)
    seed(sessions, args.owner_id)
    engine.dispose()
    print("Seed completed (idempotent).")
