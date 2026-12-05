from optimizer import (
    FinancialProfile,
    WishlistItem,
    optimize_purchases
)


def test_available_budget():
    profile = FinancialProfile(1500, 1000, 200)
    assert profile.available_budget == 300


def test_affordable_purchase():
    profile = FinancialProfile(1500, 1000, 200)
    wishlist = [WishlistItem("Shoes", 80, 3, 1)]

    schedule = optimize_purchases(profile, wishlist, 1)

    assert len(schedule[1]) == 1


def test_unaffordable_purchase():
    profile = FinancialProfile(1500, 1000, 200)
    wishlist = [WishlistItem("Laptop", 2000, 5, 3)]

    schedule = optimize_purchases(profile, wishlist, 3)

    assert sum(len(items) for items in schedule.values()) == 0


def test_purchase_deadline():
    profile = FinancialProfile(1500, 1000, 200)
    wishlist = [WishlistItem("Laptop", 800, 5, 2)]

    schedule = optimize_purchases(profile, wishlist, 6)

    assert sum(len(items) for items in schedule.values()) == 0


def test_no_duplicate_purchases():
    profile = FinancialProfile(1500, 1000, 200)
    wishlist = [WishlistItem("Headphones", 100, 3, 6)]

    schedule = optimize_purchases(profile, wishlist, 6)

    assert sum(len(items) for items in schedule.values()) == 1


def test_priority_optimization():
    profile = FinancialProfile(1500, 1000, 200)

    wishlist = [
        WishlistItem("Important item", 300, 5, 1),
        WishlistItem("Optional item", 300, 1, 1)
    ]

    schedule = optimize_purchases(profile, wishlist, 1)

    assert len(schedule[1]) == 1
    assert schedule[1][0].name == "Important item"


def test_dynamic_price_optimization():
    profile = FinancialProfile(1500, 1000, 200)

    wishlist = [
        WishlistItem(
            "Headphones", 100, 3, 3,
            [100, 60, 90]
        )
    ]

    schedule = optimize_purchases(profile, wishlist, 3)

    assert len(schedule[2]) == 1


def test_financial_constraints():
    profile = FinancialProfile(1500, 1000, 200)

    wishlist = [
        WishlistItem("Laptop", 800, 5, 4),
        WishlistItem("Headphones", 100, 3, 2),
        WishlistItem("Shoes", 80, 2, 3),
        WishlistItem("Holiday", 400, 4, 6)
    ]

    schedule = optimize_purchases(profile, wishlist, 6)

    balance = profile.current_balance

    for month, items in schedule.items():
        balance += profile.available_budget
        balance -= sum(item.price_at(month) for item in items)

        assert balance >= 0

        for item in items:
            assert month <= item.deadline


def test_empty_wishlist():
    profile = FinancialProfile(1500, 1000, 200)

    schedule = optimize_purchases(profile, [], 6)

    assert all(len(items) == 0 for items in schedule.values())


def test_insufficient_income():
    profile = FinancialProfile(1000, 1100, 200)

    wishlist = [
        WishlistItem("Headphones", 100, 3, 3)
    ]

    schedule = optimize_purchases(profile, wishlist, 3)

    assert schedule is None


def test_initial_balance():
    profile = FinancialProfile(1500, 1000, 200, 500)

    wishlist = [
        WishlistItem("Laptop", 800, 5, 1)
    ]

    schedule = optimize_purchases(profile, wishlist, 1)

    assert len(schedule[1]) == 1


def test_complete_optimization():
    profile = FinancialProfile(1500, 1000, 200)

    wishlist = [
        WishlistItem(
            "Laptop", 800, 5, 4,
            [800, 780, 750, 650, 700, 800]
        ),
        WishlistItem(
            "Headphones", 100, 3, 2,
            [100, 75, 90, 100, 100, 100]
        ),
        WishlistItem(
            "Shoes", 80, 2, 3,
            [80, 80, 60, 80, 80, 80]
        ),
        WishlistItem(
            "Holiday", 400, 4, 6,
            [400, 400, 380, 350, 300, 450]
        )
    ]

    schedule = optimize_purchases(profile, wishlist, 6)

    total_cost = sum(
        item.price_at(month)
        for month, items in schedule.items()
        for item in items
    )

    total_items = sum(
        len(items) for items in schedule.values()
    )

    assert total_items == 4
    assert total_cost == 1085