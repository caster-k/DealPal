"""Pin each retailer TCP connection to a validated public IP; retain hostname TLS.

HTTPX 0.28's transport delegates to HTTP Core's configurable network backend.
This closes the validate-DNS/resolve-again gap without disabling certificate checks.
"""

import ipaddress
import socket
import ssl

import httpcore
import httpx


class PublicNetworkBackend(httpcore.SyncBackend):
    def __init__(self, domain: str):
        self.domain = domain

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        if host != self.domain or port != 443 or local_address is not None:
            raise httpcore.ConnectError("Only the configured HTTPS retailer is allowed")
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(address[4][0] for address in addresses))
        if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
            raise httpcore.ConnectError("Retailer must resolve exclusively to public addresses")
        # The connection pool supplies the original domain separately for SNI and
        # certificate verification. Only the TCP destination uses this numeric IP.
        return super().connect_tcp(
            ips[0], port, timeout=timeout, socket_options=socket_options
        )


class RetailerTransport(httpx.HTTPTransport):
    def __init__(self, domain: str):
        super().__init__(trust_env=False)
        self._pool.close()
        self._pool = httpcore.ConnectionPool(
            ssl_context=ssl.create_default_context(),
            network_backend=PublicNetworkBackend(domain),
            max_connections=1, max_keepalive_connections=1, retries=0,
        )
