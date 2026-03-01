"""
locust -f scripts/locustfile.py --headless -u 50 -r 10 -t 30s --host http://localhost:8000
"""

import uuid

from locust import HttpUser, between, task


class RateLimitUser(HttpUser):
    wait_time = between(0.01, 0.05)

    def on_start(self):
        self.api_key = f"user-{uuid.uuid4().hex[:8]}"

    @task(10)
    def get_resource(self):
        self.client.get(
            "/api/resource",
            headers={"X-API-Key": self.api_key},
            name="/api/resource [GET]",
        )

    @task(3)
    def post_resource(self):
        self.client.post(
            "/api/resource",
            headers={"X-API-Key": self.api_key},
            name="/api/resource [POST]",
        )

    @task(1)
    def check_status(self):
        self.client.get(
            "/api/rate-limit/status",
            headers={"X-API-Key": self.api_key},
            name="/api/rate-limit/status",
        )


class SharedKeyUser(HttpUser):
    """All instances share one key to test contention."""

    wait_time = between(0.01, 0.05)
    fixed_count = 10

    @task
    def get_resource_shared(self):
        self.client.get(
            "/api/resource",
            headers={"X-API-Key": "shared-key"},
            name="/api/resource [shared]",
        )
