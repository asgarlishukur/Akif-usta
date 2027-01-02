"""Selective regeneration, media side: real FFmpeg on generated fixtures (no network, no money).

Fixture scene (10 s, 9:16 test video): Akif 0-3 s (220 Hz), Seymur 3-6 s (440 Hz), customer 6-10 s (660 Hz),
quiet noise bed underneath. A "voice" is a tone so that every replaced/kept region can be measured exactly.
"""
from pathlib import Path

import pytest

from akif.regen import ffmpeg
from akif.regen.executor import execute
from akif.regen.identity import for_sync, identity_block, load_registry, missing_references
from akif.regen.providers import MockAudioProvider, ProviderMissing, Registry
from akif.regen.replace import CorrectionBlocked, Seg, replace_dialogue
from akif.regen.storage import LocalStorage

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(not ffmpeg.available(), reason="ffmpeg not installed")

SEGS = [Seg(0, "AKIF_USTA", 0, 3000, "a"), Seg(1, "SEYMUR", 3000, 6000, "s"), Seg(2, "EP1:CUSTOMER_01", 6000, 10000, "c")]


def reg(**kw) -> Registry:
    return Registry.from_yaml(ROOT / "config" / "regen.yaml", **kw)


@pytest.fixture(scope="module")
def media(tmp_path_factory):
    d = tmp_path_factory.mktemp("fx")
    expr = ("if(between(t,0.3,2.7),0.3*sin(2*PI*220*t),0)+if(between(t,3.3,5.7),0.3*sin(2*PI*440*t),0)"
            "+if(between(t,6.3,9.6),0.3*sin(2*PI*660*t),0)+0.004*(random(0)-0.5)")
    scene = d / "scene.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=288x512:rate=24:duration=10", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d=10",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", str(scene)])
    silent = d / "silent.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=288x512:rate=24:duration=10", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(silent)])

    def take(name: str, lead: float, body: float, freq: int = 880) -> Path:
        p = d / name
        ffmpeg.run(["-f", "lavfi", "-i", f"aevalsrc='if(between(t,{lead},{lead + body}),0.2*sin(2*PI*{freq}*t),0)':s=48000:d={lead + body + 0.3}",
                    "-c:a", "pcm_s16le", str(p)])
        return p
    return {"dir": d, "scene": scene, "silent": silent, "take_ok": take("take_ok.wav", 0.4, 2.4), "take_close": take("take_close.wav", 0.3, 2.52),
            "take_long": take("take_long.wav", 0.2, 4.5)}


def pcm_window(path: Path, s: int, e: int) -> bytes:
    sr, b = ffmpeg.read_pcm(path)
    return b[int(s * sr / 1000) * 2:int(e * sr / 1000) * 2]


# 1 + 3: replace Seymur, keep video frames and the other lines
def test_replace_seymur_keeps_video_and_other_dialogue(media, tmp_path):
    res = replace_dialogue(media["scene"], SEGS, {1: media["take_ok"]}, tmp_path, reg().limits)
    assert res.report["video_stream_unchanged"] is True
    assert res.report["outside_windows_bit_identical"] is True
    assert abs(res.report["duration_delta_ms"]) <= 50
    orig = ffmpeg.extract_audio(media["scene"], tmp_path / "o.wav")
    assert pcm_window(orig, 0, 2900) == pcm_window(res.audio_wav, 0, 2900)          # Akif untouched
    assert pcm_window(orig, 6100, 10000) == pcm_window(res.audio_wav, 6100, 10000)  # customer untouched
    assert pcm_window(orig, 3100, 5900) != pcm_window(res.audio_wav, 3100, 5900)    # Seymur replaced
    ls = res.report["lipsync"][1]
    assert ls["ok"] is True, ls
    assert res.report["method"] == "room_tone_fill" and res.report["room_tone"] is not None


def test_minor_timing_correction_and_rejection_of_big_stretch(media, tmp_path):
    res = replace_dialogue(media["scene"], SEGS, {1: media["take_close"]}, tmp_path / "a", reg().limits)
    assert res.report["video_stream_unchanged"]
    assert 1.03 <= res.report["segments"][1]["tempo"] <= 1.06          # 5 % faster, inside the +-6 % limit
    assert res.report["lipsync"][1]["ok"] is True
    with pytest.raises(CorrectionBlocked) as e:
        replace_dialogue(media["scene"], SEGS, {1: media["take_long"]}, tmp_path / "b", reg().limits)
    assert e.value.code == "timing_mismatch"
    assert e.value.alternatives[0] == "new_take_matching_duration"


# 7: overlapping dialogue
def test_overlap_is_refused_with_alternatives(media, tmp_path):
    segs = [SEGS[0], Seg(1, "SEYMUR", 2500, 6000), SEGS[2]]
    with pytest.raises(CorrectionBlocked) as e:
        replace_dialogue(media["scene"], segs, {1: media["take_ok"]}, tmp_path, reg().limits)
    assert e.value.code == "overlapping_dialogue" and "shot_regen" in e.value.alternatives


# 8: unavailable source audio
def test_unavailable_source_audio(media, tmp_path):
    with pytest.raises(CorrectionBlocked) as e:
        replace_dialogue(media["silent"], SEGS, {1: media["take_ok"]}, tmp_path, reg().limits)
    assert e.value.code == "source_audio_unavailable"


# 6: missing provider
def test_missing_audio_provider_is_reported_not_simulated():
    r = reg(audio={"mock": MockAudioProvider()})
    with pytest.raises(ProviderMissing):
        r.audio_provider()                                   # simulated providers are refused outside tests
    assert reg(audio={"mock": MockAudioProvider()}, allow_simulated=True).audio_provider().simulated is True


class FakeControl:
    def __init__(self, claim):
        self.claim, self.calls, self.assets = claim, [], {}

    def call(self, path, payload=None):
        self.calls.append((path, payload))
        if path == "/api/corrections/claim":
            return self.claim
        if path == "/api/corrections/complete":
            return {"ok": True, "version_id": "EP01_SC03_V02"}
        if path == "/api/assets/register":
            self.assets[payload["id"]] = payload
        return {"ok": True}

    def paths(self):
        return [p for p, _ in self.calls]


def claim_for(store: LocalStorage, media, method: str, idx: list[int], params: dict, kind="DELIVERY"):
    v = store.put(media["scene"], "video")
    return {"action": "run", "correction": {"id": "c1", "kind": kind, "method": method, "params": params, "segment_idx": idx, "instruction": None},
            "base": {"id": "EP01_SC03_V01", "video_asset_id": v["id"], "audio_asset_id": None, "duration_ms": 10000},
            "segments": [{"idx": s.idx, "character_id": s.character_id, "start_ms": s.start_ms, "end_ms": s.end_ms, "text": s.text} for s in SEGS],
            "tracks": []}


# 2: temporary customer voice via the owner's uploaded recording, end to end through the executor
def test_executor_replaces_customer_voice_from_upload(media, tmp_path):
    store = LocalStorage(tmp_path / "r2")
    long_take = tmp_path / "cust.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "aevalsrc='if(between(t,0.3,3.6),0.2*sin(2*PI*500*t),0)':s=48000:d=3.9", "-c:a", "pcm_s16le", str(long_take)])
    ctl = FakeControl(claim_for(store, media, "replace_segment_upload", [2], {"upload_file": {"telegram_file_id": "F1"}}, kind="VOICE"))
    out = execute(ctl, store, reg(), "c1", tmp_path / "w", fetch_upload=lambda f, w: long_take)
    assert out["status"] == "review", out
    assert out["report"]["video_stream_unchanged"] is True
    done = dict(ctl.calls)["/api/corrections/complete"]["version"]
    assert "video_asset_id" not in done                         # parent's video is reused, never copied
    assert [s.get("source", "native") for s in done["segments"]] == ["native", "native", "upload"]
    assert done["credits"] == 0 and done["azn"] == 0
    assert ctl.paths()[-1] == "/api/telegram/scene-card"


def test_executor_blocks_provider_dependent_methods(media, tmp_path):
    store = LocalStorage(tmp_path / "r2")
    for method in ("replace_segment_tts", "shot_regen", "lipsync_local"):
        ctl = FakeControl(claim_for(store, media, method, [1], {}))
        out = execute(ctl, store, reg(), "c1", tmp_path / method)
        assert out == {"status": "blocked", "reason": "provider_missing", "detail": out["detail"]}
        assert ctl.paths()[-1] == "/api/corrections/fail" and dict(ctl.calls)["/api/corrections/fail"]["blocked"] is True


def test_executor_free_local_fixes_keep_video(media, tmp_path):
    store = LocalStorage(tmp_path / "r2")
    fx = tmp_path / "fx.wav"
    ffmpeg.run(["-f", "lavfi", "-i", "sine=frequency=1500:sample_rate=48000:duration=0.3", "-c:a", "pcm_s16le", str(fx)])
    fx_id = store.put(fx, "audio")["id"]
    for method, params, idx in (("gain", {"gain_db": 3}, [1]), ("denoise", {}, []), ("segment_tempo", {"tempo": 1.05}, [0]),
                                ("timing_shift", {"shift_ms": 80}, [1]), ("sfx_mix", {"sfx_asset_id": fx_id, "at_ms": 2000}, [])):
        ctl = FakeControl(claim_for(store, media, method, idx, params))
        out = execute(ctl, store, reg(), "c1", tmp_path / method)
        assert out["status"] == "review", (method, out)
        assert out["report"]["video_stream_unchanged"] is True


def test_executor_trim_shortens_and_shifts_segments(media, tmp_path):
    store = LocalStorage(tmp_path / "r2")
    ctl = FakeControl(claim_for(store, media, "trim", [], {"trim_end_ms": 2000}, kind="DURATION"))
    out = execute(ctl, store, reg(), "c1", tmp_path / "w")
    assert out["status"] == "review"
    v = dict(ctl.calls)["/api/corrections/complete"]["version"]
    assert 7900 <= v["duration_ms"] <= 8100
    assert v["segments"][-1]["end_ms"] == 8000 and "video_asset_id" in v


# 9/10 (runner side): a claim that is not "run" does nothing at all
def test_executor_does_nothing_when_claim_is_not_granted(tmp_path):
    ctl = FakeControl({"action": "wait", "state": "RUNNING"})
    assert execute(ctl, LocalStorage(tmp_path), reg(), "c1", tmp_path)["status"] == "wait"
    assert ctl.paths() == ["/api/corrections/claim"]


def test_storage_is_content_addressed(media, tmp_path):
    s = LocalStorage(tmp_path)
    assert s.put(media["scene"], "video")["id"] == s.put(media["scene"], "video")["id"]
    assert len(list(tmp_path.iterdir())) == 1


# character identity
def test_identity_registry_heights_and_pending_refs():
    r = load_registry(ROOT / "series" / "akif-usta")
    block = identity_block(r, ["AKIF_USTA", "SEYMUR"])
    assert "exactly 12 cm taller" in block and "179 cm vs 167 cm" in block
    assert "Akif" not in block and "Seymur" not in block                    # no names in prompts
    assert "Turkish" in block
    assert missing_references(r, ["ALEXANDER_DMITRIEV", "AKIF_USTA", "ELOVSET"]) == []
    r["permanent"][0]["visual_refs"]["status"] = "PENDING"
    assert missing_references(r, ["ALEXANDER_DMITRIEV", "AKIF_USTA"]) == ["AKIF_USTA"]
    assert {c["code"]: c["voice_ref_status"] for c in for_sync(r)} == {
        "AKIF_USTA": "APPROVED", "SEYMUR": "APPROVED", "SHUPCHELNIK": "PENDING", "ALEXANDER_DMITRIEV": "PENDING", "ELOVSET": "APPROVED"}


def test_storage_rejects_path_like_ids(tmp_path):
    s = LocalStorage(tmp_path / "r2")
    (tmp_path / "secret.txt").write_text("x")
    assert s.exists("../secret") is False
    with pytest.raises(ValueError):
        s.get("../secret", tmp_path)
    with pytest.raises(ValueError):
        s.get("*", tmp_path)


def test_many_people_get_a_short_height_chain():
    p = [{"code": str(h), "prompt_description": f"person {h}", "identity": {"height_cm": h}} for h in (170, 165, 180, 175)]
    block = identity_block({"permanent": p, "language_rule": "x"}, [c["code"] for c in p])
    assert block.count("cm taller") == 3 and "180 cm vs 175 cm" in block and "180 cm vs 165 cm" not in block
