"""Short load against liveness and readiness.

Forecast creation is a queued job and is not part of this profile.
"""

from locust import HttpUser, between, task


class HealthUser(HttpUser):
    wait_time = between(0.05, 0.2)

    @task(3)
    def live(self) -> None:
        self.client.get("/health/live")

    @task(1)
    def ready(self) -> None:
        self.client.get("/health/ready")
