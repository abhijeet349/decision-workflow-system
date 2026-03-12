"""External Service Simulator.

Simulates external API dependencies (credit checks, fraud detection, etc.)
with configurable failure rates and latency for testing resilience.
"""

import random
import time
from typing import Any

from app.core.config import settings
from app.core.exceptions import ExternalServiceError
from app.core.logging_config import get_logger

logger = get_logger("services.external")


class ExternalServiceSimulator:
    """Simulates external service calls with configurable behavior."""

    def __init__(
        self,
        failure_rate: float | None = None,
        latency_ms: int | None = None,
    ):
        self.failure_rate = (
            failure_rate
            if failure_rate is not None
            else settings.external_service_failure_rate
        )
        self.latency_ms = (
            latency_ms
            if latency_ms is not None
            else settings.external_service_latency_ms
        )

    # ── Service Implementations ───────────────────────────────────────────

    def call(self, service_name: str, data: dict[str, Any]) -> dict[str, Any]:
        """
        Route to the appropriate service simulation.

        Args:
            service_name: Name of the external service.
            data: Input data for the service call.

        Returns:
            Service response data.

        Raises:
            ExternalServiceError on simulated failure.
        """
        self._simulate_latency()
        self._simulate_failure(service_name)

        service_map = {
            "fraud_detection": self._fraud_detection,
            "policy_verification": self._policy_verification,
            "background_check": self._background_check,
            "document_verification": self._document_verification,
            "credit_check": self._credit_check,
        }

        handler = service_map.get(service_name)
        if not handler:
            logger.warning("unknown_service", service=service_name)
            return {"status": "completed", "service": service_name, "result": "pass"}

        result = handler(data)
        logger.info(
            "external_service_called",
            service=service_name,
            result_status=result.get("status", "unknown"),
        )
        return result

    # ── Simulated Services ────────────────────────────────────────────────

    def _fraud_detection(self, data: dict[str, Any]) -> dict[str, Any]:
        """Simulate a fraud detection API."""
        risk_score = random.uniform(0.0, 0.3)  # Low risk by default
        return {
            "status": "completed",
            "service": "fraud_detection",
            "risk_score": round(risk_score, 3),
            "risk_level": "low" if risk_score < 0.5 else "high",
            "passed": risk_score < 0.7,
            "details": {
                "identity_verified": True,
                "address_verified": True,
                "watchlist_clear": True,
            },
        }

    def _policy_verification(self, data: dict[str, Any]) -> dict[str, Any]:
        """Simulate policy verification API."""
        return {
            "status": "completed",
            "service": "policy_verification",
            "policy_active": True,
            "coverage_valid": True,
            "passed": True,
            "details": {
                "policy_number": data.get("policy_number", "UNKNOWN"),
                "coverage_type": data.get("claim_type", "general"),
                "expiry_date": "2027-12-31",
            },
        }

    def _background_check(self, data: dict[str, Any]) -> dict[str, Any]:
        """Simulate background check API."""
        return {
            "status": "completed",
            "service": "background_check",
            "passed": True,
            "details": {
                "criminal_record": False,
                "education_verified": True,
                "employment_verified": True,
            },
        }

    def _document_verification(self, data: dict[str, Any]) -> dict[str, Any]:
        """Simulate document verification API."""
        return {
            "status": "completed",
            "service": "document_verification",
            "passed": True,
            "details": {
                "documents_valid": True,
                "identity_match": True,
                "expiry_check": True,
            },
        }

    def _credit_check(self, data: dict[str, Any]) -> dict[str, Any]:
        """Simulate credit bureau API."""
        return {
            "status": "completed",
            "service": "credit_check",
            "passed": True,
            "credit_score": data.get("credit_score", 700),
            "details": {
                "bureau": "TransUnion",
                "report_date": "2026-03-12",
            },
        }

    # ── Simulation Helpers ────────────────────────────────────────────────

    def _simulate_latency(self) -> None:
        """Simulate network latency."""
        if self.latency_ms > 0:
            jitter = random.uniform(0.5, 1.5)
            time.sleep((self.latency_ms * jitter) / 1000.0)

    def _simulate_failure(self, service_name: str) -> None:
        """Randomly simulate a service failure."""
        if random.random() < self.failure_rate:
            raise ExternalServiceError(
                service_name,
                "Simulated transient failure (service unavailable)",
            )


# Global singleton (no failures in default dev mode for predictable demos)
external_service = ExternalServiceSimulator(failure_rate=0.0, latency_ms=50)
