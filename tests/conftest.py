import pytest

from cmm import ai


@pytest.fixture(autouse=True)
def no_waiting_between_retries(monkeypatch):
    """Mocked AI errors are given up at once. test_spending.py tests the repeats."""
    monkeypatch.setattr(ai, "RETRY_WAITS", ())
