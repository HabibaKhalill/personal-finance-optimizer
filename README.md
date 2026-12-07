# Personal Finance and Purchase Optimization

[![CI](https://github.com/HabibaKhalill/personal-finance-optimizer/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HabibaKhalill/personal-finance-optimizer/actions/workflows/ci.yml)

A financial analytics backend and constraint-based purchase optimization system built with Python, FastAPI, PostgreSQL, and Google OR-Tools. It combines reliable transaction processing, historical retail price analysis, and rolling-horizon optimization to evaluate purchase decisions under financial constraints.

The project is intended for local technical evaluation. It does not connect to banks or retailers, and its optimization outputs are scenario simulations rather than financial advice or price predictions.

## Results at a glance

| Area | Measured result |
|---|---|
| Database ingestion | 1 million synthetic transactions at 11,367 records/s |
| Bulk insertion | 6.02x throughput versus individual insertion in a 10,000-record comparison |
| HTTP load | 1,000 simulated users; 820 requests/s |
| HTTP failures | 0 across 98,567 requests in the final local load test |
| Historical price processing | 6.84 million M5 price observations |
| Optimization experiments | 13,000 simulated financial profiles across synthetic and historical evaluations |
| Historical priority | Rolling V4 achieved 99.69% of the perfect-foresight oracle's aggregate priority score |
| Automated tests | 149 tests |

These are local measurements, not production capacity claims. Database ingestion records/s measures database writes and commits; HTTP requests/s measures a separate API workload. Financial profiles are simulated throughout. Synthetic optimization uses generated price trajectories; historical evaluations use recorded M5 prices. The historical oracle comparison is an upper bound when its optimization problem is solved to optimality. Detailed methodologies and limitations are in [Benchmark results and methodology](docs/BENCHMARKS.md).

## Engineering overview

- **Transaction processing:** integer minor-unit amounts, PostgreSQL integrity constraints, idempotent single and bulk ingestion, and indexed account/user date queries.
- **Financial analytics:** SQL aggregation for cash flow, categories, and monthly trends, grouped by currency.
- **Optimization:** CP-SAT model for purchase priority, cost, deadlines, one-time purchase decisions, and cumulative affordability.
- **Rolling decisions:** V3 uses an optimal-stopping-inspired price estimate; V4 assumes the latest observed price persists. Both execute only current-period decisions.
- **Historical analysis:** Polars validates and transforms M5 weekly store-item prices into compressed Parquet, which feeds event analytics and offline backtests.

See [System architecture](docs/ARCHITECTURE.md) for component responsibilities, database design, and implementation trade-offs.

## Optimization model

For wishlist item $i$ and period $t$, let $x_{i,t} \in \{0,1\}$ indicate whether the item is purchased, $p_i$ be its priority, and $c_{i,t}$ its price. The CP-SAT objective is:

$$
\max \; W \sum_{i,t} p_i x_{i,t} - \sum_{i,t} c_{i,t} x_{i,t},
$$

where $W$ exceeds the maximum possible total purchase cost, so priority dominates cost. Each item can be purchased at most once; decisions after the item's deadline are fixed to zero. For every period $m$, cumulative spending is constrained by:

$$
\sum_i \sum_{t \le m} c_{i,t} x_{i,t} \le B_0 + mA,
$$

where $B_0$ is the initial balance and $A$ is monthly disposable income after essential expenses and protected savings. API price trajectories are hypothetical scenario inputs, not live prices or forecasts.

The rolling optimizer observes prices only through the current period, estimates the remaining horizon, solves again, and executes the current-period decisions. V3 combines a reference-price prior with observed prices; V4 carries forward the latest observed price. The perfect-foresight oracle sees the complete trajectory and is not an online strategy. Optimality of individual CP-SAT subproblems does not establish global optimality of the rolling strategy.

## Optimization results

Financial profiles, priorities, and budgets are simulated in both evaluations. The synthetic evaluation uses generated price trajectories; historical evaluations use selected complete price histories from the M5 dataset. Purchase and priority percentages are aggregate measurements from the recorded scenarios.

### Synthetic price scenarios

Primary evaluation: 10,000 profiles, 100,044 wishlist items, 600,264 simulated price observations, seed 42. Values are from `benchmark_v3_10000_seed42.json`.

| Strategy | Purchase completion | Priority achievement |
|---|---:|---:|
| Immediate purchasing | 79.40% | 79.32% |
| Priority-first purchasing | 81.04% | 85.37% |
| Discount-based purchasing | 86.30% | 86.27% |
| Rolling V3 | 88.70% | 91.26% |
| Perfect-foresight oracle | 89.39% | 92.02% |

Compared with immediate purchasing, Rolling V3 completed 11.72% more purchases and achieved 15.05% more aggregate priority. A matched-cost comparison found 8.55% lower cost across 3,142 scenarios where the strategies purchased identical item sets; this result applies only to that matched subset.

A separate 1,000-profile run used seed 314159. Across both reported synthetic runs, 11,000 profiles, 109,951 wishlist items, and 659,706 simulated price observations were evaluated.

### Historical retail-price scenarios

Rolling V4 was evaluated over two separate historical periods, each with a 26-week horizon and 1,000 simulated financial profiles. The price trajectories come from sampled store-product histories; profile data, priorities, and budgets remain simulated.

| Strategy | Backtest priority achievement | Validation priority achievement |
|---|---:|---:|
| Immediate purchasing | 69.83% | 69.50% |
| Priority-first purchasing | 72.96% | 73.03% |
| Discount-based purchasing | 80.13% | 80.24% |
| Rolling V4 | 85.34% | 85.29% |
| Perfect-foresight oracle | 85.58% | 85.57% |

Across both runs: 2,000 simulated profiles, 20,066 wishlist items, 521,716 sampled historical price observations, and 52,000 rolling solver calls. The saved reports record zero observed constraint violations. Rolling V4 achieved 51,324 of the oracle's 51,482 aggregate priority points (99.69%). The oracle is an upper-bound comparison when its model is solved to optimality.

Historical matched-cost comparisons did not show consistent savings: measured reductions against the baselines ranged from 0.00% to -0.41% across the two runs. Negative values mean Rolling V4 spent more on the matched subset. These retrospective results do not establish future performance or consumer savings.

## Ingestion and HTTP performance

The measurements below are from separate local workloads and are not directly comparable.

### PostgreSQL transaction ingestion

The million-record bulk run inserted synthetic transactions across 10,000 profiles in batches of 1,000. Timing includes database service execution and commits; generation is measured separately.

| Metric | Result |
|---|---:|
| Inserted transactions | 1,000,000 |
| Ingestion time | 87.98 s |
| Database ingestion throughput | 11,366.66 records/s |
| Generation plus ingestion throughput | 11,113.97 records/s |
| Batch latency, p95 | 98.19 ms |
| Batch latency, p99 | 108.67 ms |
| Replayed transactions | 1,000 |
| New rows inserted on replay | 0 |

The individual-versus-bulk comparison used 10,000 synthetic transactions, 100 profiles, batch size 1,000, and seed 42:

The measured rates were 1,908 and 11,484 records/s, respectively (6.02x). The comparison's latency distribution is based on ten batches per strategy.

### Concurrent HTTP load test

The final Locust test used 1,000 simulated users for 120 seconds. It exercised transaction ingestion and replay, transaction retrieval, and financial analytics; it excluded optimization endpoints.

| Metric | Result |
|---|---:|
| Completed HTTP requests | 98,567 |
| HTTP throughput | 820.11 requests/s |
| Failed requests | 0 |
| Average response latency | 822.43 ms |
| Response latency, p50 | 890 ms |
| Response latency, p95 | 1,000 ms |
| Response latency, p99 | 1,100 ms |
| New transaction records submitted | 412,820 |

The p95 latency was approximately one second, above the original sub-500 ms target. The API, load generator, and database ran on one machine; this result is not a production capacity estimate.

## Historical price processing

The offline pipeline validates M5 weekly store-item prices, maps retail weeks using the calendar file, converts prices to integer cents, and writes compressed Parquet data. A second script derives price changes, observation gaps, discount-like events, and product-level statistics.

| Measurement | Result |
|---|---:|
| Input price observations | 6,841,121 |
| Store-product series | 30,490 |
| Processed Parquet size | 1.91 MiB |
| Raw CSV size | 193.97 MiB |
| Storage reduction | 99.02% |
| Ingestion runtime | 1.868 s |
| Analytics runtime | 0.683 s |

A price decrease of at least 10% is classified as a discount-like event; it does not establish that the retailer advertised a promotion. Storage reduction reflects columnar encoding, repeated values, data types, and compression.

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

See [API usage examples](docs/API_EXAMPLES.md) for complete requests and responses.

## Run locally

### Prerequisites

- Python 3.14
- Docker with Docker Compose

Create a virtual environment and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configure the local database:

```bash
cp .env.example .env
```

Set `POSTGRES_PASSWORD` to a local password and replace `replace_with_local_password` in `DATABASE_URL` with the same value. Keep `.env` local; it is excluded from Git. If the password contains URL-reserved characters, percent-encode them in the URL.

Start PostgreSQL, initialize the schema, and run the API:

```bash
docker compose up -d --wait
python -m backend.init_db
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The API binds to loopback. Swagger UI is at `http://127.0.0.1:8000/docs`; ReDoc is at `http://127.0.0.1:8000/redoc`.

### Tests

The test suite requires PostgreSQL. The CI workflow provisions a separate ephemeral PostgreSQL database for each run, initializes the schema, and runs all tests.

```bash
python -m pytest -q
```

The 149 tests cover transaction ingestion and idempotency, batch rollback and concurrency, database ownership constraints, analytics, API validation, personalized profile estimation, optimization constraints, deadline handling, rolling-horizon information isolation, and solver failure handling.

## Reproduce price processing and historical evaluation

Historical price experiments use the M5 Forecasting Accuracy dataset. Obtain `calendar.csv` and `sell_prices.csv` from [the Kaggle competition dataset](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data) and place them in `data/raw/`. Dataset access and use remain subject to the source terms; raw and processed data are excluded from this repository.

```bash
python price_ingestion.py
python price_analytics.py
python historical_backtest.py --profiles 1000 --seed 42
```

Some benchmark runs reuse output filenames; preserve existing reports before rerunning. Exact runtimes and schedules may differ with hardware and solver configuration.

## Limitations

- This is a local engineering project, not a production financial service. Authentication and authorization are not implemented. Use synthetic data only; do not expose the API to untrusted networks or use real financial records.
- There are no live bank, payment-provider, or retailer integrations and no automatic currency conversion.
- Personalized profiles use historical averages. Future income, expenses, and prices are uncertain.
- The API accepts hypothetical price trajectories. Historical backtests use simulated financial profiles and selected complete historical price series.
- Historical start-date selection and complete-trajectory requirements may introduce selection bias; dataset-wide characteristics informed model development.
- Zero observed constraint violations in saved benchmarks are not a formal guarantee for every possible input.
- HTTP load tests exclude optimization endpoints. Benchmark measurements are local; several are single runs without confidence intervals.
- Historical results are retrospective and do not establish future performance or consumer savings across other periods or product categories.
- The oracle has perfect foresight. Reruns may differ from saved reports because solver settings and error handling changed during development.

## Documentation

- [System architecture](docs/ARCHITECTURE.md)
- [Benchmark methodology and full results](docs/BENCHMARKS.md)
- [API usage examples](docs/API_EXAMPLES.md)
