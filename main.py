from optimizer import (
    FinancialProfile,
    WishlistItem,
    optimize_purchases
)


profile = FinancialProfile(
    monthly_income=1500,
    essential_expenses=1000,
    monthly_savings=200,
    current_balance=0
)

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

print("=== FinPilot ===")
print(f"Monthly income: £{profile.monthly_income}")
print(f"Essential expenses: £{profile.essential_expenses}")
print(f"Protected savings: £{profile.monthly_savings}")
print(f"Available budget: £{profile.available_budget}")

print("\n=== Wishlist ===")

for item in wishlist:
    print(
        f"{item.name}: £{item.price} | "
        f"Priority: {item.priority}/5 | "
        f"Deadline: Month {item.deadline}"
    )

print("\n=== Optimized Purchase Plan ===")

schedule = optimize_purchases(profile, wishlist, months=6)

if schedule is None:
    print("No feasible purchase plan found.")
else:
    balance = profile.current_balance
    total_spent = 0

    for month, items in schedule.items():
        balance += profile.available_budget
        spending = sum(item.price_at(month) for item in items)
        balance -= spending
        total_spent += spending

        print(f"\nMonth {month}")

        if items:
            for item in items:
                print(f"  Buy: {item.name} (£{item.price_at(month)})")
        else:
            print("  No purchases")

        print(f"  Monthly spending: £{spending}")
        print(f"  Remaining balance: £{balance}")

    original_cost = sum(item.price for item in wishlist)
    purchased_count = sum(len(items) for items in schedule.values())

    print("\n=== Optimization Summary ===")
    print(f"Items purchased: {purchased_count}/{len(wishlist)}")
    print(f"Original wishlist cost: £{original_cost}")
    print(f"Optimized purchase cost: £{total_spent}")
    print(f"Final available balance: £{balance}")

    if purchased_count == len(wishlist) and original_cost > 0:
        savings = original_cost - total_spent
        reduction = savings / original_cost * 100

        print(f"Potential savings: £{savings}")
        print(f"Cost reduction: {reduction:.2f}%")