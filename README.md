# Codex Usage Monitor

[繁體中文](README.zh-TW.md) · Windows 10/11 · Python 3.10+ for source builds · MIT

See how much Codex quota you have left and how long until it resets. This unofficial Windows overlay follows the **Codex** and **ChatGPT** desktop apps. The interface is in Traditional Chinese.

[**Download for Windows x64**](https://github.com/turtursaregood/codex-usage-monitor/releases/latest/download/CodexUsageMonitor.exe) · No Python required. The EXE is unsigned.

<img src="assets/preview.png" width="310" alt="Demo showing 76% left in a five-hour window and 36% left in a seven-day window">

<img src="assets/compact.png" width="310" alt="Compact mode with the five-hour bar above and the seven-day bar below">

In compact mode, the top bar matches the left percentage and the bottom bar matches the right. Each white square marks the fraction of time left before reset.

The **mint bar** shows remaining quota. The **white dot** shows the fraction of the current window left before reset. Both run from 0% on the left to 100% on the right. In the first row above, 76% of the quota remains with about 58% of the time left.

## Try it offline

Run `.\CodexUsageMonitor.exe --demo` in PowerShell from the download folder.

### Run from source

Download and extract the ZIP, then open PowerShell in the folder containing `monitor.pyw`. Install Python for Windows with Tcl/Tk if needed. No pip packages are required.

```powershell
python monitor.pyw --demo
```

Demo mode uses sample values and stays visible across apps. Click **×** to exit.

## Show live usage

1. Install and sign in to Codex on Windows. Live mode needs a compatible `codex.exe` with app-server support.
2. Double-click `CodexUsageMonitor.exe`, or run `python monitor.pyw` from source.
3. Bring the Codex or ChatGPT desktop window to the foreground. The overlay appears near the upper right and hides when you switch away. A browser tab or terminal alone will not trigger it.

| Control | Action |
| --- | --- |
| Drag outside the buttons | Move within the active window |
| − / ＋ | Collapse to one line or expand |
| ↻ | Request a refresh in live mode |
| × | Quit the monitor |

Reset times use local time. Countdowns round up to the next minute. Window lengths depend on the account. A missing reset time or duration hides the dot. At reset, the previous percentage clears until new data arrives.

## Troubleshooting

- **No overlay** — Try demo mode first. In live mode, enlarge the desktop window and bring it to the foreground. Only one instance per mode runs at a time.
- **找不到 codex.exe** — The monitor checks `CODEX_MONITOR_EXE`, the Codex resources directory, the installed Windows app and then PATH. To override detection, replace the example below with the absolute path to your trusted Codex executable and run both lines in the same PowerShell session.

```powershell
$env:CODEX_MONITOR_EXE = 'C:\path\to\codex.exe'
python monitor.pyw
```

- **No data** — Expand the panel to read its status. Check the Codex sign-in and connection. App-server changes can affect compatibility. If reporting a problem, omit account details and credentials.

## Data and development

Live mode runs `codex.exe app-server` about once a minute, even while hidden, and requests `account/rateLimits/read` over standard input/output. It uses the local Codex session, which may differ from the account in ChatGPT. Codex may contact its service. The overlay checks the foreground process name and window bounds. It does not save account details or usage history or request a quota reset.

Run the offline tests on Windows with `python -m unittest discover -s tests -v`. This community project is independent of OpenAI. See the [MIT license](LICENSE).
