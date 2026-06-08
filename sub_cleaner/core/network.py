import socket
import time

import requests


PING_URL = "http://www.google.com/generate_204"
SPEED_URL = "https://speed.cloudflare.com/__down?bytes=5000000"
SPEED_FALLBACK_URL = "https://proof.ovh.net/files/10Mb.dat"
SPEED_TEST_URLS = (SPEED_URL, SPEED_FALLBACK_URL)
IP_INFO_URL = "http://ip-api.com/json/?fields=status,country,countryCode,isp,message"


def download_subscription(url: str) -> str:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }
    response = requests.get(url, headers=headers, timeout=(5, 25))
    response.raise_for_status()
    return response.text


def country_code_to_flag(country_code: str) -> str:
    if not country_code or len(country_code) != 2 or not country_code.isalpha():
        return ""
    base = 127397
    return "".join(chr(base + ord(char.upper())) for char in country_code)


def get_ip_info(proxy_url: str, timeout: int = 5) -> dict:
    proxies = {"http": proxy_url, "https": proxy_url}
    try:
        response = requests.get(IP_INFO_URL, proxies=proxies, timeout=timeout)
        data = response.json()
        if data.get("status") != "success":
            return {"countryCode": "", "country": "Unknown", "isp": "Unknown"}
        return {
            "countryCode": data.get("countryCode") or "",
            "country": data.get("country") or "Unknown",
            "isp": data.get("isp") or "Unknown",
        }
    except Exception:
        return {"countryCode": "", "country": "Unknown", "isp": "Unknown"}


def _is_dns_error(self, exc: Exception) -> bool:
    cause = getattr(exc, "__cause__", None)
    if isinstance(cause, socket.gaierror):
        return True
    message = str(exc).lower()
    return "name or service not known" in message or "getaddrinfo failed" in message


def _classify_request_error(self, exc: Exception) -> tuple[str, str]:
    if isinstance(exc, requests.exceptions.Timeout):
        return "retryable", "Timeout"
    if isinstance(exc, requests.exceptions.SSLError):
        return "fatal_tls", "TLS error"
    if isinstance(
        exc,
        (
            requests.exceptions.InvalidSchema,
            requests.exceptions.InvalidURL,
            requests.exceptions.MissingSchema,
        ),
    ):
        return "fatal_protocol", "Protocol error"
    if isinstance(exc, requests.exceptions.ConnectionError):
        if self._is_dns_error(exc):
            return "retryable", "DNS error"
        return "retryable", "Connection error"
    return "other", "Request error"


def connectivity_test(
    self, outbound: dict, local_port: int, timeout: int, test_url: str
) -> dict | None:
    def _test(port: int):
        if self.stop_event.is_set():
            return None
        proxies = {
            "http": f"socks5h://127.0.0.1:{port}",
            "https": f"socks5h://127.0.0.1:{port}",
        }
        urls = [test_url]
        if self.fallback_url:
            urls.append(self.fallback_url)
        retries = max(0, int(self.connectivity_retries))
        delay_sec = max(0, int(self.retry_delay_ms)) / 1000
        fail_policy = self.fail_policy_var.get()

        last_kind = "other"
        last_reason = "Unknown"

        for attempt in range(retries + 1):
            if self.stop_event.is_set():
                return None
            if attempt > 0 and delay_sec > 0:
                time.sleep(delay_sec)

            fatal_kind = None
            fatal_reason = None
            retryable_reason = None
            other_reason = None

            for url in urls:
                if not url:
                    continue
                try:
                    start = time.time()
                    response = requests.get(url, proxies=proxies, timeout=timeout)
                    if response.status_code == 204:
                        return {"alive": True, "ping_ms": (time.time() - start) * 1000}
                    other_reason = other_reason or f"HTTP {response.status_code}"
                except requests.exceptions.RequestException as exc:
                    kind, reason = self._classify_request_error(exc)
                    if kind in ("fatal_tls", "fatal_protocol"):
                        fatal_kind = kind
                        fatal_reason = fatal_reason or reason
                    elif kind == "retryable":
                        retryable_reason = retryable_reason or reason
                    else:
                        other_reason = other_reason or reason

            if fatal_kind:
                last_kind = fatal_kind
                last_reason = fatal_reason or "TLS error"
                break
            if retryable_reason:
                last_kind = "retryable"
                last_reason = retryable_reason
                if fail_policy == "Strict":
                    break
                if attempt < retries:
                    continue
                break
            if other_reason:
                last_kind = "other"
                last_reason = other_reason
                break

        unstable = False
        if last_kind not in ("fatal_tls", "fatal_protocol"):
            if fail_policy == "Lenient":
                unstable = True
            elif self.keep_unstable_var.get():
                unstable = True

        return {
            "alive": False,
            "unstable": unstable,
            "reason": last_reason,
        }

    return self.run_xray_test(outbound, local_port, _test)


def speed_and_geo_test(
    self,
    outbound: dict,
    local_port: int,
    timeout: int,
    min_speed: float,
    geo_timeout: int,
) -> tuple[float | None, dict | None] | None:
    def _test(port: int):
        if self.stop_event.is_set():
            return None, None
        proxy_url = f"socks5h://127.0.0.1:{port}"
        proxies = {"http": proxy_url, "https": proxy_url}
        warmup_kb = max(0, int(self.speed_warmup_kb))
        if warmup_kb > 0:
            warmup_url = f"https://speed.cloudflare.com/__down?bytes={warmup_kb * 1024}"
            try:
                with requests.get(
                    warmup_url,
                    proxies=proxies,
                    timeout=min(timeout, 5),
                    stream=True,
                ) as resp:
                    resp.raise_for_status()
                    for chunk in resp.iter_content(chunk_size=65536):
                        if not chunk:
                            break
            except Exception:
                if self.stop_event.is_set():
                    return None, None
        endpoint_timeout = min(timeout, 8)
        last_error = None
        for speed_url in SPEED_TEST_URLS:
            start = time.time()
            total_bytes = 0
            try:
                with requests.get(
                    speed_url,
                    proxies=proxies,
                    timeout=endpoint_timeout,
                    stream=True,
                ) as resp:
                    resp.raise_for_status()
                    for chunk in resp.iter_content(chunk_size=65536):
                        if not chunk:
                            break
                        total_bytes += len(chunk)
                        if time.time() - start > timeout:
                            break
                break
            except requests.exceptions.RequestException as exc:
                last_error = exc
                if self.stop_event.is_set():
                    return None, None
        else:
            raise last_error or requests.exceptions.RequestException(
                "All speed test endpoints failed."
            )

        elapsed = max(time.time() - start, 0.01)
        speed_mbps = total_bytes / 1024 / 1024 / elapsed
        info = None
        if speed_mbps >= min_speed:
            info = get_ip_info(proxy_url, timeout=geo_timeout)
        return speed_mbps, info

    return self.run_xray_test(outbound, local_port, _test)
