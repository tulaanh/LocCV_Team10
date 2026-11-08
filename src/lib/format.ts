import type { ApplicationStatus } from "../types";

export const statuses: Record<ApplicationStatus, string> = {
  received: "Mới nhận",
  reviewing: "Đang xem xét",
  shortlisted: "Danh sách ngắn",
  rejected: "Từ chối",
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
    return "Chỉ hỗ trợ PDF có văn bản và DOCX. Chưa hỗ trợ DOC hoặc PDF scan.";
  if (!file.size || file.size > 5 * 1024 * 1024)
    return "CV phải có dung lượng từ 1 byte đến 5 MB.";
  return null;
}
