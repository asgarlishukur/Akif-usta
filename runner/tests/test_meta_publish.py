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


# --- real uploader against a fake HTTP server object (no network) ---
from akif.publish import youtube as Y  # noqa: E402

META = {"title": "Plyonka", "description": "d", "tags": ["a"], "privacy": "private"}


class Resp:
    def __init__(self, code, body=None, headers=None):
        self.status_code, self._b, self.headers = code, body, headers or {}

    def json(self):
        if self._b is None:
            raise ValueError
        return self._b


class FakeGoogle:
    """Keeps the received bytes like YouTube does. drops: chunk numbers whose answer is lost after arriving."""
    def __init__(self, privacy="private", drops=(), dead_after=None):
        self.privacy, self.drops, self.dead_after = privacy, set(drops), dead_after
        self.got, self.starts, self.chunks, self.start_body = b"", 0, 0, None

    def request(self, method, url, headers=None, data=None, params=None, **kw):
        if url == Y.TOKEN_URL:
            return Resp(200, {"access_token": "AT"})
        if url.endswith("/videos"):
            self.starts += 1
            self.start_body = Y.json.loads(data)
            return Resp(200, {}, {"Location": "https://upload/SECRET-SESSION"})
        total = int(headers["Content-Range"].rsplit("/", 1)[1])
        if data:
            if self.dead_after is not None and self.chunks >= self.dead_after:
                raise Y.requests.ConnectionError("https://upload/SECRET-SESSION")
            first = int(headers["Content-Range"].split()[1].split("-")[0])
            assert first == len(self.got)
            self.got += data
            self.chunks += 1
            if self.chunks in self.drops:
                raise Y.requests.ConnectionError("https://upload/SECRET-SESSION")
        if len(self.got) == total:
            return Resp(200, {"id": "VID", "snippet": {"channelId": "C", "channelTitle": "T"}, "status": {"privacyStatus": self.privacy}})
        return Resp(308, None, {"Range": f"bytes=0-{len(self.got) - 1}"} if self.got else {})


@pytest.fixture
def clip(tmp_path, monkeypatch):
    monkeypatch.setattr(Y, "CHUNK", 400)
    v = tmp_path / "v.mp4"
    v.write_bytes(bytes(range(250)) * 4)
    return v


def yt(g):
    return Y.YouTube("ID", "SEC", "REF", http=g, sleep=lambda s: None)


def test_real_upload_is_private_survives_lost_answers_and_never_repeats(clip, tmp_path):
    g, jobs = FakeGoogle(drops=(1, 3)), tmp_path / "jobs.json"
    r = publish(Y.LocalJobs(jobs), yt(g), "EP01", "long", clip, META)
    assert r["status"] == "WAITING_FOR_MANUAL_PUBLICATION" and r["video_id"] == "VID" and r["channel_title"] == "T"
    assert g.got == clip.read_bytes() and g.start_body["status"]["privacyStatus"] == "private"
    assert g.start_body["status"]["containsSyntheticMedia"] is True
    again = publish(Y.LocalJobs(jobs), yt(g), "EP01", "long", clip, META)   # a new process reads the same file
    assert again["status"] == "skipped" and again["video_id"] == "VID" and g.starts == 1


def test_broken_upload_resumes_the_same_session_and_leaks_nothing(clip, tmp_path):
    g, jobs = FakeGoogle(dead_after=1), tmp_path / "jobs.json"
    r = publish(Y.LocalJobs(jobs), yt(g), "EP01", "long", clip, META)
    assert r["status"] == "failed" and r["resumable"] and "SECRET" not in str(r)
    g.dead_after = None
    r = publish(Y.LocalJobs(jobs), yt(g), "EP01", "long", clip, META)
    assert r["video_id"] == "VID" and g.starts == 1 and g.got == clip.read_bytes()
    assert "SEC" not in repr(yt(g)) and "REF" not in repr(yt(g))


def test_real_uploader_refuses_other_privacy_and_reports_a_public_answer(clip, tmp_path):
    g = FakeGoogle()
    for m in ({**META, "privacy": "public"}, {**META, "privacy": "unlisted"}, {"title": "x"}):
        with pytest.raises(ValueError):
            yt(g).start(clip, m)
    assert g.starts == 0
    jobs = Y.LocalJobs(tmp_path / "jobs.json")
    with pytest.raises(Y.NotPrivate):
        publish(jobs, yt(FakeGoogle(privacy="public")), "EP01", "long", clip, META)
    assert next(iter(jobs.jobs.values()))["external_id"] == "VID"           # recorded: no second upload


def test_real_uploader_keys_come_from_env_or_private_file_and_job_file_stays_out_of_repo(tmp_path):
    none = tmp_path / "none.json"
    with pytest.raises(NotConfigured):
        real_uploader(env={}, secrets_file=none)
    env = {"YOUTUBE_CLIENT_ID": "a", "YOUTUBE_CLIENT_SECRET": "b", "YOUTUBE_REFRESH_TOKEN": "c"}
    assert real_uploader(env=env, secrets_file=none).client_id == "a"
    f = tmp_path / "k.json"
    f.write_text(Y.json.dumps(env))
    assert real_uploader(env={}, secrets_file=f).refresh_token == "c"
    with pytest.raises(ValueError):
        Y.LocalJobs(Y.ROOT / "jobs.json")
