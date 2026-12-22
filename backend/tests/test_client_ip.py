from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.middleware import client_ip


def connection(peer, forwarded=""):
    return SimpleNamespace(
        client=SimpleNamespace(host=peer),
        headers={"x-forwarded-for": forwarded},
    )


def test_untrusted_peer_cannot_spoof_forwarded_for(monkeypatch):
    monkeypatch.setattr(client_ip.settings, "trusted_proxy_ips", "127.0.0.1")

    assert client_ip.get_client_address(
        connection("203.0.113.9", "198.51.100.10")
    ) == "203.0.113.9"


def test_trusted_proxy_uses_first_valid_forwarded_address(monkeypatch):
    monkeypatch.setattr(client_ip.settings, "trusted_proxy_ips", "127.0.0.1")

    assert client_ip.get_client_address(
        connection("127.0.0.1", "198.51.100.10, 10.0.0.2")
    ) == "198.51.100.10"


def test_invalid_forwarded_address_falls_back_to_proxy_peer(monkeypatch):
    monkeypatch.setattr(client_ip.settings, "trusted_proxy_ips", "127.0.0.1")

    assert client_ip.get_client_address(
        connection("127.0.0.1", "not-an-ip")
    ) == "127.0.0.1"


def test_invalid_trusted_proxy_address_is_rejected_by_settings():
    with pytest.raises(ValidationError, match="TRUSTED_PROXY_IPS"):
        Settings(_env_file=None, trusted_proxy_ips="127.0.0.1,not-an-ip")
