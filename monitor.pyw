"""Windows Codex usage overlay. Python 3.10+, standard library only."""
import ctypes as c
from ctypes import wintypes as w
import json
import math
import os
from pathlib import Path
import queue
import subprocess as sp
import sys
import threading
import time
import tkinter as tk

if sys.platform != "win32":
    raise SystemExit("Codex Usage Monitor requires Windows.")

DEMO = "--demo" in sys.argv
HIDDEN = sp.CREATE_NO_WINDOW


def locate():
    if os.getenv("CODEX_MONITOR_EXE"):
        exe = Path(os.environ["CODEX_MONITOR_EXE"])
        if not exe.is_absolute() or not exe.is_file():
            raise FileNotFoundError("CODEX_MONITOR_EXE")
        return str(exe)
    if os.getenv("CODEX_ELECTRON_RESOURCES_PATH"):
        exe = Path(os.environ["CODEX_ELECTRON_RESOURCES_PATH"]) / "codex.exe"
        if exe.is_absolute() and exe.is_file():
            return str(exe)
    try:
        path = sp.check_output(
            [str(Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"), "-NoProfile", "-NonInteractive", "-Command",
             "(Get-AppxPackage OpenAI.Codex | Select-Object -First 1).InstallLocation"],
            creationflags=HIDDEN, timeout=8).decode("mbcs").strip()
        if path:
            exe = Path(path) / "app/resources/codex.exe"
            if exe.is_file():
                return str(exe)
    except (OSError, sp.SubprocessError):
        pass
    for folder in os.get_exec_path():
        directory = Path(folder)
        if directory.is_absolute():
            exe = directory / "codex.exe"
            if exe.is_file():
                return str(exe)
    raise FileNotFoundError("codex.exe")


def query(exe):
    with sp.Popen([exe, "app-server"], stdin=sp.PIPE, stdout=sp.PIPE,
                  stderr=sp.DEVNULL, creationflags=HIDDEN, cwd=Path(__file__).resolve().parent) as p:
        timer = threading.Timer(20, p.kill)
        timer.start()

        def send(**obj):
            p.stdin.write(json.dumps(obj).encode() + b"\n")
            p.stdin.flush()

        try:
            send(id=1, method="initialize", params={"clientInfo": {
                "name": "usage_monitor", "title": "Usage Monitor", "version": "1.0.0"}})
            for line in p.stdout:
                obj = json.loads(line)
                if obj.get("id") not in (1, 2):
                    continue
                if "error" in obj:
                    raise RuntimeError("額度查詢失敗，請檢查登入與網路")
                if obj["id"] == 1:
                    send(method="initialized")
                    send(id=2, method="account/rateLimits/read", params={"excludeResetCreditDetails":True})
                else:
                    res = obj["result"]
                    bucket = (res.get("rateLimitsByLimitId") or {}).get("codex") or res["rateLimits"]
                    rows = [bucket.get(k) for k in ("primary", "secondary")]
                    if not any(rows):
                        raise RuntimeError("無額度資料，請確認 Codex 登入")
                    return rows, res.get("ordinaryUsageAllowed")
            raise RuntimeError("服務無回應，請檢查權限或網路")
        finally:
            timer.cancel()
            p.stdin.close()
            try:
                p.wait(timeout=1)
            except sp.TimeoutExpired:
                p.kill()


user = c.WinDLL("user32")
kernel = c.WinDLL("kernel32")
user.GetForegroundWindow.restype = w.HWND
user.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
user.GetClientRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
user.ClientToScreen.argtypes = [w.HWND, c.POINTER(w.POINT)]
kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel.OpenProcess.restype = w.HANDLE
kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
kernel.CloseHandle.argtypes = [w.HANDLE]


def foreground():
    hwnd = user.GetForegroundWindow()
    pid = w.DWORD()
    user.GetWindowThreadProcessId(hwnd, c.byref(pid))
    if pid.value == os.getpid():
        return "self"
    handle = kernel.OpenProcess(0x1000, False, pid)
    if handle:
        try:
            buf, size = c.create_unicode_buffer(2048), w.DWORD(2048)
            if kernel.QueryFullProcessImageNameW(handle, 0, buf, c.byref(size)):
                if Path(buf.value).name.lower() in ("codex.exe", "chatgpt.exe"):
                    return hwnd
        finally:
            kernel.CloseHandle(handle)
    return None


def describe(row, now):
    mins = row.get("windowDurationMins") or 0
    label = (f"{mins//1440} 天" if mins and mins % 1440 == 0 else
             f"{mins//60} 小時" if mins and mins % 60 == 0 else f"{mins} 分" if mins else "週期未知")
    reset = row.get("resetsAt")
    left = math.ceil(reset - now) if reset else 0
    if reset and left <= 0:
        return label, "—", "等待更新", "已到重設時間", 0, None
    remaining = max(0, min(100, 100-row['usedPercent']))
    quota = f"{remaining:g}%"
    fraction = remaining / 100
    if not reset:
        return label, quota, "時間未知", "—", fraction, None
    days, minutes = divmod((left + 59) // 60, 1440)
    hours, minutes = divmod(minutes, 60)
    countdown = (f"{days}天 " if days else "") + f"{hours:02d}:{minutes:02d}"
    return (label, quota, time.strftime("%m/%d %H:%M", time.localtime(reset)),
            countdown, fraction, min(1, left / (60 * mins)) if mins > 0 else None)


class Overlay:
    COMPACT_HEIGHT = 44

    def __init__(self):
        self.root = r = tk.Tk()
        r.withdraw()
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        self.scale = max(1, r.winfo_fpixels("1i") / 96)
        self.compact = False
        self.width, self.height = self.px(310), self.px(222)
        self.cv = tk.Canvas(r, bg="#111923", highlightthickness=0,
                            width=self.width, height=self.height)
        self.cv.pack()
        self.anchor = None
        self.cv.bind("<Button-1>", self.press)
        self.cv.bind("<B1-Motion>", self.drag)
        self.box = None
        self.offset = None
        self.host = None
        self.rows = [None, None]
        self.status = "正在查詢…"
        self.results = queue.Queue()
        self.busy = False
        self.next = 0
        self.exe = None
        if DEMO:
            self.rows = [dict(usedPercent=v, windowDurationMins=m, resetsAt=int(time.time())+s)
                         for v,m,s in [(24,300,10500),(64,10080,185200)]]
            self.status = "示範資料 · DEMO"
        self.tick()
        self.follow()

    def px(self, n):
        return round(n*self.scale)

    def press(self, e):
        self.anchor = None
        in_header = e.y < self.px(self.COMPACT_HEIGHT if self.compact else 36)
        if in_header and e.x > self.px(277):
            self.root.destroy()
        elif in_header and e.x > self.px(235):
            self.next = 0
        elif in_header and e.x > self.px(196):
            self.compact = not self.compact
            self.height = self.px(self.COMPACT_HEIGHT if self.compact else 222)
            self.cv.configure(height=self.height)
            self.position()
            self.draw()
        else:
            self.anchor = e.x, e.y

    def drag(self, e):
        if self.anchor and self.box:
            self.offset = (e.x_root-self.anchor[0]-self.box[0],
                           e.y_root-self.anchor[1]-self.box[1])
            self.move()

    def follow(self):
        self.position()
        self.root.after(150, self.follow)

    def position(self):
        r = self.root
        if DEMO:
            box = (0,0,r.winfo_screenwidth(),r.winfo_screenheight())
        else:
            h = foreground()
            if h != "self":
                self.host = h
            rect, pt = w.RECT(), w.POINT()
            if (self.host and user.GetClientRect(self.host,c.byref(rect))
                    and user.ClientToScreen(self.host,c.byref(pt))):
                box = pt.x, pt.y, rect.right, rect.bottom
            else:
                box = None
        if box and box[2]>=self.width and box[3]>=self.height:
            self.box = box
            self.move()
            if r.state()=="withdrawn":
                r.deiconify()
        else:
            self.box = None
            if r.state() != "withdrawn":
                r.withdraw()

    def move(self):
        # Use the cached client bounds so mouse events never need a process lookup.
        x, y, width, height = self.box
        dx, dy = self.offset or (width-self.width-self.px(18), self.px(74))
        x += max(0, min(width-self.width, dx))
        y += max(0, min(height-self.height, dy))
        geo = f"{self.width}x{self.height}+{x}+{y}"
        if geo != getattr(self, "geo", None):
            self.root.geometry(geo)
            self.geo = geo

    def fetch(self):
        try:
            self.exe = self.exe or locate()
            rows, allowed = query(self.exe)
            for row in rows:
                if row:
                    describe(row,time.time())
            msg = "目前無法使用一般額度" if allowed is False else time.strftime("更新於 %H:%M:%S")
            self.results.put((rows,msg))
        except FileNotFoundError:
            self.exe = None
            self.results.put((None,"找不到 codex.exe"))
        except RuntimeError as err:
            self.results.put((None,str(err)))
        except Exception:
            self.results.put((None,"查詢失敗，請確認版本與連線"))

    def tick(self):
        if not self.results.empty():
            rows,msg = self.results.get()
            self.rows = rows or [None,None]
            self.status = msg
            self.busy = False
        if not DEMO and not self.busy and time.monotonic()>=self.next:
            self.busy = True
            self.next = time.monotonic()+60
            threading.Thread(target=self.fetch,daemon=True).start()
        self.draw()
        self.root.after(500, self.tick)

    def draw(self):
        cv,p = self.cv,self.px
        cv.delete("all")
        dim,green = "#adbed1","#60e4bf"

        def label(x,y,s,size=13,color="#f6f9ff",right=False):
            cv.create_text(p(x),p(y),text=s,fill=color,anchor="e" if right else "w",
                           font=("Microsoft JhengHei UI",-p(size),"bold" if size>=15 else "normal"))

        def compact_progress(top, quota, remaining_time):
            size = p(5)
            y = 0 if top else self.height - size
            def strip(left, right, color):
                cv.create_rectangle(left, y, right, y+size, fill=color, outline="")
            strip(0, self.width, "#304052")
            if quota:
                strip(0, round(self.width*quota), green)
            if remaining_time is not None:
                left = round(self.width*remaining_time - size/2)
                left = max(0, min(self.width-size, left))
                strip(left, left+size, "white")

        def progress(y, quota, remaining_time):
            cy = p(y)
            for fraction, color in ((1, "#304052"), (quota, green)):
                if fraction:
                    cv.create_line(p(18), cy, p(18 + 274*fraction), cy,
                                   fill=color, width=p(6), capstyle="round")
            if remaining_time is not None:
                cx, r = p(18 + 274*remaining_time), p(5)
                cv.create_oval(cx-r, cy-r, cx+r, cy+r,
                               fill="white", outline="#111923", width=p(1))

        center = self.COMPACT_HEIGHT // 2 if self.compact else 18
        label(207,center,"＋" if self.compact else "−",19,green)
        if not self.compact:
            label(15,19,"CODEX   /   剩餘額度",15)
        label(246,center,"↻",20,green)
        label(284,center,"×",19)
        for i,row in enumerate(self.rows):
            y = 53+80*i
            name,num,date,delta,quota_left,time_left = describe(row,time.time()) if row else (
                ["短期","長期"][i],"—","—","—",0,None)
            if self.compact:
                x = 10 + 96*i
                short = name.replace(" ", "")
                if len(short) > 3:
                    short = ("短期", "長期")[i]
                label(x,center,short,12,dim)
                label(x+88,center,num,16,green,True)
                compact_progress(i == 0, quota_left, time_left)
                continue
            label(15,y,name,15)
            label(295,y,num,21,green,True)
            progress(y+21, quota_left, time_left)
            label(15,y+41,"重設 "+date,12,dim)
            label(295,y+41,"剩 "+delta,13,"#c8deff",True)
        if self.compact:
            return
        label(15,203,"更新中…" if self.busy else self.status,12,dim)
        label(295,203,"● 剩餘時間",12,"white",True)


if __name__ == "__main__":
    user.SetProcessDPIAware()
    mutex_name = "Local\\CodexUsageMonitor" + str(DEMO)
    kernel.CreateMutexW.restype = w.HANDLE
    mutex = kernel.CreateMutexW(None, False, mutex_name)
    if kernel.GetLastError() != 183:  # ERROR_ALREADY_EXISTS
        Overlay().root.mainloop()
