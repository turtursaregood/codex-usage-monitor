# Codex Usage Monitor

[English](README.md) · Windows 10/11 · 從原始碼執行需 Python 3.10+ · MIT

在 Codex 或 ChatGPT 桌面版旁查看 Codex 的剩餘額度與重設時間。這是社群開發的非官方 Windows 浮窗，介面使用繁體中文。

[**下載 Windows x64 執行檔**](https://github.com/turtursaregood/codex-usage-monitor/releases/latest/download/CodexUsageMonitor.exe) · 免安裝 Python，執行檔未經數位簽章。

<img src="assets/preview.png" width="310" alt="示範資料，5 小時額度剩 76%，7 天額度剩 36%">

<img src="assets/compact.png" width="310" alt="縮小模式，上方為 5 小時額度，下方為 7 天額度">

縮小時，上緣進度條對應左側週期，下緣對應右側週期。白色色塊表示本週期剩餘時間的比例。

**青色橫條**代表剩餘額度，**白點**代表週期剩餘時間。兩者都是左端 0%、右端 100%。以上圖第一列為例，5 小時內還有 2 小時 55 分鐘，約占整個週期的 58%，額度則還有 76%。

## 離線試用

在下載資料夾開啟 PowerShell，執行 `.\CodexUsageMonitor.exe --demo`。

### 從原始碼執行

下載 ZIP 並解壓縮，在有 `monitor.pyw` 的資料夾開啟 PowerShell。請先安裝含 Tcl/Tk 的 Windows 版 Python，不需要額外安裝套件。

```powershell
python monitor.pyw --demo
```

示範模式使用模擬資料，切換到其他程式時仍會顯示。按 **×** 即可結束。

## 查看實際額度

1. 在 Windows 安裝並登入 Codex。需要支援 app-server 的相容版本 `codex.exe`。
2. 雙擊 `CodexUsageMonitor.exe`，或從原始碼執行 `python monitor.pyw`。
3. 切回 Codex 或 ChatGPT 桌面版，浮窗會出現在右上方附近。切換到其他程式時會自動隱藏。只開網頁版或終端機時不會顯示。

| 操作 | 功能 |
| --- | --- |
| 拖曳按鈕以外的區域 | 在目前視窗內移動 |
| − / ＋ | 收成一行或展開 |
| ↻ | 手動更新實際額度 |
| × | 結束程式 |

重設時間採系統時區，倒數向上取整至分鐘。週期長度依帳號資料而定。缺少重設時間或週期長度時會隱藏白點。到達重設時間後，舊百分比會清空，等待新資料。

## 常見問題

- **沒看到浮窗**　先執行示範模式。查看實際額度時，請放大桌面版視窗並切回該程式。每種模式同時只能開一個浮窗。
- **找不到 codex.exe**　程式依序檢查 `CODEX_MONITOR_EXE`、Codex 資源目錄、Windows 安裝套件和 PATH。若要自行指定，請把下方範例換成可信任的 Codex 執行檔完整路徑，在同一個 PowerShell 視窗執行兩行指令。

```powershell
$env:CODEX_MONITOR_EXE = 'C:\path\to\codex.exe'
python monitor.pyw
```

- **沒有額度資料**　展開浮窗查看狀態，確認 Codex 已登入且網路正常。app-server 介面變更可能影響相容性。回報問題時請移除帳號資料及登入憑證。

## 資料處理與測試

實際額度模式約每分鐘啟動一次 `codex.exe app-server`，透過標準輸入與輸出查詢 `account/rateLimits/read`，浮窗隱藏時仍會更新。查詢採用本機 Codex 登入的帳號，可能與 ChatGPT 的帳號不同。Codex 可能連線至服務端。浮窗會讀取前景程式名稱及視窗位置與大小，不儲存帳號或額度紀錄，也不會要求重設額度。

在 Windows 執行 `python -m unittest discover -s tests -v` 可進行離線測試。本專案與 OpenAI 無隸屬關係，採用 [MIT 授權](LICENSE)。
