"""API tìm kiếm việc làm mẫu cho giao diện LOCCV."""

from fastapi import FastAPI, Query, HTTPException

app = FastAPI(title="LOCCV demo API")

JOBS = [
    {"id": "marketing-tong-hop", "title": "Chuyên viên Marketing tổng hợp", "company": "Công ty mẫu An Nhiên", "category": "Marketing", "location": "Hà Nội", "salary": "12 - 18 triệu", "mark": "AN", "color": "#eaf4ff"},
    {"id": "frontend-react", "title": "Lập trình viên Frontend React", "company": "Công ty mẫu Công nghệ Việt", "category": "Công nghệ thông tin", "location": "Hồ Chí Minh", "salary": "15 - 25 triệu", "mark": "V", "color": "#e6f6ef"},
    {"id": "nhan-vien-kinh-doanh", "title": "Nhân viên kinh doanh", "company": "Công ty mẫu Đại Dương", "category": "Kinh doanh", "location": "Hà Nội", "salary": "10 - 20 triệu", "mark": "DD", "color": "#fff3e1"},
    {"id": "chuyen-vien-tuyen-dung", "title": "Chuyên viên tuyển dụng", "company": "Công ty mẫu Bình Minh", "category": "Nhân sự", "location": "Đà Nẵng", "salary": "10 - 15 triệu", "mark": "BM", "color": "#fff0e8"},
    {"id": "ke-toan-tong-hop", "title": "Kế toán tổng hợp", "company": "Công ty mẫu Thành Công", "category": "Kế toán", "location": "Hồ Chí Minh", "salary": "12 - 16 triệu", "mark": "TC", "color": "#eff0ff"},
    {"id": "thiet-ke-do-hoa", "title": "Thiết kế đồ họa", "company": "Công ty mẫu Sáng Tạo", "category": "Thiết kế", "location": "Hà Nội", "salary": "12 - 18 triệu", "mark": "ST", "color": "#fceefa"},
    {"id": "cham-soc-khach-hang", "title": "Chuyên viên chăm sóc khách hàng", "company": "Công ty mẫu Mặt Trời", "category": "Kinh doanh", "location": "Đà Nẵng", "salary": "9 - 14 triệu", "mark": "MT", "color": "#fff3e1"},
    {"id": "hanh-chinh-nhan-su", "title": "Nhân viên hành chính nhân sự", "company": "Công ty mẫu Phương Nam", "category": "Nhân sự", "location": "Hồ Chí Minh", "salary": "10 - 14 triệu", "mark": "PN", "color": "#eaf4ff"},
    {"id": "noi-dung-so", "title": "Chuyên viên nội dung số", "company": "Công ty mẫu Mây Xanh", "category": "Marketing", "location": "Hà Nội", "salary": "10 - 16 triệu", "mark": "MX", "color": "#e6f6ef"},
]


@app.get("/api/jobs")
def search_jobs(q: str = Query(default="", max_length=100), location: str = "Tất cả địa điểm"):
    keyword = q.strip().casefold()
    return [
        job for job in JOBS
        if (location == "Tất cả địa điểm" or job["location"] == location)
        and (not keyword or keyword in " ".join((job["title"], job["company"], job["category"])).casefold())
    ]


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = next ( (item for item in JOBS if item["id"] == job_id), None)
    if job is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy việc làm")
    return {
        **job,
        "description": [f"Thực hiện các công việc thuộc lĩnh vực {job['category']} theo kế hoạch của nhóm.", "Phối hợp với các bộ phận liên quan và báo cáo tiến độ công việc."],
        "requirements": ["Có kiến thức phù hợp với vị trí ứng tuyển.", "Chủ động trong công việc, giao tiếp và làm việc nhóm tốt."],
        "benefits": ["Thu nhập theo thỏa thuận và năng lực.", "Được hướng dẫn công việc và có cơ hội phát triển kỹ năng."],
        "workingHours": "Toàn thời gian, từ thứ Hai đến thứ Sáu",
        "experience": "Theo yêu cầu vị trí",
        "companyInfo": "Doanh nghiệp mẫu thuộc dữ liệu minh họa của LOCCV.",
    }
