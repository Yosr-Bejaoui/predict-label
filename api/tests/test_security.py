"""Tests for URL validation (SSRF protection)."""

import socket

import pytest

from app.security import validate_public_url


def _fake_public(host, port, family=0, type_=0, proto=0, flags=0):
    """Return a fake getaddrinfo result pointing to a public IP."""
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]


def _fake_private(host, port, family=0, type_=0, proto=0, flags=0):
    """Return a fake getaddrinfo result pointing to a private IP."""
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.1", 0))]


def _fake_mixed(host, port, family=0, type_=0, proto=0, flags=0):
    """Return results with both public and private IPs."""
    return [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.1", 0)),
    ]


def _fake_fail(host, port, family=0, type_=0, proto=0, flags=0):
    raise socket.gaierror("Name or service not known")


def _fake_empty(host, port, family=0, type_=0, proto=0, flags=0):
    return []


# ── Valid URLs ────────────────────────────────────────────────


def test_valid_public_host(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    assert validate_public_url("https://example.com/path") == "https://example.com/path"


def test_valid_http(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    assert validate_public_url("http://example.com") == "http://example.com"


# ── Scheme rejection ─────────────────────────────────────────


def test_reject_file_scheme():
    with pytest.raises(ValueError, match="Unsupported scheme"):
        validate_public_url("file:///etc/passwd")


def test_reject_ftp_scheme():
    with pytest.raises(ValueError, match="Unsupported scheme"):
        validate_public_url("ftp://files.example.com/data")


# ── Missing hostname ─────────────────────────────────────────


def test_reject_missing_hostname():
    with pytest.raises(ValueError, match="no hostname"):
        validate_public_url("http://")


# ── Userinfo ─────────────────────────────────────────────────


def test_reject_userinfo():
    with pytest.raises(ValueError, match="user:pass@"):
        validate_public_url("http://admin:secret@example.com")


# ── Private IPs ──────────────────────────────────────────────


def test_reject_localhost():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://127.0.0.1")


def test_reject_link_local():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://169.254.169.254")


def test_reject_10_x():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://10.0.0.1")


def test_reject_172_16():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://172.16.0.1")


def test_reject_192_168():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://192.168.1.1")


def test_reject_ipv6_loopback():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://[::1]")


def test_reject_all_zeros():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://0.0.0.0")


# ── Legacy IP forms ──────────────────────────────────────────


def test_reject_decimal_localhost():
    """2130706433 == 127.0.0.1 in decimal."""
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://2130706433/")


def test_reject_hex_localhost():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://0x7f.0.0.1/")


# ── IPv6-mapped IPv4 ─────────────────────────────────────────


def test_reject_ipv6_mapped_private():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://[::ffff:127.0.0.1]")


# ── DNS-based rejection ──────────────────────────────────────


def test_reject_host_resolving_private(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_private)
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://evil.example.com")


def test_reject_mixed_public_private(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_mixed)
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://dual.example.com")


def test_reject_dns_failure(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_fail)
    with pytest.raises(ValueError, match="DNS resolution failed"):
        validate_public_url("http://nonexistent.example.com")


def test_reject_dns_empty(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_empty)
    with pytest.raises(ValueError, match="no results"):
        validate_public_url("http://empty.example.com")
