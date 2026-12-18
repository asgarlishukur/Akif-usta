from akif.client import sign


def test_signature_matches_worker():
    # Same vector as the TypeScript implementation (node crypto HMAC-SHA256).
    assert sign("k", "1700000000", '{"a":1}') == "1b6ad1bc9bf48c52ce01939866d5877c6cc4e87ddad27e16673cb8c4964394a3"
