"""Asset storage: content addressing, duplicates, integrity, protection, cleanup policy, R2 gate + SigV4."""
import datetime as dt
from pathlib import Path

import pytest

from akif.storage import store as S

CFG = S.load_config()


def make(tmp_path: Path, name: str, data: bytes) -> Path:
    p = tmp_path / name
    p.write_bytes(data)
    return p


def test_put_dedupes_and_get_verifies_integrity(tmp_path):
    st = S.AssetStore(S.LocalBackend(tmp_path / "store"), CFG)
    a = st.put(make(tmp_path, "clip.mp4", b"video-bytes"), "original_footage", episode="EP01")
    b = st.put(make(tmp_path, "copy.mp4", b"video-bytes"), "original_footage", episode="EP01")
    assert a.key.startswith("episodes/EP01/original/") and a.key.endswith(".mp4")
    assert b.duplicate is True and b.key == a.key
    out = st.get(a.key, tmp_path / "out.mp4")
    assert out.read_bytes() == b"video-bytes"
    (tmp_path / "store" / a.key).write_bytes(b"tampered")           # bit rot / wrong upload
    with pytest.raises(S.StorageError, match="integrity"):
        st.get(a.key, tmp_path / "out2.mp4")
    assert not (tmp_path / "out2.mp4").exists()


def test_categories_layout_and_bad_input(tmp_path):
    st = S.AssetStore(S.LocalBackend(tmp_path / "s"), CFG)
    for cat in ["character_ref", "voice_ref", "location_ref"]:
        assert st.put(make(tmp_path, f"{cat}.png", cat.encode()), cat).key.startswith("refs/")
    for cat in ["episode_asset", "audio_stem", "scene_version", "approved_master", "final_export"]:
        assert f"episodes/EP02/" in st.put(make(tmp_path, f"{cat}.bin", cat.encode()), cat, episode="EP02").key
    with pytest.raises(S.StorageError):
        st.key_for("scene_version", "a" * 64, ".mp4", episode="../x")
    with pytest.raises(S.StorageError):
        st.key_for("nope", "a" * 64, ".mp4")
    with pytest.raises(S.StorageError):
        S.LocalBackend(tmp_path / "s")._p("../../etc/passwd")


def test_protected_and_approved_never_deleted_cleanup_is_dry_run(tmp_path):
    st = S.AssetStore(S.LocalBackend(tmp_path / "s"), CFG)
    with pytest.raises(S.ProtectedAsset):
        st.delete("refs/voices/x.mp3", "voice_ref", "DRAFT")
    with pytest.raises(S.ProtectedAsset):
        st.delete("episodes/E/versions/x.mp4", "scene_version", "APPROVED")
    old = (dt.date(2026, 12, 20) - dt.timedelta(days=20)).isoformat()
    new = dt.date(2026, 12, 19).isoformat()
    assets = [
        {"key": "a", "category": "scene_version", "status": "DRAFT", "created": old, "selected": False},   # removable
        {"key": "b", "category": "scene_version", "status": "DRAFT", "created": new, "selected": False},   # too new
        {"key": "c", "category": "scene_version", "status": "DRAFT", "created": old, "selected": True},    # selected take
        {"key": "d", "category": "scene_version", "status": "APPROVED", "created": old},
        {"key": "e", "category": "original_footage", "status": "DRAFT", "created": old},                   # originals kept
    ]
    plan = st.plan_cleanup(assets, dt.date(2026, 12, 20))
    assert plan["remove"] == ["a"] and plan["dry_run"] is True
    assert st.apply_cleanup(plan, assets) == []                       # nothing without explicit confirm


def test_r2_is_off_by_default_and_needs_credentials():
    with pytest.raises(S.StorageError, match="disabled"):
        S.R2Backend(CFG, {})
    on = {**CFG, "r2": {**CFG["r2"], "enabled": True}}
    with pytest.raises(S.StorageError, match="credential missing"):
        S.R2Backend(on, {})
    assert CFG["r2"]["enabled"] is False and CFG["backend"] == "local"


def test_sigv4_matches_aws_documented_example():
    """AWS S3 docs, 'Example: GET Object' (Signature Version 4, header auth)."""
    h = S.sigv4_headers("GET", "examplebucket.s3.amazonaws.com", "/test.txt", "", {"Range": "bytes=0-9"},
                        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                        "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "us-east-1",
                        dt.datetime(2013, 5, 24, tzinfo=dt.timezone.utc))
    assert h["authorization"].endswith("Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")
    assert "SignedHeaders=host;range;x-amz-content-sha256;x-amz-date" in h["authorization"]
