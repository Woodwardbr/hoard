from __future__ import annotations

from hoard.categorize import friendly_category


def test_merchant_keyword_beats_plaid_rule():
    """A merchant keyword rule should take precedence over Plaid's category."""
    result = friendly_category(
        primary="GENERAL_SERVICES",
        detailed=None,
        merchant="Tesla Supercharger",
    )
    assert result == "EV Charging"


def test_plaid_detailed_mapping():
    """A Plaid detailed category should map to the correct friendly label."""
    result = friendly_category(
        primary="FOOD_AND_DRINK",
        detailed="FOOD_AND_DRINK_RESTAURANT",
    )
    assert result == "Restaurants"


def test_other_fallback():
    """Unrecognized categories should fall back to 'Other'."""
    result = friendly_category(
        primary="SOMETHING_UNKNOWN",
        detailed=None,
    )
    assert result == "Other"

def test_gas_and_electricity_is_utilities_not_rent():
    result = friendly_category(
        primary="RENT_AND_UTILITIES",
        detailed="RENT_AND_UTILITIES_GAS_AND_ELECTRICITY",
    )
    assert result == "Utilities"


def test_every_plaid_spending_category_has_a_label():
    """Plaid's primary categories that count as spending shouldn't fall into "Other"."""
    from hoard.categorize import friendly_category

    expected = {
        "ENTERTAINMENT": "Entertainment",
        "MEDICAL": "Medical",
        "HOME_IMPROVEMENT": "Home Improvement",
        "GOVERNMENT_AND_NON_PROFIT": "Government & Charity",
        "GENERAL_MERCHANDISE": "Merchandise",
        "TRAVEL": "Travel",
    }
    for primary, label in expected.items():
        assert friendly_category(primary, None) == label, primary
    assert friendly_category("ENTERTAINMENT", "ENTERTAINMENT_TV_AND_MOVIES") == "Entertainment"
    # Keyword rules still win (e.g. Netflix counts as a subscription).
    assert friendly_category("ENTERTAINMENT", None, merchant="Netflix") == "Subscriptions"
