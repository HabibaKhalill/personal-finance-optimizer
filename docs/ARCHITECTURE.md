
# Personal Finance and Purchase Optimization — System Architecture

## 1. Architectural Overview

The project follows a modular monolith architecture with
separate responsibilities for API routing, business logic,
data persistence, financial analytics, historical price
processing, and mathematical optimization.

This architecture was selected to minimize operational
complexity while maintaining clear component boundaries
and supporting future service extraction.

## 2. High-Level Architecture

```mermaid
flowchart TB
    Client[API Client] --> API[FastAPI REST API]

    subgraph App["Application Layer"]
        API --> Resources[Resource Management]
        API --> Transactions[Transaction Service]
        API --> Analytics[Financial Analytics]
        API --> Optimization[Purchase Optimization]
        Analytics --> Profiles[Financial Profile Estimation]
        Profiles --> Optimization
    end

    subgraph Persistence["Persistence Layer"]
        Resources --> ORM[SQLAlchemy]
        Transactions --> ORM
        Analytics --> ORM
        ORM --> DB[(PostgreSQL)]
    end

    subgraph Optimizer["Optimization Engine"]
        Optimization --> Rolling[Rolling-Horizon Controller]
        Rolling --> Forecast[Price Estimation]
        Rolling --> Solver[OR-Tools CP-SAT]
        Solver --> Schedule[Purchase Schedule]
    end

    subgraph PricePipeline["Offline Price Pipeline"]
        M5[M5 Retail Dataset] --> Ingestion[Polars Ingestion]
        Ingestion --> Parquet[(Parquet Storage)]
        Parquet --> Events[Price Event Analytics]
        Parquet --> Backtest[Historical Backtesting]
        Backtest --> Rolling
    end
```

## 3. Component Responsibilities

| Component | Responsibility |
|---|---|
| API routers | Request handling and response serialization |
| Pydantic schemas | Input validation and API contracts |
| Transaction services | Individual and bulk transaction ingestion |
| Financial analytics | SQL-based financial aggregation |
| Financial profiles | Historical income and expense estimation |
| PostgreSQL | Durable financial data persistence |
| Price ingestion | Historical price validation and transformation |
| Price analytics | Price movement and product statistics |
| Rolling optimizer | Sequential purchase decision simulation |
| CP-SAT solver | Constraint-based mathematical optimization |
| Benchmark scripts | Controlled performance evaluation |

## 4. Repository Structure

```text
personal-finance-optimizer/
├── backend/
│   ├── routers/
│   │   ├── resources.py
│   │   ├── transactions.py
│   │   ├── analytics.py
│   │   ├── optimization.py
│   │   └── personalized.py
│   ├── services/
│   │   ├── transactions.py
│   │   ├── bulk_ingestion.py
│   │   ├── analytics.py
│   │   └── financial_profiles.py
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── api_schemas.py
│   ├── optimization_schemas.py
│   └── init_db.py
├── benchmarks/
│   └── http/
├── data/
│   ├── raw/
│   └── processed/
├── docs/
├── optimizer.py
├── rolling_optimizer_v3.py
├── rolling_optimizer_v4.py
├── baselines.py
├── simulator.py
├── metrics.py
├── price_ingestion.py
├── price_analytics.py
├── benchmark_scale.py
├── benchmark_ingestion.py
├── historical_backtest.py
├── historical_validation.py
├── benchmark_http_setup.py
├── locustfile.py
├── compose.yaml
├── requirements.txt
└── README.md
```

This is a simplified repository structure. Additional
test files, experimental optimizer versions, and benchmark
reports are retained in the repository.

Raw and processed datasets are excluded from version control.

## 5. Database Design

### Entity Relationship Diagram

```mermaid
erDiagram
    USER ||--o{ ACCOUNT : owns
    USER ||--o{ CATEGORY : defines
    USER ||--o{ TRANSACTION : records
    ACCOUNT ||--o{ TRANSACTION : contains
    CATEGORY ||--o{ TRANSACTION : classifies

    USER {
        uuid id PK
        string name
        datetime created_at
    }

    ACCOUNT {
        uuid id PK
        uuid user_id FK
        string name
        string currency
        datetime created_at
    }

    CATEGORY {
        uuid id PK
        uuid user_id FK
        string name
        string type
    }

    TRANSACTION {
        uuid id PK
        uuid user_id FK
        uuid account_id FK
        uuid category_id FK
        string external_id
        bigint amount_minor
        string type
        string description
        datetime occurred_at
        datetime created_at
    }
```

### Data Integrity

Database constraints enforce:

- Positive transaction amounts.
- Valid income and expense classifications.
- Account ownership consistency.
- Category ownership consistency.
- Category and transaction type consistency.
- Unique external transaction identifiers per account.
- Nonempty external transaction identifiers.

Composite foreign keys prevent transactions from referencing
accounts or categories belonging to another user.

These constraints enforce relational integrity. They do not
replace application-level authentication or authorization.

### Monetary Representation

Monetary amounts are represented as integers in minor
currency units.

For example:

- GBP 10.50 is represented as 1050.
- USD 25.99 is represented as 2599.

This avoids binary floating-point rounding errors in
financial transaction amounts.

Analytics are grouped by currency rather than combining
incompatible monetary values.

## 6. Transaction Ingestion

### Individual Ingestion

Each transaction is identified by its account identifier
and external transaction identifier.

```mermaid
flowchart TD
    A[Incoming Transaction] --> B[Validate Payload]
    B --> C[Attempt PostgreSQL Insert]
    C --> D{Inserted?}
    D -->|Yes| E[Commit New Transaction]
    D -->|No| F[Retrieve Existing Transaction]
    F --> G{Identical Payload?}
    G -->|Yes| H[Return Existing Transaction]
    G -->|No| I[Reject Conflicting Replay]
```

PostgreSQL conflict handling and unique constraints provide
database-level duplicate prevention.

### Bulk Ingestion

Bulk ingestion supports up to 1,000 submitted transactions
per request.

The service:

1. Validates transaction payloads.
2. Identifies duplicate keys within the batch.
3. Rejects conflicting duplicate payloads.
4. Sorts records by transaction identity.
5. Executes a multi-row PostgreSQL insert.
6. Retrieves records skipped due to existing keys.
7. Verifies that existing payloads match replayed requests.
8. Commits the complete batch or rolls it back on failure.

Bulk insertion reduces database round trips compared with
individual transaction processing.

### Transaction Guarantees

- Atomic batch processing.
- Idempotent replay behavior.
- Conflicting replay rejection.
- Database-enforced uniqueness.
- Concurrent duplicate prevention.

These guarantees were evaluated through integration tests
and controlled synthetic workloads.

## 7. Financial Analytics

Financial aggregation is performed in PostgreSQL rather
than retrieving the entire ledger into application memory.

Supported analytics include:

- Total income.
- Total expenses.
- Net cash flow.
- Savings rate.
- Expense category distribution.
- Monthly income and expense trends.

Financial queries use indexed user, account, category,
and transaction timestamp fields.

Date ranges are timezone-aware and use half-open intervals:

    start_date <= occurred_at < end_date

Monthly aggregation uses UTC calendar boundaries.

## 8. Personalized Financial Profiles

The personalized optimization service derives financial
parameters from completed historical calendar months.

```mermaid
flowchart LR
    A[(Transaction History)] --> B[Financial Aggregation]
    B --> C[Average Monthly Income]
    B --> D[Average Monthly Expenses]
    E[User Savings Target] --> F[Financial Profile]
    G[User Available Balance] --> F
    C --> F
    D --> F
    F --> H[Purchase Optimization]
```

Estimated monthly income is rounded down and estimated
monthly expenses are rounded up in minor currency units.

The current incomplete calendar month is excluded.

Historical expenses are treated as recurring expenditure.
This is a simplifying assumption rather than a complete
financial forecasting model.

## 9. Mathematical Optimization

### Decision Variables

For each wishlist item i and decision period t:

$$
x_{i,t} =
\begin{cases}
1 & \text{if item } i \text{ is purchased in period } t, \\
0 & \text{otherwise.}
\end{cases}
$$

### Financial Parameters

Let:

- I represent monthly income.
- E represent monthly essential expenses.
- S represent protected monthly savings.
- B0 represent the initial available balance.
- P[i,t] represent the price of item i in period t.
- W[i] represent the priority of item i.
- D[i] represent the purchase deadline of item i.

Available periodic purchasing capacity:

$$
A = I - E - S
$$

### Constraints

Each item may be purchased at most once:

$$
\sum_t x_{i,t} \leq 1
$$

Purchases cannot occur after their deadlines:

$$
x_{i,t} = 0 \quad \text{for } t > D_i
$$

Cumulative spending must remain within available funds
at every decision period k:

$$
\sum_i \sum_{t \leq k} P_{i,t} x_{i,t}
\leq B_0 + kA
$$

These constraints protect the designated savings allocation
and prevent a negative available purchasing balance.

### Objective Function

The primary objective is to maximize purchase priority:

$$
\max \sum_i \sum_t W_i x_{i,t}
$$

The secondary objective is to minimize total purchase cost:

$$
\min \sum_i \sum_t P_{i,t} x_{i,t}
$$

The implementation combines both objectives using a
lexicographic-equivalent weighted objective:

$$
\max \; M \cdot \text{total priority} - \text{total cost}
$$

where M is greater than the maximum possible purchase cost.

This ensures that a higher priority score takes precedence
over any possible cost improvement.

### Solver Configuration

The current solver configuration uses:

- Google OR-Tools CP-SAT.
- A one-second time limit per solver invocation.
- Four search workers.
- Random seed 42.

A feasible solution is not necessarily proven optimal.

### Solver Outcome Handling

| Status | Application behavior |
|---|---|
| OPTIMAL | Return proven optimal subproblem solution |
| FEASIBLE | Return valid solution without optimality guarantee |
| INFEASIBLE | Return proven infeasibility |
| UNKNOWN | Report inconclusive solver outcome |
| MODEL_INVALID | Report internal solver error |

## 10. Rolling-Horizon Optimization

A perfect-foresight optimizer has access to the entire
future price trajectory.

A realistic sequential decision strategy cannot assume
that future prices are already known.

The application therefore uses a rolling-horizon simulation.

```mermaid
flowchart TD
    A[Start Decision Period] --> B[Reveal Current Prices]
    B --> C[Update Available Balance State]
    C --> D[Estimate Future Prices]
    D --> E[Solve Remaining Planning Horizon]
    E --> F[Execute Current Period Decisions]
    F --> G[Remove Purchased Items]
    G --> H{More Periods?}
    H -->|Yes| A
    H -->|No| I[Return Simulated Schedule]
```

At each decision period, the optimizer observes only
prices revealed up to that point.

Future periods are represented using estimated prices.

Only the current period's purchasing decisions are
executed. Subsequent decisions are recalculated as new
observations become available.

### V3: Optimal-Stopping-Inspired Estimation

V3 estimates a distribution of potential prices using
observed historical prices and a reference-price prior.

It recursively estimates the expected value of waiting
for additional purchase opportunities:

$$
V_1 = \mathbb{E}[P]
$$

$$
V_n = \mathbb{E}[\min(P, V_{n-1})]
$$

The resulting estimates are used as future price inputs
to the joint constraint optimizer.

This is a heuristic approximation, not a proof of globally
optimal stochastic purchasing behavior.

The reference-price prior was designed around the
synthetic price-generation process.

### V4: Persistence Estimation

V4 assumes that the latest observed price persists
throughout the remaining planning horizon.

This simpler estimation strategy performed well on the
historical M5 experiments, where most consecutive weekly
price observations were unchanged.

The current API uses V3. Historical backtesting and
historical validation scripts use V4.

### Perfect-Foresight Oracle

The oracle optimizes with complete future price knowledge.

It provides an offline reference for achievable priority
and cost under the same financial constraints.

It is not a deployable forecasting strategy.

## 11. Historical Price Intelligence

### Data Pipeline

```mermaid
flowchart LR
    A[Raw CSV Files] --> B[Polars Validation]
    B --> C[Calendar Join]
    C --> D[Price Normalization]
    D --> E[Sorted Time Series]
    E --> F[(Compressed Parquet)]
    F --> G[Price Change Detection]
    F --> H[Product Statistics]
    F --> I[Historical Backtesting]
```

The pipeline processes M5 retail prices and calendar data.

Each price observation is associated with a store,
product, and retail week.

The ingestion process validates records, checks duplicate
keys, associates calendar dates, converts prices to
integer cents, and stores the resulting dataset in
compressed Parquet format.

### Price Event Classification

Price observations are classified into:

- Initial observations.
- Unchanged prices.
- Price increases.
- Price decreases.
- Price decreases of at least 10 percent.
- Gaps in expected observation intervals.

A decrease of at least 10 percent is classified as a
discount-like event. This does not establish that the
retailer advertised a promotional discount.

Full-history product statistics are intended for offline
analysis and are not supplied as future information to
the rolling-horizon backtest.

## 12. Concurrency and Database Sessions

The application uses SQLAlchemy connection pooling and
PostgreSQL-backed transaction management.

The transaction and analytics routes explicitly manage
database session lifetimes within their synchronous
request handlers.

Write operations use transactional context managers.

Read operations materialize response objects before
closing their database sessions.

This reduces unnecessary connection retention and avoids
the session-cleanup scheduling bottleneck encountered
during early concurrent HTTP experiments.

The final local configuration uses:

- Connection pool size: 40.
- Maximum overflow connections: 0.
- Connection acquisition timeout: 5 seconds.
- Connection pre-ping enabled.

The final HTTP benchmark used one local Uvicorn worker.

The personalized optimization endpoint releases its
database connection before invoking the computational
optimizer.

## 13. Testing Strategy

The project combines:

- Unit tests for mathematical optimization.
- Validation tests for API input schemas.
- PostgreSQL integration tests.
- Concurrent transaction ingestion tests.
- Atomic rollback tests.
- Financial aggregation tests.
- In-process REST API tests.
- Mocked solver failure tests.
- Rolling-horizon information isolation tests.
- Synthetic optimization benchmarks.
- Historical price backtesting.
- Concurrent HTTP load testing.

These tests evaluate different aspects of correctness
and performance. They do not constitute a formal proof
of correctness or production readiness.

## 14. Engineering Trade-offs

| Decision | Benefit | Trade-off |
|---|---|---|
| Modular monolith | Simpler development and deployment | No independent service scaling |
| PostgreSQL | Strong relational integrity | Database resource constraints |
| Integer monetary amounts | Exact transaction arithmetic | Currency precision must be understood |
| Bulk SQL insertion | Reduced database round trips | Larger transactional batches |
| CP-SAT | Explicit combinatorial constraints | Solver runtime depends on problem complexity |
| Rolling horizon | Sequential information availability | Forecast-dependent decisions |
| Parquet | Compact analytical storage | Not designed for transactional updates |
| Historical averages | Interpretable profile estimation | Limited forecasting capability |
| Synchronous database access | Straightforward transaction management | Thread and connection pool limits |

## 15. Security and Deployment Boundaries

The project currently operates as a local development and
research prototype.

Implemented safeguards include:

- Strict input validation.
- Database integrity constraints.
- Transactional rollback.
- Duplicate transaction prevention.
- Environment-based database configuration.
- Localhost-bound database and API examples.
- Exclusion of local credentials and datasets from Git.

Production requirements not yet implemented include:

- Authentication and authorization.
- Tenant-level access control.
- Transport encryption for remote access.
- Production secret management.
- API rate limiting.
- Database migration management.
- Backup and disaster recovery.
- Distributed observability.
- Secure external financial integrations.

The existing API must not be exposed publicly with real
financial data.

## 16. Future Architectural Evolution

Potential extensions include:

- Authentication and user consent management.
- Secure financial data provider adapters.
- Supported retailer price monitoring.
- Background price ingestion workers.
- Adaptive financial forecasting.
- Uncertainty-aware optimization.
- Installment and financing constraints.
- Notification services.
- Interactive financial dashboards.
- Cloud deployment and monitoring.

These are proposed extensions, not implemented features.
