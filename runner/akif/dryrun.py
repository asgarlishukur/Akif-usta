"""End-to-end media dry run (R-310..R-312) with existing authorized footage and mock providers. No network,
no paid call, no generation. Control-plane steps (budget, Telegram, versions, failures) are covered by
worker/test/e2e.test.ts; this covers the media side and writes a report.

python -m akif.dryrun dryrun.json     (see dryrun_example() for the input shape)
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from akif.assembly import edit as E, qc
from akif.assembly import subtitles as S
from akif.crop import plan as CP
from akif.crop.render import render as crop_render
from akif.meta import metadata as M
from akif.packages.generator import build_episode
from akif.publish.youtube import MockYouTube, publish
from akif.regen import ffmpeg
from akif.regen.replace import CorrectionBlocked, Seg, replace_dialogue
from akif.storage.store import AssetStore, LocalBackend
import yaml

ROOT = Path(__file__).resolve().parents[2]


class MemWorker:
    """In-memory stand-in for the Worker publish API (rules tested against the real Worker in e2e.test.ts)."""
    def __init__(self):
        self.jobs = {}

    def call(self, path, b):
        if path == "/api/publish/create":
            k = (b["platform"], b["file_sha256"])
            if k not in self.jobs:
                self.jobs[k] = {"id": f"J{len(self.jobs)}", "state": "READY", "upload_session": None, "attempts": 0}
                return {"duplicate": False, "job": self.jobs[k]}
            return {"duplicate": True, "job": self.jobs[k]}
        j = next(x for x in self.jobs.values() if x["id"] == b["id"])
        if path == "/api/publish/claim":
            ok = j["state"] in ("READY", "UPLOADING", "PUBLISH_FAILED")
            if ok:
                j["state"] = "UPLOADING"
            return {"ok": ok, "job": dict(j)}
        if path == "/api/publish/session":
            j["upload_session"] = b["upload_session"]
            return {"ok": True}
        j["state"] = "WAITING_FOR_MANUAL_PUBLICATION" if b["ok"] else "PUBLISH_FAILED"
        return {"ok": True, "state": j["state"]}


def run(cfg: dict, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    work = out / "_work"
    rep: dict = {"mode": "DRY RUN · mock providers · no paid calls · not production-ready", "steps": {}}
    st = rep["steps"]

    # 1-4 Episode, brief, script, scene planning (fixture: DRY-RUN text, not canon)
    ep = cfg["episode"]
    st["episode_brief_script_plan"] = {"episode": ep["id"], "scenes": len(ep["scenes"]), "source": "dry-run fixture"}

    # 5-6 Budget approval + generation packages (budget logic itself: worker e2e test)
    pk = build_episode(ep["scenes"])
    (out / "packages.txt").write_text("\n\n────────\n\n".join(p.message for p in pk), encoding="utf-8")
    st["packages"] = {"count": len(pk), "ok": sum(p.ok for p in pk), "blockers": {p.scene: p.blockers for p in pk if p.blockers},
                      "expected_credits": sum(p.expected_credits or 0 for p in pk)}

    # 7 Manual footage receipt: local authorized clips into the content-addressed store (originals protected)
    store = AssetStore(LocalBackend(work / "store"))
    received = []
    for c in cfg["clips"]:
        s = store.put(Path(c["path"]), "original_footage", episode=ep["id"])
        received.append({"id": c["id"], "key": s.key, "duplicate": s.duplicate})
    st["footage_receipt"] = {"clips": len(received), "duplicates": sum(r["duplicate"] for r in received)}

    # 8 Quality check of each received clip (technical)
    qcs = {}
    for c in cfg["clips"]:
        info = qc.probe_full(Path(c["path"]))
        v = next(x for x in info["streams"] if x["codec_type"] == "video")
        qcs[c["id"]] = {"size": [v["width"], v["height"]], "landscape": v["width"] > v["height"],
                        "has_audio": any(x["codec_type"] == "audio" for x in info["streams"]),
                        "duration_ms": int(float(info["format"]["duration"]) * 1000)}
    st["quality_check"] = qcs

    # 9 Selective correction: audio-only line replacement, video hash must not change
    corr = cfg.get("correction")
    if corr:
        segs = [Seg(i, ch, s, e) for i, (s, e, ch) in enumerate(corr["segments"])]
        limits = yaml.safe_load((ROOT / "config" / "regen.yaml").read_text())["limits"]
        try:
            res = replace_dialogue(Path(corr["video"]), segs, {corr["replace"]: Path(corr["take"])}, work / "corr", limits)
            shutil.copyfile(res.video, out / "correction_preview.mp4")
            ls = res.report["lipsync"][corr["replace"]]
            st["selective_correction"] = {"video_stream_unchanged": res.report["video_stream_unchanged"],
                                          "outside_window_bit_identical": res.report["outside_windows_bit_identical"],
                                          "audio_timing": ls["sync"]["timeline"], "visual_lipsync": ls["sync"]["visual_lipsync"]}
        except CorrectionBlocked as e:
            st["selective_correction"] = {"blocked": e.code}

    # 10 Assembly: 16:9 master with subtitles, music (ducked), room tone
    edit = {"episode": ep["id"], "size": [1920, 1080], "fps": 24, "clips": cfg["clips"], "music": cfg.get("music"),
            "room_tone": cfg.get("room_tone"), "loudness_lufs": -16}
    asm = E.assemble(edit, out, work / "asm")
    cuts = asm["cuts"]
    exp_ms = sum(c["out_ms"] - c["in_ms"] for c in cuts) + sum(c.get("hold_after_ms", 0) for c in cfg["clips"]) \
        - sum(c.get("transition_ms", 0) for c in cfg["clips"] if c.get("transition") == "fade")
    st["assembly"] = {"master": Path(asm["master_clean"]).name, "with_subtitles": Path(asm.get("master_subs", "")).name or None,
                      "qc": qc.validate_export(Path(asm["master_clean"]), {"width": 1920, "height": 1080, "fps": 24, "duration_ms": exp_ms,
                                                                            "tolerance_ms": 150, "lufs": -16, "lufs_tol": 2})}

    # 11 Adaptive Crop: detection (if OpenCV available) + plan + render 9:16 with portrait subtitles
    master = Path(asm["master_clean"])
    from akif.crop import detect as D
    size, dur = (1920, 1080), ffmpeg.probe(master).duration_ms
    subjects, det_info = {}, "opencv_not_installed: manual keyframes needed"
    if D.available():
        size, dur, samples = D.detect(master)
        tracks = D.track(samples)
        subjects = D.map_tracks(tracks)
        det_info = {"samples": len(samples), "tracks": len(tracks), "frames_with_face": sum(1 for _, f in samples if f)}
    p = CP.plan(size, dur, subjects)
    ass = S.write_ass([S.Line(**{k: v for k, v in l.items() if k != "speaker"}) for l in asm["subtitles"]], "portrait", work / "portrait.ass")
    short = crop_render(master, p, out / f"{ep['id']}_short_9x16.mp4", work / "crop", ass=ass)
    st["adaptive_crop"] = {"detection": det_info, "segments": p.segments, "warnings": sorted(set(p.warnings)),
                           "qc": qc.validate_export(short, {"width": 1080, "height": 1920, "fps": 24, "duration_ms": dur, "tolerance_ms": 200,
                                                            "lufs": -16, "lufs_tol": 2.5})}

    # 12 Metadata + thumbnails
    meta = M.publish_metadata(ep["meta"], "short")
    from akif.meta.thumbs import candidates
    th = candidates(master, out / "thumbs", n=4)
    st["metadata"] = {"titles": meta["titles"], "issues": meta["issues"], "thumbnail_candidates": len(th), "thumbnail_texts": M.thumbnail_texts(ep["meta"])}
    (out / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

    # 13 Private publishing simulation (with one simulated network drop + recovery, then a duplicate attempt)
    w, yt = MemWorker(), MockYouTube(fail_after_start=True)
    m = {"title": meta["titles"][0] if meta["titles"] else ep["id"], "privacy": "private"}
    a = publish(w, yt, ep["id"], "short", short, m, Path(th[0]["path"]) if th else None)
    b = publish(w, yt, ep["id"], "short", short, m)
    c = publish(w, yt, ep["id"], "short", short, m)
    st["publish_simulation"] = {"first": a["status"], "recovered": b["status"], "duplicate_attempt": c["status"], "simulated": True}

    rep["ok"] = (st["assembly"]["qc"]["ok"] and "wrong_size" not in st["adaptive_crop"]["qc"]["issues"]
                 and st.get("selective_correction", {}).get("video_stream_unchanged", True) is not False)
    (out / "dryrun_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    return rep


if __name__ == "__main__":
    c = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    r = run(c, Path(c["out"]))
    print(json.dumps({"ok": r["ok"], "steps": list(r["steps"])}, ensure_ascii=False))
