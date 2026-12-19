"""Only the operator-owned exact target catalog can use the network.

Connect to a vetted numerical IP, with TLS SNI and hostname verification for
the original DNS name. No proxy, redirects, credentials or body downloads.
"""
from dataclasses import dataclass
import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import urlsplit
from .config import LIVE_TARGETS, Target

ALLOWED_URLS = frozenset(t.url for t in LIVE_TARGETS)

@dataclass(frozen=True)
class Result:
    ok: bool
    latency_ms: int | None
    status_code: int | None
    reason: str

class RejectedTarget(Exception):
    pass

def public_addresses(host: str, resolver=socket.getaddrinfo):
    answers = resolver(host, 443, type=socket.SOCK_STREAM)
    if not answers:
        raise RejectedTarget("DNS no disponible")
    result = []
    for family, _, _, _, sockaddr in answers:
        ip = ipaddress.ip_address(sockaddr[0])
        if (family not in (socket.AF_INET, socket.AF_INET6)
                or not ip.is_global or ip.is_multicast or ip.is_reserved
                or ip.is_loopback or ip.is_link_local or ip.is_unspecified
                or getattr(ip, "ipv4_mapped", None) is not None
                or getattr(ip, "scope_id", None) is not None):
            raise RejectedTarget("Dirección no pública")
        result.append((family, sockaddr))
    return result

def validate(url: str):
    if url not in ALLOWED_URLS:
        raise RejectedTarget("Destino no autorizado")
    p = urlsplit(url)
    if (p.scheme != "https" or p.port not in (None, 443) or not p.hostname
        or p.username or p.password or p.fragment or p.query):
        raise RejectedTarget("Destino inválido")
    return p

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, address, timeout=8):
        super().__init__(host, port=443, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        family, sockaddr = self.address
        raw = socket.socket(family, socket.SOCK_STREAM)
        raw.settimeout(self.timeout)
        try:
            raw.connect(sockaddr)
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise

def probe(target: Target) -> Result:
    start = time.monotonic()
    conn = None
    try:
        p = validate(target.url or "")
        addresses = public_addresses(p.hostname)
        # One verified address per check, no hidden retries or redirection.
        conn = PinnedHTTPS(p.hostname, addresses[0])
        conn.request("GET", p.path or "/", headers={
            "User-Agent": "NERO-Sentinel/1.0 (authorized status check)",
            "Accept": "*/*", "Connection": "close",
        })
        response = conn.getresponse()
        status = response.status
        ms = round((time.monotonic() - start) * 1000)
        response.close()  # Never store or download response bodies.
        return Result(200 <= status < 300, ms, status,
                      "OK" if 200 <= status < 300 else
                      "Redirección no seguida" if 300 <= status < 400 else f"HTTP {status}")
    except RejectedTarget:
        return Result(False, None, None, "Destino rechazado")
    except (TimeoutError, socket.timeout):
        return Result(False, None, None, "Tiempo de espera agotado")
    except ssl.SSLError:
        return Result(False, None, None, "Error TLS")
    except (OSError, http.client.HTTPException, ValueError):
        return Result(False, None, None, "Error de conexión o DNS")
    finally:
        if conn is not None:
            conn.close()

def synthetic(target: Target, slot: int) -> Result:
    """Deterministic fictional telemetry; no HTTP request."""
    offset = {"commerce": 0, "business": 3, "project": 8, "worker": 15}[target.id]
    latency = 72 + ((slot * 31 + offset * 17) % 112) + offset * 4
    if target.id == "worker" and (slot % 48) in (45, 46, 47):
        return Result(False, latency + 450, 503, "HTTP 503 · simulado")
    if target.id == "business" and (slot % 173) in (9, 10):
        return Result(False, None, None, "Tiempo de espera · simulado")
    return Result(True, latency, 200, "OK · simulado")
