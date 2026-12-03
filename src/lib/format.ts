import type { ApplicationStatus, ScreeningRecommendation } from "../types";

export const recommendationLabels: Record<ScreeningRecommendation, string> = {
  interview: "Đề xuất phỏng vấn",
  clarify: "Cân nhắc · Cần làm rõ",
  hold: "Chưa phù hợp hiện tại",
};
export const recommendationDescriptions: Record<ScreeningRecommendation, string> = {
  interview: "CV có bằng chứng đáp ứng đầy đủ các tiêu chí bắt buộc của vị trí.",
  clarify: "CV đáp ứng một phần yêu cầu; nên trao đổi ngắn để xác minh các mục chưa rõ.",
  hold: "Thiếu nhiều tiêu chí bắt buộc hoặc có thông tin trái yêu cầu.",
};

export const statuses: Record<ApplicationStatus, string> = {
  received: "Chờ sàng lọc",
  reviewing: "Đang rà soát",
  shortlisted: "Hồ sơ tiềm năng",
  hired: "Mời phỏng vấn",
  rejected: "Chưa phù hợp",
};
export const analysisStatuses = {
  pending: "Đang chờ",
  running: "Đang phân tích",
  completed: "Hoàn thành",
  failed: "Phân tích lỗi",
};
export const categories = [
  "Tất cả",
  "Kinh doanh",
  "Marketing",
  "Công nghệ thông tin",
  "Nhân sự",
  "Kế toán",
  "Thiết kế",
];
export const locations = [
  "Tất cả địa điểm",
  "Hà Nội",
  "Hồ Chí Minh",
  "Đà Nẵng",
  "Từ xa",
];
export const lines = (value: string) =>
  value
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);
export const dateLabel = (value: string) =>
  new Date(value).toLocaleString("vi-VN", { timeZone: "Asia/Bangkok" });
export function validateCV(file: File): string | null {
  if (!/\.(pdf|docx)$/i.test(file.name))
    return "Chỉ hỗ trợ PDF và DOCX. Chưa hỗ trợ DOC.";
  if (!file.size || file.size > 5 * 1024 * 1024)
    return "CV phải có dung lượng từ 1 byte đến 5 MB.";
  return null;
}
