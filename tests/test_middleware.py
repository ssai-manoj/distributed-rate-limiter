from unittest.mock import MagicMock

from src.middleware.rate_limit import _get_client_key


class FakeRequest:
    def __init__(self, headers=None, client_host="127.0.0.1"):
        self.headers = headers or {}
        self.client = MagicMock()
        self.client.host = client_host


def test_get_client_key_api_key():
    req = FakeRequest(headers={"x-api-key": "my-key"})
    assert _get_client_key(req) == "apikey:my-key"


def test_get_client_key_forwarded_for():
    req = FakeRequest(headers={"x-forwarded-for": "1.2.3.4, 5.6.7.8"})
    assert _get_client_key(req) == "ip:1.2.3.4"


def test_get_client_key_client_ip():
    req = FakeRequest(client_host="10.0.0.1")
    assert _get_client_key(req) == "ip:10.0.0.1"


def test_get_client_key_api_key_takes_priority():
    req = FakeRequest(
        headers={"x-api-key": "key123", "x-forwarded-for": "1.2.3.4"}
    )
    assert _get_client_key(req) == "apikey:key123"


def test_get_client_key_no_client():
    req = FakeRequest()
    req.client = None
    key = _get_client_key(req)
    assert key == "ip:unknown"
