"""Phase 5 assembly with real FFmpeg on synthetic clips (no paid assets)."""
import json
from pathlib import Path

import pytest

from akif.assembly import edit as E
from akif.assembly import qc
from akif.assembly import subtitles as S
from akif.regen import ffmpeg

pytestmark = pytest.mark.skipif(not ffmpeg.available(), reason="ffmpeg not installed")


def clip(d: Path, name: str, dur: float, speech: tuple[float, float], freq: int, size="640x360") -> Path:
    p = d / name
    expr = f"if(between(t,{speech[0]},{speech[1]}),0.25*sin(2*PI*{freq}*t),0)+0.002*(random(0)-0.5)"
    ffmpeg.run(["-f", "lavfi", "-i", f"testsrc2=size={size}:rate=24:duration={dur}", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={dur}",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(p)])
    return p


@pytest.fixture(scope="module")
def fx(tmp_path_factory):
    d = tmp_path_factory.mktemp("asm")
    music = d / "music.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "aevalsrc='0.2*sin(2*PI*196*t)*sin(2*PI*0.5*t)':s=48000:d=3", "-c:a", "pcm_s16le", str(music)])
    room = d / "room.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "anoisesrc=c=brown:a=0.05:d=2", "-ar", "48000", "-c:a", "pcm_s16le", str(room)])
    sfx = d / "clank.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "aevalsrc='0.5*sin(2*PI*1500*t)*exp(-20*t)':s=48000:d=0.4", "-c:a", "pcm_s16le", str(sfx)])
    return {"d": d, "a": clip(d, "a.mp4", 4, (1.5, 3.0), 220), "b": clip(d, "b.mp4", 3, (0.2, 2.0), 440),
            "c": clip(d, "c.mp4", 3, (0.3, 1.0), 660, "480x480"), "music": music, "room": room, "sfx": sfx}


def test_subtitles_azerbaijani_unicode_wrap_and_style():
    lines = [S.Line(0, 1500, "Ayə, səs salma! Bu *nasos* təzədir?"), S.Line(1200, 2000, "Hə, Akif usta, İnşallah.")]
    ass = S.build_ass(lines, "portrait")
    assert "PlayResX: 1080" in ass and "PlayResY: 1920" in ass
    assert "səs salma" in ass and "İnşallah" in ass and "\\c&H0000D7FF}nasos" in ass
    assert "Dialogue: 0,0:00:01.50" in ass          # second line starts after first ends: no overlap
    with pytest.raises(S.SubtitleError):
        S.clean_text("SÉ™s")                       # UTF-8 read as Latin-1
    with pytest.raises(S.SubtitleError):
        S.wrap("söz " * 40, 32, 2)
    assert S.font_covers_azerbaijani(S.load_config()["font"])


def test_dead_air_trim_keeps_inner_pauses_and_keep_ranges(fx, tmp_path):
    e = E.Edit.from_dict({"episode": "T", "clips": [
        {"id": "A", "path": str(fx["a"])},                                   # 1.5 s dead air at head
        {"id": "C", "path": str(fx["c"]), "keep": [[0, 2800]]}]})            # owner keeps the long reaction tail
    cuts = E.resolve_cuts(e, tmp_path)
    assert 1050 <= cuts[0]["trimmed_head"] <= 1250 and cuts[0]["out_ms"] <= 3500
    assert cuts[1]["trimmed_head"] == 0 and cuts[1]["out_ms"] >= 2800


def test_assemble_master_with_music_room_tone_sfx_subs_and_qc(fx, tmp_path):
    edit = {"episode": "EP99", "size": [640, 360], "fps": 24,
            "clips": [{"id": "SC01", "path": str(fx["a"]), "subtitles": [{"start_ms": 1500, "end_ms": 3000, "text": "Ayə, bu nədir?"}]},
                      {"id": "SC02", "path": str(fx["b"]), "hold_after_ms": 600,
                       "subtitles": [{"start_ms": 200, "end_ms": 2000, "text": "Təzə detaldır, usta!"}]},
                      {"id": "SC03", "path": str(fx["c"]), "transition": "fade", "transition_ms": 300, "trim_dead_air": False}],
            "music": {"path": str(fx["music"]), "db": -20, "duck": True},
            "room_tone": {"path": str(fx["room"]), "db": -32},
            "sfx": [{"path": str(fx["sfx"]), "at_ms": 500, "db": -6}]}
    res = E.assemble(edit, tmp_path / "out", tmp_path / "work")
    cuts = res["cuts"]
    expected = sum(c["out_ms"] - c["in_ms"] for c in cuts) + 600 - 300
    rep = qc.validate_export(Path(res["master_clean"]), {"width": 640, "height": 360, "fps": 24, "duration_ms": expected,
                                                        "tolerance_ms": 120, "lufs": -16, "lufs_tol": 2})
    assert rep["ok"], rep
    assert Path(res["master_subs"]).exists()
    assert res["subtitles"][0]["start_ms"] < 600          # head trim moved the first line earlier
    assert res["starts_ms"][2] == res["starts_ms"][1] + (cuts[1]["out_ms"] - cuts[1]["in_ms"]) + 600 - 300
    tl = json.loads((tmp_path / "out" / "EP99_timeline.json").read_text(encoding="utf-8"))
    assert tl["subtitles"][1]["text"] == "Təzə detaldır, usta!"
    # originals untouched
    assert ffmpeg.probe(fx["a"]).duration_ms == 4000


def test_validate_export_catches_wrong_size_and_loudness(fx, tmp_path):
    rep = qc.validate_export(fx["c"], {"width": 640, "height": 360, "fps": 24, "lufs": -45, "lufs_tol": 2})
    assert "wrong_size" in rep["issues"] and "loudness_off_target" in rep["issues"]
