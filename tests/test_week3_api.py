"""Week 3 API tests: JWT 401s, signup toggle, login rate limit, test-only watchlist, 404s, pagination, and idempotent seed."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select

from backend import config as cfg
from backend.auth import reset_login_rate_limiter
from backend.database import SessionLocal
from backend.main import app
from backend.models import Borrower, ModelScore
from backend.seed import seed_database
from ml.splits import load_splits

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_limiter():
    reset_login_rate_limiter()
    yield
    reset_login_rate_limiter()


def _login_demo() -> str:
    resp = client.post(
        "/api/auth/login",
        json={"email": cfg.DEMO_USER_EMAIL, "password": cfg.DEMO_USER_PASSWORD},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_protected_endpoints_return_401_for_missing_or_bad_tokens():
    """All endpoints except signup and login must return 401 on missing/bad token."""
    endpoints = [
        ("GET", "/api/watchlist"),
        ("GET", "/api/borrowers/1"),
        ("PATCH", "/api/borrowers/1/case"),
        ("GET", "/api/metrics/threshold"),
        ("GET", "/api/metrics/models"),
    ]
    for method, url in endpoints:
        # Missing token
        r_no_tok = client.request(method, url)
        assert r_no_tok.status_code == 401, f"{method} {url} without token returned {r_no_tok.status_code}"

        # Bad token
        r_bad_tok = client.request(method, url, headers={"Authorization": "Bearer invalid.jwt.token"})
        assert r_bad_tok.status_code == 401, f"{method} {url} with bad token returned {r_bad_tok.status_code}"


def test_disabled_signup_returns_403(monkeypatch):
    """When ALLOW_SIGNUP=false, POST /api/auth/signup must return 403."""
    monkeypatch.setattr(cfg, "ALLOW_SIGNUP", False)
    r = client.post("/api/auth/signup", json={"email": "newuser@example.com", "password": "Password123!"})
    assert r.status_code == 403


def test_login_rate_limit_returns_429(monkeypatch):
    """Exceeding LOGIN_RATE_LIMIT_PER_MIN returns 429."""
    monkeypatch.setattr(cfg, "LOGIN_RATE_LIMIT_PER_MIN", 3)
    for _ in range(3):
        r = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrongpassword"})
        assert r.status_code == 401
    r_limited = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrongpassword"})
    assert r_limited.status_code == 429


def test_watchlist_is_test_only_and_paginates():
    """Watchlist must contain only test borrowers (4,500) and paginate cleanly."""
    token = _login_demo()
    headers = {"Authorization": f"Bearer {token}"}
    splits = load_splits()
    test_ids = set(splits["test_ids"])
    val_ids = set(splits["val_ids"])

    r1 = client.get("/api/watchlist?page=1&page_size=10&cutoff=august", headers=headers)
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["total"] >= 4500
    assert d1["page"] == 1
    assert d1["page_size"] == 10
    assert d1["total_pages"] >= 450
    assert len(d1["items"]) == 10

    r2 = client.get("/api/watchlist?page=2&page_size=10&cutoff=august", headers=headers)
    assert r2.status_code == 200
    d2 = r2.json()
    ids1 = {x["borrower_id"] for x in d1["items"]}
    ids2 = {x["borrower_id"] for x in d2["items"]}
    assert ids1.isdisjoint(ids2)
    uci_ids1 = {x["borrower_id"] for x in d1["items"] if x["source"] == "uci"}
    assert uci_ids1.issubset(test_ids)
    assert ids1.isdisjoint(val_ids)


def test_borrower_detail_and_case_404_for_unknown_or_nontest_borrower():
    """Unknown ID and non-test (val) borrower ID must return 404."""
    token = _login_demo()
    headers = {"Authorization": f"Bearer {token}"}
    splits = load_splits()
    val_id = splits["val_ids"][0]
    test_id = splits["test_ids"][0]

    # Unknown ID
    assert client.get("/api/borrowers/9999999", headers=headers).status_code == 404
    # Validation borrower ID must return 404
    assert client.get(f"/api/borrowers/{val_id}", headers=headers).status_code == 404
    assert client.patch(
        f"/api/borrowers/{val_id}/case",
        json={"status": "contacted", "note": "should fail"},
        headers=headers,
    ).status_code == 404

    # Test borrower ID succeeds and returns snapshots + scores + case
    r_ok = client.get(f"/api/borrowers/{test_id}", headers=headers)
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["borrower_id"] == test_id
    assert body["currency"] == "TWD"
    assert len(body["snapshots"]) == 6
    assert len(body["scores"]) == 6  # 2 models x 3 cutoffs


def test_invalid_threshold_and_case_values_return_422():
    """Invalid threshold or case status must be rejected with 422."""
    token = _login_demo()
    headers = {"Authorization": f"Bearer {token}"}
    test_id = load_splits()["test_ids"][0]

    assert client.get("/api/metrics/threshold?threshold=0.0", headers=headers).status_code == 422
    assert client.get("/api/metrics/threshold?threshold=1.0", headers=headers).status_code == 422
    assert client.get("/api/metrics/threshold?threshold=-0.1", headers=headers).status_code == 422

    r_valid_thresh = client.get("/api/metrics/threshold?threshold=0.35&cutoff=august", headers=headers)
    assert r_valid_thresh.status_code == 200
    t_body = r_valid_thresh.json()
    assert t_body["split"] == "val"
    assert t_body["total_val_borrowers"] == 4500
    assert "slightly optimistic" in t_body["note"]

    r_bad_case = client.patch(
        f"/api/borrowers/{test_id}/case",
        json={"status": "escalated", "note": "bad status"},
        headers=headers,
    )
    assert r_bad_case.status_code == 422

    # Valid case update sets analyst_id and persists
    r_good_case = client.patch(
        f"/api/borrowers/{test_id}/case",
        json={"status": "contacted", "note": "Called borrower about August bill"},
        headers=headers,
    )
    assert r_good_case.status_code == 200
    c_body = r_good_case.json()
    assert c_body["status"] == "contacted"
    assert c_body["analyst_id"] is not None


def test_model_comparison_endpoint_returns_frozen_test_results():
    token = _login_demo()
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/api/metrics/models", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert "test" in data
    assert "august" in data["test"]


def test_reseed_without_duplicates():
    """Running seed_database() again must not duplicate borrowers or scores."""
    with SessionLocal() as db:
        before_borrowers = db.scalar(select(func.count()).select_from(Borrower))
        before_scores = db.scalar(select(func.count()).select_from(ModelScore))
        res = seed_database(db=db)
        after_borrowers = db.scalar(select(func.count()).select_from(Borrower))
        after_scores = db.scalar(select(func.count()).select_from(ModelScore))

    assert res["borrowers_added"] == 0
    assert before_borrowers == after_borrowers
    assert before_borrowers >= 9000
    assert before_scores == after_scores
    assert before_scores >= 9000 * 6


def test_create_manual_borrower_and_watch_toggle():
    """Verify POST /api/borrowers scores with saved models, sets is_watched=True, and PATCH watch toggles."""
    token = _login_demo()
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "currency": "USD",
        "limit_bal": 10000,
        "months": [
            {"bill_amt": 2000, "pay_amt": 500, "pay_status": 0},
            {"bill_amt": 3000, "pay_amt": 500, "pay_status": 0},
            {"bill_amt": 4500, "pay_amt": 200, "pay_status": 1},
            {"bill_amt": 6000, "pay_amt": 0, "pay_status": 2},
        ],
    }
    r_create = client.post("/api/borrowers", json=payload, headers=headers)
    assert r_create.status_code == 201, r_create.text
    created = r_create.json()
    new_id = created["borrower_id"]
    try:
        assert created["is_watched"] is True
        assert created["source"] == "manual"
        assert created["currency"] == "USD"
        assert len(created["snapshots"]) == 4
        assert any(s["model_name"] == "gru" and s["cutoff_month"] == "july" for s in created["scores"])
        assert any(s["model_name"] == "xgboost" and s["cutoff_month"] == "july" for s in created["scores"])

        # Verify ?watched_only=true returns it
        r_watched = client.get("/api/borrowers?watched_only=true", headers=headers)
        assert r_watched.status_code == 200
        watched_ids = {x["borrower_id"] for x in r_watched.json()["items"]}
        assert new_id in watched_ids

        # Toggle watch off
        r_off = client.patch(f"/api/borrowers/{new_id}/watch", headers=headers)
        assert r_off.status_code == 200
        assert r_off.json()["is_watched"] is False

        # Toggle watch back on
        r_on = client.patch(f"/api/borrowers/{new_id}/watch", json={"is_watched": True}, headers=headers)
        assert r_on.status_code == 200
        assert r_on.json()["is_watched"] is True

        # Verify min_score threshold filters manual USD account equivalently by risk probability
        july_score = next(
            s["score"] for s in created["scores"]
            if s["model_name"] == created["primary_model"] and s["cutoff_month"] == "july"
        )
        r_above = client.get(f"/api/borrowers?watched_only=true&min_score={max(0.0, july_score - 0.01):.4f}", headers=headers)
        assert new_id in {x["borrower_id"] for x in r_above.json()["items"]}
        if july_score < 0.99:
            r_below = client.get(f"/api/borrowers?watched_only=true&min_score={min(1.0, july_score + 0.01):.4f}", headers=headers)
            assert new_id not in {x["borrower_id"] for x in r_below.json()["items"]}
    finally:
        with SessionLocal() as db:
            b = db.get(Borrower, new_id)
            if b is not None:
                db.delete(b)
                db.commit()
