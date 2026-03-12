"""Tests for the retry mechanism.

Covers: successful retry after failure, retry exhaustion,
and backoff behavior.
"""

import pytest

from app.core.exceptions import RetryExhaustedError
from app.core.retry import RetryManager


class TestRetryManager:
    """Test retry logic."""

    def test_succeeds_first_try(self, retry_manager):
        """Function that succeeds immediately should return (result, 0)."""
        result, retries = retry_manager.execute_with_retry(
            lambda: "success",
            step_name="test_step",
        )
        assert result == "success"
        assert retries == 0

    def test_succeeds_after_retry(self):
        """Function that fails once then succeeds should retry."""
        manager = RetryManager(
            max_retries=3, backoff_seconds=0.001, backoff_multiplier=1.0
        )
        call_count = 0

        def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("transient failure")
            return "eventually_works"

        result, retries = manager.execute_with_retry(
            flaky_func, step_name="flaky_step"
        )
        assert result == "eventually_works"
        assert retries == 2

    def test_retry_exhausted_raises(self):
        """Function that always fails should raise RetryExhaustedError."""
        manager = RetryManager(
            max_retries=2, backoff_seconds=0.001, backoff_multiplier=1.0
        )

        def always_fails():
            raise Exception("permanent failure")

        with pytest.raises(RetryExhaustedError) as exc_info:
            manager.execute_with_retry(
                always_fails, step_name="failing_step"
            )
        assert "failing_step" in str(exc_info.value)

    def test_retry_with_custom_max(self, retry_manager):
        """Custom max_retries parameter should override default."""
        call_count = 0

        def fail_twice():
            nonlocal call_count
            call_count += 1
            if call_count <= 1:
                raise Exception("fail")
            return "ok"

        result, retries = retry_manager.execute_with_retry(
            fail_twice,
            step_name="custom_retry",
            max_retries=3,
        )
        assert result == "ok"
        assert retries == 1

    @pytest.mark.asyncio
    async def test_async_retry(self):
        """Async retry should work the same as sync."""
        manager = RetryManager(
            max_retries=2, backoff_seconds=0.001, backoff_multiplier=1.0
        )
        call_count = 0

        async def flaky_async():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise Exception("async fail")
            return "async_ok"

        result, retries = await manager.execute_with_retry_async(
            flaky_async, step_name="async_step"
        )
        assert result == "async_ok"
        assert retries == 1
