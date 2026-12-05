
import json
import random

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from locust import HttpUser, task, between


PROFILES = json.loads(
    Path("http_benchmark_profiles.json").read_text()
)

BATCH_SIZE = 10


class FinPilotUser(HttpUser):

    host = "http://127.0.0.1:8000"

    wait_time = between(0.1, 0.5)

    def on_start(self):

        self.profile = random.choice(PROFILES)
        self.last_batch = None

    def generate_transaction(self):

        is_income = random.random() < 0.15

        return {
            "user_id": self.profile["user_id"],
            "account_id": self.profile["account_id"],
            "category_id": (
                self.profile["income_category_id"]
                if is_income
                else self.profile["expense_category_id"]
            ),
            "external_id": str(uuid4()),
            "amount_minor": random.randint(100, 100000),
            "type": "income" if is_income else "expense",
            "description": "Synthetic HTTP benchmark",
            "occurred_at": datetime.now(
                timezone.utc
            ).isoformat(),
        }

    @task(5)
    def ingest_batch(self):

        payload = {
            "transactions": [
                self.generate_transaction()
                for _ in range(BATCH_SIZE)
            ]
        }

        with self.client.post(
            "/api/v1/transactions/batch",
            json=payload,
            name="POST /transactions/batch",
            catch_response=True,
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"Unexpected status: {response.status_code}"
                )
                return

            result = response.json()

            if (
                result["inserted"] != BATCH_SIZE
                or result["duplicates"] != 0
            ):
                response.failure("Incorrect ingestion counts")
                return

            self.last_batch = payload
            response.success()

    @task(1)
    def replay_batch(self):

        if self.last_batch is None:
            return

        with self.client.post(
            "/api/v1/transactions/batch",
            json=self.last_batch,
            name="POST /transactions/batch [replay]",
            catch_response=True,
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"Unexpected status: {response.status_code}"
                )
                return

            result = response.json()

            if (
                result["inserted"] != 0
                or result["duplicates"] != BATCH_SIZE
            ):
                response.failure("Idempotency violation")
                return

            response.success()

    @task(2)
    def list_transactions(self):

        self.client.get(
            "/api/v1/transactions",
            params={
                "user_id": self.profile["user_id"],
                "limit": 50,
                "offset": 0,
            },
            name="GET /transactions",
        )

    def analytics_params(self):

        year = datetime.now(timezone.utc).year

        return {
            "user_id": self.profile["user_id"],
            "start_date": f"{year}-01-01T00:00:00Z",
            "end_date": f"{year + 1}-01-01T00:00:00Z",
        }

    @task(2)
    def financial_summary(self):

        self.client.get(
            "/api/v1/analytics/summary",
            params=self.analytics_params(),
            name="GET /analytics/summary",
        )

    @task(1)
    def category_breakdown(self):

        self.client.get(
            "/api/v1/analytics/categories",
            params=self.analytics_params(),
            name="GET /analytics/categories",
        )

    @task(1)
    def monthly_cash_flow(self):

        self.client.get(
            "/api/v1/analytics/monthly",
            params=self.analytics_params(),
            name="GET /analytics/monthly",
        )
