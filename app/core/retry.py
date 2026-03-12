"""Retry Manager.

Provides configurable retry logic with exponential backoff
for handling transient failures in workflow step execution.
"""

import asyncio
import time
from typing import Any, Callable

from app.core.config import settings
from app.core.exceptions import RetryExhaustedError
from app.core.logging_config import get_logger

logger = get_logger("core.retry")


class RetryManager:
    """Manages retry logic with configurable backoff strategy."""

    def __init__(
        self,
        max_retries: int | None = None,
        backoff_seconds: float | None = None,
        backoff_multiplier: float | None = None,
    ):
        self.max_retries = max_retries or settings.default_max_retries
        self.backoff_seconds = backoff_seconds or settings.default_retry_backoff_seconds
        self.backoff_multiplier = (
            backoff_multiplier or settings.default_retry_backoff_multiplier
        )

    def execute_with_retry(
        self,
        func: Callable[..., Any],
        *args: Any,
        step_name: str = "unknown",
        max_retries: int | None = None,
        backoff: float | None = None,
        **kwargs: Any,
    ) -> tuple[Any, int]:
        """
        Execute a function with retry logic.

        Args:
            func: The function to execute.
            step_name: Name of the step (for logging).
            max_retries: Override max retries for this call.
            backoff: Override initial backoff for this call.

        Returns:
            Tuple of (result, retry_count).

        Raises:
            RetryExhaustedError if all retries are exhausted.
        """
        retries = max_retries if max_retries is not None else self.max_retries
        current_backoff = backoff or self.backoff_seconds
        last_error: Exception | None = None

        for attempt in range(retries + 1):
            try:
                result = func(*args, **kwargs)
                if attempt > 0:
                    logger.info(
                        "retry_succeeded",
                        step=step_name,
                        attempt=attempt + 1,
                        total_attempts=retries + 1,
                    )
                return result, attempt
            except Exception as e:
                last_error = e
                if attempt < retries:
                    logger.warning(
                        "retry_attempt",
                        step=step_name,
                        attempt=attempt + 1,
                        max_retries=retries,
                        backoff_seconds=current_backoff,
                        error=str(e),
                    )
                    time.sleep(current_backoff)
                    current_backoff *= self.backoff_multiplier
                else:
                    logger.error(
                        "retry_exhausted",
                        step=step_name,
                        attempts=retries + 1,
                        final_error=str(e),
                    )

        raise RetryExhaustedError(step_name, retries)

    async def execute_with_retry_async(
        self,
        func: Callable[..., Any],
        *args: Any,
        step_name: str = "unknown",
        max_retries: int | None = None,
        backoff: float | None = None,
        **kwargs: Any,
    ) -> tuple[Any, int]:
        """Async version of execute_with_retry."""
        retries = max_retries if max_retries is not None else self.max_retries
        current_backoff = backoff or self.backoff_seconds
        last_error: Exception | None = None

        for attempt in range(retries + 1):
            try:
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)
                if attempt > 0:
                    logger.info(
                        "retry_succeeded_async",
                        step=step_name,
                        attempt=attempt + 1,
                    )
                return result, attempt
            except Exception as e:
                last_error = e
                if attempt < retries:
                    logger.warning(
                        "retry_attempt_async",
                        step=step_name,
                        attempt=attempt + 1,
                        max_retries=retries,
                        backoff_seconds=current_backoff,
                        error=str(e),
                    )
                    await asyncio.sleep(current_backoff)
                    current_backoff *= self.backoff_multiplier
                else:
                    logger.error(
                        "retry_exhausted_async",
                        step=step_name,
                        attempts=retries + 1,
                        final_error=str(e),
                    )

        raise RetryExhaustedError(step_name, retries)


# Global singleton
retry_manager = RetryManager()
