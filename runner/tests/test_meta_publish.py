"""Phase 7 metadata/thumbnails and Phase 8 publishing (mock)."""
from pathlib import Path

import pytest

from akif.meta import metadata as M
from akif.publish.youtube import MockYouTube, NotConfigured, publish, real_uploader
from akif.regen import ffmpeg

EP = {"n": 12, "title": "Təzə detal", "object": "köhnə nasos", "character": "Akif Usta", "situation": "Müştəri təzə detal istədi",
      "question": "Sizcə usta düz edib?", "punchline": "öz nasosunu geri istədi", "hook": "Müştəri maşını gətirib, təzə nasos istəyir.",
      "conflict": "Usta isə köhnəni təmizləyib yenisi kimi göstərmək fikrindədir.", "tease": "Seymur hər şeyi korlamağa az qalır.", "tags": ["nasos", "Seymur"]}


def test_titles_natural_no_punchline_no_repeats_and_limits():
    ts = M.titles({**EP, "situation": "Müştəri öz nasosunu geri istədi"}, "short", history=["Sizcə usta düz edib?"])
    assert ts and all(len(t) <= 60 for t in ts)
    assert not any("öz nasosunu geri istədi" in t for t in ts)          # joke not given away
    assert "Sizcə usta düz edib?" not in ts                              # used before
    assert any("#12" in t for t in ts)


def test_description_tags_disclosure_and_no_ai_words():
    m = M.publish_metadata(EP, "short")
    assert m["privacy"] == "private" and m["contains_synthetic_media"] is True
    assert "#AkifUsta" in m["description"] and m["issues"] == []
    assert len([x for x in m["tags"] if x.lower() == "akif usta"]) == 1
    assert M.check_public_text("Bu video AI ilə hazırlanıb") == ["AI"]
    assert M.check_public_text("Akif Usta yağ dəyişir") == []


def test_azerbaijani_case_rules_for_thumbnail_text():
    assert M.az_upper("işıq") == "İŞIQ"
    assert M.thumbnail_texts(EP)[0] == "KÖHNƏ NASOS?"


@pytest.mark.skipif(not ffmpeg.available(), reason="ffmpeg not installed")
def test_thumbnail_candidates_are_spread_and_skip_dark_frames(tmp_path):
    from akif.meta.thumbs import candidates
    v = tmp_path / "v.mp4"
    ffmpeg.run(["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=8", "-vf", "drawbox=enable='lt(t,2)':c=black:t=fill",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(v)])
    c = candidates(v, tmp_path / "th", n=3, faces=False)
    assert len(c) == 3 and all(Path(x["path"]).exists() for x in c)
    ts = sorted(x["t"] for x in c)
    assert all(b - a >= 2.0 for a, b in zip(ts, ts[1:]))
    assert all(x["t"] >= 2.0 for x in c)                                 # black opening never chosen


class FakeWorker:
    """In-memory copy of the Worker publish API rules (the real ones are tested in worker/test/control.test.ts)."""
    def __init__(self):
        self.jobs = {}

    def call(self, path, b):
        if path == "/api/publish/create":
            key = (b["platform"], b["file_sha256"])
            if key in self.jobs:
                return {"ok": True, "duplicate": True, "job": self.jobs[key]}
            self.jobs[key] = {"id": f"J{len(self.jobs)}", "state": "READY", "upload_session": None, "attempts": 0}
            return {"ok": True, "duplicate": False, "job": self.jobs[key]}
        job = next(j for j in self.jobs.values() if j["id"] == b["id"])
        if path == "/api/publish/claim":
            ok = job["state"] in ("READY", "UPLOADING", "PUBLISH_FAILED") and job["attempts"] < 5
            if ok:
                job["state"], job["attempts"] = "UPLOADING", job["attempts"] + 1
            return {"ok": ok, "job": dict(job)}
        if path == "/api/publish/session":
            job["upload_session"] = b["upload_session"]
            return {"ok": True}
        if path == "/api/publish/result":
            job["state"] = "WAITING_FOR_MANUAL_PUBLICATION" if b["ok"] else "PUBLISH_FAILED"
            return {"ok": True, "state": job["state"]}


def test_private_upload_recovery_and_no_duplicates(tmp_path):
    v = tmp_path / "final.mp4"
    v.write_bytes(b"x" * 1000)
    w, yt = FakeWorker(), MockYouTube(fail_after_start=True)
    meta = {"title": "Təzə detal", "privacy": "private"}
    r1 = publish(w, yt, "EP12", "short", v, meta)
    assert r1["status"] == "failed"
    r2 = publish(w, yt, "EP12", "short", v, meta)                       # recovery: same job, upload resumes
    assert r2["status"] == "WAITING_FOR_MANUAL_PUBLICATION" and r2["simulated"] is True
    r3 = publish(w, yt, "EP12", "short", v, meta)                       # done: never uploaded twice
    assert r3["status"] == "skipped"
    assert len(yt.uploads) == 1
    with pytest.raises(ValueError):
        publish(w, yt, "EP12", "short", v, {**meta, "privacy": "public"})


def test_real_uploader_refuses_without_owner_connection(tmp_path):
    with pytest.raises(NotConfigured):
        real_uploader(tmp_path / "missing.yaml")
