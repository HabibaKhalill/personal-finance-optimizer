import random

from optimizer import FinancialProfile, WishlistItem


PRODUCT_CATALOG = [
    ("Laptop", 500, 1800),
    ("Smartphone", 200, 1200),
    ("Headphones", 30, 350),
    ("Shoes", 30, 200),
    ("Tablet", 150, 900),
    ("Holiday", 200, 1500),
    ("Monitor", 100, 600),
    ("Clothing", 30, 250),
    ("Camera", 200, 1500),
    ("Furniture", 100, 1000),
    ("Gaming Console", 250, 600),
    ("Smartwatch", 80, 500),
    ("Textbooks", 20, 200),
    ("Kitchen Appliance", 40, 500),
    ("Bicycle", 100, 800)
]


def generate_profile(rng):
    income = rng.randint(800, 6000)

    expenses = int(
        income * rng.uniform(0.40, 0.80)
    )

    savings = int(
        income * rng.uniform(0.05, 0.20)
    )

    balance = rng.randint(0, 2000)

    return FinancialProfile(
        monthly_income=income,
        essential_expenses=expenses,
        monthly_savings=savings,
        current_balance=balance
    )


def generate_wishlist(rng, months=6):
    wishlist = []

    number_of_items = rng.randint(5, 15)

    products = rng.sample(
        PRODUCT_CATALOG,
        number_of_items
    )

    for name, minimum, maximum in products:
        price = rng.randint(minimum, maximum)

        priority = rng.randint(1, 5)
        deadline = rng.randint(1, months)

        monthly_prices = [price]

        for month in range(1, months):
            multiplier = rng.uniform(0.75, 1.15)

            monthly_prices.append(
                max(1, round(price * multiplier))
            )

        wishlist.append(
            WishlistItem(
                name=name,
                price=price,
                priority=priority,
                deadline=deadline,
                monthly_prices=monthly_prices
            )
        )

    return wishlist


def generate_scenarios(count=1000, months=6, seed=42):
    rng = random.Random(seed)

    for scenario_id in range(count):
        yield {
            "id": scenario_id,
            "profile": generate_profile(rng),
            "wishlist": generate_wishlist(rng, months),
            "months": months
        }


if __name__ == "__main__":
    total_profiles = 0
    total_items = 0
    total_prices = 0

    for scenario in generate_scenarios(count=10000):
        total_profiles += 1

        total_items += len(scenario["wishlist"])

        total_prices += sum(
            len(item.monthly_prices)
            for item in scenario["wishlist"]
        )

    print("=== FinPilot Simulation Dataset ===")
    print(f"Financial profiles: {total_profiles:,}")
    print(f"Wishlist items: {total_items:,}")
    print(f"Price observations: {total_prices:,}")
    print("Random seed: 42")
    print("Simulation horizon: 6 months")