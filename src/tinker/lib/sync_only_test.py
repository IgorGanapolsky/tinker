"""Tests for the sync_only decorator's async-context warning message.

Regression test for https://github.com/thinking-machines-lab/tinker/issues/38:
calling a `_sync`-suffixed method (e.g. Telemetry.log_fatal_exception_sync)
from an async context produced a warning suggesting a nonexistent method
name like `log_fatal_exception_sync_async` instead of the real async
counterpart `log_fatal_exception`.
"""

from __future__ import annotations

import asyncio
import logging

import pytest

from tinker.lib.sync_only import _suggest_async_method_name, make_error_message, sync_only


class TestSuggestAsyncMethodName:
    """Tests for the method-name-suggestion helper directly."""

    def test_sync_suffix_is_stripped_not_appended(self) -> None:
        # This mirrors Telemetry.log_fatal_exception_sync, whose real async
        # counterpart is `log_fatal_exception`, not `log_fatal_exception_sync_async`.
        assert _suggest_async_method_name("log_fatal_exception_sync") == "log_fatal_exception"

    def test_another_sync_suffixed_name(self) -> None:
        # Mirrors Telemetry.log_exception_sync -> log_exception.
        assert _suggest_async_method_name("log_exception_sync") == "log_exception"

    def test_plain_name_still_gets_async_suffix(self) -> None:
        # Methods without a `_sync` suffix (e.g. ConcurrentFuture.result) keep
        # the original `_async`-suffix convention.
        assert _suggest_async_method_name("result") == "result_async"


class TestMakeErrorMessage:
    """Tests for the full warning message, including the class name."""

    def test_sync_suffixed_method_suggests_real_method(self) -> None:
        class Telemetry:
            def log_fatal_exception_sync(self) -> None: ...

        instance = Telemetry()
        message = make_error_message(Telemetry.log_fatal_exception_sync, (instance,), {})

        assert "Use 'Telemetry.log_fatal_exception()' instead." in message
        # The bug produced this nonexistent name; make sure it's gone.
        assert "log_fatal_exception_sync_async" not in message
        assert not hasattr(instance, "log_fatal_exception_sync_async")
        assert hasattr(instance, "log_fatal_exception_sync")


class TestSyncOnlyDecoratorEndToEnd:
    """End-to-end: decorate a `_sync`-suffixed method and call it from async code."""

    def test_warning_suggests_real_async_method(self, caplog: pytest.LogCaptureFixture) -> None:
        class Telemetry:
            @sync_only
            def log_fatal_exception_sync(self) -> bool:
                return True

            async def log_fatal_exception(self) -> bool:
                return True

        telemetry = Telemetry()

        async def call_from_async_context() -> bool:
            return telemetry.log_fatal_exception_sync()

        with caplog.at_level(logging.WARNING, logger="tinker.lib.sync_only"):
            result = asyncio.run(call_from_async_context())

        assert result is True
        warnings = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        joined = "\n".join(warnings)
        assert "log_fatal_exception_sync_async" not in joined
        assert "Use 'Telemetry.log_fatal_exception()' instead." in joined
