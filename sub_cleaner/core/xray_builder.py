from urllib.parse import parse_qs, urlparse


def parse_outbound(raw: str) -> dict | None:
    parsed = urlparse(raw)
    scheme = parsed.scheme
    if scheme not in ("vless", "trojan"):
        return None

    if not parsed.username or not parsed.hostname or not parsed.port:
        return None

    params = parse_qs(parsed.query)

    def _param(key: str, default: str | None = None) -> str | None:
        value = params.get(key)
        if not value:
            return default
        return value[0]

    network = _param("type") or _param("net") or "tcp"
    security = _param("security")
    path = _param("path")
    sni = _param("sni")
    fingerprint = _param("fp")
    host_header = _param("host")
    service_name = _param("serviceName")
    if network == "grpc" and not service_name:
        service_name = path

    stream_settings = {"network": network}
    if security:
        stream_settings["security"] = security
        if security in ("tls", "reality"):
            settings = {"serverName": sni or ""}
            if fingerprint:
                settings["fingerprint"] = fingerprint
            if security == "tls":
                stream_settings["tlsSettings"] = settings
            else:
                pbk = _param("pbk")
                sid = _param("sid")
                if pbk:
                    settings["publicKey"] = pbk
                if sid:
                    settings["shortId"] = sid
                stream_settings["realitySettings"] = settings

    if network == "ws":
        headers = {}
        if host_header:
            headers["Host"] = host_header
        stream_settings["wsSettings"] = {
            "path": path or "/",
            "headers": headers,
        }
    elif network == "grpc":
        stream_settings["grpcSettings"] = {"serviceName": service_name or ""}

    if scheme == "vless":
        user = {
            "id": parsed.username,
            "encryption": _param("encryption", "none"),
        }
        flow = _param("flow")
        if flow:
            user["flow"] = flow
        outbound = {
            "protocol": "vless",
            "settings": {
                "vnext": [
                    {
                        "address": parsed.hostname,
                        "port": int(parsed.port),
                        "users": [user],
                    }
                ]
            },
        }
    else:
        outbound = {
            "protocol": "trojan",
            "settings": {
                "servers": [
                    {
                        "address": parsed.hostname,
                        "port": int(parsed.port),
                        "password": parsed.username,
                    }
                ]
            },
        }

    outbound["streamSettings"] = stream_settings
    return outbound


def build_outbound(config: dict) -> dict | None:
    protocol = config["type"]
    if protocol == "vmess":
        user = {
            "id": config["id"],
            "alterId": config["aid"],
            "security": "auto",
        }
        outbound = {
            "protocol": "vmess",
            "settings": {
                "vnext": [
                    {
                        "address": config["address"],
                        "port": config["port"],
                        "users": [user],
                    }
                ]
            },
        }
        stream = build_stream_settings(config)
        if stream:
            outbound["streamSettings"] = stream
        return outbound

    if protocol == "vless":
        if config.get("raw"):
            parsed = parse_outbound(config["raw"])
            if parsed:
                return parsed
        user = {
            "id": config["id"],
            "encryption": config.get("encryption", "none"),
        }
        if config.get("flow"):
            user["flow"] = config["flow"]
        outbound = {
            "protocol": "vless",
            "settings": {
                "vnext": [
                    {
                        "address": config["address"],
                        "port": config["port"],
                        "users": [user],
                    }
                ]
            },
        }
        stream = build_stream_settings(config)
        if stream:
            outbound["streamSettings"] = stream
        return outbound

    if protocol == "trojan":
        if config.get("raw"):
            parsed = parse_outbound(config["raw"])
            if parsed:
                return parsed
        outbound = {
            "protocol": "trojan",
            "settings": {
                "servers": [
                    {
                        "address": config["address"],
                        "port": config["port"],
                        "password": config["password"],
                    }
                ]
            },
        }
        stream = build_stream_settings(config)
        if stream:
            outbound["streamSettings"] = stream
        return outbound

    if protocol == "ss":
        return {
            "protocol": "shadowsocks",
            "settings": {
                "servers": [
                    {
                        "address": config["address"],
                        "port": config["port"],
                        "method": config["method"],
                        "password": config["password"],
                    }
                ]
            },
        }

    return None


def build_stream_settings(config: dict) -> dict | None:
    network = config.get("net") or "tcp"
    security = config.get("security") or config.get("tls")
    stream = {"network": network}

    if security:
        stream["security"] = security
        if security == "tls":
            stream["tlsSettings"] = {"serverName": config.get("sni") or ""}
        elif security == "reality":
            stream["realitySettings"] = {"serverName": config.get("sni") or ""}

    if network == "ws":
        headers = {}
        host = config.get("host")
        if host:
            headers["Host"] = host
        stream["wsSettings"] = {
            "path": config.get("path") or "/",
            "headers": headers,
        }
    elif network == "grpc":
        stream["grpcSettings"] = {"serviceName": config.get("serviceName") or ""}

    return stream


def build_xray_config(outbound: dict, local_port: int) -> dict:
    return {
        "log": {"loglevel": "warning"},
        "inbounds": [
            {
                "port": local_port,
                "listen": "127.0.0.1",
                "protocol": "socks",
                "settings": {"udp": True},
            }
        ],
        "outbounds": [outbound],
        "routing": {"domainStrategy": "AsIs"},
    }
