import { useState, type FormEvent } from "react";
import type { Company } from "../types";
import { api, json } from "../lib/api";
import { ChoiceSelect } from "./Choices";
import { ErrorNotice } from "./Common";

export function CompanyEditor({ initial, onDone }: { initial: Company | null; onDone: (company: Company) => void }) {
  const [draft, setDraft] = useState({ name: initial?.name || "", info: initial?.info || "", location: initial?.location || "",
    industry: initial?.industry || "", size: initial?.size || "", website: initial?.website || "", address: initial?.address || "", contactEmail: initial?.contactEmail || "", contactPhone: initial?.contactPhone || "" });
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  function field(key: keyof typeof draft, value: string) { setDraft(old => ({ ...old, [key]: value })); }
  async function save(event: FormEvent) {
    event.preventDefault(); setError(""); setBusy(true);
    try { onDone(await api<Company>("/me/company", json("PUT", draft))); }
    catch (reason) { setError((reason as Error).message); }
    finally { setBusy(false); }
  }
  return <form className="stack-form company-editor" onSubmit={save}>
    <div className="company-editor-intro"><span className="profile-avatar" aria-hidden="true">{(draft.name.trim() || "DN").split(/\s+/).slice(0, 2).map(word => word[0]).join("").toUpperCase()}</span><div><span className="section-kicker">HỒ SƠ NHÀ TUYỂN DỤNG</span><h3>{draft.name || "Giới thiệu doanh nghiệp của bạn"}</h3><p>Thông tin rõ ràng giúp ứng viên hiểu công ty trước khi gửi hồ sơ.</p></div></div>
    <section className="editor-section"><h3>Thông tin tổng quan</h3>
      <label>Tên doanh nghiệp<input required maxLength={200} value={draft.name} onChange={e => field("name", e.target.value)} autoComplete="organization" /></label>
      <div className="form-grid"><label>Lĩnh vực hoạt động<input maxLength={120} value={draft.industry} onChange={e => field("industry", e.target.value)} placeholder="Ví dụ: Công nghệ phần mềm" /></label>
        <ChoiceSelect label="Quy mô nhân sự" value={draft.size} onChange={value => field("size", value)} options={[{ value: "", label: "Chưa cập nhật" }, ...["1–10", "11–50", "51–200", "201–500", "501–1000", "Trên 1000"].map(value => ({ value, label: `${value} nhân sự` }))]} />
      </div>
      <label>Giới thiệu<textarea maxLength={3000} rows={5} value={draft.info} onChange={e => field("info", e.target.value)} placeholder="Giới thiệu sản phẩm, lĩnh vực, văn hóa làm việc và điều ứng viên có thể mong đợi…" /><small>{draft.info.length}/3.000 ký tự</small></label>
    </section>
    <section className="editor-section"><h3>Địa chỉ và kênh liên hệ</h3><p className="muted">Các thông tin bên dưới được hiển thị công khai trên tin tuyển dụng. Chỉ dùng kênh liên hệ của doanh nghiệp.</p>
      <div className="form-grid"><label>Địa điểm doanh nghiệp<input maxLength={120} value={draft.location} onChange={e => field("location", e.target.value)} placeholder="Tỉnh / thành phố" /></label><label>Website doanh nghiệp<input type="url" maxLength={500} value={draft.website} onChange={e => field("website", e.target.value)} placeholder="https://congty.vn" autoComplete="url" /></label></div>
      <label>Địa chỉ văn phòng<input maxLength={300} value={draft.address} onChange={e => field("address", e.target.value)} placeholder="Tòa nhà, đường, quận/huyện" autoComplete="street-address" /></label>
      <div className="form-grid"><label>Email tuyển dụng<input type="email" maxLength={254} value={draft.contactEmail} onChange={e => field("contactEmail", e.target.value)} placeholder="tuyendung@congty.vn" /></label><label>Điện thoại liên hệ<input type="tel" maxLength={40} value={draft.contactPhone} onChange={e => field("contactPhone", e.target.value)} /></label></div>
    </section>
    <ErrorNotice message={error} /><div className="editor-footer"><p>Thông tin chưa có có thể bổ sung sau. Tên doanh nghiệp là trường bắt buộc.</p><button className="primary" disabled={busy}>{busy ? "Đang lưu…" : "Lưu doanh nghiệp"}</button></div>
  </form>;
}
