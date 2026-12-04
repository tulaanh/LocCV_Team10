"""Stdlib-only text cleaning for PDF/DOCX extraction and AI evidence normalization."""
import re
import unicodedata

_ZERO_WIDTH_RE = re.compile(r"[\x00\u200b\u200c\u200d\ufeff\u00ad]")
_EXOTIC_SPACE_RE = re.compile(r"[\u00a0\u2000-\u200a\u202f\u205f\u3000\t]")
_CONTROL_RE = re.compile(r"[\x01-\x09\x0b-\x1f\x7f]")
_EMOJI_RE = re.compile(r"[\U0001f300-\U0001faff\u2600-\u27bf\u2b00-\u2bff\ufe0f]")

# True Word/Symbol list bullets in Private Use Area; other PUA chars are decorative icons.
_BULLET_PUA_RE = re.compile(r"^\s*[\uf0b7\uf0a7\uf0d8\uf076\uf0fc\uf0a8\uf0fe\uf0a1]+\s*")
_BULLET_SYM_RE = re.compile(r"^\s*(?:[•▪▫◦●○■□◆◇➢➣➤➔→►▸‣⁃·*]|\u2013|\u2014)\s*")
_BULLET_SUB_O_RE = re.compile(r"^\s*o\s+(?=[A-ZÀ-Ỹ0-9])")
_INLINE_BULLET_SPLIT_RE = re.compile(r"(?<=\S)\s+[•●▪◦]\s+(?=\S)")

_INLINE_NOISE_WORD_RE = re.compile(r"(?<=\w)[\ue000-\uf8ff\ufffd]+(?=\w)")
_INLINE_NOISE_RE = re.compile(r"[\ue000-\uf8ff\ufffd]+")
_MULTI_SPACE_RE = re.compile(r" {2,}")

_LIST_START_RE = re.compile(r"^(?:[-*•]\s+|\d+[.)]\s+)")
_HEADING_STOP_RE = re.compile(r"[.!?:;|]$")
_CONTINUATION_START_RE = re.compile(r"^[a-zà-ỹ,);]")

_EVIDENCE_BULLET_RE = re.compile(
    r"^\s*(?:[-*•▪▫◦●○■□◆◇➢➣➤➔→►▸‣⁃·\ue000-\uf8ff]|o(?=\s))\s+",
    re.MULTILINE,
)
_EVIDENCE_DASH_RE = re.compile(r"[–—−]")
_EVIDENCE_DQUOTE_RE = re.compile(r"[“”„]")
_EVIDENCE_SQUOTE_RE = re.compile(r"[‘’]")
_EVIDENCE_DASH_SPACING_RE = re.compile(r"(?<=\w) *- *(?=\w)")
_LATIN_LIGATURES = str.maketrans(dict(zip("ﬀﬁﬂﬃﬄﬅﬆ", ("ff", "fi", "fl", "ffi", "ffl", "st", "st"))))
_SOFT_HYPHEN_WRAP_RE = re.compile(r"(?<=\w)\u00ad[^\S\n]*\n[^\S\n]*(?=\w)")
_EVIDENCE_TRIM = ".,;:!?-'\"()[] "


def text_quality_issues(text: str) -> int:
    """Count replacement chars and non-bullet PUA chars in a raw PDF page."""
    if not text:
        return 0
    issues = text.count("\ufffd")
    for line in text.splitlines():
        stripped = _BULLET_PUA_RE.sub("", line)
        issues += sum(1 for ch in stripped if "\ue000" <= ch <= "\uf8ff")
    return issues


def _is_all_caps_heading(line: str) -> bool:
    letters = [ch for ch in line if ch.isalpha()]
    return len(letters) >= 2 and all(ch.isupper() for ch in letters)


def _should_unwrap(prev: str, curr: str) -> bool:
    if not prev or not curr:
        return False
    if len(prev) < 35:
        return False
    if _HEADING_STOP_RE.search(prev):
        return False
    if _LIST_START_RE.match(curr) or _is_all_caps_heading(curr):
        return False
    if _CONTINUATION_START_RE.match(curr):
        return True
    if prev.count("(") > prev.count(")"):
        return True
    if prev.endswith((",", "/")):
        return True
    return False


def clean_extracted_text(text: str) -> str:
    """Normalize PDF/DOCX text: strip PUA/emoji/invisible chars, unify bullets, unwrap broken lines."""
    normalized = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    normalized = _SOFT_HYPHEN_WRAP_RE.sub("", normalized).translate(_LATIN_LIGATURES)
    normalized = _ZERO_WIDTH_RE.sub("", normalized)
    normalized = _CONTROL_RE.sub("", normalized)
    normalized = _EXOTIC_SPACE_RE.sub(" ", normalized)
    normalized = _EMOJI_RE.sub("", normalized)

    split_lines: list[str] = []
    for raw_line in normalized.split("\n"):
        parts = _INLINE_BULLET_SPLIT_RE.split(raw_line)
        for index, part in enumerate(parts):
            split_lines.append(part if index == 0 else f"- {part}")

    cleaned_lines: list[str] = []
    for raw_line in split_lines:
        line = raw_line.strip()
        if not line:
            cleaned_lines.append("")
            continue
        if _BULLET_PUA_RE.match(line):
            line = _BULLET_PUA_RE.sub("- ", line, count=1)
        elif _BULLET_SYM_RE.match(line):
            line = _BULLET_SYM_RE.sub("- ", line, count=1)
        elif _BULLET_SUB_O_RE.match(line):
            line = _BULLET_SUB_O_RE.sub("- ", line, count=1)
        line = _INLINE_NOISE_WORD_RE.sub(" ", line)
        line = _INLINE_NOISE_RE.sub("", line)
        line = _MULTI_SPACE_RE.sub(" ", line).strip()
        if line:
            cleaned_lines.append(line)
        elif not cleaned_lines or cleaned_lines[-1] != "":
            cleaned_lines.append("")

    merged: list[str] = []
    for line in cleaned_lines:
        if merged and merged[-1] and line and _should_unwrap(merged[-1], line):
            merged[-1] = f"{merged[-1]} {line}"
        else:
            merged.append(line)

    joined = "\n".join(merged)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()


def normalize_for_evidence(value: str) -> str:
    """Normalize text for strict ordered-word evidence substring matching."""
    text = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    text = _SOFT_HYPHEN_WRAP_RE.sub("", text).translate(_LATIN_LIGATURES)
    text = _ZERO_WIDTH_RE.sub("", text)
    text = _CONTROL_RE.sub(" ", text)
    text = _EXOTIC_SPACE_RE.sub(" ", text)
    text = _EMOJI_RE.sub("", text)
    text = _EVIDENCE_DASH_RE.sub("-", text)
    text = _EVIDENCE_DASH_SPACING_RE.sub("-", text)
    text = _EVIDENCE_DQUOTE_RE.sub('"', text)
    text = _EVIDENCE_SQUOTE_RE.sub("'", text)
    text = _EVIDENCE_BULLET_RE.sub("", text)
    text = _INLINE_BULLET_SPLIT_RE.sub(" ", text)
    text = _INLINE_NOISE_WORD_RE.sub(" ", text)
    text = _INLINE_NOISE_RE.sub("", text)
    collapsed = " ".join(text.split()).casefold()
    return collapsed.strip(_EVIDENCE_TRIM)
