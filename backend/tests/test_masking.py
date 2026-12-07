"""Phase 4 — PII masking (offline)."""

from app.audit.masking import mask_email, mask_gstin, mask_mobile, mask_pan, mask_pii


def test_mask_gstin_keeps_edges():
    assert mask_gstin("36ABCDE1234F1Z5") == "36***********Z5"
    assert "ABCDE" not in mask_gstin("36ABCDE1234F1Z5")


def test_mask_pan():
    masked = mask_pan("ABCDE1234F")
    assert masked.startswith("AB") and masked.endswith("F")
    assert "CDE123" not in masked


def test_mask_email():
    masked = mask_email("rohan.mehta@meridian-ind.example")
    assert masked.startswith("r") and "@" in masked
    assert "meridian-ind" not in masked


def test_mask_mobile_keeps_last_four():
    assert mask_mobile("9876543210") == "******3210"


def test_mask_pii_recurses_and_drops_secrets():
    raw = {
        "email": "a.b@x.example",
        "gstin": "36ABCDE1234F1Z5",
        "pan": "ABCDE1234F",
        "mobile": "9876543210",
        "password_hash": "$2b$12$secret",
        "nested": {"email": "c.d@y.example", "role": "BUYER"},
        "lines": [{"sku": "VL-14", "email": "e.f@z.example"}],
    }
    out = mask_pii(raw)
    assert out["password_hash"] == "***"
    assert "@x.example" not in out["email"]
    assert out["gstin"] == "36***********Z5"
    assert out["nested"]["role"] == "BUYER"  # non-PII preserved
    assert "@y.example" not in out["nested"]["email"]
    assert "@z.example" not in out["lines"][0]["email"]
    assert out["lines"][0]["sku"] == "VL-14"
