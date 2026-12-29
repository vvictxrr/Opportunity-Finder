import pytest

from cmm import ai, http


@pytest.fixture(autouse=True)
def no_waiting_between_retries(monkeypatch):
    """Mocked AI errors are given up at once. test_spending.py tests the repeats."""
    monkeypatch.setattr(ai, "RETRY_WAITS", ())


@pytest.fixture(autouse=True)
def no_name_lookups(monkeypatch):
    """Tests never touch the network, not even to look up a name. A written-out IP address still counts."""
    def addresses(host):
        try:
            return [str(http.ipaddress.ip_address(host))]
        except ValueError:
            return []
    monkeypatch.setattr(http, "_addresses", addresses)
