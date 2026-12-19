"""Azerbaijani subtitles as ASS (R-260): correct Unicode, line breaking, configurable style, optional keywords."""
from __future__ import annotations

import re
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
AZ_LETTERS = set("abcçdeəfgğhxıijkqlmnoöprsştuüvyzABCÇDEƏFGĞHXIİJKQLMNOÖPRSŞTUÜVYZ")
MOJIBAKE = re.compile(r"Ã.|É™|Ä±|Å\x9f|Ã¼|Ã§|Ä°|Æ")


def load_config(path: Path | None = None) -> dict:
    return yaml.safe_load((path or ROOT / "config" / "subtitles.yaml").read_text(encoding="utf-8"))


@dataclass
class Line:
    start_ms: int
    end_ms: int
    text: str
    speaker: str | None = None


class SubtitleError(ValueError):
    pass


def clean_text(t: str) -> str:
    t = unicodedata.normalize("NFC", t.strip())
    if MOJIBAKE.search(t):
        raise SubtitleError(f"broken encoding in subtitle: {t!r}")
    # Schwa look-alikes from bad keyboards / converters -> real ə (U+0259)
    return t.replace("\u01dd", "ə").replace("\u018e", "Ə")


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w.strip("*")) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        raise SubtitleError(f"line too long for {max_lines} lines: {text!r}")
    return lines


def _ts(ms: int) -> str:
    cs = round(ms / 10)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _escape(s: str, kw: str) -> str:
    s = s.replace("\\", "\\\\").replace("{", "(").replace("}", ")")
    return re.sub(r"\*([^*]+)\*", lambda m: f"{{\\c{kw}}}{m.group(1)}{{\\r}}", s)


def build_ass(lines: list[Line], fmt: str, cfg: dict | None = None) -> str:
    cfg = cfg or load_config()
    st = cfg["styles"][fmt]
    w, h = st["play_res"]
    out = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}", "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
           "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           f"Style: Default,{cfg['font']},{st['size']},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,{-1 if st['bold'] else 0},0,0,0,"
           f"100,100,0,0,1,{st['outline']},{st['shadow']},2,60,60,{st['margin_v']},1", "",
           "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    prev_end = -1
    for ln in sorted(lines, key=lambda x: x.start_ms):
        text = clean_text(ln.text)
        if ln.end_ms <= ln.start_ms:
            raise SubtitleError(f"bad timing {ln}")
        start = max(ln.start_ms, prev_end)          # never overlap two subtitles
        end = max(ln.end_ms, start + cfg["min_duration_ms"])
        body = r"\N".join(_escape(x, cfg["keyword_colour"]) for x in wrap(text, cfg["max_chars_per_line"], cfg["max_lines"]))
        out.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Default,,0,0,0,,{body}")
        prev_end = end
    return "\n".join(out) + "\n"


def write_ass(lines: list[Line], fmt: str, path: Path, cfg: dict | None = None) -> Path:
    path.write_text(build_ass(lines, fmt, cfg), encoding="utf-8")
    return path


def font_covers_azerbaijani(font: str) -> bool:
    """fontconfig check that the subtitle font has every Azerbaijani letter (ə is the usual failure)."""
    p = subprocess.run(["fc-list", f"{font}:charset=259 18f 11f 131 130 15f 15e e7 f6 fc", "family"], capture_output=True, text=True)
    return p.returncode == 0 and bool(p.stdout.strip())
