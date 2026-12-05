
# FinPilot

### Predictive Financial Intelligence & Purchase Optimization Platform

FinPilot is a financial intelligence backend that combines
transaction processing, historical price analytics, and
constraint-based purchase optimization to help users evaluate
what they can afford, what to prioritize, and when to purchase.

Rather than treating budgeting and purchasing as independent
problems, FinPilot models purchase decisions jointly across
multiple periods, balancing financial constraints, savings
targets, product priorities, deadlines, and changing prices.

## Performance Highlights

| Metric | Benchmark Result |
|---|---:|
| Synthetic transactions processed | 1,000,000 |
| Transaction ingestion throughput | 11,366 records/sec |
| Bulk ingestion speedup | 6.02x |
| Database batch latency (p95) | 98.19 ms |
| Concurrent simulated HTTP users | 1,000 |
| HTTP throughput | 820 requests/sec |
| HTTP requests completed | 98,567 |
| HTTP request failures in final load test | 0 |
| Historical retail price observations processed | 6,841,121 |
| Store-product price series | 30,490 |
| Historical price storage reduction | 99.02% |
| Synthetic optimization scenarios | 11,000 |
| Historical-price optimization scenarios | 2,000 |
| Historical priority achievement vs oracle | 99.69% |
| Observed optimization constraint violations | 0 |

All performance results are from controlled local benchmarks.
Financial profiles and transaction workloads are synthetic.
Historical-price experiments use real retail price observations.

See [Benchmark Methodology](docs/BENCHMARKS.md) for experimental
design, baseline comparisons, reproducibility instructions,
and limitations.

## Motivation

Traditional budgeting tools primarily explain past spending.
FinPilot explores how financial data can also support future
purchase decisions.

The system addresses questions such as:

- Can I afford multiple planned purchases without compromising
  my savings targets?
- Which purchases should take priority when funds are limited?
- How could changing prices affect my purchase schedule?
- How can historical spending inform future purchasing capacity?
- Can financial constraints be enforced automatically throughout
  a multi-period purchase simulation?

## Core Features

### 1. Financial Transaction Engine

- Individual and bulk transaction ingestion.
- PostgreSQL-backed financial ledger.
- Atomic batch processing.
- Idempotent transaction submission.
- Duplicate detection and conflicting replay rejection.
- Database-enforced account and category ownership.
- Indexed transaction retrieval.
- Integer-based monetary representation.
- Currency-separated financial analytics.

### 2. Financial Intelligence

- Income and expense aggregation.
- Net cash flow and savings-rate calculation.
- Expense category breakdown.
- Monthly financial trends.
- Historical financial profile estimation.
- Personalized optimization using recorded financial activity.

### 3. Historical Price Intelligence

Processes historical retail pricing data from the M5 dataset.

- Large-scale columnar data ingestion using Polars.
- Data validation and duplicate detection.
- Store-product price time series.
- Price increase and decrease detection.
- Discount-like price movement identification.
- Historical price volatility statistics.
- Compressed Parquet storage.

### 4. Smart Purchase Optimization

A multi-period constraint optimization engine built with
Google OR-Tools CP-SAT.

The optimizer considers:

- Available income.
- Essential expenses.
- Protected savings.
- Existing available balance.
- Purchase priorities.
- Purchase deadlines.
- Changing product prices.
- Competition between multiple wishlist items.

Its primary objective is to maximize total purchase priority.
Its secondary objective is to minimize purchase cost.

### 5. Rolling-Horizon Decision Engine

FinPilot evaluates purchasing decisions sequentially, using
only price observations available at each simulated decision
period.

Two evaluated approaches are retained:

- V3: Optimal-stopping-inspired price estimation.
- V4: Persistence-based price estimation for historical
  retail price experiments.

A perfect-foresight oracle provides an offline comparison
benchmark rather than a deployable forecasting strategy.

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

The historical price pipeline is an offline analytical and
backtesting component. It is not a live retailer integration.

See [System Architecture](docs/ARCHITECTURE.md) for component
responsibilities and design decisions.

## Optimization Results

### Synthetic Evaluation

10,000 simulated financial profiles, 100,044 wishlist items,
and 600,264 simulated price observations.

| Strategy | Purchase Completion | Priority Achievement |
|---|---:|---:|
| Immediate purchasing | 79.40% | 79.32% |
| Priority-first purchasing | 81.04% | 85.37% |
| Discount-based purchasing | 86.30% | 86.27% |
| FinPilot V3 | 88.70% | 91.26% |
| Perfect-foresight oracle | 89.39% | 92.02% |

Compared with immediate purchasing, FinPilot achieved:

- 11.72% more completed purchases.
- 15.05% higher aggregate purchase priority.
- 8.55% lower aggregate purchase cost across 3,142 scenarios
  where both strategies purchased identical item sets.

An additional 1,000 synthetic scenarios were evaluated using
a separate random seed.

### Historical Retail Price Evaluation

The V4 optimizer was evaluated across two separate historical
periods using simulated financial profiles and real M5 retail
price trajectories.

Combined evaluation scope:

- 2,000 simulated financial profiles.
- 20,066 wishlist items.
- 521,716 sampled historical price observations.
- 26-week decision horizons.
- 52,000 rolling-horizon solver calls.
- Zero observed financial constraint violations.

| Strategy | Backtest Priority | Validation Priority |
|---|---:|---:|
| Immediate purchasing | 69.83% | 69.50% |
| Priority-first purchasing | 72.96% | 73.03% |
| Discount-based purchasing | 80.13% | 80.24% |
| FinPilot V4 | 85.34% | 85.29% |
| Perfect-foresight oracle | 85.58% | 85.57% |

FinPilot achieved approximately 99.69% of the oracle's aggregate
priority score across both historical evaluation periods.

Historical experiments demonstrated stronger purchase
prioritization, but did not establish consistent purchase
cost reductions.

## Backend Performance

### Transaction Ingestion

A local PostgreSQL ingestion benchmark processed 1,000,000
synthetic transactions across 10,000 financial profiles.

| Metric | Result |
|---|---:|
| Batch size | 1,000 transactions |
| Ingestion time | 87.98 seconds |
| Ingestion throughput | 11,366.66 records/sec |
| Generation + ingestion throughput | 11,113.97 records/sec |
| Average batch latency | 87.98 ms |
| p95 batch latency | 98.19 ms |
| p99 batch latency | 108.67 ms |
| Duplicate key groups | 0 |
| Replayed transactions | 1,000 |
| New records inserted during replay | 0 |

### Concurrent HTTP Load Testing

The final local Locust benchmark exercised transaction
ingestion, transaction retrieval, replay handling, and
financial analytics endpoints.

| Metric | Result |
|---|---:|
| Simulated users | 1,000 |
| Test duration | 120 seconds |
| HTTP requests | 98,567 |
| HTTP throughput | 820.11 requests/sec |
| Newly submitted transaction records | 412,820 |
| Failed HTTP requests | 0 |
| p95 HTTP latency | 1,000 ms |
| p99 HTTP latency | 1,100 ms |

The HTTP workload did not include computational optimization
endpoints. Results represent a local controlled workload,
not production capacity guarantees.

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| REST API | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database driver | Psycopg |
| Constraint optimization | Google OR-Tools CP-SAT |
| Data processing | Polars, NumPy, Pandas |
| Columnar storage | Apache Parquet |
| Input validation | Pydantic |
| Containerization | Docker Compose |
| Automated testing | Pytest |
| HTTP load testing | Locust |
| Version control | Git |

## Getting Started

### Prerequisites

- Python 3.14
- Docker with Docker Compose
- Git

### 1. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and replace the placeholder database password.

Ensure that `POSTGRES_PASSWORD` and the password in
`DATABASE_URL` match.

### 3. Start PostgreSQL

```bash
docker compose up -d --wait
```

### 4. Initialize the database

```bash
python3 -m backend.init_db
```

### 5. Start the API

```bash
python3 -m uvicorn backend.main:app \
  --host 127.0.0.1 --port 8000
```

Interactive API documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health check: http://127.0.0.1:8000/health

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | / | Application information |
| GET | /health | Database health check |
| POST | /api/v1/users | Create user |
| POST | /api/v1/accounts | Create financial account |
| POST | /api/v1/categories | Create transaction category |
| POST | /api/v1/transactions | Ingest transaction |
| POST | /api/v1/transactions/batch | Bulk ingestion |
| GET | /api/v1/transactions | Retrieve transactions |
| GET | /api/v1/analytics/summary | Financial summary |
| GET | /api/v1/analytics/categories | Expense breakdown |
| GET | /api/v1/analytics/monthly | Monthly cash flow |
| POST | /api/v1/optimization/plan | Simulate purchase scenario |
| POST | /api/v1/optimization/personalized | Simulate using financial history |

See [API Examples](docs/API_EXAMPLES.md) for example requests.

## Example Purchase Scenario

Consider a user with:

- Monthly income: GBP 1,500.
- Essential expenses: GBP 1,000.
- Protected monthly savings: GBP 200.
- Available monthly purchase budget: GBP 300.

Their wishlist contains:

| Item | Reference Price | Priority | Deadline |
|---|---:|---:|---:|
| Laptop | GBP 800 | 5 | Month 4 |
| Headphones | GBP 100 | 3 | Month 2 |
| Shoes | GBP 80 | 2 | Month 3 |
| Holiday | GBP 400 | 4 | Month 6 |

Under an illustrative supplied price scenario, the rolling
optimizer produced a schedule completing all four purchases
for GBP 1,185, compared with GBP 1,380 in reference prices.

The simulated schedule maintained a nonnegative available
balance and preserved the designated monthly savings.

This is an illustrative simulation, not a guarantee of future
prices or real-world savings.

## Testing

Run the complete automated test suite:

```bash
python3 -m pytest -q
```

The PostgreSQL service must be running, and the database
schema must be initialized before integration tests.

Use a dedicated local development database, not a production
financial database.

Test coverage includes:

- Financial constraints and purchase deadlines.
- Duplicate purchase prevention.
- Rolling-horizon information isolation.
- Transaction idempotency.
- Concurrent transaction submissions.
- Atomic batch rollback.
- Database ownership constraints.
- Financial aggregation accuracy.
- REST API validation.
- Personalized financial profile estimation.
- Strict monetary input validation.
- Solver failure and infeasibility handling.

## Historical Dataset

Historical price experiments use the M5 Forecasting
Accuracy dataset.

Dataset source:

https://www.kaggle.com/competitions/m5-forecasting-accuracy/data

Required input files:

- calendar.csv
- sell_prices.csv

Place the downloaded files in `data/raw/`.

Run:

```bash
python3 price_ingestion.py
python3 price_analytics.py
```

Raw and processed datasets are excluded from version control.
Dataset access and use remain subject to the original terms.

## Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [Benchmark Methodology](docs/BENCHMARKS.md)
- [API Examples](docs/API_EXAMPLES.md)

## Current Limitations

FinPilot is a research and engineering prototype.

- No production authentication or authorization layer.
- No live banking or payment-provider integrations.
- No live retailer price tracking.
- No production deployment or availability guarantees.
- No automatic currency conversion.
- Financial profiles are estimated using historical averages.
- Optimization responses represent simulated scenarios.
- Future income, expenses, and prices are uncertain.
- Historical experiments use simulated financial profiles
  and selected complete price histories.
- Individual solver optimality does not imply globally
  optimal online purchasing decisions.
- The historical dataset does not establish consumer savings
  across arbitrary product categories.
- Concurrent HTTP benchmarks exclude optimization endpoints.
- Historical benchmark results were recorded during
  development; subsequent solver configuration and error
  handling changes may affect exact reproducibility.

The system is intended for local experimentation and
technical evaluation, not autonomous financial decisions.

## Future Directions

- Secure authentication and authorization.
- Consent-based financial data integrations.
- Live price monitoring through supported providers.
- Adaptive financial forecasting.
- Installment-aware purchase optimization.
- Uncertainty-aware purchase planning.
- Personalized alerts and recommendations.
- Interactive financial dashboard.
- Production deployment and observability.

## Project Status

Core backend, financial analytics, historical price processing,
purchase optimization, and controlled performance evaluation
implemented.

Production deployment and external integrations remain
future work.
