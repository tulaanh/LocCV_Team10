import { useEffect, useId, useRef, useState, type DragEvent } from "react";

export function FilePicker({ label, multiple = false, disabled = false, required = false, onFiles, resetAfterPick = false, files }: {
  label: string; multiple?: boolean; disabled?: boolean; required?: boolean; onFiles: (files: File[]) => void; resetAfterPick?: boolean; files?: File[];
}) {
  const id = useId(), input = useRef<HTMLInputElement>(null);
  const [localNames, setNames] = useState<string[]>([]), [dragging, setDragging] = useState(false);
  const names = files ? files.map(file => file.name) : localNames;
  useEffect(() => { if (files?.length === 0 && input.current) input.current.value = ""; }, [files]);
  function chosen(files: File[]) {
    setNames(files.map(file => file.name)); onFiles(files);
    if (resetAfterPick && input.current) input.current.value = "";
  }
  function dropped(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault(); setDragging(false);
    if (disabled || !input.current) return;
    const transfer = new DataTransfer();
    Array.from(event.dataTransfer.files).slice(0, multiple ? undefined : 1).forEach(file => transfer.items.add(file));
    input.current.files = transfer.files;
    chosen(Array.from(transfer.files));
  }
  return <div className="file-picker" data-disabled={disabled}>
    <span className="choice-field-label" id={`${id}-label`}>{label}</span>
    <label className="file-dropzone" data-dragging={dragging} onDragOver={event => { event.preventDefault(); if (!disabled) setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={dropped}>
      <input ref={input} id={id} className="file-input" type="file" aria-labelledby={`${id}-label`} aria-describedby={`${id}-hint`} accept=".pdf,.docx" multiple={multiple} disabled={disabled} required={required}
        onChange={event => chosen(Array.from(event.target.files || []))} />
      <span className="file-upload-symbol" aria-hidden="true"><svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M12 16V4m-4 4 4-4 4 4M5 15v5h14v-5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg></span>
      <span className="file-picker-copy"><strong>{names.length ? (multiple ? `Đã chọn ${names.length} tệp` : names[0]) : "Chọn tệp hoặc kéo thả vào đây"}</strong><small id={`${id}-hint`}>PDF hoặc DOCX · tối đa 5 MB/tệp{multiple ? " · tối đa 10 tệp/lượt" : ""}</small></span>
      <span className="file-picker-action" aria-hidden="true">{names.length ? "Chọn lại" : "Chọn tệp"}</span>
    </label>
    {!!names.length && <p className="file-selection" aria-live="polite">{names.join(" · ")}</p>}
  </div>;
}
