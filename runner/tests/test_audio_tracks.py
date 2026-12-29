"""Multitrack audio model (R-220..R-224) with real FFmpeg on synthetic tones."""
from pathlib import Path

import pytest

from akif.audio import tracks as T
from akif.regen import ffmpeg
from akif.regen.replace import Seg, replace_dialogue
from akif.regen.providers import Registry

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(not ffmpeg.available(), reason="ffmpeg not installed")
CFG = T.load_config()


def tone(p: Path, freq: int, dur: float, amp: float = 0.2, start: float = 0.0) -> Path:
    ffmpeg.run(["-f", "lavfi", "-i", f"aevalsrc='if(gte(t,{start}),{amp}*sin(2*PI*{freq}*t),0)':s=48000:d={dur}", "-c:a", "pcm_s16le", str(p)])
    return p


def test_track_mapping_permanent_customers_and_others():
    order = ["EP1:CUST_A", "EP1:CUST_B", "EP1:CUST_C"]
    assert T.track_for({"code": "AKIF_USTA"}, order, CFG) == "AKIF_VOICE"
    assert T.track_for({"code": "ALEXANDER_DMITRIEV"}, order, CFG) == "ALEXANDER_VOICE"
    assert T.track_for({"code": "SHUPCHELNIK"}, order, CFG) == "OTHER_CHARACTERS"
    assert T.track_for({"id": "EP1:CUST_B", "code": "CUST_B", "scope": "EPISODE"}, order, CFG) == "CUSTOMER_02"
    assert T.track_for({"id": "EP1:CUST_C", "code": "CUST_C", "scope": "EPISODE"}, order, CFG) == "OTHER_CHARACTERS"
    assert set(CFG["tracks"]) >= {"AKIF_VOICE", "SEYMUR_VOICE", "ALEXANDER_VOICE", "CUSTOMER_01", "CUSTOMER_02",
                                  "OTHER_CHARACTERS", "ROOM_TONE", "AMBIENCE", "SFX", "MUSIC", "ORIGINAL_MIX"}


def test_single_provider_file_is_mixed_audio_and_never_fake_tracks(tmp_path):
    m = T.Manifest.from_provider("EP01_SC01_V01", str(tone(tmp_path / "mix.wav", 300, 2)))
    assert m.source_kind == "MIXED_AUDIO" and m.isolated_dialogue == []
    assert list(m.tracks) == ["ORIGINAL_MIX"]
    plan = m.plan_volume("SEYMUR_VOICE", 3)
    assert plan["method"] is None and plan["blocked"] == "needs_line_window"
    plan = m.plan_volume("SEYMUR_VOICE", 3, (500, 1500))
    assert plan["method"] == "window_gain" and plan["affects_background"] is True
    with pytest.raises(ValueError):
        T.Manifest.from_provider("x", "a.wav", {"NOT_A_TRACK": "b.wav"})


def test_multitrack_volume_replace_restore_and_history(tmp_path):
    mix = tone(tmp_path / "mix.wav", 300, 2)
    m = T.Manifest.from_provider("V1", str(mix), {"SEYMUR_VOICE": str(tone(tmp_path / "s.wav", 440, 2)),
                                                    "AMBIENCE": str(tone(tmp_path / "amb.wav", 120, 2, 0.02))})
    assert m.source_kind == "MULTITRACK"
    assert m.plan_volume("SEYMUR_VOICE", -3)["affects_background"] is False
    m2 = m.with_track("SEYMUR_VOICE", str(tone(tmp_path / "s2.wav", 500, 2)), "REPLACEMENT", note="new take")
    assert m.tracks["SEYMUR_VOICE"].path.endswith("s.wav")          # old manifest untouched
    assert m2.history[-1]["replaced"].endswith("s.wav")
    r = m2.restore_original()
    assert list(r.tracks) == ["ORIGINAL_MIX"] and r.history[-1]["restored"] == "ORIGINAL_MIX"
    h = T.character_history([{"id": "V1", "tracks": {"SEYMUR_VOICE": {"path": "a"}}},
                             {"id": "V2", "tracks": {"SEYMUR_VOICE": {"path": "a"}}},
                             {"id": "V3", "tracks": {"SEYMUR_VOICE": {"path": "b", "source": "REPLACEMENT"}}}], "SEYMUR_VOICE")
    assert [x["version_id"] for x in h] == ["V1", "V3"]


def test_mixdown_original_only_is_bit_exact_and_sum_works(tmp_path):
    mix = tone(tmp_path / "mix.wav", 300, 2)
    out = T.mixdown(T.Manifest.from_provider("V1", str(mix)), tmp_path / "o.wav")
    assert ffmpeg.read_pcm(out)[1] == ffmpeg.read_pcm(mix)[1]
    m = T.Manifest.from_provider("V1", str(mix)).with_track("SFX", str(tone(tmp_path / "sfx.wav", 1000, 0.5)), "LIBRARY", offset_ms=700)
    out2 = T.mixdown(m, tmp_path / "o2.wav")
    assert ffmpeg.probe(out2).duration_ms >= 1990
    assert ffmpeg.read_pcm(out2)[1] != ffmpeg.read_pcm(mix)[1]


def test_quality_check_flags_clipping_silence_and_normalize_fixes_loudness(tmp_path):
    loud = tone(tmp_path / "loud.wav", 200, 3, amp=1.4)       # clipped square-ish
    q = T.quality_check(loud, CFG)
    assert "clipping" in q.issues
    gap = tmp_path / "gap.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "aevalsrc='if(lt(t,1)+gt(t,4.5),0.2*sin(2*PI*300*t),0)':s=48000:d=5.5", "-c:a", "pcm_s16le", str(gap)])
    assert "long_silence" in T.quality_check(gap, CFG).issues
    quiet = tone(tmp_path / "quiet.wav", 300, 3, amp=0.02)
    assert "loudness_off_target" in T.quality_check(quiet, CFG).issues
    norm = T.normalize(quiet, tmp_path / "norm.wav")
    q2 = T.quality_check(norm, CFG)
    assert "loudness_off_target" not in q2.issues and "clipping" not in q2.issues, q2


def test_replacement_report_separates_three_sync_kinds(tmp_path):
    """R-224: 0 ms audio timing is never reported as visual lip-sync proof."""
    expr = "if(between(t,0.5,2.0),0.3*sin(2*PI*440*t),0)+0.004*(random(0)-0.5)"
    scene = tmp_path / "scene.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=160x284:rate=24:duration=3", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d=3",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(scene)])
    take = tmp_path / "take.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "aevalsrc='if(between(t,0.1,1.6),0.2*sin(2*PI*880*t),0)':s=48000:d=1.9", "-c:a", "pcm_s16le", str(take)])
    lim = Registry.from_yaml(ROOT / "config" / "regen.yaml").limits
    res = replace_dialogue(scene, [Seg(0, "SEYMUR", 300, 2300, "x")], {0: take}, tmp_path, lim)
    ls = res.report["lipsync"][0]
    assert set(ls["sync"]) == {"duration", "timeline", "visual_lipsync"}
    assert ls["sync"]["visual_lipsync"] == "HUMAN_REVIEW_REQUIRED" and ls["visual_verified"] is False


def test_loudnorm_json_ignores_trailing_log_lines():
    s = 'x\n[Parsed_loudnorm_0 @ 0x1] \n{\n "input_i" : "-20.0"\n}\n[out#0] video:0kB audio:1kB\n'
    assert ffmpeg.loudnorm_json(s)["input_i"] == "-20.0"
