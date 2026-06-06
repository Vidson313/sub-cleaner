import base64
import ctypes
import hashlib
import json
import os
import sys
import queue
import socket
import subprocess
import tempfile
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from urllib.parse import parse_qs, quote, unquote, urlparse

import customtkinter as ctk
import requests
import socks
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

try:
    import qrcode
    from PIL import Image, ImageTk
except Exception:  # Pillow or qrcode may be missing; handled at runtime
    qrcode = None
    Image = None
    ImageTk = None

APP_VERSION = "1.0"


def _resource_path(relative: str) -> str:
    """Return absolute path to a resource, working both in dev and PyInstaller."""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative)
    return os.path.join(os.path.dirname(__file__), relative)


XRAY_PATH = _resource_path("xray.exe")
PING_URL = "http://www.google.com/generate_204"
SPEED_URL = "http://speed.cloudflare.com/__down?bytes=5000000"
IP_INFO_URL = "http://ip-api.com/json/?fields=status,country,countryCode,isp,message"

COLOR_PRIMARY = "#3B82F6"
COLOR_PRIMARY_HOVER = "#2563EB"
COLOR_DANGER = "#EF4444"
COLOR_DANGER_HOVER = "#DC2626"
COLOR_GHOST_BORDER = "#2A3344"
COLOR_GHOST_TEXT = "#E5E7EB"
COLOR_PANEL_BG = "#111827"
COLOR_PANEL_BORDER = "#1F2937"
COLOR_STATUS_SUCCESS = "#16A34A"
COLOR_STATUS_WARNING = "#F59E0B"
COLOR_STATUS_ERROR = "#DC2626"
COLOR_STATUS_MUTED = "#9CA3AF"
COLOR_INPUT_VALID = "#22C55E"
COLOR_INPUT_INVALID = "#EF4444"

CURRENT_LANG = "EN"


def _bi(en: str, fa: str) -> str:
    return fa if CURRENT_LANG == "FA" else en


def _ui_font_family() -> str:
    return "Peyda" if CURRENT_LANG == "FA" else "Segoe UI"


INPUT_MODE_URL = "url"
INPUT_MODE_PASTE = "paste"
OUTPUT_MODE_PLAIN = "plain"
OUTPUT_MODE_B64 = "b64"

INPUT_MODE_LABELS = {
    INPUT_MODE_URL: ("Subscription URL", "لینک اشتراک"),
    INPUT_MODE_PASTE: ("Paste Configs", "پیست کانفیگ‌ها"),
}
OUTPUT_MODE_LABELS = {
    OUTPUT_MODE_PLAIN: ("Plain List", "لیست ساده"),
    OUTPUT_MODE_B64: ("Base64 Sub", "ساب Base64"),
}


def _settings_path() -> str:
    base_dir = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base_dir, "SubCleaner", "settings.json")


def _b64_decode(data: str) -> bytes:
    data = data.strip()
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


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


def decode_subscription(text: str) -> str:
    raw = (text or "").strip()
    if not raw:
        raise ValueError(
            _bi("Subscription content is empty.", "محتوای اشتراک خالی است.")
        )

    try:
        decoded = _b64_decode(raw).decode("utf-8", errors="ignore").strip()
        if decoded:
            return decoded
    except Exception:
        pass

    return raw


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


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.title(_bi("SubCleaner - V2Ray Subscription Refiner", "ساب‌کلینر - پالایش اشتراک V2Ray"))
        self.geometry("1020x760")
        self.minsize(980, 720)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.stop_event = threading.Event()
        self.ui_queue = queue.Queue()
        self.worker_thread = None
        self.healthy_configs: list[str] = []
        self.active_processes: dict[int, dict] = {}
        self.active_lock = threading.Lock()
        self.output_is_placeholder = True
        self.sort_state: dict[str, bool] = {}
        self._save_settings_job = None
        self.row_config_map: dict[str, str] = {}
        self.row_map_lock = threading.Lock()
        self.is_running = False
        self.status_mode = "message"
        self.last_phase = None
        self.last_total = 0
        self.count_lock = threading.Lock()
        self.total_count = 0
        self.phase1_tested = 0
        self.phase1_alive = 0
        self.phase2_tested = 0
        self.phase2_healthy = 0
        self.about_overlay = None
        self.about_visible = False

        settings = self._load_settings()
        self.ping_timeout = int(settings.get("ping_timeout", 5))
        self.download_timeout = int(settings.get("download_timeout", 10))
        self.phase1_threads = int(settings.get("phase1_threads", 10))
        self.test_url = settings.get("test_url", PING_URL)
        self.fallback_url = settings.get("fallback_url", "")
        self.connectivity_retries = int(settings.get("connectivity_retries", 2))
        self.retry_delay_ms = int(settings.get("retry_delay_ms", 500))
        self.speed_warmup_kb = int(settings.get("speed_warmup_kb", 256))

        self.input_mode_key = INPUT_MODE_URL
        self.output_mode_key = OUTPUT_MODE_PLAIN
        self.input_mode = ctk.StringVar(
            value=_bi(*INPUT_MODE_LABELS[self.input_mode_key])
        )
        self.output_mode = ctk.StringVar(
            value=_bi(*OUTPUT_MODE_LABELS[self.output_mode_key])
        )
        self.advanced_var = ctk.BooleanVar(value=bool(settings.get("advanced_mode", False)))
        self.min_speed_var = ctk.DoubleVar(value=float(settings.get("min_speed", 2.0)))
        self.phase2_threads_var = ctk.IntVar(value=int(settings.get("phase2_threads", 1)))
        self.fail_policy_var = ctk.StringVar(value=settings.get("fail_policy", "Balanced"))
        self.keep_unstable_var = ctk.BooleanVar(value=bool(settings.get("keep_unstable", False)))
        self.paste_placeholder = _bi(
            "Paste vmess://, vless://, trojan://, ss:// (one per line)",
            "پیست vmess://, vless://, trojan://, ss:// (هر خط یکی)",
        )
        self.paste_is_placeholder = False
        self.url_valid_state = "neutral"
        self.lang_var = ctk.StringVar(value=CURRENT_LANG)
        self.font_title = ctk.CTkFont(size=14, weight="bold")
        self.font_label = ctk.CTkFont(size=12, weight="normal")
        self.font_data = ctk.CTkFont(size=12, weight="bold")
        self.font_caption = ctk.CTkFont(size=11, weight="normal")
        self.font_body = self.font_label

        self._load_persian_fonts()
        self._build_ui()
        self._apply_language_ui()
        self.bind("<Configure>", self._on_root_resize)
        self._set_paste_placeholder()
        self._update_min_speed_label()
        self._update_phase2_label()
        self._apply_advanced_mode(initial=True)
        self._apply_input_mode(initial=True)
        self.on_output_mode_change()
        self.set_status(_bi("Ready", "آماده"))
        self._show_output_placeholder()
        self.after(100, self.process_ui_queue)

    def _build_ui(self):
        top_frame = ctk.CTkFrame(
            self,
            fg_color=COLOR_PANEL_BG,
            border_width=1,
            border_color=COLOR_PANEL_BORDER,
        )
        top_frame.grid(row=0, column=0, sticky="we", padx=16, pady=(12, 6))

        self.input_mode_toggle = ctk.CTkSegmentedButton(
            top_frame,
            values=[
                _bi(*INPUT_MODE_LABELS[INPUT_MODE_URL]),
                _bi(*INPUT_MODE_LABELS[INPUT_MODE_PASTE]),
            ],
            variable=self.input_mode,
            command=self.on_input_mode_change,
        )
        self.input_mode_toggle.grid(row=0, column=0, columnspan=1, sticky="w", padx=8, pady=6)
        self.lang_menu = ctk.CTkOptionMenu(
            top_frame,
            values=["EN", "FA"],
            variable=self.lang_var,
            command=self.on_language_change,
            width=70,
        )
        self.lang_menu.grid(row=0, column=1, padx=6, pady=6, sticky="w")

        self.url_label = ctk.CTkLabel(
            top_frame,
            text=_bi("Subscription URL", "لینک اشتراک"),
            width=130,
            font=self.font_label,
        )
        self.url_label.grid(row=1, column=0, sticky="w", padx=8, pady=6)
        self.url_entry = ctk.CTkEntry(
            top_frame, width=600, border_color=COLOR_PANEL_BORDER
        )
        self.url_entry.grid(row=1, column=1, columnspan=4, sticky="we", padx=8, pady=6)
        self.url_paste_button = ctk.CTkButton(
            top_frame,
            text=_bi("Paste", "پیست"),
            command=self.paste_url_from_clipboard,
            fg_color="transparent",
            hover_color=COLOR_PANEL_BORDER,
            border_width=1,
            border_color=COLOR_GHOST_BORDER,
            text_color=COLOR_GHOST_TEXT,
            width=80,
        )
        self.url_paste_button.grid(row=1, column=5, padx=6, pady=6)
        self.url_valid_label = ctk.CTkLabel(
            top_frame,
            text="",
            text_color=COLOR_STATUS_MUTED,
            width=90,
            anchor="w",
            font=self.font_caption,
        )
        self.url_valid_label.grid(row=1, column=6, padx=6, pady=6, sticky="w")
        self.url_entry.bind("<KeyRelease>", self._update_start_state)
        self.url_entry.bind("<FocusOut>", self._update_start_state)

        self.start_button = ctk.CTkButton(
            top_frame, text=_bi("Start Test", "شروع تست"), command=self.start_tests
        )
        self.start_button.configure(
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
        )
        self.start_button.grid(row=0, column=2, padx=6, pady=6)
        self.stop_button = ctk.CTkButton(
            top_frame, text=_bi("Stop", "توقف"), command=self.stop_tests, state="disabled"
        )
        self.stop_button.configure(
            fg_color="transparent",
            hover_color=COLOR_PANEL_BORDER,
            border_width=1,
            border_color=COLOR_GHOST_BORDER,
            text_color=COLOR_GHOST_TEXT,
        )
        self.stop_button.grid(row=0, column=3, padx=6, pady=6)
        self.reset_button = ctk.CTkButton(
            top_frame,
            text=_bi("Reset", "ریست"),
            command=self.reset_app,
            fg_color=COLOR_DANGER,
            hover_color=COLOR_DANGER_HOVER,
            state="normal",
        )
        self.reset_button.grid(row=0, column=4, padx=6, pady=6)
        self.settings_button = ctk.CTkButton(
            top_frame, text=_bi("Settings", "تنظیمات"), command=self.open_settings
        )
        self.settings_button.configure(
            fg_color="transparent",
            hover_color=COLOR_PANEL_BORDER,
            border_width=1,
            border_color=COLOR_GHOST_BORDER,
            text_color=COLOR_GHOST_TEXT,
        )
        self.settings_button.grid(row=0, column=5, padx=6, pady=6)
        self.advanced_container = ctk.CTkFrame(top_frame, fg_color="transparent")
        self.advanced_container.grid(row=0, column=6, padx=6, pady=6, sticky="w")
        self.advanced_switch = ctk.CTkSwitch(
            self.advanced_container,
            text=_bi("Advanced", "پیشرفته"),
            variable=self.advanced_var,
            command=self.toggle_advanced,
        )
        self.advanced_switch.grid(row=0, column=0, sticky="w")
        self.advanced_hint = ctk.CTkLabel(
            self.advanced_container,
            text=_bi("Tune speed & retries", "تنظیم سرعت و تلاش‌مجدد"),
            text_color=COLOR_STATUS_MUTED,
            font=self.font_caption,
        )
        self.advanced_hint.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.about_button = ctk.CTkButton(
            top_frame,
            text=_bi("About", "درباره"),
            command=self.open_about,
            width=90,
            fg_color="transparent",
            hover_color=COLOR_PANEL_BORDER,
            border_width=1,
            border_color=COLOR_GHOST_BORDER,
            text_color=COLOR_GHOST_TEXT,
        )
        self.about_button.grid(row=0, column=7, padx=6, pady=6)

        top_frame.columnconfigure(1, weight=0)
        for col in range(2, 5):
            top_frame.columnconfigure(col, weight=1)
        top_frame.columnconfigure(5, weight=0)
        top_frame.columnconfigure(6, weight=0)
        top_frame.columnconfigure(7, weight=0)
        top_frame.grid_rowconfigure(2, minsize=6)
        top_bar_accent = ctk.CTkFrame(top_frame, fg_color="#1E2230", corner_radius=0, height=6)
        top_bar_accent.grid(row=2, column=0, columnspan=8, sticky="we", padx=0, pady=(0, 0))

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 12))
        self.scroll_frame.grid_columnconfigure(0, weight=1)
        self.scroll_frame.grid_rowconfigure(2, weight=1)
        self.scroll_frame.grid_rowconfigure(4, weight=1)

        self.paste_frame = ctk.CTkFrame(
            self.scroll_frame,
            fg_color=COLOR_PANEL_BG,
            border_width=1,
            border_color=COLOR_PANEL_BORDER,
        )
        self.paste_label = ctk.CTkLabel(
            self.paste_frame,
            text=_bi("Paste Configs (one per line)", "پیست کانفیگ‌ها (هر خط یکی)"),
            font=self.font_label,
        )
        self.paste_label.pack(anchor="w", padx=8, pady=(6, 2))
        self.paste_text = ctk.CTkTextbox(self.paste_frame, height=130)
        self.paste_text.pack(fill="x", padx=8, pady=(0, 6))
        self.paste_text.bind("<FocusIn>", self._on_paste_focus_in)
        self.paste_text.bind("<FocusOut>", self._on_paste_focus_out)
        self.paste_text.bind("<Key>", self._on_paste_key)
        paste_buttons = ctk.CTkFrame(self.paste_frame)
        paste_buttons.pack(fill="x", padx=8, pady=(0, 6))
        self.paste_clipboard_button = ctk.CTkButton(
            paste_buttons,
            text=_bi("Paste from Clipboard", "پیست از کلیپ‌بورد"),
            command=self.paste_from_clipboard,
            width=170,
        )
        self.paste_clipboard_button.pack(side="left", padx=4)
        self.load_paste_button = ctk.CTkButton(
            paste_buttons, text=_bi("Load from File", "بارگذاری فایل"), command=self.load_paste_file, width=140
        )
        self.load_paste_button.pack(side="left", padx=4)
        self.clear_paste_button = ctk.CTkButton(
            paste_buttons, text=_bi("Clear", "پاک‌کردن"), command=self.clear_paste_text, width=90
        )
        self.clear_paste_button.pack(side="left", padx=4)

        self.paste_frame.grid(row=0, column=0, sticky="ew", padx=8, pady=(0, 10))

        self.advanced_frame = ctk.CTkFrame(
            self.scroll_frame,
            fg_color=COLOR_PANEL_BG,
            border_width=1,
            border_color=COLOR_PANEL_BORDER,
        )
        self.advanced_frame.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 10))

        self.min_speed_label = ctk.CTkLabel(
            self.advanced_frame,
            text=_bi("Minimum Speed: 2.00 MB/s", "حداقل سرعت: 2.00 MB/s"),
            font=self.font_label,
        )
        self.min_speed_label.grid(row=0, column=0, sticky="w", padx=8, pady=4)
        self.min_speed_slider = ctk.CTkSlider(
            self.advanced_frame,
            from_=0.05,
            to=20.0,
            number_of_steps=199,
            variable=self.min_speed_var,
            command=self._update_min_speed_label,
        )
        self.min_speed_slider.grid(row=0, column=1, sticky="we", padx=8, pady=4)
        self.min_speed_entry = ctk.CTkEntry(self.advanced_frame, width=80)
        self.min_speed_entry.grid(row=0, column=2, sticky="e", padx=8, pady=4)
        self.min_speed_entry.bind("<Return>", self._on_min_speed_entry_commit)
        self.min_speed_entry.bind("<FocusOut>", self._on_min_speed_entry_commit)

        self.phase2_label = ctk.CTkLabel(
            self.advanced_frame,
            text=_bi("Speed Test Concurrency: 1", "همزمانی تست سرعت: 1"),
            font=self.font_label,
        )
        self.phase2_label.grid(row=1, column=0, sticky="w", padx=8, pady=4)
        self.phase2_slider = ctk.CTkSlider(
            self.advanced_frame,
            from_=1,
            to=5,
            number_of_steps=4,
            variable=self.phase2_threads_var,
            command=self._update_phase2_label,
        )
        self.phase2_slider.grid(row=1, column=1, sticky="we", padx=8, pady=4)
        self.phase2_entry = ctk.CTkEntry(self.advanced_frame, width=80)
        self.phase2_entry.grid(row=1, column=2, sticky="e", padx=8, pady=4)
        self.phase2_entry.bind("<Return>", self._on_phase2_entry_commit)
        self.phase2_entry.bind("<FocusOut>", self._on_phase2_entry_commit)

        self.advanced_frame.columnconfigure(1, weight=1)

        table_frame = ctk.CTkFrame(
            self.scroll_frame,
            fg_color=COLOR_PANEL_BG,
            border_width=1,
            border_color=COLOR_PANEL_BORDER,
        )
        table_frame.grid(row=2, column=0, sticky="nsew", padx=8, pady=10)
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)

        tree_container = ctk.CTkFrame(table_frame, fg_color="transparent")
        tree_container.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        tree_container.columnconfigure(0, weight=1)
        tree_container.rowconfigure(0, weight=1)

        self.tree_style = ttk.Style()
        self.tree_style.configure("Treeview", font=("Segoe UI", 10), rowheight=24)
        self.tree_style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        columns = ("quality", "name", "ping", "speed", "location", "isp", "status")
        self.tree = ttk.Treeview(tree_container, columns=columns, show="headings", height=12)
        self.tree.heading("quality", text=_bi("Quality", "کیفیت"), command=lambda: self.sort_tree("quality"))
        self.tree.heading("name", text=_bi("Config Name", "نام کانفیگ"), command=lambda: self.sort_tree("name"))
        self.tree.heading(
            "ping", text=_bi("Ping (ms)", "پینگ (ms)"), command=lambda: self.sort_tree("ping")
        )
        self.tree.heading(
            "speed",
            text=_bi("Speed (MB/s)", "سرعت (MB/s)"),
            command=lambda: self.sort_tree("speed"),
        )
        self.tree.heading("location", text=_bi("Location", "موقعیت"), command=lambda: self.sort_tree("location"))
        self.tree.heading("isp", text=_bi("ISP", "ISP"), command=lambda: self.sort_tree("isp"))
        self.tree.heading("status", text=_bi("Status", "وضعیت"), command=lambda: self.sort_tree("status"))
        self.tree.column("quality", width=80, anchor="center")
        self.tree.column("name", width=360)
        self.tree.column("ping", width=90, anchor="center")
        self.tree.column("speed", width=110, anchor="center")
        self.tree.column("location", width=130, anchor="center")
        self.tree.column("isp", width=180, anchor="center")
        self.tree.column("status", width=150, anchor="center")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<Button-3>", self._on_tree_right_click)

        self.tree.tag_configure("quality_a", background="#e8f5e9")
        self.tree.tag_configure("quality_b", background="#fff4e5")
        self.tree.tag_configure("quality_c", background="#fdecea")
        self.tree.tag_configure("status_alive", foreground=COLOR_STATUS_SUCCESS)
        self.tree.tag_configure("status_dead", foreground=COLOR_STATUS_ERROR)
        self.tree.tag_configure("status_testing", foreground=COLOR_STATUS_WARNING)
        self.tree.tag_configure("status_queued", foreground=COLOR_STATUS_MUTED)

        self.tree_scrollbar = ttk.Scrollbar(
            tree_container, orient="vertical", command=self.tree.yview
        )
        self.tree_scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=self.tree_scrollbar.set)

        self.tree_menu = tk.Menu(self, tearoff=0)
        self.tree_menu.add_command(
            label=_bi("Copy Config", "کپی کانفیگ"),
            command=self.copy_selected_config,
        )

        progress_frame = ctk.CTkFrame(
            self.scroll_frame,
            fg_color=COLOR_PANEL_BG,
            border_width=1,
            border_color=COLOR_PANEL_BORDER,
        )
        progress_frame.grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 10))
        self.status_label = ctk.CTkLabel(
            progress_frame, text=_bi("Ready", "آماده"), font=self.font_label
        )
        self.status_label.pack(anchor="w", padx=8, pady=(6, 2))
        self.progress = ctk.CTkProgressBar(progress_frame)
        self.progress.set(0)
        self.progress.configure(progress_color=COLOR_PRIMARY, fg_color=COLOR_PANEL_BORDER)
        self.progress.pack(fill="x", padx=8, pady=(0, 6))

        self.result_frame = ctk.CTkFrame(
            self.scroll_frame,
            fg_color=COLOR_PANEL_BG,
            border_width=1,
            border_color=COLOR_PANEL_BORDER,
        )
        self.result_frame.grid(row=4, column=0, sticky="nsew", padx=8, pady=(0, 8))

        output_header_frame = ctk.CTkFrame(self.result_frame, fg_color="transparent")
        output_header_frame.pack(fill="x", padx=8, pady=(6, 2))
        self.output_header_label = ctk.CTkLabel(
            output_header_frame,
            text=_bi("Healthy Configs Output", "خروجی کانفیگ‌های سالم"),
            fg_color=COLOR_PANEL_BORDER,
            corner_radius=6,
            font=self.font_title,
        )
        self.output_header_label.pack(side="left", padx=(0, 8))
        self.output_count_label = ctk.CTkLabel(
            output_header_frame,
            text=self._format_healthy_count(0),
            text_color=COLOR_STATUS_MUTED,
            font=self.font_data,
        )
        self.output_count_label.pack(side="left")

        self.output_toggle = ctk.CTkSegmentedButton(
            self.result_frame,
            values=[
                _bi(*OUTPUT_MODE_LABELS[OUTPUT_MODE_PLAIN]),
                _bi(*OUTPUT_MODE_LABELS[OUTPUT_MODE_B64]),
            ],
            variable=self.output_mode,
            command=self.on_output_mode_change,
        )
        self.output_toggle.set(_bi(*OUTPUT_MODE_LABELS[self.output_mode_key]))
        self.output_toggle.pack(anchor="w", padx=8, pady=(0, 2))

        self.output_help_label = ctk.CTkLabel(
            self.result_frame, text="", font=self.font_caption
        )
        self.output_help_label.pack(anchor="w", padx=8, pady=(0, 6))

        self.result_box = ctk.CTkTextbox(self.result_frame, height=150)
        self.result_box.pack(fill="both", expand=True, padx=8, pady=4)

        buttons_frame = ctk.CTkFrame(self.result_frame, fg_color="transparent")
        buttons_frame.pack(fill="x", padx=8, pady=4)
        self.copy_button = ctk.CTkButton(
            buttons_frame,
            text=_bi("Copy Healthy Sub", "کپی اشتراک سالم"),
            command=self.copy_result,
            state="disabled",
        )
        self.copy_button.configure(
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
        )
        self.copy_button.pack(side="left", padx=6)
        self.save_button = ctk.CTkButton(
            buttons_frame, text=_bi("Save to File", "ذخیره به فایل"), command=self.save_result, state="disabled"
        )
        self.save_button.configure(
            fg_color="transparent",
            hover_color=COLOR_PANEL_BORDER,
            border_width=1,
            border_color=COLOR_GHOST_BORDER,
            text_color=COLOR_GHOST_TEXT,
        )
        self.save_button.pack(side="left", padx=6)

    def _load_settings(self) -> dict:
        path = _settings_path()
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
                if isinstance(data, dict):
                    return data
        except (OSError, json.JSONDecodeError):
            return {}
        return {}

    def _save_settings(self):
        data = {
            "advanced_mode": bool(self.advanced_var.get()),
            "min_speed": float(self.min_speed_var.get()),
            "phase2_threads": int(self.phase2_threads_var.get()),
            "ping_timeout": int(self.ping_timeout),
            "download_timeout": int(self.download_timeout),
            "phase1_threads": int(self.phase1_threads),
            "test_url": self.test_url,
            "fallback_url": self.fallback_url,
            "connectivity_retries": int(self.connectivity_retries),
            "retry_delay_ms": int(self.retry_delay_ms),
            "speed_warmup_kb": int(self.speed_warmup_kb),
            "fail_policy": self.fail_policy_var.get(),
            "keep_unstable": bool(self.keep_unstable_var.get()),
        }
        path = _settings_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
        finally:
            self._save_settings_job = None

    def _schedule_settings_save(self):
        if self._save_settings_job:
            self.after_cancel(self._save_settings_job)
        self._save_settings_job = self.after(300, self._save_settings)

    def toggle_advanced(self):
        self._apply_advanced_mode()

    def _apply_advanced_mode(self, initial: bool = False):
        advanced = bool(self.advanced_var.get())
        if advanced:
            if not self.advanced_frame.winfo_manager():
                self.advanced_frame.grid()
            self.settings_button.grid()
            self.advanced_frame.configure(border_color=COLOR_PRIMARY)
        else:
            if self.advanced_frame.winfo_manager():
                self.advanced_frame.grid_remove()
            self.settings_button.grid_remove()
            self.advanced_frame.configure(border_color=COLOR_PANEL_BORDER)
        if not initial:
            self._schedule_settings_save()

    def on_input_mode_change(self, _value=None):
        self.input_mode_key = self._mode_key_from_label(
            self.input_mode.get(), INPUT_MODE_LABELS, INPUT_MODE_URL
        )
        self._apply_input_mode()

    def _apply_input_mode(self, initial: bool = False):
        mode = self.input_mode_key
        if mode == INPUT_MODE_PASTE:
            self.url_label.grid_remove()
            self.url_entry.grid_remove()
            self.url_paste_button.grid_remove()
            self.url_valid_label.grid_remove()
            if not self.paste_frame.winfo_manager():
                self.paste_frame.grid()
            self._set_paste_placeholder(only_if_empty=True)
        else:
            self.url_label.grid()
            self.url_entry.grid()
            self.url_paste_button.grid()
            self.url_valid_label.grid()
            if self.paste_frame.winfo_manager():
                self.paste_frame.grid_remove()
        if not initial:
            self.set_status(_bi("Ready", "آماده"))
        self._update_start_state()

    def _mode_key_from_label(self, label: str, mapping: dict, default_key: str):
        for key, (en_text, fa_text) in mapping.items():
            if label in (en_text, fa_text):
                return key
        return default_key

    def _load_persian_fonts(self):
        if getattr(self, "_persian_fonts_loaded", False):
            return
        font_dir = _resource_path("FONTS")
        if os.path.isdir(font_dir):
            for name in ("Peyda-Regular.ttf", "Peyda-Medium.ttf", "Peyda-Bold.ttf"):
                path = os.path.join(font_dir, name)
                if os.path.exists(path):
                    try:
                        ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, 0)
                    except Exception:
                        pass
        self._persian_fonts_loaded = True

    def _resolve_persian_families(self):
        try:
            families = set(tkfont.families(self))
        except Exception:
            families = set()
        regular = None
        medium = None
        bold = None
        for name in families:
            lowered = name.lower()
            if lowered in ("peyda", "peyda regular"):
                regular = name
            elif "peyda" in lowered and "medium" in lowered:
                medium = name
            elif "peyda" in lowered and "bold" in lowered:
                bold = name
        if not regular:
            for name in families:
                if name.lower().startswith("peyda"):
                    regular = name
                    break
        regular = regular or "Peyda"
        medium = medium or regular
        bold = bold or regular
        return regular, medium, bold

    def _set_fonts_for_language(self):
        if CURRENT_LANG == "FA":
            regular, medium, bold = self._resolve_persian_families()
            self.font_label.configure(family=medium, size=12, weight="normal")
            self.font_caption.configure(family=medium, size=11, weight="normal")
            self.font_data.configure(family=medium, size=12, weight="normal")
            self.font_title.configure(family=bold, size=14, weight="bold")
            self.tree_style.configure("Treeview", font=(medium, 10), rowheight=24)
            self.tree_style.configure("Treeview.Heading", font=(bold, 10, "bold"))
        else:
            family = "Segoe UI"
            self.font_label.configure(family=family, size=12, weight="normal")
            self.font_caption.configure(family=family, size=11, weight="normal")
            self.font_data.configure(family=family, size=12, weight="bold")
            self.font_title.configure(family=family, size=14, weight="bold")
            self.tree_style.configure("Treeview", font=(family, 10), rowheight=24)
            self.tree_style.configure("Treeview.Heading", font=(family, 10, "bold"))

    def _apply_fonts_to_widgets(self):
        for widget in (
            self.url_label,
            self.paste_label,
            self.min_speed_label,
            self.phase2_label,
            self.status_label,
        ):
            widget.configure(font=self.font_label)
        for widget in (
            self.url_valid_label,
            self.output_help_label,
            self.advanced_hint,
        ):
            widget.configure(font=self.font_caption)
        for widget in (
            self.start_button,
            self.stop_button,
            self.reset_button,
            self.settings_button,
            self.about_button,
            self.url_paste_button,
            self.paste_clipboard_button,
            self.load_paste_button,
            self.clear_paste_button,
            self.copy_button,
            self.save_button,
        ):
            widget.configure(font=self.font_label)
        for widget in (
            self.url_entry,
            self.min_speed_entry,
            self.phase2_entry,
            self.result_box,
            self.paste_text,
        ):
            widget.configure(font=self.font_label)
        self.advanced_switch.configure(font=self.font_label)
        self.input_mode_toggle.configure(font=self.font_label)
        self.output_toggle.configure(font=self.font_label)
        self.lang_menu.configure(font=self.font_label)
        self.output_header_label.configure(font=self.font_title)
        self.output_count_label.configure(font=self.font_data)

    def _translate_status_text(self, text: str) -> str:
        if not text:
            return text
        mapping = {
            "Queued": _bi("Queued", "در صف"),
            "در صف": _bi("Queued", "در صف"),
            "Testing": _bi("Testing", "در حال تست"),
            "در حال تست": _bi("Testing", "در حال تست"),
            "Alive": _bi("Alive", "زنده"),
            "زنده": _bi("Alive", "زنده"),
            "Healthy": _bi("Healthy", "سالم"),
            "سالم": _bi("Healthy", "سالم"),
            "Unsupported": _bi("Unsupported", "پشتیبانی‌نشده"),
            "پشتیبانی‌نشده": _bi("Unsupported", "پشتیبانی‌نشده"),
        }
        for en_prefix, fa_prefix in (("Dead", "مرده"), ("Unstable", "ناپایدار")):
            if text.startswith(en_prefix):
                return _bi(en_prefix + text[len(en_prefix) :], fa_prefix + text[len(en_prefix) :])
            if text.startswith(fa_prefix):
                return _bi(en_prefix + text[len(fa_prefix) :], fa_prefix + text[len(fa_prefix) :])
        return mapping.get(text, text)

    def on_language_change(self, _value=None):
        global CURRENT_LANG
        CURRENT_LANG = self.lang_var.get()
        self._apply_language_ui()

    def _apply_language_ui(self):
        self._set_fonts_for_language()
        self._apply_fonts_to_widgets()
        self.title(_bi("SubCleaner - V2Ray Subscription Refiner", "ساب‌کلینر - پالایش اشتراک V2Ray"))
        self.input_mode_toggle.configure(
            values=[
                _bi(*INPUT_MODE_LABELS[INPUT_MODE_URL]),
                _bi(*INPUT_MODE_LABELS[INPUT_MODE_PASTE]),
            ]
        )
        self.input_mode.set(_bi(*INPUT_MODE_LABELS[self.input_mode_key]))
        self.output_toggle.configure(
            values=[
                _bi(*OUTPUT_MODE_LABELS[OUTPUT_MODE_PLAIN]),
                _bi(*OUTPUT_MODE_LABELS[OUTPUT_MODE_B64]),
            ]
        )
        self.output_mode.set(_bi(*OUTPUT_MODE_LABELS[self.output_mode_key]))
        self.url_label.configure(text=_bi("Subscription URL", "لینک اشتراک"))
        self.url_paste_button.configure(text=_bi("Paste", "پیست"))
        self.start_button.configure(
            text=_bi("Testing...", "در حال تست...") if self.is_running else _bi("Start Test", "شروع تست")
        )
        self.stop_button.configure(text=_bi("Stop", "توقف"))
        self.reset_button.configure(text=_bi("Reset", "ریست"))
        self.settings_button.configure(text=_bi("Settings", "تنظیمات"))
        self.about_button.configure(text=_bi("About", "درباره"))
        self.advanced_switch.configure(text=_bi("Advanced", "پیشرفته"))
        self.advanced_hint.configure(text=_bi("Tune speed & retries", "تنظیم سرعت و تلاش‌مجدد"))
        self.paste_label.configure(
            text=_bi("Paste Configs (one per line)", "پیست کانفیگ‌ها (هر خط یکی)")
        )
        self.paste_clipboard_button.configure(text=_bi("Paste from Clipboard", "پیست از کلیپ‌بورد"))
        self.load_paste_button.configure(text=_bi("Load from File", "بارگذاری فایل"))
        self.clear_paste_button.configure(text=_bi("Clear", "پاک‌کردن"))
        self.output_help_label.configure(text="")
        self.output_count_label.configure(text=self._format_healthy_count(len(self.healthy_configs)))
        self.output_header_label.configure(
            text=_bi("Healthy Configs Output", "خروجی کانفیگ‌های سالم")
        )
        self.output_toggle.set(_bi(*OUTPUT_MODE_LABELS[self.output_mode_key]))
        self.on_output_mode_change()
        self.copy_button.configure(text=_bi("Copy Healthy Sub", "کپی اشتراک سالم"))
        self.save_button.configure(text=_bi("Save to File", "ذخیره به فایل"))
        self.tree.heading("quality", text=_bi("Quality", "کیفیت"))
        self.tree.heading("name", text=_bi("Config Name", "نام کانفیگ"))
        self.tree.heading("ping", text=_bi("Ping (ms)", "پینگ (ms)"))
        self.tree.heading("speed", text=_bi("Speed (MB/s)", "سرعت (MB/s)"))
        self.tree.heading("location", text=_bi("Location", "موقعیت"))
        self.tree.heading("isp", text=_bi("ISP", "ISP"))
        self.tree.heading("status", text=_bi("Status", "وضعیت"))
        self._set_url_validation_state(self.url_valid_state)
        self._update_min_speed_label()
        self._update_phase2_label()
        for item_id in self.tree.get_children(""):
            values = list(self.tree.item(item_id, "values"))
            if len(values) >= 7:
                values[6] = self._translate_status_text(values[6])
                self.tree.item(item_id, values=values)
                self._apply_row_tags(item_id, values[0], values[6])
        self.paste_placeholder = _bi(
            "Paste vmess://, vless://, trojan://, ss:// (one per line)",
            "پیست vmess://, vless://, trojan://, ss:// (هر خط یکی)",
        )
        if self.paste_is_placeholder:
            self._set_paste_placeholder()
        if not self.is_running and self.status_mode == "message":
            self.set_status(_bi("Ready", "آماده"))
        self._update_start_state()
        self._apply_about_language()
        self._apply_direction(CURRENT_LANG == "FA")

    def _apply_direction(self, rtl: bool):
        align = "e" if rtl else "w"
        justify = "right" if rtl else "left"
        pack_anchor = "e" if rtl else "w"

        # Grid stickiness for key labels
        for widget in (
            self.url_label,
            self.url_valid_label,
            self.min_speed_label,
            self.phase2_label,
            self.advanced_hint,
        ):
            try:
                widget.grid_configure(sticky=align)
            except Exception:
                pass

        # Pack anchors
        for widget in (
            self.paste_label,
            self.status_label,
            self.output_toggle,
            self.output_help_label,
        ):
            try:
                widget.pack_configure(anchor=pack_anchor)
            except Exception:
                pass

        # Label alignment
        for lbl in (
            self.url_label,
            self.url_valid_label,
            self.paste_label,
            self.min_speed_label,
            self.phase2_label,
            self.status_label,
            self.output_header_label,
            self.output_count_label,
            self.output_help_label,
            self.advanced_hint,
        ):
            try:
                lbl.configure(anchor=align, justify=justify)
            except Exception:
                pass

        # Entries justification
        for entry in (
            self.url_entry,
            self.min_speed_entry,
            self.phase2_entry,
        ):
            try:
                entry.configure(justify=justify)
            except Exception:
                pass

        # Text boxes direction
        self._apply_text_direction(rtl)

        # Tree headings/columns direction
        self._apply_tree_direction(rtl)

    def _apply_text_direction(self, rtl: bool):
        justify = "right" if rtl else "left"
        for tb in (self.paste_text, self.result_box):
            try:
                tb.tag_configure("dir", justify=justify)
                tb.tag_add("dir", "1.0", "end")
            except Exception:
                pass

    def _apply_tree_direction(self, rtl: bool):
        if rtl:
            heading_anchor = {
                "quality": "center",
                "name": "e",
                "ping": "e",
                "speed": "e",
                "location": "e",
                "isp": "e",
                "status": "e",
            }
            column_anchor = {
                "quality": "center",
                "name": "e",
                "ping": "e",
                "speed": "e",
                "location": "e",
                "isp": "e",
                "status": "e",
            }
        else:
            heading_anchor = {
                "quality": "center",
                "name": "w",
                "ping": "center",
                "speed": "center",
                "location": "center",
                "isp": "center",
                "status": "center",
            }
            column_anchor = {
                "quality": "center",
                "name": "w",
                "ping": "center",
                "speed": "center",
                "location": "center",
                "isp": "center",
                "status": "center",
            }

        for col, anc in heading_anchor.items():
            try:
                self.tree.heading(col, anchor=anc)
            except Exception:
                pass
        for col, anc in column_anchor.items():
            try:
                self.tree.column(col, anchor=anc)
            except Exception:
                pass

    def load_paste_file(self):
        file_path = filedialog.askopenfilename(
            title=_bi("Load Configs", "بارگذاری کانفیگ‌ها"),
            filetypes=[(_bi("Text Files", "فایل‌های متنی"), "*.txt"), (_bi("All Files", "همه فایل‌ها"), "*.*")],
        )
        if not file_path:
            return
        try:
            with open(file_path, "r", encoding="utf-8") as handle:
                content = handle.read()
        except OSError as exc:
            messagebox.showerror(
                _bi("Error", "خطا"),
                _bi(f"Failed to read file: {exc}", f"خواندن فایل ناموفق بود: {exc}"),
            )
            return
        self._replace_paste_text(content)

    def clear_paste_text(self):
        self.paste_text.delete("1.0", "end")
        self._set_paste_placeholder()
        self._update_start_state()

    def paste_from_clipboard(self):
        try:
            content = self.clipboard_get()
        except Exception:
            messagebox.showerror(_bi("Error", "خطا"), _bi("Clipboard is empty.", "کلیپ‌بورد خالی است."))
            return
        if not content.strip():
            messagebox.showerror(_bi("Error", "خطا"), _bi("Clipboard is empty.", "کلیپ‌بورد خالی است."))
            return
        if self.paste_is_placeholder:
            self._replace_paste_text(content)
            return
        existing = self.paste_text.get("1.0", "end").strip()
        if existing:
            content = f"{existing}\n{content.strip()}"
        self._replace_paste_text(content)

    def _replace_paste_text(self, content: str):
        self.paste_text.delete("1.0", "end")
        self.paste_text.insert("end", content)
        self.paste_is_placeholder = False
        self._update_start_state()

    def _set_paste_placeholder(self, only_if_empty: bool = False):
        if only_if_empty:
            current = self.paste_text.get("1.0", "end").strip()
            if current:
                return
        self.paste_text.delete("1.0", "end")
        self.paste_text.insert("end", self.paste_placeholder)
        self.paste_is_placeholder = True

    def _clear_paste_placeholder(self):
        if self.paste_is_placeholder:
            self.paste_text.delete("1.0", "end")
            self.paste_is_placeholder = False

    def _on_paste_focus_in(self, _event=None):
        self._clear_paste_placeholder()

    def _on_paste_focus_out(self, _event=None):
        if not self.paste_text.get("1.0", "end").strip():
            self._set_paste_placeholder()
        self._update_start_state()

    def _on_paste_key(self, _event=None):
        self._clear_paste_placeholder()
        self._update_start_state()

    def _on_min_speed_entry_commit(self, _event=None):
        raw = self.min_speed_entry.get().strip()
        try:
            value = float(raw)
        except ValueError:
            self._update_min_speed_label()
            return
        value = max(0.05, min(20.0, value))
        self.min_speed_var.set(value)
        self._update_min_speed_label()

    def _on_phase2_entry_commit(self, _event=None):
        raw = self.phase2_entry.get().strip()
        try:
            value = int(float(raw))
        except ValueError:
            self._update_phase2_label()
            return
        value = max(1, min(5, value))
        self.phase2_threads_var.set(value)
        self._update_phase2_label()

    def _get_paste_input(self) -> str:
        if self.paste_is_placeholder:
            return ""
        return self.paste_text.get("1.0", "end").strip()

    def on_output_mode_change(self, _value=None):
        self.output_mode_key = self._mode_key_from_label(
            self.output_mode.get(), OUTPUT_MODE_LABELS, OUTPUT_MODE_PLAIN
        )
        if self.output_mode_key == OUTPUT_MODE_PLAIN:
            help_text = _bi(
                "Plain List: Copy/paste into your client",
                "لیست ساده: در کلاینت خود کپی/پیست کنید",
            )
        else:
            help_text = _bi(
                "Base64: Use as a subscription payload",
                "Base64: به‌عنوان محتوای اشتراک استفاده شود",
            )
        self.output_help_label.configure(text=help_text)
        self.refresh_output()

    def _show_output_placeholder(self):
        if hasattr(self, "output_count_label"):
            self.output_count_label.configure(text=self._format_healthy_count(0))
        self._set_output_content(
            _bi(
                "Healthy configs will appear here after testing.",
                "کانفیگ‌های سالم بعد از تست اینجا نمایش داده می‌شوند.",
            ),
            is_placeholder=True,
        )

    def _set_output_content(self, text: str, is_placeholder: bool):
        self.output_is_placeholder = is_placeholder
        self.result_box.delete("1.0", "end")
        self.result_box.insert("end", text)
        enabled = bool(text.strip()) and not is_placeholder
        self._set_output_buttons_enabled(enabled)

    def _set_output_buttons_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.copy_button.configure(state=state)
        self.save_button.configure(state=state)

    def _format_healthy_count(self, count: int) -> str:
        return _bi(
            f"{count} Healthy Configs Found",
            f"{count} کانفیگ سالم پیدا شد",
        )

    def _normalize_paste_text(self, text: str) -> str:
        raw = (text or "").strip()
        if not raw:
            raise ValueError(
                _bi(
                    "Please paste one or more config links.",
                    "لطفاً یک یا چند لینک کانفیگ پیست کنید.",
                )
            )
        try:
            decoded = _b64_decode(raw).decode("utf-8", errors="ignore").strip()
        except Exception:
            return raw
        if any(proto in decoded for proto in ("vmess://", "vless://", "trojan://", "ss://")):
            return decoded
        return raw

    def _dedupe_text_lines(self, text: str) -> str:
        seen = set()
        lines = []
        for line in text.splitlines():
            item = line.strip()
            if not item or item in seen:
                continue
            seen.add(item)
            lines.append(item)
        return "\n".join(lines)

    def _is_valid_url(self, text: str) -> bool:
        raw = (text or "").strip()
        if not raw:
            return False
        parsed = urlparse(raw)
        if parsed.scheme not in ("http", "https"):
            return False
        return bool(parsed.netloc)

    def _set_url_validation_state(self, state: str):
        self.url_valid_state = state
        if state == "valid":
            self.url_valid_label.configure(
                text=_bi("Valid", "معتبر"), text_color=COLOR_STATUS_SUCCESS
            )
            self.url_entry.configure(border_color=COLOR_INPUT_VALID)
        elif state == "invalid":
            self.url_valid_label.configure(
                text=_bi("Invalid URL", "لینک نامعتبر"),
                text_color=COLOR_STATUS_ERROR,
            )
            self.url_entry.configure(border_color=COLOR_INPUT_INVALID)
        else:
            self.url_valid_label.configure(text="", text_color=COLOR_STATUS_MUTED)
            self.url_entry.configure(border_color=COLOR_PANEL_BORDER)

    def _update_start_state(self, _event=None):
        if self.is_running:
            self.start_button.configure(state="disabled")
            return
        mode = self.input_mode_key
        can_start = False
        if mode == INPUT_MODE_PASTE:
            self._set_url_validation_state("neutral")
            can_start = bool(self._get_paste_input())
        else:
            text = self.url_entry.get().strip()
            if not text:
                self._set_url_validation_state("neutral")
                can_start = False
            else:
                is_valid = self._is_valid_url(text)
                self._set_url_validation_state("valid" if is_valid else "invalid")
                can_start = is_valid
        self.start_button.configure(state="normal" if can_start else "disabled")

    def paste_url_from_clipboard(self):
        try:
            content = self.clipboard_get()
        except Exception:
            messagebox.showerror(_bi("Error", "خطا"), _bi("Clipboard is empty.", "کلیپ‌بورد خالی است."))
            return
        if not content.strip():
            messagebox.showerror(_bi("Error", "خطا"), _bi("Clipboard is empty.", "کلیپ‌بورد خالی است."))
            return
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, content.strip())
        self._update_start_state()

    def _flash_output_panel(self):
        if not hasattr(self, "result_frame"):
            return
        self.result_frame.configure(fg_color="#162032")
        self.after(220, lambda: self.result_frame.configure(fg_color=COLOR_PANEL_BG))

    def _set_row_config(self, item_id: str, raw: str):
        with self.row_map_lock:
            self.row_config_map[item_id] = raw

    def _get_row_config(self, item_id: str) -> str:
        with self.row_map_lock:
            return self.row_config_map.get(item_id, "")

    def _reset_counters(self):
        with self.count_lock:
            self.total_count = 0
            self.phase1_tested = 0
            self.phase1_alive = 0
            self.phase2_tested = 0
            self.phase2_healthy = 0
            self.last_phase = None
            self.last_total = 0

    def _set_total_count(self, total: int):
        with self.count_lock:
            self.total_count = int(total)
        self.update_status_counts()

    def _increment_counter(self, name: str, delta: int = 1):
        with self.count_lock:
            current = getattr(self, name, 0)
            setattr(self, name, current + delta)
        self.update_status_counts()

    def _get_counts_snapshot(self) -> dict:
        with self.count_lock:
            return {
                "total_count": self.total_count,
                "phase1_tested": self.phase1_tested,
                "phase1_alive": self.phase1_alive,
                "phase2_tested": self.phase2_tested,
                "phase2_healthy": self.phase2_healthy,
                "last_phase": self.last_phase,
                "last_total": self.last_total,
            }

    def set_status(self, text: str):
        if threading.current_thread() is threading.main_thread():
            self._set_status_ui(text)
        else:
            self.ui_queue.put(("set_status", text))

    def show_success_summary(self, total: int, healthy: int):
        message = _bi(
            f"Finished: from {total} configs, {healthy} healthy.",
            f"تمام شد: از {total} کانفیگ، {healthy} سالم.",
        )
        if threading.current_thread() is threading.main_thread():
            messagebox.showinfo(_bi("Finished", "اتمام"), message)
        else:
            self.ui_queue.put(("success_summary", message))

    def _set_status_ui(self, text: str):
        self.status_mode = "message"
        self.status_label.configure(text=text)

    def update_status_counts(self):
        if threading.current_thread() is threading.main_thread():
            self._refresh_status_label()
        else:
            self.ui_queue.put(("refresh_status", None))

    def _refresh_status_label(self):
        if self.status_mode != "phase" or not self.is_running or self.stop_event.is_set():
            return
        counts = self._get_counts_snapshot()
        if counts["last_phase"] == "phase1":
            total = counts["last_total"]
            tested = counts["phase1_tested"]
            alive = counts["phase1_alive"]
            text = _bi(
                f"Phase 1: Checking connectivity ({tested}/{total}) | Alive: {alive}",
                f"فاز ۱: بررسی اتصال ({tested}/{total}) | زنده: {alive}",
            )
        elif counts["last_phase"] == "phase2":
            total = counts["last_total"]
            tested = counts["phase2_tested"]
            healthy = counts["phase2_healthy"]
            text = _bi(
                f"Phase 2: Testing speed ({tested}/{total}) | Healthy: {healthy}",
                f"فاز ۲: تست سرعت ({tested}/{total}) | سالم: {healthy}",
            )
        else:
            return
        self.status_label.configure(text=text)

    def set_running_state(self, is_running: bool):
        if threading.current_thread() is threading.main_thread():
            self._set_running_state_ui(is_running)
        else:
            self.ui_queue.put(("set_running_state", is_running))

    def _set_running_state_ui(self, is_running: bool):
        self.is_running = is_running
        if is_running:
            self.start_button.configure(text=_bi("Testing...", "در حال تست..."))
            self.start_button.configure(state="disabled")
            self.stop_button.configure(state="normal")
            self.advanced_switch.configure(state="disabled")
            self.url_entry.configure(state="disabled")
            self.url_paste_button.configure(state="disabled")
            self.settings_button.configure(state="disabled")
            self.input_mode_toggle.configure(state="disabled")
            self.lang_menu.configure(state="disabled")
            self.paste_text.configure(state="disabled")
            self.load_paste_button.configure(state="disabled")
            self.clear_paste_button.configure(state="disabled")
            self.paste_clipboard_button.configure(state="disabled")
        else:
            self.start_button.configure(text=_bi("Start Test", "شروع تست"))
            self.start_button.configure(state="normal")
            self.stop_button.configure(state="disabled")
            self.advanced_switch.configure(state="normal")
            self.url_entry.configure(state="normal")
            self.url_paste_button.configure(state="normal")
            self.settings_button.configure(state="normal")
            self.input_mode_toggle.configure(state="normal")
            self.lang_menu.configure(state="normal")
            self.paste_text.configure(state="normal")
            self.load_paste_button.configure(state="normal")
            self.clear_paste_button.configure(state="normal")
            self.paste_clipboard_button.configure(state="normal")
            self._update_start_state()

    def update_progress(self, phase: str, done: int, total: int):
        self.ui_queue.put(
            (
                "progress_update",
                {"phase": phase, "done": int(done), "total": int(total)},
            )
        )

    def set_progress_value(self, value: float):
        self.ui_queue.put(("progress_value", float(value)))

    def _apply_progress_update(self, phase: str, done: int, total: int):
        if self.stop_event.is_set() or not self.is_running:
            return
        ratio = 0.0 if total <= 0 else min(done / max(total, 1), 1.0)
        if phase == "phase1":
            progress = ratio * 0.6
        elif phase == "phase2":
            progress = 0.6 + ratio * 0.4
        else:
            progress = ratio
        self.progress.set(progress)
        with self.count_lock:
            self.last_phase = phase
            self.last_total = total
        self.status_mode = "phase"
        self._refresh_status_label()

    def add_result_row(self, config: dict) -> str:
        status_text = _bi("Queued", "در صف")
        item_id = self.tree.insert(
            "",
            "end",
            values=("-", config["name"], "-", "-", "-", "-", status_text),
        )
        self._apply_row_tags(item_id, quality=None, status=status_text)
        return item_id

    def sort_tree(self, col: str):
        reverse = self.sort_state.get(col, False)
        rows = []
        for item_id in self.tree.get_children(""):
            value = self.tree.set(item_id, col)
            rows.append((self._sort_key(col, value), item_id))
        rows.sort(reverse=reverse)
        for index, (_, item_id) in enumerate(rows):
            self.tree.move(item_id, "", index)
        self.sort_state[col] = not reverse

    def _sort_key(self, col: str, value: str):
        if col == "quality":
            order = {"A": 0, "B": 1, "C": 2}
            return order.get(value.strip(), 3)
        if col == "speed":
            return self._parse_speed_value(value)
        if col == "ping":
            return self._parse_ping_value(value)
        return value.lower()

    def _parse_speed_value(self, value: str) -> float:
        if not value or value == "-":
            return -1.0
        cleaned = value.replace("MB/s", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return -1.0

    def _parse_ping_value(self, value: str) -> float:
        if not value or value == "-":
            return -1.0
        cleaned = value.replace("ms", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return -1.0

    def _apply_row_tags(self, item_id, quality, status):
        tags = []
        if quality:
            if str(quality).strip() == "A":
                tags.append("quality_a")
            elif str(quality).strip() == "B":
                tags.append("quality_b")
            elif str(quality).strip() == "C":
                tags.append("quality_c")
        status_text = str(status or "").lower()
        if status_text.startswith("alive") or status_text.startswith("healthy"):
            tags.append("status_alive")
        elif status_text.startswith("testing"):
            tags.append("status_testing")
        elif status_text.startswith("queued"):
            tags.append("status_queued")
        elif status_text.startswith("unstable"):
            tags.append("status_testing")
        elif status_text.startswith("dead") or status_text.startswith("unsupported"):
            tags.append("status_dead")
        self.tree.item(item_id, tags=tuple(tags))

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

    def _compute_quality(self, speed: float, min_speed: float, ping_ms: float | None) -> str:
        if speed >= min_speed * 2:
            if ping_ms is None or ping_ms <= 150:
                return "A"
        if speed >= min_speed:
            return "B"
        return "C"

    def _register_process(self, process: subprocess.Popen, config_path: str):
        with self.active_lock:
            self.active_processes[process.pid] = {
                "process": process,
                "config_path": config_path,
            }

    def _unregister_process(self, process: subprocess.Popen):
        with self.active_lock:
            self.active_processes.pop(process.pid, None)

    def _cleanup_process(self, process: subprocess.Popen | None, config_path: str):
        if process:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
            self._unregister_process(process)
        try:
            os.remove(config_path)
        except OSError:
            pass

    def _terminate_active_processes(self):
        with self.active_lock:
            active = list(self.active_processes.values())
            self.active_processes.clear()
        for item in active:
            process = item.get("process")
            config_path = item.get("config_path")
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
            if config_path:
                try:
                    os.remove(config_path)
                except OSError:
                    pass

    def _stop_worker_thread(self, timeout: float = 8.0) -> bool:
        if self.worker_thread and self.worker_thread.is_alive():
            self.worker_thread.join(timeout=timeout)
            still_alive = self.worker_thread.is_alive()
            if not still_alive:
                self.worker_thread = None
            return still_alive
        self.worker_thread = None
        return False

    def _clear_ui_queue(self):
        try:
            while True:
                self.ui_queue.get_nowait()
        except queue.Empty:
            return

    def run_xray_test(self, outbound: dict, local_port: int, test_func):
        if self.stop_event.is_set():
            return None
        config = build_xray_config(outbound, local_port)
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        temp_file.close()
        config_path = temp_file.name

        with open(config_path, "w", encoding="utf-8") as handle:
            json.dump(config, handle, ensure_ascii=True)

        process = None
        try:
            process = subprocess.Popen(
                [XRAY_PATH, "run", "-c", config_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self._register_process(process, config_path)
            time.sleep(0.4)
            if self.stop_event.is_set():
                return None
            return test_func(local_port)
        finally:
            self._cleanup_process(process, config_path)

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
                warmup_url = f"http://speed.cloudflare.com/__down?bytes={warmup_kb * 1024}"
                try:
                    with requests.get(
                        warmup_url, proxies=proxies, timeout=timeout, stream=True
                    ) as resp:
                        resp.raise_for_status()
                        for chunk in resp.iter_content(chunk_size=65536):
                            if not chunk:
                                break
                except Exception:
                    if self.stop_event.is_set():
                        return None, None
            start = time.time()
            total_bytes = 0
            with requests.get(
                SPEED_URL, proxies=proxies, timeout=timeout, stream=True
            ) as resp:
                resp.raise_for_status()
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if time.time() - start > timeout:
                        break

            elapsed = max(time.time() - start, 0.01)
            speed_mbps = total_bytes / 1024 / 1024 / elapsed
            info = None
            if speed_mbps >= min_speed:
                info = get_ip_info(proxy_url, timeout=geo_timeout)
            return speed_mbps, info

        return self.run_xray_test(outbound, local_port, _test)

    def _update_min_speed_label(self, value=None):
        speed = float(self.min_speed_var.get())
        if speed < 1.0:
            kbps = speed * 1024
            self.min_speed_label.configure(
                text=_bi(
                    f"Minimum Speed: {kbps:.0f} KB/s",
                    f"حداقل سرعت: {kbps:.0f} KB/s",
                )
            )
        else:
            self.min_speed_label.configure(
                text=_bi(
                    f"Minimum Speed: {speed:.2f} MB/s",
                    f"حداقل سرعت: {speed:.2f} MB/s",
                )
            )
        if hasattr(self, "min_speed_entry"):
            self.min_speed_entry.delete(0, "end")
            self.min_speed_entry.insert(0, f"{speed:.2f}")
        self._schedule_settings_save()

    def _update_phase2_label(self, value=None):
        threads = int(round(self.phase2_threads_var.get()))
        self.phase2_threads_var.set(threads)
        self.phase2_label.configure(
            text=_bi(
                f"Speed Test Concurrency: {threads}",
                f"همزمانی تست سرعت: {threads}",
            )
        )
        if hasattr(self, "phase2_entry"):
            self.phase2_entry.delete(0, "end")
            self.phase2_entry.insert(0, str(threads))
        self._schedule_settings_save()

    def open_settings(self):
        window = ctk.CTkToplevel(self)
        window.title(_bi("SubCleaner - Settings", "ساب‌کلینر - تنظیمات"))
        window.geometry("460x520")
        window.grab_set()

        fields = [
            (
                "Connectivity Timeout (s)",
                _bi("Connectivity Timeout (s)", "مهلت اتصال (ثانیه)"),
                str(self.ping_timeout),
            ),
            (
                "Speed Test Timeout (s)",
                _bi("Speed Test Timeout (s)", "مهلت تست سرعت (ثانیه)"),
                str(self.download_timeout),
            ),
            (
                "Phase 1 Threads",
                _bi("Phase 1 Threads", "تعداد ترد فاز ۱"),
                str(self.phase1_threads),
            ),
            ("Connectivity URL", _bi("Connectivity URL", "آدرس اتصال"), self.test_url),
            (
                "Connectivity Fallback URL",
                _bi("Connectivity Fallback URL", "آدرس جایگزین اتصال"),
                self.fallback_url,
            ),
            (
                "Connectivity Retries",
                _bi("Connectivity Retries", "تلاش مجدد اتصال"),
                str(self.connectivity_retries),
            ),
            (
                "Retry Delay (ms)",
                _bi("Retry Delay (ms)", "تاخیر تلاش مجدد (میلی‌ثانیه)"),
                str(self.retry_delay_ms),
            ),
            (
                "Speed Warmup Size (KB)",
                _bi("Speed Warmup Size (KB)", "حجم گرم‌کردن سرعت (KB)"),
                str(self.speed_warmup_kb),
            ),
        ]

        entries = {}
        for idx, (key, label, value) in enumerate(fields):
            ctk.CTkLabel(window, text=label).grid(
                row=idx, column=0, sticky="w", padx=12, pady=8
            )
            entry = ctk.CTkEntry(window, width=220)
            entry.insert(0, value)
            entry.grid(row=idx, column=1, sticky="we", padx=12, pady=8)
            entries[key] = entry

        current_row = len(fields)
        window.columnconfigure(1, weight=1)

        ctk.CTkLabel(window, text=_bi("Fail Policy", "سیاست خطا")).grid(
            row=current_row, column=0, sticky="w", padx=12, pady=8
        )
        fail_menu = ctk.CTkOptionMenu(
            window,
            values=["Strict", "Balanced", "Lenient"],
            variable=self.fail_policy_var,
            width=220,
        )
        fail_menu.grid(row=current_row, column=1, sticky="we", padx=12, pady=8)
        current_row += 1

        keep_check = ctk.CTkCheckBox(
            window,
            text=_bi("Keep Unstable Configs", "نگه داشتن کانفیگ‌های ناپایدار"),
            variable=self.keep_unstable_var,
        )
        keep_check.grid(row=current_row, column=0, columnspan=2, sticky="w", padx=12, pady=8)
        current_row += 1

        def save_settings():
            try:
                ping_timeout = int(float(entries["Connectivity Timeout (s)"].get().strip()))
                download_timeout = int(float(entries["Speed Test Timeout (s)"].get().strip()))
                phase1_threads = int(entries["Phase 1 Threads"].get().strip())
                test_url = entries["Connectivity URL"].get().strip() or PING_URL
                fallback_url = entries["Connectivity Fallback URL"].get().strip()
                connectivity_retries = int(entries["Connectivity Retries"].get().strip())
                retry_delay_ms = int(entries["Retry Delay (ms)"].get().strip())
                speed_warmup_kb = int(entries["Speed Warmup Size (KB)"].get().strip())
                if ping_timeout <= 0 or download_timeout <= 0 or phase1_threads <= 0:
                    raise ValueError
                if connectivity_retries < 0 or retry_delay_ms < 0 or speed_warmup_kb < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    _bi("Error", "خطا"),
                    _bi("Please enter valid positive numbers.", "لطفاً اعداد معتبر و مثبت وارد کنید."),
                )
                return

            self.ping_timeout = ping_timeout
            self.download_timeout = download_timeout
            self.phase1_threads = phase1_threads
            self.test_url = test_url
            self.fallback_url = fallback_url
            self.connectivity_retries = connectivity_retries
            self.retry_delay_ms = retry_delay_ms
            self.speed_warmup_kb = speed_warmup_kb
            self._schedule_settings_save()
            window.destroy()

        button_frame = ctk.CTkFrame(window)
        button_frame.grid(row=current_row, column=0, columnspan=2, pady=12)
        ctk.CTkButton(button_frame, text=_bi("Save", "ذخیره"), command=save_settings).pack(
            side="left", padx=8
        )
        ctk.CTkButton(button_frame, text=_bi("Cancel", "انصراف"), command=window.destroy).pack(
            side="left", padx=8
        )

    def open_about(self):
        AboutWindow(self)

    def _show_about_overlay(self):
        if self.about_visible:
            return
        if not self.about_overlay:
            self._build_about_overlay()
        self.update_idletasks()
        width = max(self.winfo_width(), 800)
        height = max(self.winfo_height(), 600)
        self.about_overlay.configure(width=width, height=height)
        self.about_overlay.place(x=width, y=0)
        self.about_visible = True
        self._animate_about_overlay(start=width, end=0, step=-max(24, width // 24))

    def _hide_about_overlay(self):
        if not self.about_visible or not self.about_overlay:
            return
        width = max(self.winfo_width(), 800)
        self._animate_about_overlay(start=0, end=width, step=max(24, width // 24), hide_on_end=True)

    def _animate_about_overlay(self, start: int, end: int, step: int, hide_on_end: bool = False):
        if not self.about_overlay:
            return
        direction = 1 if step > 0 else -1
        x = start

        def _tick():
            nonlocal x
            done = (direction > 0 and x >= end) or (direction < 0 and x <= end)
            if done:
                self.about_overlay.place_configure(x=end)
                if hide_on_end:
                    self.about_overlay.place_forget()
                    self.about_visible = False
                return
            self.about_overlay.place_configure(x=x)
            x += step
            self.after(12, _tick)

        _tick()

    def _build_about_overlay(self):
        self.about_overlay = ctk.CTkFrame(
            self,
            fg_color="#0F172A",
            corner_radius=0,
            width=max(self.winfo_width(), 800),
            height=max(self.winfo_height(), 600),
        )
        self.about_overlay.bind("<Escape>", lambda _e: self._hide_about_overlay())

        top_bar = ctk.CTkFrame(self.about_overlay, fg_color="#0B1220", height=48)
        top_bar.pack(fill="x")
        self.about_back_button = ctk.CTkButton(
            top_bar,
            text=_bi("Back", "بازگشت"),
            command=self._hide_about_overlay,
            fg_color="transparent",
            hover_color=COLOR_PANEL_BORDER,
            border_width=1,
            border_color=COLOR_GHOST_BORDER,
            text_color=COLOR_GHOST_TEXT,
            width=80,
        )
        self.about_back_button.pack(side="left", padx=12, pady=8)

        content = ctk.CTkScrollableFrame(self.about_overlay, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=24, pady=16)

        self.about_title = ctk.CTkLabel(
            content,
            text=_bi(
                "SubCleaner | Smart V2Ray Subscription Refiner",
                "SubCleaner | پالایشگر هوشمند اشتراک‌های V2Ray",
            ),
            font=self.font_title,
            text_color=COLOR_PRIMARY,
        )
        self.about_title.pack(anchor="center", pady=(4, 6))

        self.about_version = ctk.CTkLabel(
            content,
            text=_bi("Version: 1.0.0", "نسخه: 1.0.0"),
            font=self.font_label,
        )
        self.about_version.pack(anchor="center")

        self.about_dev = ctk.CTkLabel(
            content,
            text=_bi("Developer: [Your Name/ID]", "توسعه‌دهنده: [نام یا آیدی شما]"),
            font=self.font_label,
        )
        self.about_dev.pack(anchor="center", pady=(0, 10))

        self.about_update_btn = ctk.CTkButton(
            content,
            text=_bi("Check for Updates", "بررسی بروزرسانی"),
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
            width=180,
        )
        self.about_update_btn.pack(anchor="center", pady=(0, 12))

        social_frame = ctk.CTkFrame(content, fg_color="transparent")
        social_frame.pack(anchor="center", pady=(0, 12))
        self.about_telegram = ctk.CTkButton(
            social_frame,
            text="Telegram",
            width=110,
            fg_color="#229ED9",
            hover_color="#1D8ABF",
            command=lambda: webbrowser.open("https://t.me/mhmd_seraj"),
        )
        self.about_telegram.pack(side="left", padx=6)
        self.about_github = ctk.CTkButton(
            social_frame,
            text="GitHub",
            width=110,
            fg_color="#111827",
            hover_color="#0B1220",
            command=lambda: webbrowser.open("https://github.com/vidson313"),
        )
        self.about_github.pack(side="left", padx=6)
        self.about_instagram = ctk.CTkButton(
            social_frame,
            text="Instagram",
            width=110,
            fg_color="#E1306C",
            hover_color="#C6285C",
            command=lambda: webbrowser.open("https://instagram.com/mhmd_seraj"),
        )
        self.about_instagram.pack(side="left", padx=6)

        features_box = ctk.CTkFrame(
            content,
            fg_color="#0B1220",
            border_width=1,
            border_color=COLOR_PANEL_BORDER,
        )
        features_box.pack(fill="x", pady=(8, 12))
        self.about_features_title = ctk.CTkLabel(
            features_box,
            text=_bi("Key Features", "قابلیت‌های کلیدی"),
            font=self.font_title,
        )
        self.about_features_title.pack(anchor="w", padx=12, pady=(8, 4))
        self.about_features_text = ctk.CTkLabel(
            features_box,
            text=_bi(
                "• Real-time Speed & Ping Test (Xray-core)\n"
                "• Service Access Check (YouTube, ChatGPT)\n"
                "• Smart Deduplication (IP/Port)\n"
                "• Quality-based Filtering\n"
                "• Standard Output (Plain Text / Base64)",
                "• تست سرعت و پینگ واقعی (هسته Xray)\n"
                "• بررسی دسترسی سرویس‌ها (YouTube, ChatGPT)\n"
                "• حذف هوشمند تکراری‌ها (IP/Port)\n"
                "• فیلتر بر اساس کیفیت\n"
                "• خروجی استاندارد (Plain Text / Base64)",
            ),
            font=self.font_label,
            justify="left",
        )
        self.about_features_text.pack(anchor="w", padx=12, pady=(0, 10))

        support_box = ctk.CTkFrame(
            content,
            fg_color="#0B1220",
            border_width=1,
            border_color=COLOR_PANEL_BORDER,
        )
        support_box.pack(fill="x", pady=(0, 12))
        self.about_support_title = ctk.CTkLabel(
            support_box,
            text=_bi("Support the Developer", "حمایت از توسعه‌دهنده"),
            font=self.font_title,
            text_color=COLOR_DANGER,
        )
        self.about_support_title.pack(anchor="center", padx=12, pady=(8, 4))
        self.about_support_text = ctk.CTkLabel(
            support_box,
            text=_bi(
                "If you want future updates, please consider supporting the developer.",
                "اگر می‌خواهید توسعه ادامه پیدا کند، لطفاً از توسعه‌دهنده حمایت کنید.",
            ),
            font=self.font_label,
            justify="center",
        )
        self.about_support_text.pack(anchor="center", padx=12, pady=(0, 8))

        payment_btn = ctk.CTkButton(
            support_box,
            text=_bi("Secure Online Payment (Gateway)", "پرداخت آنلاین امن (درگاه)"),
            fg_color="#16A34A",
            hover_color="#15803D",
        )
        payment_btn.pack(fill="x", padx=12, pady=(0, 8))

        wallet_row = ctk.CTkFrame(support_box, fg_color="transparent")
        wallet_row.pack(fill="x", padx=12, pady=(0, 12))
        self.about_wallet_entry = ctk.CTkEntry(wallet_row)
        self.about_wallet_entry.insert(0, "USDT-TRC20 Address: Txxxxxxxxxxxxxxxxxxxxxxxxxxxx")
        self.about_wallet_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.about_wallet_copy = ctk.CTkButton(
            wallet_row,
            text=_bi("Copy", "کپی"),
            width=80,
            command=lambda: self._copy_wallet_address(),
        )
        self.about_wallet_copy.pack(side="left")

        qr_frame = ctk.CTkFrame(support_box, fg_color="transparent")
        qr_frame.pack(fill="x", padx=12, pady=(0, 12))
        self.about_qr_placeholder = ctk.CTkLabel(
            qr_frame,
            text=_bi("QR Code", "کد QR"),
            width=120,
            height=120,
            fg_color="#111827",
            corner_radius=8,
        )
        self.about_qr_placeholder.pack(side="right")

        self._apply_about_language()

    def _on_root_resize(self, _event=None):
        if not self.about_overlay:
            return
        width = max(self.winfo_width(), 800)
        height = max(self.winfo_height(), 600)
        self.about_overlay.configure(width=width, height=height)
        if self.about_visible:
            self.about_overlay.place_configure(x=0, y=0)

    def _copy_wallet_address(self):
        address = self.about_wallet_entry.get().strip()
        if not address:
            return
        self.clipboard_clear()
        self.clipboard_append(address)
        self.set_status(_bi("Payment address copied.", "آدرس پرداخت کپی شد."))

    def _apply_about_language(self):
        if not self.about_overlay:
            return
        self.about_back_button.configure(text=_bi("Back", "بازگشت"))
        self.about_title.configure(
            text=_bi(
                "SubCleaner | Smart V2Ray Subscription Refiner",
                "SubCleaner | پالایشگر هوشمند اشتراک‌های V2Ray",
            )
        )
        self.about_version.configure(text=_bi("Version: 1.0.0", "نسخه: 1.0.0"))
        self.about_dev.configure(text=_bi("Developer: [Your Name/ID]", "توسعه‌دهنده: [نام یا آیدی شما]"))
        self.about_update_btn.configure(text=_bi("Check for Updates", "بررسی بروزرسانی"))
        self.about_features_title.configure(text=_bi("Key Features", "قابلیت‌های کلیدی"))
        self.about_features_text.configure(
            text=_bi(
                "• Real-time Speed & Ping Test (Xray-core)\n"
                "• Service Access Check (YouTube, ChatGPT)\n"
                "• Smart Deduplication (IP/Port)\n"
                "• Quality-based Filtering\n"
                "• Standard Output (Plain Text / Base64)",
                "• تست سرعت و پینگ واقعی (هسته Xray)\n"
                "• بررسی دسترسی سرویس‌ها (YouTube, ChatGPT)\n"
                "• حذف هوشمند تکراری‌ها (IP/Port)\n"
                "• فیلتر بر اساس کیفیت\n"
                "• خروجی استاندارد (Plain Text / Base64)",
            )
        )
        self.about_support_title.configure(text=_bi("Support the Developer", "حمایت از توسعه‌دهنده"))
        self.about_support_text.configure(
            text=_bi(
                "If you want future updates, please consider supporting the developer.",
                "اگر می‌خواهید توسعه ادامه پیدا کند، لطفاً از توسعه‌دهنده حمایت کنید.",
            )
        )
        self.about_wallet_copy.configure(text=_bi("Copy", "کپی"))
        self.about_qr_placeholder.configure(text=_bi("QR Code", "کد QR"))
        self.about_title.configure(font=self.font_title)
        self.about_version.configure(font=self.font_label)
        self.about_dev.configure(font=self.font_label)
        self.about_update_btn.configure(font=self.font_label)
        self.about_features_title.configure(font=self.font_title)
        self.about_features_text.configure(font=self.font_label)
        self.about_support_title.configure(font=self.font_title)
        self.about_support_text.configure(font=self.font_label)
        self.about_wallet_entry.configure(font=self.font_label)
        self.about_wallet_copy.configure(font=self.font_label)
        self.about_qr_placeholder.configure(font=self.font_label)

    def process_ui_queue(self):
        try:
            while True:
                action, payload = self.ui_queue.get_nowait()
                if action == "init_rows":
                    rows = {}
                    for config in payload["configs"]:
                        item_id = self.add_result_row(config)
                        rows[config["id"]] = item_id
                        self._set_row_config(item_id, config["raw"])
                    payload["rows"].update(rows)
                    payload["event"].set()
                elif action == "update_row":
                    self._update_row(**payload)
                elif action == "progress_update":
                    self._apply_progress_update(**payload)
                elif action == "progress_value":
                    self.progress.set(payload)
                elif action == "result":
                    self._set_output_content(payload, is_placeholder=False)
                elif action == "healthy":
                    self.healthy_configs = payload
                    self.refresh_output()
                    self._flash_output_panel()
                elif action == "set_status":
                    self._set_status_ui(payload)
                elif action == "set_running_state":
                    self._set_running_state_ui(payload)
                elif action == "refresh_status":
                    self._refresh_status_label()
                elif action == "success_summary":
                    messagebox.showinfo(_bi("Finished", "اتمام"), payload)
                elif action == "error":
                    messagebox.showerror(_bi("Error", "خطا"), payload)
        except queue.Empty:
            pass

        self.after(100, self.process_ui_queue)

    def _update_row(
        self,
        item_id,
        quality=None,
        ping=None,
        speed=None,
        location=None,
        isp=None,
        status=None,
    ):
        values = list(self.tree.item(item_id, "values"))
        if quality is not None:
            values[0] = quality
        if ping is not None:
            values[2] = ping
        if speed is not None:
            values[3] = speed
        if location is not None:
            values[4] = location
        if isp is not None:
            values[5] = isp
        if status is not None:
            values[6] = status
        self.tree.item(item_id, values=values)
        current_quality = quality if quality is not None else values[0]
        current_status = status if status is not None else values[6]
        self._apply_row_tags(item_id, current_quality, current_status)

    def refresh_output(self):
        if not self.healthy_configs:
            self._show_output_placeholder()
            return
        if hasattr(self, "output_count_label"):
            self.output_count_label.configure(
                text=self._format_healthy_count(len(self.healthy_configs))
            )
        data = "\n".join(self.healthy_configs)
        if self.output_mode_key == OUTPUT_MODE_PLAIN:
            output = data
        else:
            output = base64.b64encode(data.encode("utf-8")).decode("utf-8")
        self._set_output_content(output, is_placeholder=False)

    def start_tests(self):
        if self.worker_thread and self.worker_thread.is_alive():
            return

        if not os.path.exists(XRAY_PATH):
            messagebox.showerror(
                _bi("Error", "خطا"),
                _bi("xray.exe not found in the app folder.", "فایل xray.exe در پوشه برنامه پیدا نشد."),
            )
            return

        min_speed = float(self.min_speed_var.get())
        if min_speed <= 0:
            messagebox.showerror(
                _bi("Error", "خطا"),
                _bi("Minimum speed must be positive.", "حداقل سرعت باید مقدار مثبت باشد."),
            )
            return

        mode = self.input_mode_key
        if mode == INPUT_MODE_PASTE:
            source = self._get_paste_input()
            if not source:
                messagebox.showerror(
                    _bi("Error", "خطا"),
                    _bi(
                        "Please paste at least one config link.",
                        "لطفاً حداقل یک لینک کانفیگ پیست کنید.",
                    ),
                )
                return
        else:
            source = self.url_entry.get().strip()
            if not source:
                messagebox.showerror(
                    _bi("Error", "خطا"),
                    _bi("Please enter a subscription URL.", "لطفاً لینک اشتراک را وارد کنید."),
                )
                return
            if not self._is_valid_url(source):
                messagebox.showerror(
                    _bi("Error", "خطا"),
                    _bi("Invalid subscription URL.", "لینک اشتراک نامعتبر است."),
                )
                return

        self.stop_event.clear()
        self._reset_counters()
        self.set_running_state(True)
        self._terminate_active_processes()
        self.progress.set(0)
        self.set_status(_bi("Starting...", "در حال شروع..."))
        self.tree.delete(*self.tree.get_children())
        with self.row_map_lock:
            self.row_config_map.clear()
        self.healthy_configs = []
        self._show_output_placeholder()

        self.worker_thread = threading.Thread(
            target=self.run_pipeline, args=(source, min_speed, mode), daemon=True
        )
        self.worker_thread.start()

    def stop_tests(self):
        self.stop_event.set()
        self.stop_button.configure(state="disabled")
        self.set_status(_bi("Stopping...", "در حال توقف..."))
        self._terminate_active_processes()

    def reset_app(self):
        # Force-stop any ongoing work and return UI to the initial state.
        self.stop_event.set()
        self._terminate_active_processes()
        thread_alive = self._stop_worker_thread()
        self._clear_ui_queue()
        status_text = _bi("Ready", "آماده")
        if thread_alive:
            # Keep stop flag raised if background thread is still winding down.
            status_text = _bi(
                "Stopping... please wait a moment, then retry reset.",
                "در حال توقف... کمی صبر کنید و دوباره ریست کنید.",
            )
        else:
            self.stop_event.clear()
        self._reset_counters()
        self.tree.delete(*self.tree.get_children())
        with self.row_map_lock:
            self.row_config_map.clear()
        self.healthy_configs = []
        self._show_output_placeholder()
        self.progress.set(0)
        self.status_mode = "message"
        self.set_status(status_text)
        self.set_running_state(False)

    def run_pipeline(self, source: str, min_speed: float, mode: str):
        if mode == INPUT_MODE_PASTE:
            self.set_status(_bi("Reading pasted configs...", "در حال خواندن کانفیگ‌های پیست‌شده..."))
            try:
                decoded = self._normalize_paste_text(source)
            except ValueError as exc:
                self.ui_queue.put(("error", str(exc)))
                self.set_status(_bi("Ready", "آماده"))
                self._finish()
                return
        else:
            self.set_status(_bi("Downloading subscription...", "در حال دانلود اشتراک..."))
            try:
                response_text = download_subscription(source)
            except Exception as exc:
                self.ui_queue.put(
                    (
                        "error",
                        _bi(
                            f"Failed to download subscription: {exc}",
                            f"دانلود اشتراک ناموفق بود: {exc}",
                        ),
                    )
                )
                self.set_status(_bi("Ready", "آماده"))
                self._finish()
                return

            try:
                decoded = decode_subscription(response_text)
            except ValueError as exc:
                self.ui_queue.put(("error", str(exc)))
                self.set_status(_bi("Ready", "آماده"))
                self._finish()
                return

        decoded = self._dedupe_text_lines(decoded)
        configs = parse_subscription(decoded)
        if not configs:
            self.ui_queue.put(
                (
                    "error",
                    _bi(
                        "No valid configs found in subscription.",
                        "کانفیگ معتبری در اشتراک پیدا نشد.",
                    ),
                )
            )
            self.set_status(_bi("Ready", "آماده"))
            self._finish()
            return

        self._set_total_count(len(configs))
        rows = {}
        rows_ready = threading.Event()
        self.ui_queue.put(("init_rows", {"configs": configs, "rows": rows, "event": rows_ready}))
        rows_ready.wait()

        healthy = []
        phase2_candidates = []

        phase1_total = len(configs)
        phase1_done = 0
        self.update_progress("phase1", 0, phase1_total)

        base_port = 10800
        max_workers = max(1, int(self.phase1_threads))

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = []
            for index, config in enumerate(configs):
                if self.stop_event.is_set():
                    break
                outbound = build_outbound(config)
                if not outbound:
                    self.ui_queue.put(
                        (
                            "update_row",
                            {
                                "item_id": rows[config["id"]],
                                "status": _bi("Unsupported", "پشتیبانی‌نشده"),
                            },
                        )
                    )
                    phase1_done += 1
                    self.update_progress("phase1", phase1_done, phase1_total)
                    continue
                port = base_port + index
                futures.append(
                    executor.submit(self._phase1_task, config, outbound, port, rows)
                )

            for future in futures:
                if self.stop_event.is_set():
                    break
                result = future.result()
                if result.get("cancelled"):
                    continue
                phase1_done += 1
                self.update_progress("phase1", phase1_done, phase1_total)
                if result["passed"]:
                    phase2_candidates.append(result)

        if self.stop_event.is_set():
            self.set_status(_bi("Stopped by user", "توقف توسط کاربر"))
            self._finish()
            return

        phase2_workers = max(1, int(self.phase2_threads_var.get()))
        base_port = 11800
        phase2_total = len(phase2_candidates)
        if phase2_total == 0:
            self.set_progress_value(1.0)
            counts = self._get_counts_snapshot()
            self.set_status(
                _bi(
                    f"Completed: Total {counts['total_count']} | Alive {counts['phase1_alive']} | "
                    f"Healthy {counts['phase2_healthy']}",
                    f"تکمیل: کل {counts['total_count']} | زنده {counts['phase1_alive']} | "
                    f"سالم {counts['phase2_healthy']}",
                )
            )
            self.ui_queue.put(("healthy", []))
            self.show_success_summary(counts["total_count"], counts["phase2_healthy"])
            self._finish()
            return

        phase2_done = 0
        self.update_progress("phase2", 0, phase2_total)
        with ThreadPoolExecutor(max_workers=phase2_workers) as executor:
            futures = []
            for index, result in enumerate(phase2_candidates):
                if self.stop_event.is_set():
                    break
                port = base_port + index
                futures.append(
                    executor.submit(
                        self._phase2_task,
                        result,
                        port,
                        rows,
                        min_speed,
                    )
                )

            for future in futures:
                if self.stop_event.is_set():
                    break
                res = future.result()
                if res.get("cancelled"):
                    continue
                phase2_done += 1
                if res["passed"]:
                    healthy.append(res)
                self.update_progress("phase2", phase2_done, phase2_total)

        if self.stop_event.is_set():
            self.set_status(_bi("Stopped by user", "توقف توسط کاربر"))
            self._finish()
            return

        healthy_raw = [item["raw"] for item in healthy]
        self.ui_queue.put(("healthy", healthy_raw))
        self.set_progress_value(1.0)
        counts = self._get_counts_snapshot()
        self.set_status(
            _bi(
                f"Completed: Total {counts['total_count']} | Alive {counts['phase1_alive']} | "
                f"Healthy {counts['phase2_healthy']}",
                f"تکمیل: کل {counts['total_count']} | زنده {counts['phase1_alive']} | "
                f"سالم {counts['phase2_healthy']}",
            )
        )
        self.show_success_summary(counts["total_count"], counts["phase2_healthy"])
        self._finish()

    def _phase1_task(self, config, outbound, port, rows):
        item_id = rows[config["id"]]
        if self.stop_event.is_set():
            return {"passed": False, "cancelled": True}
        if not self.stop_event.is_set():
            self.ui_queue.put(
                (
                    "update_row",
                    {"item_id": item_id, "status": _bi("Testing", "در حال تست")},
                )
            )
        self._increment_counter("phase1_tested")
        try:
            result = self.connectivity_test(
                outbound, port, timeout=self.ping_timeout, test_url=self.test_url
            )
            if result is None or self.stop_event.is_set():
                return {"passed": False, "cancelled": True}
            if result.get("alive"):
                ping = result.get("ping_ms")
                self._increment_counter("phase1_alive")
                ping_value = f"{int(ping)} ms" if ping else "-"
                if not self.stop_event.is_set():
                    self.ui_queue.put(
                        (
                            "update_row",
                            {
                                "item_id": item_id,
                                "ping": ping_value,
                                "status": _bi("Alive", "زنده"),
                            },
                        )
                    )
                return {
                    "passed": True,
                    "config": config,
                    "outbound": outbound,
                    "ping_ms": ping,
                }
            reason = result.get("reason", "Failed")
            if result.get("unstable") and self.keep_unstable_var.get():
                if not self.stop_event.is_set():
                    self.ui_queue.put(
                        (
                            "update_row",
                            {
                                "item_id": item_id,
                                "ping": "-",
                                "status": _bi(
                                    f"Unstable ({reason})",
                                    f"ناپایدار ({reason})",
                                ),
                            },
                        )
                    )
                return {"passed": False, "config": config, "unstable": True}
            if not self.stop_event.is_set():
                self.ui_queue.put(
                    (
                        "update_row",
                        {
                            "item_id": item_id,
                            "ping": "-",
                            "status": _bi(f"Dead ({reason})", f"مرده ({reason})"),
                        },
                    )
                )
        except Exception:
            if not self.stop_event.is_set():
                self.ui_queue.put(
                    (
                        "update_row",
                        {
                            "item_id": item_id,
                            "ping": "-",
                            "status": _bi("Dead (Error)", "مرده (خطا)"),
                        },
                    )
                )
        return {"passed": False, "config": config}

    def _phase2_task(self, result, port, rows, min_speed):
        config = result["config"]
        outbound = result["outbound"]
        item_id = rows[config["id"]]
        if self.stop_event.is_set():
            return {"passed": False, "cancelled": True}
        if not self.stop_event.is_set():
            self.ui_queue.put(
                (
                    "update_row",
                    {"item_id": item_id, "status": _bi("Testing", "در حال تست")},
                )
            )
        self._increment_counter("phase2_tested")
        ping_ms = result.get("ping_ms")
        try:
            test_result = self.speed_and_geo_test(
                outbound,
                port,
                timeout=self.download_timeout,
                min_speed=min_speed,
                geo_timeout=5,
            )
            if test_result is None or self.stop_event.is_set():
                return {"passed": False, "cancelled": True}
            speed, info = test_result
            if speed is not None:
                speed_value = f"{speed:.2f} MB/s"
                quality = self._compute_quality(speed, min_speed, ping_ms)
                if speed >= min_speed:
                    self._increment_counter("phase2_healthy")
                    info = info or {"countryCode": "", "country": "Unknown", "isp": "Unknown"}
                    code = info.get("countryCode") or ""
                    country = info.get("country") or "Unknown"
                    isp = info.get("isp") or "Unknown"
                    flag = country_code_to_flag(code)
                    location = (
                        f"{flag} {country}".strip() if country != "Unknown" else "Unknown"
                    )
                    prefix = f"{flag} {code}".strip() if code else country
                    if not prefix:
                        prefix = "Unknown"
                    new_name = f"{prefix} - {config['name']}"
                    updated_raw = rename_config(config["raw"], new_name)
                    self._set_row_config(item_id, updated_raw)
                    if not self.stop_event.is_set():
                        self.ui_queue.put(
                            (
                                "update_row",
                                {
                                    "item_id": item_id,
                                    "quality": quality,
                                    "speed": speed_value,
                                    "location": location,
                                    "isp": isp,
                                    "status": _bi("Healthy", "سالم"),
                                },
                            )
                        )
                    return {"passed": True, "config": config, "raw": updated_raw}
                if not self.stop_event.is_set():
                    self.ui_queue.put(
                        (
                            "update_row",
                            {
                                "item_id": item_id,
                                "quality": quality,
                                "speed": speed_value,
                                "status": _bi("Dead (Too slow)", "مرده (خیلی کند)"),
                            },
                        )
                    )
                return {"passed": False, "config": config}
            if not self.stop_event.is_set():
                self.ui_queue.put(
                    (
                        "update_row",
                        {
                            "item_id": item_id,
                            "speed": "-",
                            "status": _bi("Dead (Test failed)", "مرده (تست ناموفق)"),
                        },
                    )
                )
        except Exception:
            if not self.stop_event.is_set():
                self.ui_queue.put(
                    (
                        "update_row",
                        {
                            "item_id": item_id,
                            "speed": "-",
                            "status": _bi("Dead (Test failed)", "مرده (تست ناموفق)"),
                        },
                    )
                )
        return {"passed": False, "config": config}

    def _on_tree_right_click(self, event):
        item_id = self.tree.identify_row(event.y)
        if not item_id:
            return
        self.tree.selection_set(item_id)
        try:
            self.tree_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.tree_menu.grab_release()

    def copy_selected_config(self):
        selection = self.tree.selection()
        if not selection:
            return
        item_id = selection[0]
        raw = self._get_row_config(item_id)
        if not raw:
            self.set_status(_bi("No config available for this row.", "کانفیگی برای این ردیف موجود نیست."))
            return
        self.clipboard_clear()
        self.clipboard_append(raw)
        self.set_status(_bi("Config copied to clipboard.", "کانفیگ در کلیپ‌بورد کپی شد."))

    def copy_result(self):
        if self.output_is_placeholder:
            return
        content = self.result_box.get("1.0", "end").strip()
        if not content:
            return
        self.clipboard_clear()
        self.clipboard_append(content)
        self.set_status(
            _bi(
                "Healthy subscription copied to clipboard.",
                "اشتراک سالم در کلیپ‌بورد کپی شد.",
            )
        )

    def save_result(self):
        if self.output_is_placeholder:
            return
        content = self.result_box.get("1.0", "end").strip()
        if not content:
            return
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[(_bi("Text Files", "فایل‌های متنی"), "*.txt")],
        )
        if not file_path:
            return
        try:
            with open(file_path, "w", encoding="utf-8") as handle:
                handle.write(content)
                if self.output_mode_key == OUTPUT_MODE_PLAIN and content:
                    handle.write("\n")
            self.set_status(_bi("Saved successfully.", "با موفقیت ذخیره شد."))
        except OSError as exc:
            self.ui_queue.put(
                (
                    "error",
                    _bi(
                        f"Failed to save file: {exc}",
                        f"ذخیره فایل ناموفق بود: {exc}",
                    ),
                )
            )

    def _finish(self):
        self.stop_event.clear()
        self.is_running = False
        self._terminate_active_processes()
        self.set_running_state(False)


class AboutWindow(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title(_bi("SubCleaner - About", "ساب‌کلینر - درباره"))
        self.geometry("450x550")
        self.grab_set()

        self.font_title = ctk.CTkFont(family=_ui_font_family(), size=16, weight="bold")
        self.font_body = ctk.CTkFont(family=_ui_font_family(), size=12, weight="normal")

        self._build_ui()

    def _build_ui(self):
        header = ctk.CTkLabel(
            self,
            text=_bi(f"SubCleaner v{APP_VERSION}", f"ساب‌کلینر نسخه {APP_VERSION}"),
            font=self.font_title,
        )
        header.pack(anchor="w", padx=16, pady=(16, 8))

        info_block = ctk.CTkLabel(
            self,
            text=_bi(
                """SubCleaner | Smart V2Ray Subscription Refiner
Version: 1.0.0
Developer: Vidson313""",
                """ساب‌کلینر | ابزار پیشرفته بررسی و پاکسازی سابسکریپشن‌های V2Ray
نسخه: 1.0.0
توسعه‌دهنده: Vidson313""",
            ),
            wraplength=410,
            justify="left",
            font=self.font_body,
        )
        info_block.pack(anchor="w", padx=16, pady=(0, 10))

        github_label = ctk.CTkLabel(
            self,
            text=_bi("GitHub: vidson313", "گیت‌هاب: vidson313"),
            font=self.font_body,
            cursor="hand2",
        )
        github_label.pack(anchor="w", padx=16, pady=(0, 10))
        github_label.bind("<Button-1>", lambda _e: webbrowser.open("https://github.com/vidson313"))

        about_title = ctk.CTkLabel(
            self,
            text=_bi("About this project:", "درباره این پروژه:"),
            font=self.font_title,
        )
        about_title.pack(anchor="w", padx=16, pady=(4, 4))

        about_text = ctk.CTkLabel(
            self,
            text=_bi(
                "SubCleaner is designed to optimize and intelligently manage V2Ray subscription links. "
                "It helps users identify the most stable and fastest configs among many and build a personalized list.",
                "هدف SubCleaner بهینه‌سازی و مدیریت هوشمند لینک‌های سابسکریپشن V2Ray است. "
                "این ابزار به کاربران کمک می‌کند تا از میان تعداد بسیاری کانفیگ، پایدارترین و سریع‌ترین‌ها را شناسایی کنند "
                "و یک لیست شخصی‌سازی‌شده بسازند.",
            ),
            wraplength=410,
            justify="left",
            font=self.font_body,
        )
        about_text.pack(anchor="w", padx=16, pady=(0, 10))

        features_title = ctk.CTkLabel(
            self,
            text=_bi("Key features:", "ویژگی‌های کلیدی:"),
            font=self.font_title,
        )
        features_title.pack(anchor="w", padx=16, pady=(4, 4))

        features_text = ctk.CTkLabel(
            self,
            text=_bi(
                """✓ Real speed & ping testing: accurate connectivity and download speed checks using the powerful Xray core.
✓ Smart duplicate removal: detects and removes similar configs based on IP and Port to keep a clean list.
✓ Service access detection: live checks for access to restricted platforms like YouTube and ChatGPT.
✓ Quality-based filtering: set a minimum speed to automatically keep the best configs.
✓ Standard output: export as Plain Text or Base64 for all clients.""",
                """✓ تست سرعت و پینگ واقعی: بررسی دقیق اتصال و سرعت دانلود با استفاده از هسته قدرتمند Xray.
✓ حذف هوشمند تکراری‌ها: شناسایی و حذف کانفیگ‌های مشابه بر اساس IP و Port برای حفظ لیست تمیز و مرتب.
✓ بررسی دسترسی به سرویس‌ها: تست زنده برای دسترسی به پلتفرم‌های محدود مانند YouTube و ChatGPT.
✓ فیلتر بر اساس کیفیت: تنظیم حداقل سرعت برای نگه‌داشتن خودکار بهترین کانفیگ‌ها.
✓ خروجی استاندارد: تولید خروجی به صورت متن ساده (Plain Text) یا Base64 برای همه کلاینت‌ها.""",
            ),
            wraplength=410,
            justify="left",
            font=self.font_body,
        )
        features_text.pack(anchor="w", padx=16, pady=(0, 12))

        transparency = ctk.CTkLabel(
            self,
            text=_bi(
                "Transparency: Tests use google.com/generate_204, speed.cloudflare.com, and ip-api.com.",
                "شفافیت: تست‌ها از google.com/generate_204 و speed.cloudflare.com و ip-api.com استفاده می‌کنند.",
            ),
            wraplength=410,
            justify="left",
            font=self.font_body,
        )
        transparency.pack(anchor="w", padx=16, pady=(4, 12))

        donate_header = ctk.CTkLabel(
            self, text=_bi("Support / Donate", "حمایت / دونیت"), font=self.font_title
        )
        donate_header.pack(anchor="w", padx=16, pady=(8, 6))

        donate_desc = ctk.CTkLabel(
            self,
            text=_bi("Support the project with crypto:", "حمایت از پروژه با رمزارز:"),
            font=self.font_body,
        )
        donate_desc.pack(anchor="w", padx=16, pady=(0, 8))

        donate_frame = ctk.CTkFrame(self)
        donate_frame.pack(fill="x", padx=16, pady=(0, 16))

        self._add_wallet_row(donate_frame, "USDT (TRC20)", "YOUR_USDT_TRC20_ADDRESS")
        self._add_wallet_row(donate_frame, "TRX (Tron)", "YOUR_TRX_ADDRESS")
        self._add_wallet_row(donate_frame, "BTC", "YOUR_BTC_ADDRESS")

    def _add_info_row(self, parent, label, value, link, wraplength=None):
        row = ctk.CTkFrame(parent)
        row.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(
            row, text=f"{label}:", width=110, anchor="w", font=self.font_body
        ).pack(side="left")
        value_label = ctk.CTkLabel(
            row, text=value, anchor="w", wraplength=wraplength or 0, font=self.font_body
        )
        value_label.pack(side="left", padx=8, expand=True, fill="x")
        if link:
            value_label.configure(cursor="hand2")
            value_label.bind("<Button-1>", lambda _e, url=link: webbrowser.open(url))

    def _get_xray_info(self) -> str:
        if not os.path.exists(XRAY_PATH):
            return _bi("Not found", "یافت نشد")
        try:
            modified = time.strftime(
                "%Y-%m-%d", time.localtime(os.path.getmtime(XRAY_PATH))
            )
        except OSError:
            modified = _bi("Unknown", "نامشخص")
        try:
            hasher = hashlib.sha256()
            with open(XRAY_PATH, "rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    hasher.update(chunk)
            digest = hasher.hexdigest()
        except OSError:
            digest = _bi("Unavailable", "ناموجود")
        return _bi(
            f"Modified {modified}, SHA256 {digest}",
            f"ویرایش {modified}، SHA256 {digest}",
        )

    def _add_wallet_row(self, parent, coin, address):
        row = ctk.CTkFrame(parent)
        row.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(row, text=f"{coin}:", width=110, anchor="w").pack(side="left")
        addr_label = ctk.CTkLabel(row, text=address, anchor="w")
        addr_label.pack(side="left", padx=8, expand=True, fill="x")
        copy_button = ctk.CTkButton(row, text=_bi("Copy", "کپی"), width=70)
        copy_button.pack(side="right", padx=6)

        def do_copy():
            self.clipboard_clear()
            self.clipboard_append(address)
            copy_button.configure(text=_bi("Copied!", "کپی شد!"))
            self.after(1000, lambda: copy_button.configure(text=_bi("Copy", "کپی")))

        copy_button.configure(command=do_copy)


if __name__ == "__main__":
    app = App()
    app.mainloop()
