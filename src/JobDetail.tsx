import {useEffect, useRef, useState} from 'react';
import type {Job} from './main';

type Detail = Job & {description:string[]; requirements:string[]; benefits:string[]; workingHours:string; experience:string; companyInfo:string};
type Props = {id:string; jobs:Job[]; onLogout:()=>void};

export function JobDetail({id, jobs, onLogout}:Props) {
  const [job,setJob]=useState<Detail|null>(null);
  const [status,setStatus]=useState<'loading'|'ready'|'missing'|'error'>('loading');
  const [applyOpen,setApplyOpen]=useState(false);
  const applyButtonRef=useRef<HTMLButtonElement>(null);
  const [saved,setSaved]=useState<string[]>(()=>{try {const stored=JSON.parse(localStorage.getItem('loccv-saved-jobs') || '[]'); return Array.isArray(stored) ? stored.filter((value):value is string=>typeof value==='string') : [];} catch {return []}});
  useEffect(()=>{
    const controller=new AbortController();
    setStatus('loading'); setJob(null); setApplyOpen(false); window.scrollTo(0,0);
    fetch(`/api/jobs/${encodeURIComponent(id)}`,{signal:controller.signal}).then(async response=>{
      if(response.status===404){setStatus('missing');return}
      if(!response.ok) throw new Error('API error');
      const data:Detail=await response.json(); setJob(data); setStatus('ready');
    }).catch(error=>{if(error.name!=='AbortError')setStatus('error')});
    return ()=>controller.abort();
  },[id]);
  const toggleSaved=()=>{const next=saved.includes(id)?saved.filter(item=>item!==id):[...saved,id];setSaved(next);try{localStorage.setItem('loccv-saved-jobs',JSON.stringify(next))}catch{/* Storage can be unavailable in private browsing. */}};
  const related=job ? jobs.filter(item=>item.id!==job.id).sort((a,b)=>Number(b.category===job.category)-Number(a.category===job.category)).slice(0,3):[];
  return <><header className="topbar"><div className="top-inner"><a href="#jobs" className="brand-link"><span className="logo">LOC<span>CV</span><i>.</i></span></a><nav aria-label="Điều hướng chính"><a href="#jobs">Việc làm</a><a href="#categories">Ngành nghề</a><a href="#companies">Doanh nghiệp</a></nav><div className="account"><span className="avatar">D</span><span className="account-name">Tài khoản demo</span><button onClick={onLogout}>Đăng xuất</button></div></div></header><main className="detail-page"><div className="detail-wrap"><div className="breadcrumbs"><a href="#jobs">Việc làm</a><span> / </span><span>Chi tiết tuyển dụng</span></div>
  {status==='loading' && <div className="detail-state" role="status">Đang tải thông tin việc làm...</div>}
  {status==='missing' && <div className="detail-state"><h1>Không tìm thấy việc làm</h1><p>Tin tuyển dụng này không có trong danh sách mẫu.</p><a href="#jobs">← Quay lại danh sách việc làm</a></div>}
  {status==='error' && <div className="detail-state" role="alert"><h1>Không thể tải thông tin</h1><p>Hãy kiểm tra máy chủ FastAPI và thử tải lại trang.</p><a href="#jobs">← Quay lại danh sách việc làm</a></div>}
  {status==='ready' && job && <div className="detail-layout"><div className="detail-main"><section className="detail-card detail-heading"><span className="detail-label">TIN TUYỂN DỤNG MẪU</span><h1>{job.title}</h1><p className="detail-salary">{job.salary}</p><div className="detail-facts"><div><span>Địa điểm</span><strong>{job.location}</strong></div><div><span>Kinh nghiệm</span><strong>{job.experience}</strong></div><div><span>Hình thức</span><strong>Toàn thời gian</strong></div></div><div className="detail-actions"><button ref={applyButtonRef} className="primary" onClick={()=>setApplyOpen(true)}>Ứng tuyển ngay</button><button className="save-job" aria-pressed={saved.includes(job.id)} onClick={toggleSaved}>{saved.includes(job.id)?'♥ Đã lưu tin':'♡ Lưu tin'}</button></div></section><div className="demo-strip">Thông tin tuyển dụng và doanh nghiệp trên trang là dữ liệu minh họa.</div><section className="detail-card detail-content"><h2>Chi tiết việc làm</h2><section><h3>Tổng quan</h3><p><strong>Ngành nghề:</strong> {job.category}</p><p><strong>Mức lương:</strong> {job.salary}</p></section><DetailList title="Mô tả công việc" items={job.description}/><DetailList title="Yêu cầu ứng viên" items={job.requirements}/><DetailList title="Quyền lợi" items={job.benefits}/><section><h3>Địa điểm và thời gian làm việc</h3><p><strong>Địa điểm:</strong> {job.location}</p><p><strong>Thời gian:</strong> {job.workingHours}</p></section></section></div><aside className="detail-sidebar"><section className="detail-card"><div className="company-heading"><div className="company-mark" style={{background:job.color}}>{job.mark}</div><div><span className="detail-label">DOANH NGHIỆP MẪU</span><h2>{job.company}</h2></div></div><p>{job.companyInfo}</p><p><strong>Địa điểm:</strong> {job.location}</p></section><section className="detail-card"><h2>Thông tin chung</h2><dl className="detail-list"><div><dt>Ngành nghề</dt><dd>{job.category}</dd></div><div><dt>Kinh nghiệm</dt><dd>{job.experience}</dd></div><div><dt>Hình thức làm việc</dt><dd>Toàn thời gian</dd></div></dl></section><section className="detail-card"><h2>Việc làm liên quan</h2><div className="related-list">{related.map(item=><a href={`#/jobs/${item.id}`} className="related-job" key={item.id}><div className="company-mark" style={{background:item.color}}>{item.mark}</div><div><strong>{item.title}</strong><span>{item.company}</span><small>{item.salary} · {item.location}</small></div></a>)}</div></section></aside></div>}</div></main>{applyOpen&&job&&<ApplyModal job={job} onClose={()=>setApplyOpen(false)} returnFocus={()=>applyButtonRef.current?.focus()}/>}</>;
}
function DetailList({title,items}:{title:string;items:string[]}){return <section><h3>{title}</h3><ul>{items.map(item=><li key={item}>{item}</li>)}</ul></section>}


type ApplyProps={job:Detail;onClose:()=>void;returnFocus:()=>void};
function ApplyModal({job,onClose,returnFocus}:ApplyProps){
  const dialogRef=useRef<HTMLDivElement>(null);
  const fileRef=useRef<HTMLInputElement>(null);
  const [file,setFile]=useState<File|null>(null);
  const [cover,setCover]=useState('');
  const [ai,setAi]=useState(false);
  const [agreed,setAgreed]=useState(false);
  const [error,setError]=useState('');
  const [success,setSuccess]=useState(false);
  useEffect(()=>{
    const oldOverflow=document.body.style.overflow;document.body.style.overflow='hidden';
    dialogRef.current?.focus();
    const key=(event:KeyboardEvent)=>{
      if(event.key==='Escape'){onClose();return}
      if(event.key==='Tab'&&dialogRef.current){
        const items=Array.from(dialogRef.current.querySelectorAll<HTMLElement>('button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[href]'));
        if(!items.length)return;const first=items[0],last=items[items.length-1];
        if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus()}
        else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus()}
      }
    };
    document.addEventListener('keydown',key);return()=>{document.removeEventListener('keydown',key);document.body.style.overflow=oldOverflow;returnFocus()};
  },[onClose,returnFocus]);
  const chooseFile=(candidate:File|undefined)=>{setError('');if(!candidate){setFile(null);return}const extension=candidate.name.split('.').pop()?.toLowerCase();if(!['pdf','doc','docx'].includes(extension||'')){setFile(null);setError('CV cần có định dạng PDF, DOC hoặc DOCX.');return}if(candidate.size>5*1024*1024){setFile(null);setError('CV phải có dung lượng tối đa 5 MB.');return}setFile(candidate)};
  const submit=(event:React.FormEvent)=>{event.preventDefault();setError('');if(!file){setError('Vui lòng chọn CV để ứng tuyển.');return}if(!agreed){setError('Vui lòng xác nhận đã đọc và đồng ý điều khoản demo.');return}setSuccess(true)};
  return <div className="apply-overlay" onMouseDown={event=>{if(event.target===event.currentTarget)onClose()}}><div className="apply-dialog" role="dialog" aria-modal="true" aria-labelledby="apply-title" tabIndex={-1} ref={dialogRef}><header className="apply-header"><div><h2 id="apply-title">Ứng tuyển</h2><p>{job.title}</p></div><button className="apply-close" type="button" aria-label="Đóng cửa sổ ứng tuyển" onClick={onClose}>×</button></header>{success?<div className="apply-success" role="status"><div className="success-mark">✓</div><h3>Đã hoàn tất biểu mẫu demo</h3><p>Hồ sơ chưa được gửi đến nhà tuyển dụng. Đây chỉ là bản trình diễn giao diện LOCCV.</p><button className="primary" onClick={onClose}>Đóng</button></div>:<form className="apply-form" onSubmit={submit}><div className="apply-body"><h3 className="apply-section-title"><span>♙</span> Chọn CV để ứng tuyển</h3><label className="cv-choice"><input type="radio" name="cv-choice" checked={Boolean(file)} onChange={()=>fileRef.current?.click()}/><span><strong>{file?file.name:'Tải lên CV từ máy tính'}</strong><small>{file?`${(file.size/1024/1024).toFixed(2)} MB`:'Chọn tệp PDF, DOC hoặc DOCX, tối đa 5 MB'}</small></span><button type="button" className="choose-cv" onClick={()=>fileRef.current?.click()}>{file?'Đổi CV':'Chọn CV'}</button><input ref={fileRef} type="file" accept=".pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document" className="sr-only" onChange={event=>chooseFile(event.target.files?.[0])}/></label><label className="apply-label">Địa điểm làm việc<input type="text" value={job.location} readOnly /></label><label className="apply-label cover-label"><span>✎ &nbsp;Thư giới thiệu</span><textarea value={cover} onChange={event=>setCover(event.target.value)} maxLength={1000} placeholder="Viết vài dòng giới thiệu về bản thân và lý do bạn phù hợp với vị trí này..."/><small>{cover.length}/1000 ký tự</small></label><div className="apply-note"><strong>ⓘ &nbsp;Lưu ý</strong><p>Đây là biểu mẫu minh họa. Hãy kiểm tra thông tin tuyển dụng trước khi gửi hồ sơ trên các nền tảng thật.</p></div>{error&&<p className="apply-error" role="alert">{error}</p>}</div><footer className="apply-footer"><label className="check-row"><input type="checkbox" checked={ai} onChange={event=>setAi(event.target.checked)}/><span>Cho phép LOCCV phân tích độ phù hợp CV trong bản demo</span></label><label className="check-row"><input type="checkbox" checked={agreed} onChange={event=>setAgreed(event.target.checked)}/><span>Tôi đã đọc và đồng ý với <u>điều khoản sử dụng dữ liệu</u> trong bản demo</span></label><button className="primary apply-submit" type="submit">Nộp hồ sơ ứng tuyển</button></footer></form>}</div></div>;
}

