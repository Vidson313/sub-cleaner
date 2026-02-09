import base64
import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, quote, unquote, urlparse

import customtkinter as ctk
import requests
from tkinter import filedialog, messagebox, ttk

XRAY_PATH = os.path.join(os.path.dirname(__file__), "xray.exe")
PING_URL = "http://www.google.com/generate_204"
SPEED_URL = "http://speed.cloudflare.com/__down?bytes=5000000"
IP_INFO_URL = "http://ip-api.com/json/?fields=status,country,countryCode,isp,message"


def _b64_decode(data: str) -> bytes:
    data = data.strip()
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def decode_subscription(text: str) -> str:
    raw = (text or "").strip()
    if not raw:
        raise ValueError("Subscription content is empty.")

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


def run_xray_test(outbound: dict, local_port: int, test_func):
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
        time.sleep(0.5)
        return test_func(local_port)
    finally:
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
        try:
            os.remove(config_path)
        except OSError:
            pass


def connectivity_test(outbound: dict, local_port: int, timeout: int, test_url: str) -> tuple[bool, float | None]:
    def _test(port: int):
        proxies = {
            "http": f"socks5h://127.0.0.1:{port}",
            "https": f"socks5h://127.0.0.1:{port}",
        }
        start = time.time()
        response = requests.get(test_url, proxies=proxies, timeout=timeout)
        if response.status_code == 204:
            return True, (time.time() - start) * 1000
        return False, None

    return run_xray_test(outbound, local_port, _test)


def speed_and_geo_test(
    outbound: dict,
    local_port: int,
    timeout: int,
    min_speed: float,
    geo_timeout: int,
) -> tuple[float | None, dict | None]:
    def _test(port: int):
        proxy_url = f"socks5h://127.0.0.1:{port}"
        proxies = {"http": proxy_url, "https": proxy_url}
        start = time.time()
        total_bytes = 0
        with requests.get(SPEED_URL, proxies=proxies, timeout=timeout, stream=True) as resp:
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

    return run_xray_test(outbound, local_port, _test)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.title("SubCleaner - V2Ray Subscription Refiner")
        self.geometry("1020x760")

        self.stop_event = threading.Event()
        self.ui_queue = queue.Queue()
        self.worker_thread = None
        self.healthy_configs: list[str] = []

        self.ping_timeout = 5
        self.download_timeout = 10
        self.phase1_threads = 20
        self.test_url = PING_URL

        self.output_mode = ctk.StringVar(value="Plain List")
        self.min_speed_var = ctk.DoubleVar(value=2.0)
        self.phase2_threads_var = ctk.IntVar(value=1)

        self._build_ui()
        self.after(100, self.process_ui_queue)

    def _build_ui(self):
        top_frame = ctk.CTkFrame(self)
        top_frame.pack(fill="x", padx=16, pady=12)

        url_label = ctk.CTkLabel(top_frame, text="Subscription URL")
        url_label.grid(row=0, column=0, sticky="w", padx=8, pady=4)
        self.url_entry = ctk.CTkEntry(top_frame, width=600)
        self.url_entry.grid(row=0, column=1, sticky="we", padx=8, pady=4)

        self.min_speed_label = ctk.CTkLabel(top_frame, text="Minimum Speed: 2.00 MB/s")
        self.min_speed_label.grid(row=1, column=0, sticky="w", padx=8, pady=4)
        self.min_speed_slider = ctk.CTkSlider(
            top_frame,
            from_=0.05,
            to=20.0,
            number_of_steps=199,
            variable=self.min_speed_var,
            command=self._update_min_speed_label,
        )
        self.min_speed_slider.grid(row=1, column=1, sticky="we", padx=8, pady=4)

        self.phase2_label = ctk.CTkLabel(top_frame, text="Phase 2 Concurrency: 1")
        self.phase2_label.grid(row=2, column=0, sticky="w", padx=8, pady=4)
        self.phase2_slider = ctk.CTkSlider(
            top_frame,
            from_=1,
            to=5,
            number_of_steps=4,
            variable=self.phase2_threads_var,
            command=self._update_phase2_label,
        )
        self.phase2_slider.grid(row=2, column=1, sticky="we", padx=8, pady=4)

        self.start_button = ctk.CTkButton(top_frame, text="Start Test", command=self.start_tests)
        self.start_button.grid(row=0, column=2, rowspan=2, padx=8, pady=4)
        self.stop_button = ctk.CTkButton(
            top_frame, text="Stop", command=self.stop_tests, state="disabled"
        )
        self.stop_button.grid(row=0, column=3, rowspan=2, padx=8, pady=4)
        self.settings_button = ctk.CTkButton(
            top_frame, text="Settings ??", command=self.open_settings
        )
        self.settings_button.grid(row=0, column=4, rowspan=2, padx=8, pady=4)
        self.about_button = ctk.CTkButton(
            top_frame,
            text="About / Donate ❤️",
            command=self.open_about,
            fg_color="#8A6F00",
            hover_color="#6E5900",
        )
        self.about_button.grid(row=0, column=5, rowspan=2, padx=8, pady=4)

        top_frame.columnconfigure(1, weight=1)

        table_frame = ctk.CTkFrame(self)
        table_frame.pack(fill="both", expand=True, padx=16, pady=8)

        tree_container = ctk.CTkFrame(table_frame)
        tree_container.pack(fill="both", expand=True, padx=8, pady=8)
        tree_container.columnconfigure(0, weight=1)
        tree_container.rowconfigure(0, weight=1)

        columns = ("name", "ping", "speed", "location", "isp", "status")
        self.tree = ttk.Treeview(tree_container, columns=columns, show="headings", height=12)
        self.tree.heading("name", text="Config Name")
        self.tree.heading("ping", text="Ping")
        self.tree.heading("speed", text="Speed")
        self.tree.heading("location", text="Location")
        self.tree.heading("isp", text="ISP")
        self.tree.heading("status", text="Status")
        self.tree.column("name", width=420)
        self.tree.column("ping", width=100, anchor="center")
        self.tree.column("speed", width=120, anchor="center")
        self.tree.column("location", width=120, anchor="center")
        self.tree.column("isp", width=180, anchor="center")
        self.tree.column("status", width=140, anchor="center")
        self.tree.grid(row=0, column=0, sticky="nsew")

        self.tree_scrollbar = ttk.Scrollbar(
            tree_container, orient="vertical", command=self.tree.yview
        )
        self.tree_scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=self.tree_scrollbar.set)

        self.progress = ctk.CTkProgressBar(self)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=16, pady=8)

        result_frame = ctk.CTkFrame(self)
        result_frame.pack(fill="both", expand=True, padx=16, pady=8)

        self.output_toggle = ctk.CTkSegmentedButton(
            result_frame,
            values=["Plain List", "Base64 Sub"],
            variable=self.output_mode,
            command=lambda _: self.refresh_output(),
        )
        self.output_toggle.set("Plain List")
        self.output_toggle.pack(anchor="w", padx=8, pady=6)

        self.result_box = ctk.CTkTextbox(result_frame, height=150)
        self.result_box.pack(fill="both", expand=True, padx=8, pady=4)

        buttons_frame = ctk.CTkFrame(result_frame)
        buttons_frame.pack(fill="x", padx=8, pady=4)
        self.copy_button = ctk.CTkButton(
            buttons_frame, text="Copy Healthy Sub", command=self.copy_result
        )
        self.copy_button.pack(side="left", padx=6)
        self.save_button = ctk.CTkButton(
            buttons_frame, text="Save to File", command=self.save_result
        )
        self.save_button.pack(side="left", padx=6)

    def _update_min_speed_label(self, value=None):
        speed = float(self.min_speed_var.get())
        if speed < 1.0:
            kbps = speed * 1024
            self.min_speed_label.configure(text=f"Minimum Speed: {kbps:.0f} KB/s")
        else:
            self.min_speed_label.configure(text=f"Minimum Speed: {speed:.2f} MB/s")

    def _update_phase2_label(self, value=None):
        threads = int(round(self.phase2_threads_var.get()))
        self.phase2_threads_var.set(threads)
        self.phase2_label.configure(text=f"Phase 2 Concurrency: {threads}")

    def open_settings(self):
        window = ctk.CTkToplevel(self)
        window.title("SubCleaner - Settings")
        window.geometry("420x320")
        window.grab_set()

        fields = [
            ("Ping Timeout (s)", str(self.ping_timeout)),
            ("Download Timeout (s)", str(self.download_timeout)),
            ("Phase 1 Threads", str(self.phase1_threads)),
            ("Test URL", self.test_url),
        ]

        entries = {}
        for idx, (label, value) in enumerate(fields):
            ctk.CTkLabel(window, text=label).grid(row=idx, column=0, sticky="w", padx=12, pady=8)
            entry = ctk.CTkEntry(window, width=220)
            entry.insert(0, value)
            entry.grid(row=idx, column=1, sticky="we", padx=12, pady=8)
            entries[label] = entry

        window.columnconfigure(1, weight=1)

        def save_settings():
            try:
                ping_timeout = int(float(entries["Ping Timeout (s)"].get().strip()))
                download_timeout = int(float(entries["Download Timeout (s)"].get().strip()))
                phase1_threads = int(entries["Phase 1 Threads"].get().strip())
                test_url = entries["Test URL"].get().strip() or PING_URL
                if ping_timeout <= 0 or download_timeout <= 0 or phase1_threads <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Error", "Please enter valid positive numbers.")
                return

            self.ping_timeout = ping_timeout
            self.download_timeout = download_timeout
            self.phase1_threads = phase1_threads
            self.test_url = test_url
            window.destroy()

        button_frame = ctk.CTkFrame(window)
        button_frame.grid(row=len(fields), column=0, columnspan=2, pady=12)
        ctk.CTkButton(button_frame, text="Save", command=save_settings).pack(side="left", padx=8)
        ctk.CTkButton(button_frame, text="Cancel", command=window.destroy).pack(side="left", padx=8)

    def open_about(self):
        AboutWindow(self)

    def process_ui_queue(self):
        try:
            while True:
                action, payload = self.ui_queue.get_nowait()
                if action == "init_rows":
                    rows = {}
                    for config in payload["configs"]:
                        item_id = self.tree.insert(
                            "", "end", values=(config["name"], "-", "-", "-", "-", "Queued")
                        )
                        rows[config["id"]] = item_id
                    payload["rows"].update(rows)
                    payload["event"].set()
                elif action == "update_row":
                    self._update_row(**payload)
                elif action == "progress":
                    self.progress.set(payload)
                elif action == "result":
                    self.result_box.delete("1.0", "end")
                    self.result_box.insert("end", payload)
                elif action == "healthy":
                    self.healthy_configs = payload
                    self.refresh_output()
                elif action == "status":
                    messagebox.showinfo("Info", payload)
                elif action == "error":
                    messagebox.showerror("Error", payload)
        except queue.Empty:
            pass

        self.after(100, self.process_ui_queue)

    def _update_row(self, item_id, ping=None, speed=None, location=None, isp=None, status=None):
        values = list(self.tree.item(item_id, "values"))
        if ping is not None:
            values[1] = ping
        if speed is not None:
            values[2] = speed
        if location is not None:
            values[3] = location
        if isp is not None:
            values[4] = isp
        if status is not None:
            values[5] = status
        self.tree.item(item_id, values=values)

    def refresh_output(self):
        if self.output_mode.get() == "Plain List":
            output = "\n".join(self.healthy_configs)
        else:
            data = "\n".join(self.healthy_configs)
            output = base64.b64encode(data.encode("utf-8")).decode("utf-8") if data else ""
        self.result_box.delete("1.0", "end")
        self.result_box.insert("end", output)

    def start_tests(self):
        if self.worker_thread and self.worker_thread.is_alive():
            return

        if not os.path.exists(XRAY_PATH):
            messagebox.showerror("Error", "xray.exe not found in the app folder.")
            return

        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a subscription URL.")
            return

        min_speed = float(self.min_speed_var.get())
        if min_speed <= 0:
            messagebox.showerror("Error", "Minimum speed must be positive.")
            return

        self.stop_event.clear()
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.result_box.delete("1.0", "end")
        self.progress.set(0)
        self.tree.delete(*self.tree.get_children())
        self.healthy_configs = []

        self.worker_thread = threading.Thread(
            target=self.run_pipeline, args=(url, min_speed), daemon=True
        )
        self.worker_thread.start()

    def stop_tests(self):
        self.stop_event.set()
        self.stop_button.configure(state="disabled")

    def run_pipeline(self, url: str, min_speed: float):
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
        except Exception as exc:
            self.ui_queue.put(("error", f"Failed to download subscription: {exc}"))
            self._finish()
            return

        try:
            decoded = decode_subscription(response.text)
        except ValueError as exc:
            self.ui_queue.put(("error", str(exc)))
            self._finish()
            return

        configs = parse_subscription(decoded)
        if not configs:
            self.ui_queue.put(("error", "No valid configs found in subscription."))
            self._finish()
            return

        rows = {}
        rows_ready = threading.Event()
        self.ui_queue.put(("init_rows", {"configs": configs, "rows": rows, "event": rows_ready}))
        rows_ready.wait()

        total_steps = len(configs) * 2
        completed_steps = 0
        healthy = []
        phase2_candidates = []

        def update_progress(delta=1):
            nonlocal completed_steps
            completed_steps += delta
            self.ui_queue.put(("progress", completed_steps / total_steps))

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
                                "status": "Unsupported",
                            },
                        )
                    )
                    update_progress(delta=2)
                    continue
                port = base_port + index
                futures.append(
                    executor.submit(self._phase1_task, config, outbound, port, rows)
                )

            for future in futures:
                if self.stop_event.is_set():
                    break
                result = future.result()
                if result["passed"]:
                    phase2_candidates.append(result)
                    update_progress()
                else:
                    update_progress(delta=2)

        if self.stop_event.is_set():
            self.ui_queue.put(("status", "Testing stopped by user."))
            self._finish()
            return

        phase2_workers = max(1, int(self.phase2_threads_var.get()))
        base_port = 11800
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
                if res["passed"]:
                    healthy.append(res)
                update_progress()

        if self.stop_event.is_set():
            self.ui_queue.put(("status", "Testing stopped by user."))
            self._finish()
            return

        healthy_raw = [item["raw"] for item in healthy]
        self.ui_queue.put(("healthy", healthy_raw))
        self.ui_queue.put(("status", f"Finished. Healthy configs: {len(healthy)}"))
        self._finish()

    def _phase1_task(self, config, outbound, port, rows):
        item_id = rows[config["id"]]
        try:
            passed, ping = connectivity_test(
                outbound, port, timeout=self.ping_timeout, test_url=self.test_url
            )
            if passed:
                ping_value = f"{int(ping)} ms" if ping else "-"
                self.ui_queue.put(
                    (
                        "update_row",
                        {
                            "item_id": item_id,
                            "ping": ping_value,
                            "status": "Phase1 OK",
                        },
                    )
                )
                return {"passed": True, "config": config, "outbound": outbound}
            self.ui_queue.put(
                (
                    "update_row",
                    {"item_id": item_id, "ping": "-", "status": "Dead"},
                )
            )
        except Exception:
            self.ui_queue.put(
                (
                    "update_row",
                    {"item_id": item_id, "ping": "-", "status": "Dead"},
                )
            )
        return {"passed": False, "config": config}

    def _phase2_task(self, result, port, rows, min_speed):
        config = result["config"]
        outbound = result["outbound"]
        item_id = rows[config["id"]]
        try:
            speed, info = speed_and_geo_test(
                outbound,
                port,
                timeout=self.download_timeout,
                min_speed=min_speed,
                geo_timeout=5,
            )
            if speed is not None:
                speed_value = f"{speed:.2f} MB/s"
                if speed >= min_speed:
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
                    self.ui_queue.put(
                        (
                            "update_row",
                            {
                                "item_id": item_id,
                                "speed": speed_value,
                                "location": location,
                                "isp": isp,
                                "status": "Healthy",
                            },
                        )
                    )
                    return {"passed": True, "config": config, "raw": updated_raw}
                self.ui_queue.put(
                    (
                        "update_row",
                        {
                            "item_id": item_id,
                            "speed": speed_value,
                            "status": "Too Slow",
                        },
                    )
                )
                return {"passed": False, "config": config}
            self.ui_queue.put(
                (
                    "update_row",
                    {"item_id": item_id, "speed": "-", "status": "Failed"},
                )
            )
        except Exception:
            self.ui_queue.put(
                (
                    "update_row",
                    {"item_id": item_id, "speed": "-", "status": "Failed"},
                )
            )
        return {"passed": False, "config": config}

    def copy_result(self):
        content = self.result_box.get("1.0", "end").strip()
        if not content:
            return
        self.clipboard_clear()
        self.clipboard_append(content)
        self.ui_queue.put(("status", "Healthy subscription copied to clipboard."))

    def save_result(self):
        content = self.result_box.get("1.0", "end").strip()
        if not content:
            return
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text Files", "*.txt")]
        )
        if not file_path:
            return
        try:
            with open(file_path, "w", encoding="utf-8") as handle:
                handle.write(content)
                if self.output_mode.get() == "Plain List" and content:
                    handle.write("\n")
            self.ui_queue.put(("status", "Saved successfully."))
        except OSError as exc:
            self.ui_queue.put(("error", f"Failed to save file: {exc}"))

    def _finish(self):
        self.stop_event.clear()
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")


class AboutWindow(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("SubCleaner - About")
        self.geometry("450x550")
        self.grab_set()

        self._build_ui()

    def _build_ui(self):
        header = ctk.CTkLabel(self, text="SubCleaner v1.0", font=ctk.CTkFont(size=16))
        header.pack(anchor="w", padx=16, pady=(16, 8))

        description = ctk.CTkLabel(
            self,
            text="The ultimate tool to clean, test, and optimize your V2Ray subscriptions.",
            wraplength=410,
            justify="left",
        )
        description.pack(anchor="w", padx=16, pady=(0, 12))

        info_frame = ctk.CTkFrame(self)
        info_frame.pack(fill="x", padx=16, pady=(0, 12))

        self._add_info_row(info_frame, "Developer", "Vidson Seraj", None)
        self._add_info_row(info_frame, "Email", "vidson313@gmail.com", "mailto:vidson313@gmail.com")
        self._add_info_row(info_frame, "Telegram", "@mhmd.seraj", "https://t.me/mhmd_seraj")
        self._add_info_row(info_frame, "Instagram", "@mhmd.seraj", "https://instagram.com/mhmd.seraj")
        self._add_info_row(info_frame, "GitHub", "vidson313", "https://github.com/vidson313")

        donate_header = ctk.CTkLabel(self, text="Support / Donate ☕", font=ctk.CTkFont(size=16))
        donate_header.pack(anchor="w", padx=16, pady=(8, 6))

        donate_desc = ctk.CTkLabel(self, text="Support the project with crypto:")
        donate_desc.pack(anchor="w", padx=16, pady=(0, 8))

        donate_frame = ctk.CTkFrame(self)
        donate_frame.pack(fill="x", padx=16, pady=(0, 16))

        self._add_wallet_row(donate_frame, "USDT (TRC20)", "YOUR_USDT_TRC20_ADDRESS")
        self._add_wallet_row(donate_frame, "TRX (Tron)", "YOUR_TRX_ADDRESS")
        self._add_wallet_row(donate_frame, "BTC", "YOUR_BTC_ADDRESS")

    def _add_info_row(self, parent, label, value, link):
        row = ctk.CTkFrame(parent)
        row.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(row, text=f"{label}:", width=110, anchor="w").pack(side="left")
        value_label = ctk.CTkLabel(row, text=value, anchor="w")
        value_label.pack(side="left", padx=8, expand=True, fill="x")
        if link:
            value_label.configure(cursor="hand2")
            value_label.bind("<Button-1>", lambda _e, url=link: webbrowser.open(url))

    def _add_wallet_row(self, parent, coin, address):
        row = ctk.CTkFrame(parent)
        row.pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(row, text=f"{coin}:", width=110, anchor="w").pack(side="left")
        addr_label = ctk.CTkLabel(row, text=address, anchor="w")
        addr_label.pack(side="left", padx=8, expand=True, fill="x")
        copy_button = ctk.CTkButton(row, text="Copy", width=70)
        copy_button.pack(side="right", padx=6)

        def do_copy():
            self.clipboard_clear()
            self.clipboard_append(address)
            copy_button.configure(text="Copied!")
            self.after(1000, lambda: copy_button.configure(text="Copy"))

        copy_button.configure(command=do_copy)


if __name__ == "__main__":
    app = App()
    app.mainloop()
