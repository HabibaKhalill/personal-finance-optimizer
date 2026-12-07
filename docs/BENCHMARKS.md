
# Personal Finance and Purchase Optimization — Performance Benchmarks

## 1. Evaluation Overview

The project was evaluated across four independent dimensions:

1. Financial transaction ingestion performance.
2. Concurrent REST API performance.
3. Historical price processing performance.
4. Constraint-based purchase optimization effectiveness.

The evaluation combines synthetic financial workloads,
historical retail price observations, deterministic random
seeds, baseline comparisons, and automated correctness checks.

All benchmarks were conducted locally during development.

## 2. Experimental Environment

| Component | Configuration |
|---|---|
| Operating system | macOS |
| Processor architecture | ARM64 / Apple Silicon |
| Python | 3.14.3 |
| Database | PostgreSQL 16 |
| Database environment | Docker Desktop |
| API server | Uvicorn |
| Optimization solver | Google OR-Tools CP-SAT |
| Data processing | Polars |
| HTTP load generator | Locust |

The final HTTP benchmark used a single local Uvicorn worker
and a database connection pool of 40 connections.

The load generator, application, and database operated
on the same machine.

Results should not be interpreted as distributed-system
or production infrastructure capacity measurements.

## 3. Transaction Ingestion Benchmark

### Objective

Evaluate transaction ingestion throughput, database
latency, idempotency, and duplicate prevention.

### Methodology

Synthetic transactions were generated using seeded
financial profiles.

The benchmark compared:

- Individual SQL transaction insertion.
- Multi-row bulk SQL insertion.

Both strategies used the same database schema and
transaction integrity constraints.

Ingestion timing includes database service execution
and transaction commits.

Synthetic data generation is measured separately.

### Individual vs Bulk Ingestion

Workload:

- 10,000 synthetic transactions.
- 100 financial profiles.
- Batch size of 1,000.
- Random seed 42.

| Metric | Individual | Bulk |
|---|---:|---:|
| Transactions | 10,000 | 10,000 |
| Ingestion time | 5.241 s | 0.871 s |
| Throughput | 1,908/sec | 11,484/sec |
| Average batch latency | 524.11 ms | 87.07 ms |
| p95 batch latency | 842.64 ms | 105.92 ms |

### Improvements

- 6.02x ingestion throughput.
- 83.39% reduction in ingestion time.
- 87.43% reduction in measured p95 batch latency.

The latency comparison uses only ten batches per strategy
and should be interpreted accordingly.

### Million-Transaction Benchmark

| Metric | Result |
|---|---:|
| Financial profiles | 10,000 |
| Generated transactions | 1,000,000 |
| Inserted transactions | 1,000,000 |
| Stored transactions | 1,000,000 |
| Batch size | 1,000 |
| Number of batches | 1,000 |
| Data generation time | 1.996 s |
| Ingestion time | 87.977 s |
| Generation and ingestion time | 89.977 s |
| Ingestion throughput | 11,366.66 records/sec |
| End-to-end throughput | 11,113.97 records/sec |
| Average batch latency | 87.98 ms |
| p50 batch latency | 87.19 ms |
| p95 batch latency | 98.19 ms |
| p99 batch latency | 108.67 ms |
| Duplicate key groups | 0 |

### Idempotency Verification

The first batch of 1,000 transactions was replayed
after the initial million-record ingestion.

| Metric | Result |
|---|---:|
| Replayed transactions | 1,000 |
| Newly inserted transactions | 0 |
| Recognized duplicates | 1,000 |
| Replay execution time | 120.85 ms |

The benchmark verified database record counts and
duplicate key groups before cleaning up its synthetic data.

### Interpretation

The million-record experiment measures sequential
database-service ingestion, not HTTP request throughput.

It demonstrates the effectiveness of bulk insertion
under the evaluated local workload.

### Reproduction

Initialize the local database before running:

```bash
python3 benchmark_ingestion.py \
  --count 10000 \
  --batch-size 1000 \
  --profiles 100 \
  --strategy individual \
  --seed 42
```

```bash
python3 benchmark_ingestion.py \
  --count 10000 \
  --batch-size 1000 \
  --profiles 100 \
  --strategy bulk \
  --seed 42
```

```bash
python3 benchmark_ingestion.py \
  --count 1000000 \
  --batch-size 1000 \
  --profiles 10000 \
  --strategy bulk \
  --seed 42
```

Use a dedicated development database.

### Recorded Reports

- `ingestion_individual_10000_batch1000_profiles100_seed42.json`
- `ingestion_bulk_10000_batch1000_profiles100_seed42.json`
- `ingestion_bulk_100000_batch1000_profiles1000_seed42.json`
- `ingestion_bulk_1000000_batch1000_profiles10000_seed42.json`

## 4. Concurrent HTTP Load Testing

### Objective

Evaluate API throughput, request latency, concurrent
transaction processing, and database session management.

### Workload

The Locust workload combines:

- Bulk transaction ingestion.
- Transaction replay.
- Transaction retrieval.
- Financial summary queries.
- Expense category analytics.
- Monthly cash flow analytics.

New transaction batches contain ten transactions.

Simulated users wait between 0.1 and 0.5 seconds
between tasks.

The workload does not include purchase optimization
endpoints.

### Final Load Test

| Metric | Result |
|---|---:|
| Simulated users | 1,000 |
| User spawn rate | 50/sec |
| Duration | 120 seconds |
| Completed HTTP requests | 98,567 |
| HTTP throughput | 820.11 requests/sec |
| Failed requests | 0 |
| Average response latency | 822.43 ms |
| p50 response latency | 890 ms |
| p95 response latency | 1,000 ms |
| p99 response latency | 1,100 ms |
| New transaction batch requests | 41,282 |
| Newly submitted transaction records | 412,820 |
| Replay requests | 7,937 |
| Replayed transaction submissions | 79,370 |

### Engineering Iterations

Early experiments at 1,000 simulated users exposed
database connection acquisition failures and severe
request latency.

Increasing the connection pool alone did not resolve
the bottleneck.

The final implementation introduced explicit database
session management within synchronous transaction and
analytics handlers.

Write operations use transactional context managers.

Read operations materialize response objects before
closing their database sessions.

These changes were followed by a successful final
load test with zero recorded request failures.

### Latency Trade-off

The final experiment achieved substantial throughput
and concurrency improvements.

However, the p95 response latency remained at
approximately one second.

The original sub-500-ms p95 latency target was not met
at the 1,000-user workload.

This remains an opportunity for future optimization.

### Interpretation

The 1,000 users are simulated Locust users, not actual
customers or simultaneous database connections.

HTTP throughput and database ingestion throughput are
different measurements and should not be combined.

The results do not establish the capacity of the
computational optimization endpoints.

### Recorded Reports

Locust HTML and CSV reports are retained under:

`benchmarks/http/`

Earlier unsuccessful experiments are preserved alongside
the final successful benchmark for transparency.

## 5. Historical Price Processing

### Dataset

M5 Forecasting Accuracy historical retail dataset.

Source:

https://www.kaggle.com/competitions/m5-forecasting-accuracy/data

The pipeline uses the calendar and sell-price files.

### Dataset Characteristics

| Metric | Result |
|---|---:|
| Original price observations | 6,841,121 |
| Processed observations | 6,841,121 |
| Unique products | 3,049 |
| Stores | 10 |
| Store-product time series | 30,490 |
| Earliest price observation | 2011-01-29 |
| Latest price observation | 2016-06-18 |
| Invalid observations | 0 |
| Duplicate observations removed | 0 |
| Unmatched calendar records | 0 |

### Ingestion Performance

| Metric | Result |
|---|---:|
| Raw CSV size | 193.97 MiB |
| Processed Parquet size | 1.91 MiB |
| Storage compression ratio | 101.78x |
| Storage reduction | 99.02% |
| Ingestion runtime | 1.868 s |
| Processing throughput | Approximately 3.66M records/sec |

The processed dataset uses compressed Parquet storage.

The compression comparison reflects the combined effects
of columnar representation, repeated values, data types,
and compression.

### Price Analytics

| Metric | Result |
|---|---:|
| Observations analyzed | 6,841,121 |
| Price change events | 78,815 |
| Price increases | 45,212 |
| Smaller price decreases | 16,559 |
| Price decreases of at least 10% | 17,044 |
| Unchanged observations | 6,731,816 |
| Series containing discount-like events | 9,266 |
| Analytics runtime | 0.683 s |
| Analytics throughput | Approximately 10.02M records/sec |

Price decreases of at least 10% are classified as
discount-like events.

They are inferred from price observations and do not
necessarily represent advertised retailer promotions.

### Reproduction

Download the required dataset files and place them in:

`data/raw/`

Run:

```bash
python3 price_ingestion.py
python3 price_analytics.py
```

### Recorded Reports

- `price_ingestion_report.json`
- `price_analytics_report.json`

### Limitations

The ingestion and analytics timings represent individual
local runs rather than averages across repeated trials.

Operating system caching, storage hardware, processor
performance, and dataset characteristics may affect results.

The M5 dataset primarily contains historical retail goods
and does not represent every consumer product category.

## 6. Purchase Optimization Evaluation

### Objective

Evaluate whether joint constraint-based optimization
improves purchase completion and priority achievement
relative to simpler purchasing strategies.

### Compared Strategies

| Strategy | Description |
|---|---|
| Immediate | Purchases affordable items in wishlist order |
| Priority | Prioritizes higher-priority affordable items |
| Discount | Purchases at qualifying discounts or deadlines |
| Rolling strategy | Reoptimizes using currently available information |
| Perfect-foresight oracle | Optimizes with complete future price knowledge |

All strategies operate under the same scenario-specific
financial constraints and purchase deadlines.

The oracle has an informational advantage and is used
only as an offline comparison reference.

### Evaluation Metrics

Purchase completion rate:

    Purchased items / Total wishlist items

Priority achievement:

    Purchased priority score / Total wishlist priority

Feasibility rate:

    Feasible scenarios / Total evaluated scenarios

Relative priority improvement:

$$
\frac{\text{Rolling strategy priority} - \text{Baseline priority}}
{\text{Baseline priority}}
$$

Matched cost reduction:

$$
\frac{\text{Baseline cost} - \text{Rolling strategy cost}}
{\text{Baseline cost}}
$$

Cost comparisons are restricted to scenarios in which
both strategies purchased identical nonempty item sets.

This avoids incorrectly rewarding a strategy for
spending less simply because it purchased fewer items.

Constraint checks evaluate purchase deadlines, duplicate
purchases, item validity, and available financial balances.

## 7. Synthetic Optimization Benchmark

### Experimental Design

| Parameter | Configuration |
|---|---|
| Financial profiles | 10,000 |
| Wishlist items | 100,044 |
| Simulated price observations | 600,264 |
| Decision horizon | 6 months |
| Random seed | 42 |
| Rolling optimizer | V3 |
| Compared strategies | 5 |

Financial profiles vary in income, expenses, savings,
available balances, product priorities, and deadlines.

Price trajectories are generated synthetically.

V3 uses a reference-price prior designed around the
synthetic price-generation process.

### Main Results

| Strategy | Items Purchased | Completion | Priority |
|---|---:|---:|---:|
| Immediate | 79,434 | 79.40% | 79.32% |
| Priority | 81,076 | 81.04% | 85.37% |
| Discount | 86,339 | 86.30% | 86.27% |
| Rolling V3 | 88,744 | 88.70% | 91.26% |
| Oracle | 89,432 | 89.39% | 92.02% |

### Relative Improvements

Compared with immediate purchasing:

- 11.72% more completed purchases.
- 15.05% higher aggregate purchase priority.
- 9.31 percentage-point improvement in completion.
- 11.94 percentage-point improvement in priority.

Rolling V3 achieved approximately 99.17% of the
oracle's aggregate priority score.

### Matched Cost Comparisons

| Baseline | Matched Scenarios | Cost Reduction |
|---|---:|---:|
| Immediate | 3,142 | 8.55% |
| Priority | 3,816 | 8.06% |
| Discount | 6,083 | 0.25% |

These cost reductions apply only to the matched
synthetic scenario subsets.

The subsets differ across baseline strategies.

They are not estimates of real consumer savings.

### Runtime and Correctness

| Metric | Result |
|---|---:|
| Average V3 runtime per profile | 16.82 ms |
| Complete experiment runtime | 204.31 s |
| Feasible V3 profiles | 10,000 |
| V3 constraint violations | 0 |

### Separate Seed Evaluation

An additional 1,000 synthetic profiles were evaluated
using random seed 314159.

| Metric | Result |
|---|---:|
| Wishlist items | 9,907 |
| Simulated price observations | 59,442 |
| V3 purchase completion | 89.51% |
| V3 priority achievement | 91.89% |
| Matched cost reduction vs immediate | 8.35% |
| Matched cost reduction vs priority | 8.11% |
| Matched cost reduction vs discount | 0.23% |
| Constraint violations | 0 |

### Combined Synthetic Evaluation Scope

- 11,000 scenarios across the two reported seeds.
- 109,951 wishlist items.
- 659,706 simulated price observations.
- 55,000 strategy-scenario evaluations.

Smaller development experiments using seed 42 are not
added to this total.

### Reproduction

```bash
python3 benchmark_scale.py \
  --profiles 10000 \
  --seed 42
```

```bash
python3 benchmark_scale.py \
  --profiles 1000 \
  --seed 314159
```

### Recorded Reports

- `benchmark_v3_10000_seed42.json`
- `benchmark_v3_1000_seed314159.json`

Earlier experimental optimizer versions and their
reports are also retained.

## 8. Historical Price Backtesting

### Experimental Design

Historical experiments replace synthetic price
trajectories with real M5 retail price observations.

Financial profiles, wishlist priorities, available
balances, and deadlines remain simulated.

The experiments use V4, which estimates future prices
using the latest observed price.

Complete 26-week price trajectories are sampled from
eligible store-product series.

### Backtest Configuration

| Parameter | Configuration |
|---|---|
| Profiles | 1,000 |
| Seed | 42 |
| Decision horizon | 26 weeks |
| Historical start dates | 26 |
| Wishlist items | 10,038 |
| Sampled price observations | 260,988 |
| Unique sampled store-product series | 8,537 |

Historical scenario start dates range from 2014 to 2015.

### Backtest Results

| Strategy | Completion | Priority |
|---|---:|---:|
| Immediate | 69.77% | 69.83% |
| Priority | 70.42% | 72.96% |
| Discount | 80.20% | 80.13% |
| Rolling V4 | 80.55% | 85.34% |
| Oracle | 80.91% | 85.58% |

Relative aggregate priority improvement:

| Baseline | Improvement |
|---|---:|
| Immediate | 22.20% |
| Priority | 16.96% |
| Discount | 6.50% |

Rolling V4 completed 8,086 purchases, compared with
7,004 for immediate purchasing.

This represents a 15.45% relative increase.

### Solver Performance

| Metric | Result |
|---|---:|
| Average V4 runtime per profile | 89.455 ms |
| Rolling solver invocations | 26,000 |
| Proven optimal rolling subproblems | 26,000 |
| Feasible V4 profiles | 1,000 |
| Constraint violations | 0 |

Individual subproblem optimality does not imply global
optimality of the sequential purchasing strategy.

### Matched Cost Comparisons

| Baseline | Matched Profiles | Cost Reduction |
|---|---:|---:|
| Immediate | 110 | 0.00% |
| Priority | 135 | -0.02% |
| Discount | 458 | -0.28% |

Negative cost reductions indicate that the rolling strategy spent
more than the corresponding baseline on the matched subset.

The historical experiment demonstrates improved purchase
prioritization rather than meaningful cost reduction.

## 9. Separate Historical Validation

### Configuration

A separate historical period was evaluated using a
different random seed.

| Parameter | Configuration |
|---|---|
| Profiles | 1,000 |
| Seed | 2027 |
| Decision horizon | 26 weeks |
| Historical start dates | 20 |
| Wishlist items | 10,028 |
| Sampled price observations | 260,728 |
| Unique sampled store-product series | 8,053 |

Scenario start dates range from January 2012 to June 2013.

The selected 26-week windows precede the main historical
backtest period.

### Results

| Strategy | Completion | Priority |
|---|---:|---:|
| Immediate | 69.48% | 69.50% |
| Priority | 70.26% | 73.03% |
| Discount | 80.09% | 80.24% |
| Rolling V4 | 80.31% | 85.29% |
| Oracle | 80.63% | 85.57% |

### Validation Findings

- 22.71% higher aggregate priority than immediate purchasing.
- Approximately 99.67% of oracle priority.
- 26,000 proven optimal rolling subproblems.
- Average runtime of 88.977 ms per profile.
- Zero observed constraint violations.

### Matched Cost Comparisons

| Baseline | Matched Profiles | Cost Reduction |
|---|---:|---:|
| Immediate | 114 | -0.41% |
| Priority | 133 | -0.09% |
| Discount | 443 | -0.41% |

The separate historical evaluation reinforces the
priority-achievement findings but does not establish
consistent purchase cost savings.

## 10. Combined Historical Evaluation

| Metric | Result |
|---|---:|
| Simulated financial profiles | 2,000 |
| Wishlist items | 20,066 |
| Sampled historical price observations | 521,716 |
| Rolling strategy purchases | 16,139 |
| Rolling strategy aggregate priority score | 51,324 |
| Oracle aggregate priority score | 51,482 |
| Oracle priority achieved | 99.69% |
| Rolling solver calls | 52,000 |
| Proven optimal rolling subproblems | 52,000 |
| Oracle solver calls | 2,000 |
| Observed rolling strategy constraint violations | 0 |

The oracle comparison uses aggregate priority scores:

$$
\frac{51{,}324}{51{,}482} \approx 99.69\%
$$

The historical evaluation demonstrates that the rolling
strategy approached the offline oracle's priority score
under the sampled financial and retail price conditions.

It does not establish that the strategy will achieve
the same results in other markets or future periods.

### Reproduction

After processing the M5 dataset:

```bash
python3 historical_backtest.py \
  --profiles 1000 \
  --seed 42
```

```bash
python3 historical_validation.py \
  --profiles 1000 \
  --seed 2027
```

### Recorded Reports

- `historical_backtest_v4_1000_seed42.json`
- `historical_validation_v4_1000_seed2027.json`

## 11. Forecasting Strategy Comparison

Two rolling-horizon estimation approaches were evaluated.

| Strategy | Estimation Method |
|---|---|
| V3 | Optimal-stopping-inspired expected price estimation |
| V4 | Latest-price persistence |

V3 performed well on synthetic price trajectories.

V4 was selected for the historical evaluation because
the M5 price series exhibit substantial price persistence.

A development comparison across 100 historical scenarios
produced the following results:

| Metric | V3 | V4 |
|---|---:|---:|
| Average runtime per profile | 1,210.17 ms | 86.53 ms |
| Priority achievement | 82.76% | 83.96% |
| Proven optimal rolling subproblems | 98.23% | 100% |

V4 was approximately 13.99 times faster in this
particular historical development comparison.

This does not establish that persistence forecasting
is universally superior to V3.

The current API retains V3, while historical evaluation
scripts use V4.

## 12. Information Availability

The rolling-horizon optimizer reveals price observations
sequentially.

At each decision period:

1. Current and previous price observations are available.
2. Future prices are estimated.
3. The remaining planning horizon is optimized.
4. Only the current period's decisions are executed.
5. The process repeats when new observations are revealed.

The oracle receives complete future price trajectories
and is explicitly separated from online-style strategies.

Full-history product statistics are not provided as
future inputs to the rolling decision engine.

Automated tests check that changing future observations
does not change the first-period decision when the
available initial information remains identical.

## 13. Reproducibility and Limitations

### Reproducibility

The repository retains:

- Benchmark scripts.
- Seeded synthetic workload generation.
- Baseline implementations.
- Experimental optimizer versions.
- JSON benchmark reports.
- HTTP benchmark CSV and HTML reports.
- Automated correctness tests.

Some benchmark scripts reuse output filenames.

Preserve existing reports before rerunning experiments.

Solver settings and error handling were refined during
development. Consequently, rerunning older experiments
with the current implementation may not reproduce
identical schedules or runtimes.

### Experimental Limitations

- Financial profiles and transaction workloads are synthetic.
- No real customer savings have been measured.
- Historical retail prices are real, but purchase decisions
  are simulated.
- Historical scenarios select complete price trajectories,
  introducing potential selection bias.
- V3's price prior is informed by the synthetic generator.
- Historical evaluation periods are retrospective, not
  prospective real-world trials.
- Dataset-wide characteristics informed model development.
- Matched cost subsets differ between baseline comparisons.
- Reported timings are local measurements.
- Several performance measurements are individual runs,
  without confidence intervals across repeated trials.
- HTTP benchmarks exclude computational optimization.
- Solver optimality applies to individual mathematical
  subproblems rather than globally optimal online decisions.
- Zero observed constraint violations do not constitute
  a formal guarantee for every possible input.

## 14. Conclusions

The evaluated implementation demonstrates:

- High-throughput bulk financial transaction processing.
- Database-enforced duplicate prevention and replay handling.
- Concurrent HTTP processing under a controlled workload.
- Efficient historical retail price processing.
- Improved purchase completion and priority achievement
  compared with simpler purchasing strategies.
- Near-oracle aggregate priority achievement on the
  sampled historical price scenarios.

Synthetic experiments also demonstrate matched-subset
purchase cost reductions.

Historical experiments do not establish consistent
purchase cost reductions.

The results support the project's value as an engineering
and optimization research prototype, while leaving
production deployment and real-world financial validation
as future work.
