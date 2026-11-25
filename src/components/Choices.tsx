import { useEffect, useId, useRef, useState, type KeyboardEvent, type CSSProperties } from "react";
import { createPortal } from "react-dom";

export type Choice = { value: string; label: string; description?: string };

export function ChoiceCards({ label, value, options, onChange, disabled = false }: {
  label: string; value: string; options: Choice[]; onChange: (value: string) => void; disabled?: boolean;
}) {
  const name = useId();
  return <fieldset className="choice-cards" disabled={disabled}><legend>{label}</legend>
    <div className="choice-card-grid">{options.map(option => <label className="choice-card" data-selected={value === option.value} key={option.value}>
      <input type="radio" name={name} value={option.value} checked={value === option.value} onChange={() => onChange(option.value)} aria-label={option.label} />
      <span><strong>{option.label}</strong>{option.description && <small>{option.description}</small>}</span>
    </label>)}</div>
  </fieldset>;
}

export function ChoiceSelect({ label, value, options, onChange, disabled = false, compact = false, menuTitle }: {
  label: string; value: string; options: Choice[]; onChange: (value: string) => void; disabled?: boolean; compact?: boolean; menuTitle?: string;
}) {
  const id = useId();
  const trigger = useRef<HTMLButtonElement>(null), menu = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false), [active, setActive] = useState(0);
  const [position, setPosition] = useState<CSSProperties>({ top: 0, left: 0, width: 280, maxHeight: 300 });
  const typeahead = useRef({ value: "", time: 0 });
  const selected = options.find(option => option.value === value);
  function show() { setActive(Math.max(0, options.findIndex(option => option.value === value))); setOpen(true); }
  function choose(index: number) { if (options[index]) onChange(options[index].value); setOpen(false); trigger.current?.focus(); }
  useEffect(() => {
    if (!open || !trigger.current) return;
    function place() {
    if (!trigger.current) return;
    const rect = trigger.current.getBoundingClientRect();
    const below = window.innerHeight - rect.bottom - 12, above = rect.top - 12;
    const height = Math.min(320, Math.max(100, below < 200 && above > below ? above : below));
    const width = Math.min(Math.max(rect.width, 280), window.innerWidth - 24);
    setPosition({ ...(below < 200 && above > below ? { bottom: window.innerHeight - rect.top + 6 } : { top: rect.bottom + 6 }),
      left: Math.max(12, Math.min(rect.left, window.innerWidth - width - 12)), width, maxHeight: height });
    }
    place();
    const outside = (event: PointerEvent) => { if (!menu.current?.contains(event.target as Node) && !trigger.current?.contains(event.target as Node)) setOpen(false); };
    const reposition = (event: Event) => { if (!menu.current?.contains(event.target as Node)) place(); };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("scroll", reposition, true);
    window.addEventListener("resize", reposition);
    return () => { document.removeEventListener("pointerdown", outside); document.removeEventListener("scroll", reposition, true); window.removeEventListener("resize", reposition); };
  }, [open]);
  useEffect(() => { if (open) document.getElementById(`${id}-option-${active}`)?.scrollIntoView({ block: "nearest" }); }, [active, open, id]);
  useEffect(() => { if (disabled) setOpen(false); }, [disabled]);
  function keyboard(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key === "Escape" && open) { event.stopPropagation(); event.preventDefault(); setOpen(false); return; }
    if (event.key === "Tab") { setOpen(false); return; }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault(); if (!open) show(); else setActive(old => (old + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length); return;
    }
    if ((event.key === "Home" || event.key === "End") && open) { event.preventDefault(); setActive(event.key === "Home" ? 0 : options.length - 1); return; }
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); if (open) choose(active); else show(); return; }
    if (event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
      event.preventDefault(); const now = Date.now();
      typeahead.current = { value: (now - typeahead.current.time < 600 ? typeahead.current.value : "") + event.key.toLocaleLowerCase("vi"), time: now };
      const found = options.findIndex(option => option.label.toLocaleLowerCase("vi").startsWith(typeahead.current.value));
      if (!open) setOpen(true); if (found >= 0) setActive(found);
    }
  }
  return <div className={`choice-select ${compact ? "choice-select-compact" : ""}`}>
    <span id={`${id}-label`} className={compact ? "sr-only" : "choice-field-label"}>{label}</span>
    <button ref={trigger} type="button" className="choice-trigger" role="combobox" aria-labelledby={`${id}-label`}
      aria-expanded={open} aria-controls={open ? `${id}-list` : undefined} aria-haspopup="listbox"
      aria-activedescendant={open ? `${id}-option-${active}` : undefined} disabled={disabled || !options.length}
      onClick={() => open ? setOpen(false) : show()} onKeyDown={keyboard}>
      <span>{selected?.label || "Chọn một mục"}</span><svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="m4 6 4 4 4-4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
    </button>
    {open && createPortal(<div ref={menu} id={`${id}-list`} role="listbox" aria-labelledby={`${id}-label`} className="choice-menu" style={position}>
      <div className="choice-menu-caption">{menuTitle || label}</div>
      {options.map((option, index) => <div key={option.value} id={`${id}-option-${index}`} role="option" aria-label={option.label} aria-selected={value === option.value}
        className="choice-option" data-active={active === index} onPointerMove={() => setActive(index)} onMouseDown={event => event.preventDefault()} onClick={() => choose(index)}>
        <span><strong>{option.label}</strong>{option.description && <small>{option.description}</small>}</span><span className="choice-check" aria-hidden="true">{value === option.value ? "✓" : ""}</span>
      </div>)}
    </div>, document.body)}
  </div>;
}
