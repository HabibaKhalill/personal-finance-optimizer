
# Personal Finance and Purchase Optimization — API Usage Examples

## 1. Overview

The application exposes a REST API built with FastAPI.

Base URL:

    http://127.0.0.1:8000

API version prefix:

    /api/v1

Interactive documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

The current API is intended for local development and
technical evaluation. Authentication and authorization
are not implemented.

Use synthetic financial data only.

## 2. Start the Application

From the repository root, activate the virtual environment:

```bash
source .venv/bin/activate
```

Start PostgreSQL:

```bash
docker compose up -d --wait
```

Initialize the database:

```bash
python3 -m backend.init_db
```

Start the API:

```bash
python3 -m uvicorn backend.main:app \
  --host 127.0.0.1 --port 8000
```

Run subsequent commands in a separate terminal.

## 3. Health Check

```bash
curl http://127.0.0.1:8000/health
```

A successful response indicates that the API can
communicate with its PostgreSQL database.

## 4. Create a User

Endpoint:

    POST /api/v1/users

```bash
curl -X POST http://127.0.0.1:8000/api/v1/users \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Demo User"
  }'
```

Expected HTTP status: 201.

The response contains a generated user UUID.

Save this identifier for subsequent requests.

## 5. Create a Financial Account

Endpoint:

    POST /api/v1/accounts

```bash
curl -X POST http://127.0.0.1:8000/api/v1/accounts \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "USER_UUID",
    "name": "Current Account",
    "currency": "GBP"
  }'
```

Replace `USER_UUID` with the generated user identifier.

Expected HTTP status: 201.

Save the returned account UUID.

## 6. Create Transaction Categories

### Income Category

```bash
curl -X POST http://127.0.0.1:8000/api/v1/categories \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "USER_UUID",
    "name": "Salary",
    "type": "income"
  }'
```

### Expense Category

```bash
curl -X POST http://127.0.0.1:8000/api/v1/categories \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "USER_UUID",
    "name": "Groceries",
    "type": "expense"
  }'
```

Save the returned category UUIDs.

Transaction categories must belong to the specified
user and match the transaction type.

## 7. Record a Transaction

Endpoint:

    POST /api/v1/transactions

```bash
curl -X POST http://127.0.0.1:8000/api/v1/transactions \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "USER_UUID",
    "account_id": "ACCOUNT_UUID",
    "category_id": "EXPENSE_CATEGORY_UUID",
    "external_id": "demo-transaction-001",
    "amount_minor": 4500,
    "type": "expense",
    "description": "Weekly groceries",
    "occurred_at": "2026-11-10T12:00:00Z"
  }'
```

The transaction represents a GBP 45.00 expense.

All monetary amounts use integer minor currency units.

### Expected Behavior

| Operation | HTTP Status |
|---|---|
| New transaction | 201 |
| Identical transaction replay | 200 |
| Conflicting transaction replay | 409 |
| Invalid request payload | 422 |

Repeating the identical request returns the existing
transaction rather than creating a duplicate.

Changing the amount while retaining the same account
and external transaction identifier produces a conflict.

## 8. Bulk Transaction Ingestion

Endpoint:

    POST /api/v1/transactions/batch

```bash
curl -X POST \
  http://127.0.0.1:8000/api/v1/transactions/batch \
  -H "Content-Type: application/json" \
  -d '{
    "transactions": [
      {
        "user_id": "USER_UUID",
        "account_id": "ACCOUNT_UUID",
        "category_id": "INCOME_CATEGORY_UUID",
        "external_id": "demo-salary-001",
        "amount_minor": 150000,
        "type": "income",
        "description": "Monthly salary",
        "occurred_at": "2026-11-01T09:00:00Z"
      },
      {
        "user_id": "USER_UUID",
        "account_id": "ACCOUNT_UUID",
        "category_id": "EXPENSE_CATEGORY_UUID",
        "external_id": "demo-expense-002",
        "amount_minor": 100000,
        "type": "expense",
        "description": "Illustrative monthly expenses",
        "occurred_at": "2026-11-02T12:00:00Z"
      }
    ]
  }'
```

Expected response for a new batch:

```json
{
  "received": 2,
  "inserted": 2,
  "duplicates": 0
}
```

Expected response when replaying the identical batch:

```json
{
  "received": 2,
  "inserted": 0,
  "duplicates": 2
}
```

The batch endpoint accepts up to 1,000 transactions.

Conflicting records or database integrity violations
cause the batch to be rolled back.

## 9. Retrieve Transactions

Endpoint:

    GET /api/v1/transactions

```bash
curl -G http://127.0.0.1:8000/api/v1/transactions \
  --data-urlencode "user_id=USER_UUID" \
  --data-urlencode "limit=50" \
  --data-urlencode "offset=0"
```

Transactions are returned in reverse chronological order,
with a deterministic identifier-based tie-breaker.

An optional account identifier can restrict the results
to a particular account.

## 10. Financial Summary

Endpoint:

    GET /api/v1/analytics/summary

```bash
curl -G \
  http://127.0.0.1:8000/api/v1/analytics/summary \
  --data-urlencode "user_id=USER_UUID" \
  --data-urlencode "start_date=2026-11-01T00:00:00Z" \
  --data-urlencode "end_date=2026-12-01T00:00:00Z"
```

The response contains currency-separated financial
summaries, including:

- Total income.
- Total expenses.
- Net cash flow.
- Savings rate.
- Transaction count.

Date ranges use inclusive start boundaries and
exclusive end boundaries.

## 11. Expense Category Analytics

Endpoint:

    GET /api/v1/analytics/categories

```bash
curl -G \
  http://127.0.0.1:8000/api/v1/analytics/categories \
  --data-urlencode "user_id=USER_UUID" \
  --data-urlencode "start_date=2026-11-01T00:00:00Z" \
  --data-urlencode "end_date=2026-12-01T00:00:00Z"
```

The response includes category totals, transaction
counts, and each category's percentage of expenses
within its currency.

## 12. Monthly Cash Flow

Endpoint:

    GET /api/v1/analytics/monthly

```bash
curl -G \
  http://127.0.0.1:8000/api/v1/analytics/monthly \
  --data-urlencode "user_id=USER_UUID" \
  --data-urlencode "start_date=2026-01-01T00:00:00Z" \
  --data-urlencode "end_date=2027-01-01T00:00:00Z"
```

The response contains monthly income, expenses,
net cash flow, and transaction counts.

Monthly boundaries are calculated in UTC.

Currencies are reported separately.

## 13. Purchase Optimization

Endpoint:

    POST /api/v1/optimization/plan

This endpoint does not require an existing user
or transaction history.

It accepts a supplied financial profile and
wishlist price scenario.

### Example Scenario

A user has:

- Monthly income: GBP 1,500.
- Essential expenses: GBP 1,000.
- Protected monthly savings: GBP 200.
- Available monthly purchase budget: GBP 300.

The user wants to evaluate four purchases over
a six-month horizon.

```bash
curl -X POST \
  http://127.0.0.1:8000/api/v1/optimization/plan \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "GBP",
    "profile": {
      "monthly_income": 150000,
      "essential_expenses": 100000,
      "monthly_savings": 20000,
      "current_balance": 0
    },
    "months": 6,
    "wishlist": [
      {
        "name": "Laptop",
        "price": 80000,
        "priority": 5,
        "deadline": 4,
        "monthly_prices": [
          80000, 78000, 75000,
          65000, 70000, 80000
        ]
      },
      {
        "name": "Headphones",
        "price": 10000,
        "priority": 3,
        "deadline": 2,
        "monthly_prices": [
          10000, 7500, 9000,
          10000, 10000, 10000
        ]
      },
      {
        "name": "Shoes",
        "price": 8000,
        "priority": 2,
        "deadline": 3,
        "monthly_prices": [
          8000, 8000, 6000,
          8000, 8000, 8000
        ]
      },
      {
        "name": "Holiday",
        "price": 40000,
        "priority": 4,
        "deadline": 6,
        "monthly_prices": [
          40000, 40000, 38000,
          35000, 30000, 45000
        ]
      }
    ]
  }'
```

### Illustrative Recorded Result

A development run produced the following schedule:

| Month | Purchases | Spending | Remaining Balance |
|---|---|---:|---:|
| 1 | None | GBP 0 | GBP 300 |
| 2 | Headphones | GBP 75 | GBP 525 |
| 3 | Laptop, Shoes | GBP 810 | GBP 15 |
| 4 | None | GBP 0 | GBP 315 |
| 5 | Holiday | GBP 300 | GBP 315 |
| 6 | None | GBP 0 | GBP 615 |

Summary:

| Metric | Result |
|---|---:|
| Wishlist items | 4 |
| Purchased items | 4 |
| Purchase completion | 100% |
| Priority achieved | 14/14 |
| Total reference prices | GBP 1,380 |
| Simulated purchase cost | GBP 1,185 |
| Difference from reference prices | GBP 195 |
| Final available balance | GBP 615 |
| Protected savings allocation | GBP 1,200 |

The response includes:

- Feasibility status.
- Optimization strategy.
- Simulation indicator and assumptions.
- Monthly available purchasing budget.
- Purchase completion statistics.
- Priority achievement.
- Total purchase cost.
- Monthly purchase schedule.
- Remaining balances.
- Unpurchased items.
- Internal optimization runtime.

Exact schedules may vary when equivalent solutions
exist or solver configuration changes.

The supplied monthly prices represent hypothetical
scenario observations, not live price predictions.

The recorded cost difference is illustrative and
does not establish actual consumer savings.

## 14. Constant-Price Scenario

The monthly price trajectory is optional.

When omitted, the reference price is used as the
realized price throughout the simulated horizon.

```bash
curl -X POST \
  http://127.0.0.1:8000/api/v1/optimization/plan \
  -H "Content-Type: application/json" \
  -d '{
    "currency": "GBP",
    "profile": {
      "monthly_income": 150000,
      "essential_expenses": 100000,
      "monthly_savings": 20000,
      "current_balance": 0
    },
    "months": 3,
    "wishlist": [
      {
        "name": "Laptop",
        "price": 80000,
        "priority": 5,
        "deadline": 3
      }
    ]
  }'
```

The V3 optimizer may still estimate changing future
prices internally when making sequential decisions.

## 15. Personalized Purchase Optimization

Endpoint:

    POST /api/v1/optimization/personalized

This endpoint derives estimated monthly income and
expenses from a user's recorded transaction history.

The user supplies:

- User identifier.
- Currency.
- Historical lookback period.
- Protected monthly savings.
- Current available balance.
- Wishlist.
- Planning horizon.

```bash
curl -X POST \
  http://127.0.0.1:8000/api/v1/optimization/personalized \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "USER_UUID",
    "currency": "GBP",
    "lookback_months": 1,
    "monthly_savings": 20000,
    "current_balance": 0,
    "months": 6,
    "wishlist": [
      {
        "name": "Laptop",
        "price": 80000,
        "priority": 5,
        "deadline": 4,
        "monthly_prices": [
          80000, 78000, 75000,
          65000, 70000, 80000
        ]
      },
      {
        "name": "Headphones",
        "price": 10000,
        "priority": 3,
        "deadline": 2
      }
    ]
  }'
```

The response contains:

- Estimated financial profile.
- Historical analysis period.
- Historical transaction count.
- Historical income and expense totals.
- Simulated optimization result.

The historical lookback period is relative to the
current UTC calendar date.

For this example, the November 2026 transaction dates
are suitable when running the request in December 2026.

When reproducing the example at another date, adjust
the transaction timestamps to fall within the preceding
completed calendar month.

The current incomplete month is excluded.

If the required historical financial data is missing,
the endpoint returns a validation error.

Historical averages are estimates rather than
guarantees of future financial capacity.

## 16. Validation Rules

### Transactions

- Monetary amounts must be positive integers.
- Transaction types must be income or expense.
- Transaction timestamps must include a timezone.
- Accounts and categories must belong to the user.
- Category types must match transaction types.
- External transaction identifiers must be nonempty.

### Optimization

- Financial inputs must be nonnegative integers.
- Product prices must be positive integers.
- Priorities must be between 1 and 5.
- Planning horizons must be between 1 and 12 months.
- Wishlist item deadlines cannot exceed the horizon.
- Wishlist item names must be unique.
- Wishlists may contain up to 50 items.
- Supplied price trajectories must match the horizon.
- Currency codes must contain three uppercase letters.

Currency format validation does not establish that
a code is an officially recognized currency.

## 17. Error Handling

| HTTP Status | Meaning |
|---|---|
| 200 | Successful operation or evaluated scenario |
| 201 | Resource or transaction created |
| 404 | Requested user not found |
| 409 | Transaction conflict or integrity violation |
| 422 | Invalid request or financial profile input |
| 500 | Internal application or solver error |
| 503 | Database unavailable or inconclusive solver outcome |

A proven infeasible optimization scenario returns
a successful HTTP response with:

```json
{
  "feasible": false
}
```

This is an excerpt of the full response.

An inconclusive solver outcome returns HTTP 503
rather than incorrectly claiming mathematical
infeasibility.

## 18. Testing Through Swagger UI

Open:

http://127.0.0.1:8000/docs

Select an endpoint, click "Try it out", provide
the request payload, and execute the request.

The interactive documentation exposes request
schemas, response schemas, and validation rules.

## 19. Stop the Application

Stop Uvicorn using Ctrl+C.

Stop the PostgreSQL container:

```bash
docker compose down
```

The named database volume is preserved.

Do not remove the volume unless you intend to
permanently delete the local database contents.

## 20. Usage Boundaries

This project is a local engineering prototype.

Do not expose the unauthenticated API publicly.

Do not submit real banking credentials, sensitive
personal financial records, or confidential information.

Optimization results represent scenario simulations
and should not be treated as guaranteed financial
recommendations.
