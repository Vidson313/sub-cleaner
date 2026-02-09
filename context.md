PROJECT CONTEXT: V2Ray Subscription Tester & Filter (Windows GUI)

1. Project Overview
We are building a Windows Desktop Application using Python.
The purpose of this app is to take a V2Ray Subscription Link (containing VMess, VLESS, Trojan, Shadowsocks configs), parse it, and perform a two-stage verification process to filter out dead or slow configurations.
The application must prevent system crashes by managing concurrency intelligently. It should output a clean, new subscription string containing only the healthy and high-speed configurations.

2. Tech Stack & Dependencies
OS: Windows 10/11.

Language: Python 3.10+.

GUI Library: CustomTkinter (Modern, Dark-mode friendly).

Core Engine: Xray-core (binary xray.exe must be executed via subprocess).

Network: requests library (for downloading sub links and testing connectivity).

Concurrency: threading (for UI non-blocking) and concurrent.futures.ThreadPoolExecutor.

1. Core Logic & Pipeline (CRITICAL)
The application MUST follow this exact pipeline to ensure stability and accuracy:

Step A: Input & Parsing
User inputs a Subscription URL.

App downloads the content and decodes Base64.

App parses protocols (vmess://, vless://, trojan://, ss://) into a list of objects/dictionaries.

Step B: Phase 1 - Connectivity Test (The "Fast Sieve")
Goal: Quickly discard dead servers.

Method: Establish a SOCKS5 proxy via Xray and send a request to <http://www.google.com/generate_204>.

Concurrency: High (e.g., 20 to 50 threads). Since this is just a ping, it won't choke the bandwidth.

Timeout: Short (e.g., 3 seconds).

Action: If connection fails or times out -> DISCARD. If success -> Pass to Phase 2.

Step C: Phase 2 - Throughput Test (The "Heavy Test")
Goal: Measure actual download speed.

Method: Download a chunk of a file from a CDN (e.g., Cloudflare Speed Test URL: <http://speed.cloudflare.com/__down?bytes=5000000>).

Concurrency: Low/Serial (Strictly 1 or 2 threads max).

Reasoning: Running multiple speed tests simultaneously will saturate the user's local internet bandwidth, causing false negatives (good configs looking slow).

Timeout: Medium (e.g., 10 seconds).

Threshold: User-defined minimum speed (default: 2 MB/s).

Action: If speed < Threshold -> DISCARD. If speed >= Threshold -> KEEP.

Step D: Output
Encode the list of "Kept" configs back into a Base64 string.

Display the string to the user.

Provide "Copy to Clipboard" and "Save to File" buttons.

1. Technical Implementation Details for Xray
The agent must handle xray.exe programmatically:

Dynamic Config Generation: For each test, generate a temporary config.json file.

Port Management: Assign a unique local SOCKS5 port for each test thread (e.g., start at 10800 and increment) to avoid port conflicts.

Process Management: Use subprocess.Popen.

Crucial: Ensure the xray.exe process is killed (process.terminate()) immediately after the test (whether passed or failed) to prevent memory leaks and zombie processes.

Cleanup: Delete the temporary JSON config file after the test.

1. UI Requirements (CustomTkinter)
Main Window:

Entry field for "Subscription URL".

Entry field for "Minimum Speed (MB/s)".

"Start Test" and "Stop" buttons.

Progress Area:

A Log box or Table showing real-time status:

Columns: Config Name | Ping | Speed | Status.

Progress Bar (0% to 100%).

Result Area:

Text area displaying the final Base64 code.

Button: "Copy Healthy Sub".

1. Error Handling
Handle invalid Base64 strings.

Handle network errors during the subscription download.

Gracefully handle xray.exe not found (show an alert asking user to place xray.exe in the app folder).

Ensure the GUI remains responsive (non-blocking) during tests.
