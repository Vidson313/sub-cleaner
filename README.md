<div align="center">

# 🧹 SubCleaner

**Smart V2Ray Subscription Refiner**

[![License: MPL 2.0](https://img.shields.io/badge/License-MPL%202.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/downloads/)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows-0078D7.svg)](https://www.microsoft.com/windows)
[![GUI: CustomTkinter](https://img.shields.io/badge/GUI-CustomTkinter-3B82F6.svg)](https://github.com/TomSchimansky/CustomTkinter)

<p>
  <strong>🇬🇧 English</strong> · <strong>🇮🇷 فارسی (Persian)</strong> — Fully bilingual UI with RTL support
</p>

<p>
  Filter dead, slow, and unstable configs from your V2Ray subscriptions.<br>
  Keep only the healthy ones — powered by <strong>Xray-core</strong> real-time testing.
</p>

![SubCleaner Banner](https://via.placeholder.com/800x200?text=SubCleaner+-+Smart+V2Ray+Subscription+Refiner)

</div>

---

## 📖 Table of Contents

- [🧹 SubCleaner](#-subcleaner)
  - [📖 Table of Contents](#-table-of-contents)
  - [✨ Features](#-features)
  - [🧠 How It Works](#-how-it-works)
    - [Phase 1 — Connectivity Test (Fast Sieve)](#phase-1--connectivity-test-fast-sieve)
    - [Phase 2 — Throughput Test (Heavy Test)](#phase-2--throughput-test-heavy-test)
    - [Output](#output)
  - [📸 Screenshots](#-screenshots)
  - [⚡ Quick Start](#-quick-start)
  - [🔧 Installation](#-installation)
    - [Prerequisites](#prerequisites)
    - [Clone \& Setup](#clone--setup)
    - [Dependencies](#dependencies)
  - [🚀 Usage](#-usage)
    - [Running from Source](#running-from-source)
    - [Input Modes](#input-modes)
    - [Workflow](#workflow)
    - [Output Modes](#output-modes)
  - [⚙️ Settings](#️-settings)
    - [Advanced Mode](#advanced-mode)
  - [📁 Project Structure](#-project-structure)
  - [🛠️ Tech Stack](#️-tech-stack)
  - [📦 Building the EXE \& Installer](#-building-the-exe--installer)
    - [Option A: Automated Build (Recommended)](#option-a-automated-build-recommended)
    - [Option B: Manual Build](#option-b-manual-build)
  - [🤝 Contributing](#-contributing)
  - [📄 License](#-license)
  - [💬 Contact](#-contact)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🔍 **Two-Phase Testing** | Phase 1: Fast connectivity sieve → Phase 2: Real throughput speed test |
| 🏷️ **Quality Grading** | Automatic A/B/C quality labels based on speed & ping thresholds |
| 🌐 **Geo & ISP Detection** | Country flag 🇩🇪, ISP name, and location via `ip-api.com` |
| 🧹 **Smart Deduplication** | Removes duplicate configs by IP/Port to keep a clean list |
| 🔄 **Bilingual UI** | Full English 🇬🇧 / Persian 🇮🇷 support with RTL layout and Peyda fonts |
| 📋 **Dual Input Modes** | Subscription URL download or direct paste of config links |
| 📤 **Dual Output Modes** | Plain text list or Base64 subscription payload |
| ⚡ **Concurrency Control** | High concurrency for ping tests, low/serial for speed tests |
| 🛡️ **Fail Policies** | Strict, Balanced, or Lenient — control how unstable configs are handled |
| 🔄 **Retry Logic** | Configurable retries with delay for connectivity checks |
| 💾 **Persistent Settings** | All preferences saved to `%APPDATA%/SubCleaner/settings.json` |
| 📊 **Real-Time Results Table** | Sortable columns: Quality, Name, Ping, Speed, Location, ISP, Status |
| 🎯 **Right-Click Copy** | Copy any individual config directly from the results table |
| 📱 **QR Code Support** | Optional QR code generation for wallet/donation addresses |

---

## 🧠 How It Works

SubCleaner uses a **two-phase pipeline** to ensure stability and accuracy:

### Phase 1 — Connectivity Test (Fast Sieve)

> **Goal:** Quickly discard dead servers.

- Spawns an **Xray-core** process per config with a unique local SOCKS5 port
- Sends a request to `http://www.google.com/generate_204` through the proxy
- **High concurrency** (default: 10 threads) — just a ping, won't saturate bandwidth
- **Short timeout** (default: 5 seconds)
- Result: `Alive` → pass to Phase 2 · `Dead` → discard · `Unstable` → optional keep

### Phase 2 — Throughput Test (Heavy Test)

> **Goal:** Measure actual download speed and filter slow configs.

- Downloads through Cloudflare over HTTPS, with an OVH HTTPS fallback if the
  primary endpoint is unavailable
- **Low concurrency** (1–2 threads) — prevents false negatives from bandwidth saturation
- **Medium timeout** (default: 10 seconds)
- **Warmup phase** — optional initial small download to establish the connection
- Threshold: user-defined minimum speed (default: 2 MB/s)
- Result: `Healthy` → keep · `Too slow` → discard

### Output

- Healthy configs are encoded back into a Base64 subscription string
- Available as **Plain Text** or **Base64** — ready to paste into any V2Ray client

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  Input: Sub  │────▶│ Phase 1:     │────▶│ Phase 2:     │
│  Link/Paste  │     │ Connectivity │     │ Speed Test   │
└──────────────┘     └──────────────┘     └──────────────┘
                                                │
                                    ┌────────────▼────────────┐
                                    │  Output: Healthy Sub    │
                                    │  (Plain / Base64)       │
                                    └─────────────────────────┘
```

---

## 📸 Screenshots

> *Screenshots will be added here — the dark-themed UI features a modern dashboard with a sortable results table, progress bar, and output panel.*

---

## ⚡ Quick Start

The easiest way to get started is to use the pre-built executable:

1. **Download** the latest release from the [Releases page](https://github.com/vidson313/sub-cleaner/releases)
2. **Extract** the ZIP file to any folder
3. **Run** `SubCleaner.exe` — no installation required

> ⚠️ The release ZIP includes `xray.exe`, `geoip.dat`, and `geosite.dat` — they must remain in the same folder as the executable.

---

## 🔧 Installation

### Prerequisites

- **Windows 10/11**
- **Python 3.10+** (for running from source)
- **Xray-core binary** — must be downloaded separately (see below)

### Clone & Setup

```bash
# Clone the repository
git clone https://github.com/vidson313/sub-cleaner.git
cd sub-cleaner

# Download Xray-core binaries (required — not included in repo)
# 👉 Go to https://github.com/XTLS/Xray-core/releases
#    Download the latest Windows ZIP and extract these 3 files
#    into the project root folder:
#      • xray.exe
#      • geoip.dat
#      • geosite.dat

# Create a virtual environment (recommended)
python -m venv .venv
.venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt
```

> ⚠️ `xray.exe`, `geoip.dat`, and `geosite.dat` are **not included** in the repository due to their size. You must download them from [Xray-core Releases](https://github.com/XTLS/Xray-core/releases) and place them in the project root before running or building the app.

### Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| [`customtkinter`](requirements.txt:1) | 5.2.2 | Modern dark-themed GUI framework |
| [`requests`](requirements.txt:2) | 2.32.3 | HTTP requests for sub download & testing |
| [`pysocks`](requirements.txt:3) | 1.7.1 | SOCKS5 proxy support for connectivity tests |
| `Pillow` | *(optional)* | QR code generation in About window |
| `qrcode` | *(optional)* | QR code generation in About window |

> `Pillow` and `qrcode` are optional — the app handles their absence gracefully.

---

## 🚀 Usage

### Running from Source

```bash
python main.py
```

### Input Modes

| Mode | Description |
|------|-------------|
| **Subscription URL** | Enter a V2Ray subscription link — the app downloads and decodes it automatically |
| **Paste Configs** | Directly paste `vmess://`, `vless://`, `trojan://`, `ss://` links (one per line) |

### Workflow

1. **Enter** your subscription URL or paste config links
2. **Click** `Start Test`
3. **Watch** the two-phase pipeline in real time (progress bar + results table)
4. **Review** quality grades, ping, speed, country, and ISP for each config
5. **Copy** or **Save** the healthy subscription output

### Output Modes

| Mode | Description |
|------|-------------|
| **Plain List** | Raw config links — copy/paste into your client |
| **Base64 Sub** | Base64-encoded subscription payload — use as a subscription URL |

---

## ⚙️ Settings

Click the **Settings** button (visible in Advanced mode) to configure:

| Setting | Default | Description |
|---------|---------|-------------|
| Connectivity Timeout | 5 s | Timeout for Phase 1 ping tests |
| Speed Test Timeout | 10 s | Timeout for Phase 2 download tests |
| Phase 1 Threads | 10 | Concurrency for connectivity tests |
| Connectivity URL | `google.com/generate_204` | URL used for alive checks |
| Connectivity Fallback URL | *(empty)* | Alternate URL if primary fails |
| Connectivity Retries | 2 | Number of retry attempts |
| Retry Delay | 500 ms | Delay between retries |
| Speed Warmup Size | 256 KB | Initial warmup download before speed measurement |
| Fail Policy | Balanced | `Strict` / `Balanced` / `Lenient` — how unstable configs are treated |
| Keep Unstable | Off | Whether to retain configs that pass only sometimes |

### Advanced Mode

Toggle the **Advanced** switch to access:

- **Minimum Speed** slider (0.05–20 MB/s) — configs below this threshold are discarded
- **Speed Test Concurrency** slider (1–2) — number of parallel speed tests

All settings are **persisted** across sessions in `%APPDATA%\SubCleaner\settings.json`.

---

## 📁 Project Structure

```
sub-cleaner/
├── .gitattributes           # Git text normalization settings
├── .gitignore               # Files excluded from repository
├── main.py                  # Application entry point & full GUI logic
├── requirements.txt         # Python dependencies
├── SubCleaner.spec          # PyInstaller build spec
├── installer.iss            # Inno Setup installer script
├── build_installer.ps1      # Automated build pipeline (PyInstaller + Inno Setup)
├── LICENSE                  # Mozilla Public License 2.0
├── README.md                # This file
├── context.md               # Project design document
├── xray_no_window.ps1       # PowerShell helper: run Xray without console
├── xray_no_window.vbs       # VBS helper: run Xray without console
├── package.json             # Optional Node config (for dev tooling)
├── FONTS/
│   ├── Peyda-Regular.ttf    # Persian font (Regular)
│   ├── Peyda-Medium.ttf     # Persian font (Medium)
│   └── Peyda-Bold.ttf       # Persian font (Bold)
│
│   ── Not in repo (download separately) ──
├── xray.exe                 # ⬇ Xray-core binary (from XTLS/Xray-core releases)
├── geoip.dat                # ⬇ GeoIP database for Xray (bundled with Xray-core)
├── geosite.dat              # ⬇ GeoSite database for Xray (bundled with Xray-core)
│
│   ── Gitignored (generated locally) ──
├── build/                   # PyInstaller build artifacts (local only)
├── dist/                    # PyInstaller output EXE (local only)
├── installer_output/        # Inno Setup installer EXE (local only)
└── .venv/                   # Python virtual environment (local only)
```

> **Note:** Large binaries (`xray.exe` ~14 MB, `geoip.dat` ~5 MB, `geosite.dat` ~5 MB) and user-specific files (`best_config.txt`) are excluded from the repo via [`.gitignore`](.gitignore). See [Clone & Setup](#clone--setup) for download instructions.

---

## 🛠️ Tech Stack

| Component | Technology | Details |
|-----------|-----------|---------|
| **Language** | Python 3.10+ | Type hints, `list[dict]`, `dict | None` syntax |
| **GUI** | CustomTkinter | Dark theme, modern widgets, responsive layout |
| **Core Engine** | Xray-core | Spawned via `subprocess.Popen` with `CREATE_NO_WINDOW` |
| **Networking** | requests + PySocks | SOCKS5 proxy for all connectivity/speed tests |
| **Concurrency** | threading + ThreadPoolExecutor | Non-blocking UI + controlled parallelism |
| **Packaging** | PyInstaller + Inno Setup | Single-file EXE → professional Windows installer |
| **Fonts** | Peyda (TFamily) | Bundled Persian fonts loaded via `gdi32.AddFontResourceExW` |
| **License** | MPL 2.0 | See [`LICENSE`](LICENSE) |

---

## 📦 Building the EXE & Installer

### Option A: Automated Build (Recommended)

Use the included [`build_installer.ps1`](build_installer.ps1) PowerShell script to automate the entire pipeline:

```powershell
# Full build: PyInstaller + Inno Setup installer
.\build_installer.ps1

# Clean previous builds and rebuild
.\build_installer.ps1 -Clean

# Skip PyInstaller (if dist/SubCleaner.exe already exists)
.\build_installer.ps1 -SkipPyInstaller

# Only build the EXE (no installer)
.\build_installer.ps1 -SkipInnoSetup
```

**Prerequisites for the automated build:**
- **Inno Setup 6** — download from [jrsoftware.org](https://jrsoftware.org/isdl.php)
- **PyInstaller** — `pip install pyinstaller`
- **Xray-core files** — `xray.exe`, `geoip.dat`, `geosite.dat` in project root

The script will:
1. Verify all required files are present
2. Activate the `.venv` virtual environment
3. Run PyInstaller to create `dist/SubCleaner.exe`
4. Run Inno Setup to create `installer_output/SubCleaner_Setup_1.0.exe`

### Option B: Manual Build

<details>
<summary><strong>Build just the EXE (PyInstaller)</strong></summary>

```bash
# Install PyInstaller
pip install pyinstaller

# Build using the spec file
pyinstaller SubCleaner.spec
```

The [`SubCleaner.spec`](SubCleaner.spec) bundles `xray.exe`, `geoip.dat`, `geosite.dat`, and `FONTS/` into a single-file EXE with `console=False` (no terminal window).

</details>

<details>
<summary><strong>Build the Windows Installer (Inno Setup)</strong></summary>

1. Install [Inno Setup 6](https://jrsoftware.org/isdl.php)
2. Make sure `dist/SubCleaner.exe` exists (run PyInstaller first)
3. Compile the [`installer.iss`](installer.iss) script:

```bash
# Using Inno Setup Command Line Compiler
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
```

Or open `installer.iss` in the Inno Setup GUI IDE and click **Build → Compile**.

The installer will be output to `installer_output/SubCleaner_Setup_1.0.exe`.

**What the installer includes:**
- ✅ Start Menu & Desktop shortcuts
- ✅ License agreement page (MPL 2.0)
- ✅ Proper uninstaller with `%LOCALAPPDATA%\SubCleaner` cleanup
- ✅ Windows 10+ compatibility check
- ✅ English & Persian language support

</details>

> ⚠️ Make sure `xray.exe`, `geoip.dat`, and `geosite.dat` exist in the project root before building. Download them from [Xray-core Releases](https://github.com/XTLS/Xray-core/releases) if you haven't already.

---

## 🤝 Contributing

Contributions are welcome! To contribute:

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/my-feature`)
3. **Commit** your changes (`git commit -m 'Add my feature'`)
4. **Push** to the branch (`git push origin feature/my-feature`)
5. **Open** a Pull Request

Please ensure your code follows the existing style and includes appropriate error handling.

---

## 📄 License

This project is licensed under the **Mozilla Public License 2.0** — see the [`LICENSE`](LICENSE) file for details.

---

## 💬 Contact

<div align="center">

| Platform | Link |
|----------|------|
| 🐙 **GitHub** | [vidson313](https://github.com/vidson313) |
| 📱 **Telegram** | [@mhmd_seraj](https://t.me/mhmd_seraj) |
| 📸 **Instagram** | [@mhmd_seraj](https://instagram.com/mhmd.seraj) |

</div>

---

<div align="center">

**If you find SubCleaner useful, consider supporting the developer ❤️**

</div>

