import ipaddress
import socket
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx


class UnsafeDownloadURL(ValueError):
    pass


class DownloadTooLarge(ValueError):
    pass


def validate_public_https_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise UnsafeDownloadURL("PDF links must use HTTPS and cannot contain credentials")
    if parsed.port not in (None, 443):
        raise UnsafeDownloadURL("PDF links on nonstandard ports are blocked")
    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".home", ".lan")):
        raise UnsafeDownloadURL("Private network hosts are blocked")
    try:
        literal_ip = ipaddress.ip_address(host)
    except ValueError:
        try:
            addresses = {ipaddress.ip_address(row[4][0]) for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        except OSError as exc:
            raise UnsafeDownloadURL("PDF host could not be resolved") from exc
    else:
        addresses = {literal_ip}
    if not addresses or any(not address.is_global for address in addresses):
        raise UnsafeDownloadURL("Private or reserved network addresses are blocked")
    return host


def download_pdf(url: str, destination: Path, max_bytes: int, last_arxiv_download: float = 0.0) -> float:
    current_url = url
    start_host = urlsplit(url).hostname or ""
    is_arxiv = start_host.lower() == "arxiv.org" or start_host.lower().endswith(".arxiv.org")
    if is_arxiv:
        delay = 3.0 - (time.monotonic() - last_arxiv_download)
        if delay > 0:
            time.sleep(delay)
    redirects = 0
    with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0), follow_redirects=False, trust_env=False) as client:
        while True:
            host = validate_public_https_url(current_url)
            with client.stream("GET", current_url, headers={"Accept": "application/pdf"}) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location or redirects >= 5:
                        raise ValueError("PDF link redirected too many times or omitted its destination")
                    current_url = urljoin(current_url, location)
                    redirects += 1
                    continue
                response.raise_for_status()
                content_length = response.headers.get("content-length")
                if content_length and content_length.isdigit() and int(content_length) > max_bytes:
                    raise DownloadTooLarge("Downloaded PDF exceeds the 30 MB limit")
                received = 0
                with destination.open("wb") as output:
                    for block in response.iter_bytes():
                        received += len(block)
                        if received > max_bytes:
                            raise DownloadTooLarge("Downloaded PDF exceeds the 30 MB limit")
                        output.write(block)
                if received < 5:
                    raise ValueError("Downloaded file is empty")
                break
    return time.monotonic() if is_arxiv else last_arxiv_download
