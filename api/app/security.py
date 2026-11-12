"""URL validation with SSRF protection."""

import ipaddress
import socket
import struct
from urllib.parse import urlparse


def _check_ip(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> None:
    """Raise ValueError if the IP address is not globally routable."""
    ip = addr
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if not ip.is_global:
        raise ValueError(f"Host resolves to non-public IP: {addr}")


def validate_public_url(url: str) -> str:
    """Validate that *url* is an HTTP(S) URL pointing to a public host.

    Returns the url unchanged. Raises ``ValueError`` with a clear message
    if the URL is invalid, uses a non-HTTP scheme, has userinfo, or
    resolves to a private/reserved IP address.
    """
    parsed = urlparse(url)

    # Scheme
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported scheme: {parsed.scheme!r} (only http and https)")

    # Hostname
    hostname = parsed.hostname
    if not hostname:
        raise ValueError("URL has no hostname")

    # Userinfo
    if parsed.username or parsed.password:
        raise ValueError("URLs with user:pass@ are not allowed")

    # Port – urlparse sets port to None for default; invalid ports raise on access
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"Invalid port: {exc}") from exc

    # --- Resolve hostname to IP(s) ---
    # 1. Direct IP literal
    try:
        ip = ipaddress.ip_address(hostname)
        _check_ip(ip)
        return url
    except ValueError:
        pass  # not an IP literal, continue

    # 2. Legacy decimal / hex / octal forms (e.g. 2130706433, 0x7f.0.0.1)
    try:
        packed = socket.inet_aton(hostname)
        int_val = struct.unpack("!I", packed)[0]
        ip = ipaddress.IPv4Address(int_val)
        _check_ip(ip)
        return url
    except OSError:
        pass  # not a legacy form, continue

    # 3. DNS resolution
    try:
        results = socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"DNS resolution failed for {hostname!r}: {exc}") from exc

    if not results:
        raise ValueError(f"DNS resolution returned no results for {hostname!r}")

    for family, _type, _proto, _canonname, sockaddr in results:
        addr_str = sockaddr[0]
        ip = ipaddress.ip_address(addr_str)
        _check_ip(ip)

    return url
