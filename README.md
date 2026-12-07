# Personal Finance and Purchase Optimization

A financial analytics backend and constraint-based purchase optimization system built with Python, FastAPI, PostgreSQL, and Google OR-Tools. It combines reliable transaction processing, historical retail price analysis, and rolling-horizon optimization to evaluate purchase decisions under financial constraints.

## Benchmark Summary

- 1 million synthetic transactions ingested at approximately 11,367 records/sec.
- Bulk ingestion achieved 6.02x the throughput of individual insertion in the measured comparison.
- A local HTTP test used 1,000 simulated concurrent users and measured approximately 820 requests/sec.
- The final HTTP load test recorded zero failed requests across 98,567 requests.
- The historical price pipeline processed 6.84 million retail price observations.
- 13,000 simulated financial profiles were evaluated across the reported synthetic and historical optimization experiments.
- Rolling V4 achieved 99.69% of the perfect-foresight oracle's aggregate priority score across the reported historical evaluations.
- The automated test suite contains 149 passing tests.

These are local measurements, not production capacity claims. Database ingestion records/sec measures database writes and commits; HTTP requests/sec measures a separate API workload. Synthetic experiments use generated financial profiles and, for the synthetic optimization evaluation, generated price trajectories. Historical-price experiments use real M5 price observations with simulated financial profiles. See [Benchmark Methodology](docs/BENCHMARKS.md) for experimental details and qualifications.

## Project Scope

The project combines a PostgreSQL-backed financial ledger, SQL-based analytics, a constraint optimizer, and an offline historical price analysis pipeline. It is intended for local experimentation and technical evaluation. It does not retrieve bank data or live retailer prices.

## Implementation

### Transaction processing

Transactions use integer minor currency units, such as 1050 for GBP 10.50. PostgreSQL constraints enforce positive transaction amounts, valid transaction types, account and category ownership, and uniqueness of external transaction identifiers per account.

Individual and bulk ingestion support idempotent replays. An identical replay returns the existing transaction; reuse of an identifier with conflicting financial data is rejected. Bulk ingestion uses PostgreSQL multi-row insertion and conflict handling.

### Financial analytics

SQL queries calculate income, expenses, net cash flow, savings rate, category spending, and monthly trends. Results are grouped by currency; amounts in different currencies are not combined. Personalized optimization estimates monthly income and expenses from a selected transaction history period. Protected savings and current balance are provided separately as request inputs.

### Purchase optimization

The optimizer uses Google OR-Tools CP-SAT to select whether and when each wishlist item is purchased. Its primary objective is to maximize total purchase priority; its secondary objective is to minimize purchase cost. The priority weight is selected so that priority dominates cost in the objective.

Constraints limit each item to one purchase, prohibit purchases after their deadlines, and require cumulative spending through each period to remain within the initial balance plus accumulated monthly disposable income. Monthly disposable income is income minus essential expenses and protected savings.

For item \(i\) and period \(t\), let \(x_{i,t}\) be a binary purchase decision, \(p_i\) its priority, and \(c_{i,t}\) its price. The model maximizes

\[
W \sum_{i,t} p_i x_{i,t} - \sum_{i,t} c_{i,t} x_{i,t},
\]

where \(W\) exceeds the maximum possible total cost. For each item, \(\sum_t x_{i,t} \leq 1\); decisions after its deadline are fixed to zero. For every period \(m\), cumulative spending is constrained by

\[
\sum_i \sum_{t \leq m} c_{i,t} x_{i,t}
\leq B_0 + mA,
\]

where \(B_0\) is the initial balance and \(A\) is monthly disposable income.

The API accepts a constant reference price or a hypothetical monthly price trajectory. These are scenario inputs, not live prices or guaranteed forecasts.

### Rolling-horizon strategies

The rolling optimizer makes decisions period by period using price observations available up to the current simulated period. It passes a forecasted remaining horizon to CP-SAT and executes only the current-period decisions.

- **V3** estimates future prices from a prior based on the first observed price and a set of price ratios, combined with prices observed so far. It is optimal-stopping-inspired, not a trained forecasting model.
- **V4** assumes the latest observed price persists throughout the remaining horizon. This simpler assumption was evaluated against historical price trajectories.

The perfect-foresight oracle is an offline upper-bound comparison when its optimization problem is solved to optimality. It has access to the full price trajectory and is not a deployable online strategy. Optimality of individual CP-SAT subproblems does not imply globally optimal online decisions.

## System Architecture

```mermaid
flowchart TD
    A[API Client] --> B[FastAPI REST API]

    B --> C[Transaction Services]
    B --> D[Financial Analytics]
    B --> E[Purchase Optimization]

    C --> F[(PostgreSQL)]
    D --> F

    D --> G[Historical Financial Profile]
    G --> E

    E --> H[Rolling-Horizon Engine]
    H --> I[Price Estimation]
    H --> J[OR-Tools CP-SAT]
    J --> K[Simulated Purchase Schedule]

    L[M5 Historical Retail Prices] --> M[Polars Ingestion]
    M --> N[(Parquet Price History)]
    N --> O[Price Analytics]
    N --> P[Historical Backtesting]
    P --> H
```

The historical price pipeline is an offline analytics and backtesting component, not a live retailer integration. See [System Architecture](docs/ARCHITECTURE.md) for component responsibilities, database design, and engineering decisions.

## Optimization Evaluations

Financial profiles, wishlist priorities, and budgets in these experiments are simulated. The synthetic evaluation uses generated price trajectories; the historical evaluation uses recorded M5 retail prices. Neither demonstrates real consumer savings.

### Synthetic price scenarios

The primary evaluation used 10,000 simulated profiles, 100,044 wishlist items, and 600,264 simulated price observations. Results are from `benchmark_v3_10000_seed42.json`.

| Strategy | Purchase completion | Priority achievement |
|---|---:|---:|
| Immediate purchasing | 79.40% | 79.32% |
| Priority-first purchasing | 81.04% | 85.37% |
| Discount-based purchasing | 86.30% | 86.27% |
| FinPilot V3 | 88.70% | 91.26% |
| Perfect-foresight oracle | 89.39% | 92.02% |

Compared with immediate purchasing, V3 completed 11.72% more purchases and achieved 15.05% more aggregate priority. A matched-cost comparison found 8.55% lower cost across 3,142 scenarios where the strategies purchased identical item sets. This cost result applies only to that matched subset.

A separate 1,000-profile evaluation used seed 314159. Across both reported synthetic evaluations, there were 11,000 profiles, 109,951 wishlist items, and 659,706 simulated price observations.

### Historical retail-price scenarios

V4 was evaluated over two separate historical periods. Financial profiles and priorities remained simulated; price trajectories came from sampled store-product histories in the M5 dataset. Each scenario used a 26-week horizon.

| Strategy | Backtest priority achievement | Validation priority achievement |
|---|---:|---:|
| Immediate purchasing | 69.83% | 69.50% |
| Priority-first purchasing | 72.96% | 73.03% |
| Discount-based purchasing | 80.13% | 80.24% |
| FinPilot V4 | 85.34% | 85.29% |
| Perfect-foresight oracle | 85.58% | 85.57% |

Across both evaluations, the runs included 2,000 simulated profiles, 20,066 wishlist items, 521,716 sampled price observations, and 52,000 rolling solver calls. The reports recorded zero constraint violations. Rolling V4 achieved 51,324 of the oracle's 51,482 aggregate priority points, approximately 99.69%. The oracle's upper-bound interpretation applies when its optimization problem is solved to optimality.

Historical matched-cost comparisons did not show consistent savings: V4 cost reductions against the baselines ranged from 0.00% to -0.41% across the two runs. Negative values mean V4 spent more on the matched subset. The results support a prioritization comparison for the sampled scenarios; they do not establish future performance or consumer savings.

See [Benchmark Methodology](docs/BENCHMARKS.md) for scenario selection, baselines, seeds, full result tables, and limitations.

## Transaction and API Performance

All measurements below were collected locally. Database ingestion throughput and HTTP request throughput measure different operations and should not be compared directly.

### PostgreSQL transaction ingestion

A bulk-ingestion run inserted one million synthetic transactions across 10,000 profiles in batches of 1,000. Timing includes database service execution and transaction commits; generation time was measured separately.

| Metric | Result |
|---|---:|
| Inserted transactions | 1,000,000 |
| Ingestion time | 87.98 s |
| Database ingestion throughput | 11,366.66 records/s |
| Generation plus ingestion throughput | 11,113.97 records/s |
| Batch latency, p95 | 98.19 ms |
| Batch latency, p99 | 108.67 ms |
| Duplicate key groups after initial load | 0 |
| Replayed transactions | 1,000 |
| New rows inserted on replay | 0 |

An individual-versus-bulk comparison of 10,000 transactions measured 1,908 versus 11,484 records/s, respectively, or 6.02x throughput for bulk insertion. That latency comparison used ten batches per strategy.

### Concurrent HTTP load test

The final recorded Locust run used 1,000 simulated users for 120 seconds. It exercised transaction ingestion and replay, transaction retrieval, and financial analytics. It did not include optimization endpoints.

| Metric | Result |
|---|---:|
| Completed HTTP requests | 98,567 |
| HTTP throughput | 820.11 requests/s |
| Request failures | 0 |
| Average response latency | 822.43 ms |
| Response latency, p50 | 890 ms |
| Response latency, p95 | 1,000 ms |
| Response latency, p99 | 1,100 ms |
| New transaction records submitted | 412,820 |

The p95 latency was approximately one second; the original sub-500 ms target was not met. The API, load generator, and database ran on one local machine, so these results do not represent distributed production capacity.

See [Benchmark Methodology](docs/BENCHMARKS.md) for environment details, workload configuration, and recorded reports.

## Historical Price Processing

The offline pipeline validates and transforms M5 weekly store-item prices, maps retail weeks to dates using the calendar file, converts prices to integer cents, and writes compressed Parquet data. A second script derives price changes, observation gaps, discount-like events, and product-level statistics.

| Measurement | Recorded result |
|---|---:|
| Input price observations | 6,841,121 |
| Store-product series | 30,490 |
| Processed Parquet size | 1.91 MiB |
| Raw CSV size | 193.97 MiB |
| Storage reduction | 99.02% |
| Ingestion runtime | 1.868 s |
| Analytics runtime | 0.683 s |

A decrease of at least 10% is classified as a discount-like event. It is inferred from observed prices and does not necessarily indicate an advertised promotion. The storage comparison reflects columnar encoding, repeated values, data types, and compression.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Application information |
| `GET` | `/health` | Database health check |
| `POST` | `/api/v1/users` | Create a user |
| `POST` | `/api/v1/accounts` | Create a financial account |
| `POST` | `/api/v1/categories` | Create a transaction category |
| `POST` | `/api/v1/transactions` | Ingest one transaction |
| `POST` | `/api/v1/transactions/batch` | Ingest a transaction batch |
| `GET` | `/api/v1/transactions` | Retrieve transactions |
| `GET` | `/api/v1/analytics/summary` | Income, expenses, and net cash flow |
| `GET` | `/api/v1/analytics/categories` | Expense category breakdown |
| `GET` | `/api/v1/analytics/monthly` | Monthly cash flow |
| `POST` | `/api/v1/optimization/plan` | Simulate a purchase plan |
| `POST` | `/api/v1/optimization/personalized` | Estimate a profile from transaction history and simulate a plan |

See [API Examples](docs/API_EXAMPLES.md) for request and response examples.

For local API access, start the application as described below, then open Swagger UI at `http://127.0.0.1:8000/docs`. For example, the optimization endpoint accepts a profile and hypothetical price trajectories:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/optimization/plan \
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
        "monthly_prices": [80000, 78000, 75000, 65000, 70000, 80000]
      }
    ]
  }'
```

Monetary values in API requests are integer minor units; this GBP example represents income of GBP 1,500.00 and a reference laptop price of GBP 800.00. The supplied trajectory is a scenario input, not a price forecast from the service.

## Installation and Local Use

### Prerequisites

- Python 3.14
- Docker with Docker Compose
- Git

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy the example environment file and edit the two settings:

```bash
cp .env.example .env
```

Set `POSTGRES_PASSWORD` to a local password. Replace `replace_with_local_password` in `DATABASE_URL` with the same value. The URL must remain a valid `postgresql+psycopg` URL. If the password contains URL-reserved characters, percent-encode them in the URL. Keep `.env` local; it is excluded from Git.

Start PostgreSQL, initialize the schema, and run the API:

```bash
docker compose up -d --wait
python3 -m backend.init_db
python3 -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The server binds to loopback for local use. Interactive API documentation is available at:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Health check: `http://127.0.0.1:8000/health`

The API and integration tests require PostgreSQL to be running and its schema initialized.

## Tests

Run the complete test suite from the repository root:

```bash
python3 -m pytest -q
```

Tests cover transaction insertion and idempotency, batch rollback and concurrency, database ownership constraints, analytics, API validation, personalized profile estimation, optimization constraints, deadline handling, rolling-horizon information isolation, and solver failure handling.

## Reproducing Price Analysis and Backtests

The historical price data is the M5 Forecasting Accuracy dataset. Obtain the required `calendar.csv` and `sell_prices.csv` files from [the Kaggle competition dataset](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data) and place them in `data/raw/`. Dataset access and use remain subject to the source terms; raw and processed data are excluded from this repository.

Run ingestion and analytics:

```bash
python3 price_ingestion.py
python3 price_analytics.py
```

Run the historical backtest after generating the processed price data:

```bash
python3 historical_backtest.py --profiles 1000 --seed 42
```

The scripts write JSON reports. Some benchmark runs reuse output filenames; preserve existing reports before rerunning experiments. Exact runtimes or schedules are not guaranteed because hardware and solver configuration affect results.

## Limitations

- This project is intended for local experimentation and technical evaluation, not production use or autonomous financial decisions.
- Authentication and authorization are not implemented. Use synthetic data only; do not expose the API to untrusted networks or use real financial records.
- There are no live banking, payment-provider, or retailer integrations.
- The system does not convert currencies.
- Personalized profiles use historical averages, while future income, expenses, and prices remain uncertain.
- Price trajectories supplied to the API are hypothetical inputs. Historical backtests use simulated financial profiles and selected complete historical price series.
- Historical start-date selection and complete-trajectory requirements may introduce selection bias. Dataset-wide characteristics informed model development.
- Zero observed constraint violations in recorded benchmarks are not a formal guarantee for every possible input.
- HTTP load tests exclude optimization endpoints.
- The oracle has perfect foresight and is not an implementable forecasting strategy.
- Benchmark measurements are local; several are single runs without confidence intervals. Historical results are retrospective and do not establish performance in future periods or arbitrary product categories.
- Reruns with current code may differ from historical reports because solver settings and error handling changed during development.

## Detailed Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [Benchmark Methodology and Results](docs/BENCHMARKS.md)
- [API Usage Examples](docs/API_EXAMPLES.md)
