# 🔍 SubCleaner UI/UX — Professional Review

> A critical, expert-level analysis of the SubCleaner application's user interface,
> identifying shortcomings, missing features, and areas that must be addressed
> for the app to meet professional desktop software standards.

---

## 📋 Executive Summary

SubCleaner is a functional V2Ray subscription refiner with a dark-themed CustomTkinter GUI.
While the core two-phase testing pipeline works correctly, the **user interface falls short
of professional desktop application standards** in several critical areas: architectural
monolith, accessibility, RTL support, error presentation, missing standard features,
visual inconsistencies, and user experience gaps that reduce efficiency and trust.

This document catalogs **all findings** organized by severity and category,
with actionable recommendations for each.

---

## 🏗️ 1. Architecture & Code Structure Issues

### 1.1 Monolithic Single-File Design ⛔ CRITICAL

[`main.py`](main.py) contains **3,386 lines** mixing every concern into one file:

- Protocol parsers (vmess, vless, trojan, ss)
- Xray config builders
- Network testing logic (connectivity, speed, geo)
- Process management & threading
- All UI construction & event handling
- Settings persistence
- About window & overlay
- Internationalization helpers

**Impact:** Impossible to maintain, test, or extend professionally. No unit tests can
be written against UI-entangled logic. Any UI change risks breaking core functionality.

**Recommendation:**
```
sub_cleaner/
├── core/
│   ├── parsers.py          # Protocol parsing (vmess, vless, trojan, ss)
│   ├── xray_builder.py     # Xray config generation & outbound building
│   ├── tester.py           # Connectivity & speed test logic
│   ├── process_manager.py  # Xray subprocess lifecycle
│   └── network.py          # HTTP helpers, IP info, subscription download
├── ui/
│   ├── app.py              # Main window class
│   ├── settings_dialog.py  # Settings window
│   ├── about_window.py     # About overlay/window
│   ├── result_panel.py     # Output panel component
│   ├── test_table.py       # Results treeview component
│   └── theme.py            # Colors, fonts, style constants
├── i18n/
│   ├── translations.py     # Translation dictionary & helpers
│   ├── en.py               # English strings
│   └── fa.py               # Persian strings
├── config/
│   └── settings.py         # Settings load/save logic
├── main.py                 # Entry point (5 lines)
└── tests/
    ├── test_parsers.py
    ├── test_xray_builder.py
    └── test_network.py
```

### 1.2 Global Mutable Language State ⛔ HIGH

[`CURRENT_LANG`](main.py:63) is a **global mutable variable** modified at
[`on_language_change()`](main.py:1238):

```python
global CURRENT_LANG
CURRENT_LANG = self.lang_var.get()
```

Every call to [`_bi()`](main.py:66) reads this global — fragile, not thread-safe,
and breaks if any future component reads it from a different context.

**Recommendation:** Use a language context object or pass language explicitly
to all translation calls.

### 1.3 Duplicate About Implementations ⚠️ MEDIUM

Two separate About systems exist:

1. [`_build_about_overlay()`](main.py:2357) — a slide-in overlay panel
2. [`AboutWindow`](main.py:3213) class — a separate `CTkToplevel` dialog

[`open_about()`](main.py:2314) calls `AboutWindow(self)`, making the overlay
code **dead code** that still consumes memory and complexity.

**Recommendation:** Remove one implementation entirely. The overlay approach
is more modern; remove `AboutWindow` or vice-versa, but not both.

---

## 🖥️ 2. Layout & Visual Design Issues

### 2.1 Overcrowded Top Bar ⛔ CRITICAL

The top bar (`top_frame`) packs **8 interactive controls** into a single row
across 8 columns at [`_build_ui()`](main.py:637):

| Column | Widget |
|--------|--------|
| 0 | Input mode segmented button |
| 1 | Language dropdown |
| 2 | Start Test button |
| 3 | Stop button |
| 4 | Reset button |
| 5 | Settings button |
| 6 | Advanced switch + hint label (2 rows!) |
| 7 | About button |

This creates a **cluttered, hard-to-scan** control bar. On smaller screens or
when Persian text is wider, widgets overlap or compress unpredictably.

**Recommendation:**
- Group action buttons (Start/Stop/Reset) into a distinct button group
- Move Settings and About to a toolbar or menu bar
- Separate input controls from action controls vertically or with visual dividers
- Use icon buttons (▶ ⏹ 🔄) for Start/Stop/Reset to save space

### 2.2 ttk.Treeview Theme Clash ⛔ HIGH

[`ttk.Treeview`](main.py:891) uses **native OS styling** which does not
match CustomTkinter's dark theme:

- Quality tag backgrounds are **light colors** on a dark app:
  - `quality_a`: `#e8f5e9` (light green) — [`line 915`](main.py:915)
  - `quality_b`: `#fff4e5` (light orange) — [`line 916`](main.py:916)
  - `quality_c`: `#fdecea` (light red) — [`line 917`](main.py:917)
- Native selection highlight is typically blue/white — clashes with `#111827` panels
- Scrollbar is native ttk style, not CustomTkinter styled
- Row height `24px` ([`line 887`](main.py:887)) is tight for readability

**Recommendation:**
- Use dark-compatible quality colors: `#1B3A2D` (A), `#3A2E1B` (B), `#3A1B1B` (C)
- Apply `theme_use("clam")` and customize Treeview styles for dark mode
- Use `ctk.CTkScrollbar` instead of `ttk.Scrollbar`
- Increase row height to `28-32px` for better readability
- Add quality badges with emoji or icons: 🟢 🟡 🔴

### 2.3 No Iconography ⚠️ MEDIUM

**Every button is text-only** — no icons anywhere in the application:

- Start, Stop, Reset, Settings, About, Paste, Copy, Save — all plain text
- Quality grades are letters (A/B/C) — no color badges or icons
- Status column has no visual indicators (spinner, checkmark, cross)

Professional apps use icons to improve scanability and reduce cognitive load.

**Recommendation:** Add icon indicators:
- ▶ / ⏹ / 🔄 for Start/Stop/Reset
- 🟢 / 🟡 / 🔴 for Quality A/B/C (or colored circles)
- ✅ / ❌ / ⏳ / ⚠️ for Status Healthy/Dead/Testing/Unstable
- 📋 / 💾 / 🔗 for Copy/Save/Paste actions

### 2.4 No Consistent Spacing System ⚠️ MEDIUM

Padding values are inconsistent throughout [`_build_ui()`](main.py:637):

- `padx=16, pady=(12, 6)` — top frame
- `padx=8, pady=6` — input mode toggle
- `padx=6, pady=6` — language menu
- `padx=8, pady=6` — URL label
- `padx=8, pady=(0, 10)` — paste frame
- `padx=8, pady=10` — table frame
- `padx=8, pady=4` — advanced sliders
- `padx=12, pady=8` — settings entries

**Recommendation:** Define a spacing scale (e.g., 4, 8, 12, 16, 24, 32)
and apply consistently. Use `SPACING_SMALL=4, SPACING_MED=8, SPACING_LARGE=16`.

### 2.5 No Window Icon / Branding ⚠️ MEDIUM

[`App.__init__()`](main.py:552) sets `self.title()` but never sets:

- `self.iconbitmap()` — no custom taskbar icon
- No logo image in the main window
- No splash screen on startup

**Recommendation:** Create a `.ico` file and set it. Add a small logo
in the top bar or as a watermark in the results panel.

---

## 🌐 3. RTL & Bilingual Support Issues

### 3.1 Incomplete RTL Layout Reversal ⛔ CRITICAL

[`_apply_direction()`](main.py:1314) changes **alignment and anchors** but
does NOT reverse the **actual widget order**:

- `buttons_frame` packs `side="left"` at [`line 1009`](main.py:1009) —
  never changed to `side="right"` for RTL
- `paste_buttons` packs `side="left"` at [`line 809`](main.py:809) —
  never reversed
- `social_frame` buttons pack `side="left"` at [`line 2429`](main.py:2429)
- Segmented buttons don't reverse segment order
- Tree columns stay in LTR order (only anchor changes)

A proper RTL layout requires **full visual reversal**, not just text alignment.

**Recommendation:**
- Repack all `side="left"` widgets as `side="right"` when RTL
- Reverse Treeview column order for RTL
- Reverse SegmentedButton segment order
- Or: rebuild the layout from scratch for each language direction

### 3.2 Garbled Persian Text in AboutWindow ⛔ HIGH

[`AboutWindow._build_ui()`](main.py:3225) contains **broken Persian strings**
where actual Persian characters are replaced with `?`:

```python
"SubCleaner | ???????? ?????? ?????????? V2Ray"
"????: 1.0.0"
"???????????: [??? ?? ???? ???]"
"?????? ??? ?????:"
"?????????? ?????:"
```

This renders as unreadable gibberish in Persian mode.

**Recommendation:** Replace all `?` placeholders with proper Persian Unicode text.

### 3.3 Fail Policy Dropdown Not Translated ⚠️ MEDIUM

[`open_settings()`](main.py:2195) hardcodes English values for Fail Policy:

```python
fail_menu = ctk.CTkOptionMenu(
    window,
    values=["Strict", "Balanced", "Lenient"],  # Always English!
    ...
)
```

In Persian mode, the dropdown still shows English options while the label
says "سیاست خطا".

**Recommendation:** Translate dropdown values or use a mapping:
`{"Strict": "سخت‌گیر", "Balanced": "متعادل", "Lenient": "سهل‌گیر"}`

### 3.4 _bi() Pattern Is Not Scalable ⚠️ MEDIUM

[`_bi(en, fa)`](main.py:66) requires **every string to be written inline**
in both languages at every call site. This means:

- 100+ bilingual string pairs scattered across 3000+ lines
- No central translation dictionary
- Impossible for translators to work independently
- No pluralization support
- No dynamic string interpolation safety

**Recommendation:** Adopt a proper i18n system:
```python
TRANSLATIONS = {
    "EN": {"start_test": "Start Test", "stop": "Stop", ...},
    "FA": {"start_test": "شروع تست", "stop": "توقف", ...},
}

def t(key: str) -> str:
    return TRANSLATIONS[CURRENT_LANG].get(key, key)
```

---

## ⚡ 4. User Experience & Interaction Issues

### 4.1 No Keyboard Shortcuts ⛔ HIGH

No keyboard shortcuts are defined anywhere in the application:

- No **Enter** to start test from URL entry
- No **Ctrl+C** to copy result
- No **Ctrl+S** to save result
- No **Escape** to stop running test
- No **Ctrl+V** shortcut for paste (only button)

Professional desktop apps **must** support keyboard shortcuts for all
primary actions.

**Recommendation:**
```python
self.bind("<Return>", self.start_tests)
self.bind("<Escape>", self.stop_tests if self.is_running else None)
self.bind("<Control-c>", self.copy_result)
self.bind("<Control-s>", self.save_result)
self.bind("<Control-v>", self.paste_url_from_clipboard)
```

### 4.2 No Drag & Drop Support ⛔ HIGH

Users cannot:
- Drag a `.txt` file onto the paste area
- Drag a URL from a browser onto the URL entry
- Drag output text out of the result box

This is a standard desktop interaction pattern that dramatically improves workflow.

**Recommendation:** Implement `tkdnd` (Tkinter DnD) or at minimum,
support file drop on the paste textbox.

### 4.3 No Progress Percentage or ETA ⚠️ HIGH

The progress bar at [`line 946`](main.py:946) shows only a visual bar.
The status label at [`line 942`](main.py:942) shows phase text like:

```
Phase 1: Checking connectivity (15/50) | Alive: 8
```

But there is:
- **No percentage number** (e.g., "30%")
- **No estimated time remaining** (e.g., "≈ 2 min left")
- **No time elapsed counter**

**Recommendation:**
- Add percentage text overlay on the progress bar
- Calculate ETA based on average test duration × remaining configs
- Show elapsed time in the status label

### 4.4 No Notification on Completion ⚠️ MEDIUM

When tests finish, [`show_success_summary()`](main.py:1724) shows a
`messagebox.showinfo()` — a blocking native OS dialog that:

- Doesn't match the dark theme
- Interrupts the user workflow
- Doesn't work if the user stepped away (no system tray notification)

**Recommendation:**
- Use a non-blocking toast notification within the app
- Optional: system tray notification via `win10toast` or similar
- Flash the taskbar icon

### 4.5 No Cancel Confirmation for Reset ⚠️ MEDIUM

[`reset_app()`](main.py:2758) is a **destructive action** that clears all
results, stops tests, and resets state — with **zero confirmation**.

If a user accidentally clicks Reset during a long test run, all progress is lost
with no way to undo.

**Recommendation:** Add a confirmation dialog:
```python
if self.is_running or self.healthy_configs:
    if not messagebox.askyesno("Reset", "Are you sure? All results will be lost."):
        return
```

### 4.6 No Search/Filter in Results Table ⚠️ MEDIUM

After testing 50+ configs, users have no way to:
- Search for a specific config by name
- Filter by quality grade (only A configs)
- Filter by status (only Healthy)
- Filter by country/ISP

The only interaction is column sorting ([`sort_tree()`](main.py:1844)).

**Recommendation:** Add a search/filter bar above the results table:
```
🔍 [Search...] | Quality: [All ▼] | Status: [All ▼] | Country: [All ▼]
```

### 4.7 No Multi-Select Copy ⚠️ MEDIUM

[`copy_selected_config()`](main.py:3149) copies only **one** config
via right-click menu. The tree supports selection but there's no way to:

- Select multiple rows and copy all
- Select multiple rows and export them
- Select all healthy rows at once

**Recommendation:** Enable multi-select (`selectmode="extended"`) and
add "Copy Selected" and "Copy All Healthy" options.

### 4.8 No Config Detail View ⚠️ MEDIUM

Clicking a row in the results table does nothing. Users cannot:

- See full config details (address, port, protocol, network, TLS, path)
- Edit/rename a config before exporting
- View the raw config string in a readable format

**Recommendation:** Add double-click to show config details in a popup,
or a detail panel below the table.

### 4.9 No Loading Indicator for Subscription Download ⚠️ LOW

When downloading a subscription URL at [`run_pipeline()`](main.py:2784),
the status simply says "Downloading subscription..." but there's:

- No spinner animation
- No download progress (size/percentage)
- No indication of how large the subscription is

**Recommendation:** Add a spinning indicator or download size estimate.

---

## 🛡️ 5. Error Handling & Feedback Issues

### 5.1 Native OS Error Dialogs ⛔ HIGH

All errors use `messagebox.showerror()` which spawns a **native Windows dialog**
that:

- Has a **white/light background** — jarring break from dark theme
- Uses Windows system fonts — inconsistent with Peyda/Segoe UI
- Is **blocking** — freezes the app until dismissed
- Has no custom icon or branding

Seen at:
- [`start_tests()`](main.py:2694) — xray.exe not found
- [`start_tests()`](main.py:2702) — invalid min speed
- [`paste_from_clipboard()`](main.py:1466) — empty clipboard
- [`load_paste_file()`](main.py:1450) — file read error
- [`open_settings() save_settings()`](main.py:2288) — invalid settings values
- [`process_ui_queue()`](main.py:2640) — pipeline errors

**Recommendation:** Create a custom dark-themed error dialog:
```python
class ErrorDialog(ctk.CTkToplevel):
    """Dark-themed, non-blocking error notification."""
```

### 5.2 Raw Exception Text Shown to Users ⚠️ MEDIUM

At [`run_pipeline()`](main.py:2800):
```python
_bi(f"Failed to download subscription: {exc}", ...)
```

Users see raw Python exception text like:
`"Failed to download subscription: HTTPSConnectionPool(host='example.com', port=443): Max retries exceeded..."`

This is **not user-friendly** and exposes internal implementation details.

**Recommendation:** Map exceptions to user-friendly messages:
```python
ERROR_MESSAGES = {
    requests.exceptions.Timeout: "Connection timed out. Please check your internet.",
    requests.exceptions.ConnectionError: "Could not reach the server.",
    ...
}
```

### 5.3 No Error Log / Debug Panel ⚠️ MEDIUM

There is no way for users or developers to:
- View a history of errors/warnings
- Debug why a config failed
- See xray.exe stderr output
- Export a debug report

**Recommendation:** Add a collapsible "Debug Log" panel at the bottom
that captures all errors, warnings, and xray output.

---

## 📱 6. Missing Professional Features

### 6.1 No Subscription URL History ⛔ HIGH

Every time the user opens the app, they must **re-enter or re-paste**
the subscription URL. There's no:

- Recently used URLs list
- URL autocomplete
- Saved/bookmarked subscriptions
- URL persistence between sessions

**Recommendation:** Save recent URLs in settings and show a dropdown
of recent subscriptions when the URL entry is focused.

### 6.2 No Auto-Update Mechanism ⛔ HIGH

[`about_update_btn`](main.py:2410) says "Check for Updates" but the button
has **no command** — it's a visual placeholder only:

```python
self.about_update_btn = ctk.CTkButton(
    content,
    text=_bi("Check for Updates", "بررسی بروزرسانی"),
    ...
    # NO command= parameter!
)
```

Professional apps must support auto-update or at least update checking.

**Recommendation:** Implement GitHub releases API check:
```python
def check_for_updates():
    response = requests.get("https://api.github.com/repos/vidson313/sub-cleaner/releases/latest")
    latest = response.json()["tag_name"]
    if latest > APP_VERSION:
        offer_download(latest)
```

### 6.3 No Test History Persistence ⚠️ MEDIUM

After closing the app, **all test results are lost**. There's no:

- Test result history saved to disk
- Comparison between runs
- Timestamp tracking of when tests were run

**Recommendation:** Save test results to `%APPDATA%/SubCleaner/history/`
with timestamps, and offer a "Previous Results" view.

### 6.4 No Dark/Light Theme Toggle ⚠️ MEDIUM

[`ctk.set_appearance_mode("dark")`](main.py:554) is hardcoded.
Users cannot switch to light mode, which is:

- A standard feature in all modern apps
- Important for accessibility (some users need light mode)
- Required for outdoor/bright-environment use

**Recommendation:** Add appearance mode toggle in Settings or top bar.

### 6.5 No Export Options Beyond TXT ⚠️ MEDIUM

[`save_result()`](main.py:3177) only saves to `.txt` format.
Professional apps offer:

- CSV export (for spreadsheet analysis)
- JSON export (for programmatic use)
- HTML report (for sharing)

**Recommendation:** Add export format options in the save dialog.

### 6.6 No QR Code Generation ⚠️ LOW

[`about_qr_placeholder`](main.py:2529) is just a label saying "QR Code".
The `qrcode` import at [`line 26`](main.py:26) is guarded but **never used**
to actually generate a QR code for the crypto wallet address.

**Recommendation:** Generate actual QR code:
```python
if qrcode and Image and ImageTk:
    qr_img = qrcode.make(wallet_address)
    qr_photo = ImageTk.PhotoImage(qr_img)
    self.about_qr_label.configure(image=qr_photo)
```

### 6.7 Placeholder Content in About ⚠️ LOW

Multiple placeholder values in [`_build_about_overlay()`](main.py:2357):

- Developer name: `"Developer: [Your Name/ID]"` — [`line 2405`](main.py:2405)
- Wallet address: `"USDT-TRC20 Address: Txxxxxxxxxxxxxxxxxxxxxxxxxxxx"` — [`line 2517`](main.py:2517)
- Payment gateway button: no URL/functionality — [`line 2506`](main.py:2506)
- Update button: no command — [`line 2410`](main.py:2410)

**Recommendation:** Fill in real values or remove placeholder sections
until content is ready.

---

## 🔧 7. Settings Dialog Issues

### 7.1 No Inline Validation ⚠️ HIGH

[`save_settings()`](main.py:2273) validates all fields **only after
clicking Save**, then shows a generic error:

```python
messagebox.showerror("Error", "Please enter valid positive numbers.")
```

This doesn't tell the user **which field** is invalid.

**Recommendation:**
- Validate each field on `FocusOut` with inline red/green indicators
- Highlight the specific invalid field(s)
- Show field-specific error messages

### 7.2 No Setting Descriptions ⚠️ MEDIUM

Each setting has only a label and entry. No:
- Tooltip explaining what the setting does
- Recommended value range hint
- Impact description ("Higher values = slower but more accurate")

**Recommendation:** Add description tooltips or hint text below each setting.

### 7.3 No Reset-to-Defaults Button ⚠️ MEDIUM

Users who misconfigure settings must manually figure out defaults.
There's no "Reset to Defaults" button.

**Recommendation:**
```python
DEFAULTS = {
    "ping_timeout": 5, "download_timeout": 10,
    "phase1_threads": 10, ...
}
def reset_to_defaults():
    for key, value in DEFAULTS.items():
        entries[key].delete(0, "end")
        entries[key].insert(0, str(value))
```

### 7.4 No Visual Grouping ⚠️ LOW

All 8 settings are listed flat without grouping. Related settings
(timeout + retries, threads + concurrency) should be visually grouped.

**Recommendation:** Use grouped frames:
- **Connectivity Group**: Timeout, URL, Fallback, Retries, Delay
- **Speed Test Group**: Timeout, Threads, Warmup
- **Policy Group**: Fail Policy, Keep Unstable

---

## 🧪 8. Results Table Issues

### 8.1 Fixed Column Widths ⚠️ MEDIUM

[`self.tree.column()`](main.py:905) uses **hardcoded pixel widths**:

```python
self.tree.column("quality", width=80, anchor="center")
self.tree.column("name", width=360)
self.tree.column("ping", width=90, anchor="center")
self.tree.column("speed", width=110, anchor="center")
self.tree.column("location", width=130, anchor="center")
self.tree.column("isp", width=180, anchor="center")
self.tree.column("status", width=150, anchor="center")
```

These don't adapt to window resizing or different content lengths.

**Recommendation:** Use `minwidth` + `stretch=True` for flexible columns.
Let "name" and "isp" columns stretch while numeric columns stay fixed.

### 8.2 No Column Visibility Toggle ⚠️ LOW

Users cannot hide columns they don't need (e.g., hide ISP when not relevant).
Professional data tables offer column visibility toggles.

**Recommendation:** Add a column visibility dropdown or right-click
column header menu to show/hide columns.

### 8.3 No Row Hover Effect ⚠️ LOW

The native `ttk.Treeview` doesn't show hover effects on rows in the dark theme.
Users can't visually track which row they're pointing at.

**Recommendation:** Bind `<Motion>` on the tree and apply a hover
tag with a subtle background change.

---

## 📐 9. Accessibility Issues

### 9.1 Color-Only Status Indicators ⛔ HIGH

Quality grades (A/B/C) and status text rely on **color alone** to convey meaning:

- Quality A rows: light green background
- Quality B rows: light orange background
- Quality C rows: light red background
- Status text colors: green/red/gray

This fails **WCAG 1.4.1 Use of Color** — information must not be conveyed
by color alone.

**Recommendation:** Add text/icons alongside colors:
- Quality: `🟢 A`, `🟡 B`, `🔴 C`
- Status: `✅ Healthy`, `❌ Dead`, `⚠️ Unstable`

### 9.2 No Focus Indicators ⚠️ MEDIUM

CustomTkinter's dark theme has **low-contrast focus indicators**.
Users navigating with Tab/keyboard cannot see which widget is focused.

**Recommendation:** Add explicit focus ring styles with `COLOR_PRIMARY`
border on focused widgets.

### 9.3 Small Font Sizes ⚠️ LOW

- Treeview font: `("Segoe UI", 10)` — [`line 888`](main.py:888)
- Caption font: `size=11` — [`line 620`](main.py:620)
- Data font: `size=12` — [`line 619`](main.py:619)

These are below the **14px minimum** recommended for desktop UI readability.

**Recommendation:** Increase base font sizes to 13-14pt minimum.

---

## 🔁 10. State Management & Thread Safety Issues

### 10.1 UI Queue Polling Lag ⚠️ MEDIUM

[`process_ui_queue()`](main.py:2607) polls every **100ms** at [`line 2644`](main.py:2644):

```python
self.after(100, self.process_ui_queue)
```

During rapid phase 1 testing with 10+ threads, this creates visible lag
between test completion and UI update — rows appear to "jump" in status.

**Recommendation:** Reduce polling interval to `30-50ms` during active
testing, or use a notification-based approach.

### 10.2 No Smooth Progress Animation ⚠️ LOW

[`_apply_progress_update()`](main.py:1817) sets `self.progress.set(progress)`
directly — the bar "jumps" to each new position rather than animating smoothly.

**Recommendation:** Animate progress bar transitions over 200-300ms
using incremental `self.after()` steps.

### 10.3 Arbitrary Phase Progress Weights ⚠️ LOW

Progress calculation at [`line 1822`](main.py:1822):
```python
if phase == "phase1":
    progress = ratio * 0.6     # Phase 1 = 60% of progress bar
elif phase == "phase2":
    progress = 0.6 + ratio * 0.4  # Phase 2 = 40% of progress bar
```

This 60/40 split is **arbitrary** and doesn't reflect actual time proportions.
If phase 1 has 50 configs and phase 2 has 5, the bar reaches 60% quickly
then crawls through the last 40%.

**Recommendation:** Calculate progress proportionally based on actual
config counts: `phase1_weight = phase1_total / grand_total`.

---

## 📊 Summary: Priority Matrix

| # | Issue | Severity | Effort | Priority |
|---|-------|----------|--------|----------|
| 1.1 | Monolithic single-file design | ⛔ CRITICAL | High | P0 |
| 3.1 | Incomplete RTL layout reversal | ⛔ CRITICAL | High | P0 |
| 2.1 | Overcrowded top bar | ⛔ CRITICAL | Medium | P0 |
| 5.1 | Native OS error dialogs | ⛔ HIGH | Medium | P1 |
| 4.1 | No keyboard shortcuts | ⛔ HIGH | Low | P1 |
| 4.2 | No drag & drop support | ⛔ HIGH | Medium | P1 |
| 6.1 | No subscription URL history | ⛔ HIGH | Low | P1 |
| 6.2 | No auto-update (button is dead) | ⛔ HIGH | Medium | P1 |
| 9.1 | Color-only status indicators | ⛔ HIGH | Low | P1 |
| 1.2 | Global mutable language state | ⛔ HIGH | Medium | P1 |
| 2.2 | ttk.Treeview theme clash | ⛔ HIGH | Medium | P1 |
| 3.2 | Garbled Persian in AboutWindow | ⛔ HIGH | Low | P1 |
| 1.3 | Duplicate About implementations | ⚠️ MEDIUM | Low | P2 |
| 2.3 | No iconography | ⚠️ MEDIUM | Medium | P2 |
| 2.4 | Inconsistent spacing | ⚠️ MEDIUM | Low | P2 |
| 2.5 | No window icon/branding | ⚠️ MEDIUM | Low | P2 |
| 3.3 | Fail Policy not translated | ⚠️ MEDIUM | Low | P2 |
| 3.4 | _bi() pattern not scalable | ⚠️ MEDIUM | Medium | P2 |
| 4.3 | No progress percentage/ETA | ⚠️ MEDIUM | Low | P2 |
| 4.4 | Blocking completion notification | ⚠️ MEDIUM | Low | P2 |
| 4.5 | No reset confirmation | ⚠️ MEDIUM | Low | P2 |
| 4.6 | No search/filter in table | ⚠️ MEDIUM | Medium | P2 |
| 4.7 | No multi-select copy | ⚠️ MEDIUM | Low | P2 |
| 4.8 | No config detail view | ⚠️ MEDIUM | Medium | P2 |
| 5.2 | Raw exception text shown | ⚠️ MEDIUM | Low | P2 |
| 5.3 | No error log/debug panel | ⚠️ MEDIUM | Medium | P2 |
| 6.3 | No test history persistence | ⚠️ MEDIUM | Medium | P2 |
| 6.4 | No dark/light theme toggle | ⚠️ MEDIUM | Low | P2 |
| 6.5 | No export beyond TXT | ⚠️ MEDIUM | Low | P2 |
| 7.1 | No inline settings validation | ⚠️ HIGH | Medium | P2 |
| 7.2 | No setting descriptions | ⚠️ MEDIUM | Low | P2 |
| 7.3 | No reset-to-defaults | ⚠️ MEDIUM | Low | P2 |
| 7.4 | No visual grouping in settings | ⚠️ LOW | Low | P3 |
| 8.1 | Fixed column widths | ⚠️ MEDIUM | Low | P2 |
| 8.2 | No column visibility toggle | ⚠️ LOW | Low | P3 |
| 8.3 | No row hover effect | ⚠️ LOW | Low | P3 |
| 9.2 | No focus indicators | ⚠️ MEDIUM | Low | P2 |
| 9.3 | Small font sizes | ⚠️ LOW | Low | P3 |
| 10.1 | UI queue polling lag | ⚠️ MEDIUM | Low | P2 |
| 10.2 | No smooth progress animation | ⚠️ LOW | Low | P3 |
| 10.3 | Arbitrary progress weights | ⚠️ LOW | Low | P3 |
| 4.9 | No loading spinner | ⚠️ LOW | Low | P3 |
| 6.6 | No QR code generation | ⚠️ LOW | Low | P3 |
| 6.7 | Placeholder content in About | ⚠️ LOW | Low | P3 |

---

## ✅ Recommended Action Plan

### Phase 0 — Immediate Fixes (1-2 days)
1. Fix garbled Persian text in [`AboutWindow`](main.py:3213)
2. Add keyboard shortcuts (Enter, Escape, Ctrl+C, Ctrl+S)
3. Add reset confirmation dialog
4. Fix placeholder content (developer name, wallet addresses)
5. Add "Reset to Defaults" button in Settings
6. Translate Fail Policy dropdown values

### Phase 1 — UI Foundation (1 week)
1. Refactor into multi-file architecture
2. Create centralized i18n/translation system
3. Fix RTL layout reversal (repack widgets, reverse tree columns)
4. Create custom dark-themed error/notification dialogs
5. Style Treeview for dark theme (dark quality colors, hover, focus)
6. Add icons/emoji to buttons and status indicators
7. Add progress percentage and ETA
8. Add subscription URL history

### Phase 2 — Feature Completeness (2 weeks)
1. Add search/filter bar in results table
2. Add multi-select copy and "Copy All Healthy"
3. Add config detail view (double-click)
4. Add drag & drop support
5. Add test history persistence
6. Add CSV/JSON export options
7. Add inline settings validation
8. Implement update check mechanism
9. Add dark/light theme toggle
10. Generate actual QR codes

### Phase 3 — Polish & Accessibility (1 week)
1. Consistent spacing system
2. Window icon and branding
3. Increase font sizes for readability
4. Add focus indicators
5. Smooth progress animation
6. Column visibility toggle
7. Row hover effects
8. Non-blocking completion notifications
9. Error log/debug panel
10. Dynamic progress weight calculation

---

*This review was conducted by analyzing the full source code of [`main.py`](main.py)
(3,386 lines), [`context.md`](context.md), [`README.md`](README.md), and
[`requirements.txt`](requirements.txt). All line references are accurate to the
current codebase.*