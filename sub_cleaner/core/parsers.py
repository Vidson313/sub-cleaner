import base64
import json
from urllib.parse import parse_qs, quote, unquote, urlparse


def _b64_decode(data: str) -> bytes:
    data = data.strip()
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def parse_subscription(decoded_text: str) -> list[dict]:
    lines = [line.strip() for line in decoded_text.splitlines() if line.strip()]
    configs = []
    for line in lines:
        try:
            if line.startswith("vmess://"):
                parsed = parse_vmess(line)
            elif line.startswith("vless://"):
                parsed = parse_vless(line)
            elif line.startswith("trojan://"):
                parsed = parse_trojan(line)
            elif line.startswith("ss://"):
                parsed = parse_ss(line)
            else:
                parsed = None
        except Exception:
            parsed = None

        if parsed:
            parsed["raw"] = line
            parsed["id"] = str(len(configs))
            configs.append(parsed)
    return configs


def parse_vmess(raw: str) -> dict | None:
    payload = raw[len("vmess://") :]
    try:
        decoded = _b64_decode(payload).decode("utf-8", errors="ignore")
        obj = json.loads(decoded)
    except Exception:
        return None

    name = obj.get("ps") or f"{obj.get('add')}:{obj.get('port')}"
    return {
        "type": "vmess",
        "name": name,
        "address": obj.get("add"),
        "port": int(obj.get("port", 0)),
        "id": obj.get("id"),
        "aid": int(obj.get("aid") or 0),
        "net": obj.get("net", "tcp"),
        "host": obj.get("host"),
        "path": obj.get("path"),
        "tls": obj.get("tls"),
        "sni": obj.get("sni") or obj.get("host"),
        "serviceName": obj.get("serviceName"),
    }


def parse_vless(raw: str) -> dict | None:
    parsed = urlparse(raw)
    if not parsed.username or not parsed.hostname or not parsed.port:
        return None

    params = parse_qs(parsed.query)
    name = unquote(parsed.fragment) or f"{parsed.hostname}:{parsed.port}"
    return {
        "type": "vless",
        "name": name,
        "address": parsed.hostname,
        "port": int(parsed.port),
        "id": parsed.username,
        "encryption": _get_param(params, "encryption", "none"),
        "flow": _get_param(params, "flow"),
        "net": _get_param(params, "type", "tcp"),
        "host": _get_param(params, "host"),
        "path": _get_param(params, "path"),
        "security": _get_param(params, "security"),
        "sni": _get_param(params, "sni") or _get_param(params, "host"),
        "serviceName": _get_param(params, "serviceName"),
    }


def parse_trojan(raw: str) -> dict | None:
    parsed = urlparse(raw)
    if not parsed.username or not parsed.hostname or not parsed.port:
        return None

    params = parse_qs(parsed.query)
    name = unquote(parsed.fragment) or f"{parsed.hostname}:{parsed.port}"
    return {
        "type": "trojan",
        "name": name,
        "address": parsed.hostname,
        "port": int(parsed.port),
        "password": parsed.username,
        "net": _get_param(params, "type", "tcp"),
        "host": _get_param(params, "host"),
        "path": _get_param(params, "path"),
        "security": _get_param(params, "security", "tls"),
        "sni": _get_param(params, "sni") or _get_param(params, "host"),
        "serviceName": _get_param(params, "serviceName"),
    }


def parse_ss(raw: str) -> dict | None:
    trimmed = raw[len("ss://") :]
    name = ""
    if "#" in trimmed:
        trimmed, frag = trimmed.split("#", 1)
        name = unquote(frag)

    if "@" in trimmed:
        userinfo, hostinfo = trimmed.split("@", 1)
        if ":" not in userinfo:
            try:
                userinfo = _b64_decode(userinfo).decode("utf-8", errors="ignore")
            except Exception:
                return None
        if ":" not in userinfo:
            return None
        method, password = userinfo.split(":", 1)
        host, port = hostinfo.split(":", 1)
    else:
        try:
            decoded = _b64_decode(trimmed).decode("utf-8", errors="ignore")
        except Exception:
            return None
        if "@" not in decoded:
            return None
        userinfo, hostinfo = decoded.split("@", 1)
        if ":" not in userinfo:
            return None
        method, password = userinfo.split(":", 1)
        host, port = hostinfo.split(":", 1)

    if not name:
        name = f"{host}:{port}"

    return {
        "type": "ss",
        "name": name,
        "address": host,
        "port": int(port),
        "method": method,
        "password": password,
    }


def _get_param(params: dict, key: str, default: str | None = None) -> str | None:
    values = params.get(key)
    if not values:
        return default
    return values[0]


def rename_config(raw: str, new_name: str) -> str:
    if raw.startswith("vmess://"):
        payload = raw[len("vmess://") :]
        try:
            decoded = _b64_decode(payload).decode("utf-8", errors="ignore")
            obj = json.loads(decoded)
            obj["ps"] = new_name
            encoded = base64.urlsafe_b64encode(
                json.dumps(obj, ensure_ascii=True).encode("utf-8")
            ).decode("utf-8")
            return f"vmess://{encoded}"
        except Exception:
            return raw

    try:
        parsed = urlparse(raw)
        return parsed._replace(fragment=quote(new_name, safe="")).geturl()
    except Exception:
        return raw
