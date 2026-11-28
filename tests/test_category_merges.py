from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hoard import analytics
from hoard.app import app


def _totals(start="2026-06-01", end="2026-06-30") -> dict[str, float]:
    from datetime import date

    rows = analytics.spending_by_friendly_category(
        date.fromisoformat(start), date.fromisoformat(end)
    )
    return {c.category: c.total for c in rows}


@pytest.fixture
def food(make_account, make_txn):
    make_account("cc", kind="credit")
    make_txn("t1", "cc", "2026-06-02", 20.0, name="CORNER MARKET", primary="FOOD_AND_DRINK")
    make_txn("t2", "cc", "2026-06-03", 30.0, name="BLUE DOOR CAFE", primary="FOOD_AND_DRINK")
    make_txn("t3", "cc", "2026-06-04", 50.0, name="PASTA HOUSE", primary="FOOD_AND_DRINK",
             detailed="FOOD_AND_DRINK_RESTAURANT")


def test_merge_moves_everything_into_target(food):
    assert _totals() == {"Food & Drink": 50.0, "Restaurants": 50.0}

    analytics.merge_category("Food & Drink", "Restaurants")

    assert _totals() == {"Restaurants": 100.0}
    assert "Food & Drink" not in analytics.friendly_category_options()


def test_vendor_rules_still_send_exceptions_elsewhere(food):
    analytics.merge_category("Food & Drink", "Restaurants")
    analytics.upsert_merchant_rule("corner market", "Groceries")

    assert _totals() == {"Restaurants": 80.0, "Groceries": 20.0}


def test_single_transaction_changed_to_merged_category_follows_merge(food):
    analytics.set_transaction_override("t3", "Food & Drink")
    analytics.merge_category("Food & Drink", "Groceries")
    assert _totals() == {"Groceries": 100.0}


def test_undo_restores(food):
    analytics.merge_category("Food & Drink", "Restaurants")
    analytics.unmerge_category("Food & Drink")
    assert _totals() == {"Food & Drink": 50.0, "Restaurants": 50.0}
    assert analytics.list_category_merges() == []


def test_chained_merges_resolve(food):
    analytics.merge_category("Food & Drink", "Restaurants")
    analytics.merge_category("Restaurants", "Dining Out")
    assert _totals() == {"Dining Out": 100.0}


def test_refuses_self_and_cycles(food):
    with pytest.raises(ValueError):
        analytics.merge_category("Restaurants", "Restaurants")
    analytics.merge_category("Food & Drink", "Restaurants")
    with pytest.raises(ValueError, match="already merged"):
        analytics.merge_category("Restaurants", "Food & Drink")


def test_budget_moves_to_target_or_is_removed(food):
    analytics.upsert_budget("Food & Drink", 300)
    assert analytics.merge_category("Food & Drink", "Restaurants") == {"budget": "moved"}
    assert {b["category"]: b["monthly_limit"] for b in analytics.list_budgets()} == {
        "Restaurants": 300
    }

    analytics.upsert_budget("Coffee", 40)
    analytics.upsert_budget("Groceries", 500)
    assert analytics.merge_category("Coffee", "Groceries") == {"budget": "removed"}
    assert {b["category"] for b in analytics.list_budgets()} == {"Restaurants", "Groceries"}


def test_merge_api_round_trip(food):
    client = TestClient(app)
    origin = {"Origin": "http://testserver"}
    resp = client.post(
        "/api/category-merges",
        json={"source": "Food & Drink", "target": "Restaurants"},
        headers=origin,
    )
    assert resp.status_code == 200 and resp.json()["status"] == "merged"
    assert client.get("/api/category-merges").json()[0]["target"] == "Restaurants"
    bad = client.post(
        "/api/category-merges", json={"source": "Restaurants", "target": "Restaurants"},
        headers=origin,
    )
    assert bad.status_code == 400
    assert client.delete(
        "/api/category-merges/Food%20%26%20Drink", headers=origin
    ).status_code == 200
    assert client.get("/api/category-merges").json() == []
