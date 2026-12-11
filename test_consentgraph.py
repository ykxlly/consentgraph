"""Minimal tests: python -m pytest test_consentgraph.py  (or run directly)."""
import consentgraph as cg


def db():
    return cg.open_db(":memory:")


def test_orphans_excludes_break_glass():
    out = cg.rows(db(), cg.QUERIES["orphans"])
    assert [o["access"] for o in out] == ["ACC-7"]  # ACC-8 ER is justified


def test_drift_is_purpose_mismatch():
    out = cg.rows(db(), cg.QUERIES["drift"])
    assert len(out) == 1 and out[0]["access"] == "ACC-6"
    assert out[0]["consent_purpose"] == "treatment"
    assert out[0]["access_purpose"] == "research"


def test_withdraw_counterfactual():
    out = cg.rows(db(), cg.QUERIES["withdraw"], {"id": "CON-101"})
    assert [o["access"] for o in out] == ["ACC-1", "ACC-5"]
    assert all(o["would_stop"] and o["alternatives"] == 0 for o in out)


def test_check_gate():
    d = db()
    assert cg.check(d, "care-agent", "visit summary", "treatment")["decision"] == "allow"
    # The unconsented research export (ACC-7) would have been denied here.
    assert cg.check(d, "care-agent", "visit summary", "research")["decision"] == "deny"
    assert cg.check(d, "referral-agent", "imaging", "research")["decision"] == "deny"
    assert cg.check(d, "ER clinician", "visit summary", "emergency",
                    emergency=True)["decision"] == "allow_break_glass"


if __name__ == "__main__":
    test_orphans_excludes_break_glass()
    test_drift_is_purpose_mismatch()
    test_withdraw_counterfactual()
    test_check_gate()
    print("4 tests passed")
