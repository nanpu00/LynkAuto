"""离线自检"""

import hashlib

from lynkauto.services import defaults, storage, tasks, transport


def selftest():
    h1, _, _ = transport.build_native_headers(
        "GET", "/up/api/v1/user/sign/day/info",
        token="bearer00000000-0000-4000-8000-000000000001",
        ts_ms="1797222291841", nonce="9d9cbc2c-c045-49a2-a4b1-2defd3c2aba5",
        secret="offline-test", date="Mon, 14 Dec 2026 04:24:51 GMT",
    )
    assert h1["X-Ca-Signature"] == "XeLVyzYUqR4S2IIdJ3KsNMIO7qjxuAG1rA8IO9xVlCY="
    h2, _, _ = transport.build_native_headers(
        "POST", "/app/api/userwhite/isHitQuery", token=None, body_bytes=b'{"ruleCode":"APPXSMS"}',
        ts_ms="1797221326510", nonce="4573488a-78f2-4356-9ef3-522e4a29e10a",
        secret="offline-test", date="Mon, 14 Dec 2026 04:08:46 GMT",
    )
    assert h2["Content-MD5"] == "ukYRayH5HLYck1iTDXf8DA=="
    assert h2["X-Ca-Signature"] == "W9dD59J/DbSq8KVQ8zHcEW8Pe/9PwSrbycIRE+WkHz0="
    sig = transport.build_h5_signature("GET", "/auth/login/refresh", {"deviceId": "abc", "refreshToken": "t"},
                             ts_ms=1797222291841, nonce="TEST-NONCE", secret="offline-test")
    assert sig["X-Ca-Signature-Headers"] == defaults.CA_SIGN_HEADERS and sig["X-Ca-Key"] == defaults.CA_KEY
    raw = "1797222291841|9d9cbc2c-c045-49a2-a4b1-2defd3c2aba5|{\"path\":\"/sign/upgrade/secured\"}|SIGN_IN|offline-test"
    assert hashlib.sha256(raw.encode()).hexdigest() == "c8801175c5977c560992ce94006cb704cc65398b2e6deb47e1a133ab2b957a37"
    assert storage.normalize_token("bearerabc") == "abc" and storage.normalize_token("abc") == "abc"
    assert "shareCode=" in tasks.build_share_url("123", "a" * 32)
    storage.log("selftest OK")
    return 0
