# -*- coding: utf-8 -*-
"""
LDCoord —— 雷电模拟器坐标悬浮窗（纯 Win32 + ctypes，无需任何第三方库）

用法：鼠标移到雷电模拟器窗口的画面上，悬浮窗显示模拟器内坐标（默认 1280x720）。
  · 在画面上单击 = 锁定这一个点的坐标（之后鼠标怎么移动，读数都不再变）
  · 左键单击悬浮窗 = 复制锁定的 "x,y" 到剪贴板
  · 按住悬浮窗拖动 = 移动窗口位置（只是在本次运行内移动，不写配置文件）
  · 右键 = 菜单（复制 / 取消锁定 / 鼠标穿透 / 回右上角 / 退出）
  · Ctrl+Alt+F9 = 切换鼠标穿透（穿透后点不到它，只能用这个热键切回来）

窗口位置只在这份运行里有效：下次启动仍会回到 config.json 里的 x / y，
没写或写得不在屏幕上时，就落在光标所在屏幕的右上角。

为什么要"锁定"：读取和操作抢同一个鼠标指针。原来实时跟随，你想复制就得把鼠标
移向悬浮窗，而移动路上读数已经变成边缘坐标了，复制到的是另一个点。改成单击即
锁定之后，复制的是你按下左键那一刻的点，中途不管怎么移动都不影响。

同目录 config.json 会自动生成，坐标有固定偏差时可微调 dx / dy。万一写坏了
（比如照着 README 抄进了注释），启动时会备份成 config.json.bad 并停止写盘，
不会拿默认值把你的设置盖掉。
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import threading
import time

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# ---------------- DPI 感知（保证鼠标/窗口坐标都是物理像素） ----------------
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

# ---------------- 类型声明（64 位下句柄必须声明 restype，否则会被截断） ----------------
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, ctypes.c_size_t, LRESULT)


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [("hdc", wt.HDC), ("fErase", wt.BOOL), ("rcPaint", wt.RECT),
                ("fRestore", wt.BOOL), ("fIncUpdate", wt.BOOL),
                ("rgbReserved", ctypes.c_byte * 32)]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT),
                ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]


user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, ctypes.c_size_t, LRESULT]
user32.GetDC.restype = wt.HDC
user32.GetDC.argtypes = [wt.HWND]
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.BeginPaint.restype = wt.HDC
user32.BeginPaint.argtypes = [wt.HWND, ctypes.POINTER(PAINTSTRUCT)]
user32.EndPaint.argtypes = [wt.HWND, ctypes.POINTER(PAINTSTRUCT)]
user32.CreateWindowExW.restype = wt.HWND
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   wt.HWND, wt.HMENU, wt.HINSTANCE, ctypes.c_void_p]
user32.WindowFromPoint.restype = wt.HWND
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.GetAncestor.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.LoadCursorW.restype = wt.HANDLE
user32.LoadCursorW.argtypes = [wt.HINSTANCE, ctypes.c_void_p]
user32.CreatePopupMenu.restype = wt.HMENU
user32.CreatePopupMenu.argtypes = []
user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
user32.TrackPopupMenu.restype = ctypes.c_int
user32.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, wt.HWND, ctypes.c_void_p]
user32.DestroyMenu.argtypes = [wt.HMENU]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
gdi32.TextOutW.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, wt.LPCWSTR, ctypes.c_int]
user32.FillRect.argtypes = [wt.HDC, ctypes.POINTER(wt.RECT), wt.HBRUSH]
user32.SetWindowRgn.restype = ctypes.c_int
user32.SetWindowRgn.argtypes = [wt.HWND, wt.HANDLE, ctypes.c_bool]
user32.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.DWORD, ctypes.c_ubyte, wt.DWORD]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wt.UINT]
user32.SetTimer.argtypes = [wt.HWND, ctypes.c_size_t, wt.UINT, ctypes.c_void_p]
user32.KillTimer.argtypes = [wt.HWND, ctypes.c_size_t]
user32.RegisterHotKey.restype = ctypes.c_bool
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.UnregisterHotKey.restype = ctypes.c_bool
user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
user32.SetCapture.argtypes = [wt.HWND]
user32.ReleaseCapture.argtypes = []
user32.SetCursor.argtypes = [wt.HANDLE]
user32.MonitorFromPoint.restype = wt.HMONITOR
user32.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]
user32.GetMonitorInfoW.argtypes = [wt.HMONITOR, ctypes.POINTER(MONITORINFO)]
user32.InvalidateRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT), ctypes.c_bool]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.PostQuitMessage.argtypes = [ctypes.c_int]

gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateSolidBrush.restype = wt.HBRUSH
gdi32.CreateSolidBrush.argtypes = [wt.COLORREF]
gdi32.CreateFontW.restype = wt.HFONT
gdi32.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.SetBkMode.argtypes = [wt.HDC, ctypes.c_int]
gdi32.SetTextColor.argtypes = [wt.HDC, wt.COLORREF]
gdi32.GetTextExtentPoint32W.argtypes = [wt.HDC, wt.LPCWSTR, ctypes.c_int,
                                        ctypes.POINTER(wt.SIZE)]
gdi32.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
gdi32.CreateRoundRectRgn.restype = wt.HANDLE
gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int] * 6

kernel32.GetModuleHandleW.restype = wt.HINSTANCE
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.OpenProcess.argtypes = [wt.DWORD, ctypes.c_bool, wt.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR,
                                                ctypes.POINTER(wt.DWORD)]
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.GlobalAlloc.restype = wt.HGLOBAL
kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
kernel32.GlobalFree.restype = wt.HGLOBAL
kernel32.GlobalFree.argtypes = [wt.HGLOBAL]
kernel32.CreateMutexW.restype = wt.HANDLE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, wt.LPCWSTR]

# 剪贴板：句柄必须按 HANDLE 传，否则 64 位下会被截成 32 位
user32.OpenClipboard.restype = ctypes.c_bool
user32.OpenClipboard.argtypes = [wt.HWND]
user32.EmptyClipboard.restype = ctypes.c_bool
user32.EmptyClipboard.argtypes = []
user32.SetClipboardData.restype = wt.HANDLE
user32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
user32.CloseClipboard.restype = ctypes.c_bool
user32.CloseClipboard.argtypes = []
user32.MessageBoxW.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.UINT]
user32.DestroyWindow.argtypes = [wt.HWND]
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]

# ---------------- 常量 ----------------
CLS_NAME = "LDCoordOverlayWnd"
WIN_W, WIN_H = 218, 100
ALPHA = 238

COL_BG = 0x00221E1E
COL_X = 0x00FFD17F     # COLORREF(BGR)：偏蓝
COL_Y = 0x0050C8FF     # 偏橙
COL_DIM = 0x00A3A3A9
COL_HINT = 0x007A7A82
COL_OK = 0x0090E0B0
COL_WARN = 0x00609AF0     # 暖橙色：配置/热键出问题时的警示

WS_POPUP = 0x80000000
WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x8, 0x80, 0x80000, 0x20
SW_SHOWNA = 8
GWL_EXSTYLE = -20
SRCCOPY = 0x00CC0020
TRANSPARENT_BK = 1
VK_LBUTTON = 0x01
VK_F9 = 0x78
MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
HK_THROUGH = 2        # RegisterHotKey 的热键编号
MSG_PRESS = 0x8002    # 自定义消息（WM_APP+2）：按键线程通知"左键按下了，坐标是这两个"
IDC_ARROW, IDC_SIZEALL = 32512, 32646
TICK_MS = 20          # 界面刷新周期（悬停读数）
PRESS_POLL_MS = 4     # 按键轮询间隔：决定"按下"被察觉的最长延迟
DRAG_SLOP = 3         # 移动超过这么多像素才算拖动，否则算单击复制

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(HERE, "config.json")
LOG_PATH = os.path.join(HERE, "debug.log")
DEBUG = bool(os.environ.get("LDCOORD_DEBUG"))
DEFAULT_CFG = {
    "x": None,
    "y": None,
    "click_through": False,
    "dx": 0,
    "dy": 0,
    "toolbar": 52,           # 顶部工具栏高度（物理像素）
    "border": 1,             # 画面左边界距窗口左边的像素
    "scale": None,           # 强制缩放比，null = 自动
    "auto_resolution": True, # 从 vms\config 自动识别分辨率
    "guest_w": 1280,
    "guest_h": 720,
    "lock_on_click": True,   # 在画面上单击即锁定该点坐标（关闭则退回纯实时跟随）
    "auto_copy": False,      # 锁定后顺便复制到剪贴板（穿透模式下尤其有用）
}


CFG_KEYS = tuple(DEFAULT_CFG)
CFG_BAD_PATH = CFG_PATH + ".bad"
_LOAD_ERROR = None      # 上次 load_cfg 失败的原因；非 None 时一律不写盘


def load_cfg():
    """读 config.json。

    写坏了（多一个逗号、抄了带注释的示例）不能就这么退默认值：那样下一次
    save_cfg 会把用户的设置整份盖掉。所以先把原文件备份成 config.json.bad，
    并置 _LOAD_ERROR 让后续写盘全部停手，界面上也会挂一条提示。
    """
    global _LOAD_ERROR
    cfg = dict(DEFAULT_CFG)
    _LOAD_ERROR = None
    raw = {}
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            raise ValueError("顶层要是一个 JSON 对象")
    except FileNotFoundError:
        raw = {}                      # 首次运行没有文件，属于正常情况
    except Exception as e:
        _LOAD_ERROR = "%s: %s" % (type(e).__name__, e)
        try:
            shutil.copyfile(CFG_PATH, CFG_BAD_PATH)
        except Exception:
            pass
        return cfg
    # 只接受认识的键：v1.3 删掉的热键项之类，不再跟着写回去
    cfg.update({k: v for k, v in raw.items() if k in DEFAULT_CFG})
    # 兼容旧键名：早期 config.example.json 写的是 top_bar，代码读的是 toolbar
    if raw.get("top_bar") and "toolbar" not in raw:
        try:
            cfg["toolbar"] = float(raw["top_bar"])
        except (TypeError, ValueError):
            pass
    return cfg


def save_cfg(cfg):
    """只写认识的键，且先写临时文件再原子替换（写一半断电也不会把配置留成空壳）"""
    if _LOAD_ERROR:
        return False                  # 手里的值本来是默认值，写回去等于毁掉用户的文件
    data = {k: cfg.get(k, DEFAULT_CFG[k]) for k in CFG_KEYS}
    tmp = CFG_PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, CFG_PATH)
        return True
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


# ---------------- 窗口位置 ----------------
def work_area_near_cursor():
    """光标所在那块屏幕的可用区域 (left, top, right, bottom)"""
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(mi)
    hmon = user32.MonitorFromPoint(pt, 2)      # MONITOR_DEFAULTTONEAREST
    if hmon and user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
        return mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom
    return 0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def default_pos():
    """默认位置：光标所在屏幕的右上角（多显示器时不固定在主屏）"""
    left, top, right, _ = work_area_near_cursor()
    return right - WIN_W - 24, top + 24


def on_any_monitor(x, y):
    """配置里写的 x/y 是否落在某块屏幕上（判断窗口会不会跑到看不见的地方）"""
    try:
        pt = wt.POINT(int(x) + WIN_W // 2, int(y) + WIN_H // 2)
    except (TypeError, ValueError):
        return False
    return bool(user32.MonitorFromPoint(pt, 0))   # MONITOR_DEFAULTTONULL


# ---------------- 窗口识别 ----------------
def exe_name_of(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    h = kernel32.OpenProcess(0x1000, False, pid.value)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(h)
    return ""


# exe_name_of 每次要 OpenProcess + 查进程路径，一帧一次太贵（实测把 10ms 的定时器
# 拖到 15.6ms，短按就漏）。这里按 (hwnd, 标题) 缓存几秒：标题变了或过期就重新查，
# 窗口句柄被系统复用时也不会张冠李戴。
_EXE_CACHE = {}
EXE_CACHE_SEC = 5.0


def exe_name_cached(hwnd, title):
    key = (hwnd, title)
    now = time.time()
    hit = _EXE_CACHE.get(key)
    if hit and now - hit[1] < EXE_CACHE_SEC:
        return hit[0]
    name = exe_name_of(hwnd)
    if len(_EXE_CACHE) > 64:          # 兜住多开时标题频繁变化的情况
        _EXE_CACHE.clear()
    _EXE_CACHE[key] = (name, now)
    return name


def exe_path_of(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    h = kernel32.OpenProcess(0x1000, False, pid.value)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value
    finally:
        kernel32.CloseHandle(h)
    return ""


def is_ld_window(hwnd):
    return bool(hwnd) and exe_name_cached(hwnd, wnd_title(hwnd)) in ("dnplayer.exe", "dnmultiplayer.exe")


def wnd_title(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def signed32(v):
    """WPARAM/LPARAM 是无符号传过来的，还原成有符号坐标（负坐标 = 副屏在左边）"""
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def set_clipboard(text):
    CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002
    data = text.encode("utf-16-le") + b"\x00\x00"
    if not user32.OpenClipboard(None):
        return False
    try:
        user32.EmptyClipboard()
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h:
            return False
        p = kernel32.GlobalLock(h)
        if not p:
            kernel32.GlobalFree(h)
            return False
        try:
            ctypes.memmove(p, data, len(data))
        finally:
            kernel32.GlobalUnlock(h)
        # 成功后所有权交给系统，不能再 GlobalFree
        if not user32.SetClipboardData(CF_UNICODETEXT, h):
            kernel32.GlobalFree(h)
            return False
        return True
    finally:
        user32.CloseClipboard()


class Overlay(object):
    STALE_SEC = 8.0   # 鼠标离开模拟器后，读数保留多久（秒）

    def __init__(self):
        self.cfg = load_cfg()
        self.hwnd = None
        self.payload = ("把鼠标移到模拟器窗口上", "--", "--", None)
        self.lock_payload = None    # 单击锁定的坐标：(标题, X, Y, (x, y))
        self.cur_hit = None         # 本帧鼠标在画面上的坐标：(标题, x, y)
        self.hover_text = None      # 悬停小字："悬停 640,359"
        self.flash_text = None      # 底部临时提示（已复制 / 已锁定）
        self._sig = None
        self._res_cache = {}
        self.last_live = None
        self.drag_from = None       # 拖动起点（屏幕坐标）
        self.drag_origin = None     # 按下那一刻窗口左上角
        self.dragging = False
        self._watch_stop = threading.Event()

        self.hinst = kernel32.GetModuleHandleW(None)
        self._proc = WNDPROC(self._wndproc)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = self.hinst
        wc.hCursor = user32.LoadCursorW(None, IDC_ARROW)
        wc.lpszClassName = CLS_NAME
        user32.RegisterClassW(ctypes.byref(wc))

        ex = WS_EX_TOPMOST | WS_EX_LAYERED | WS_EX_TOOLWINDOW
        if self.cfg.get("click_through"):
            ex |= WS_EX_TRANSPARENT

        # 位置：config 里写了有效坐标就用它，否则放到光标所在屏幕的右上角。
        # 拖动只在本次运行内改变位置，不写回 config，避免"下次启动位置又跑掉"。
        x, y = self.cfg.get("x"), self.cfg.get("y")
        if x is None or y is None or not on_any_monitor(x, y):
            x, y = default_pos()

        self.hwnd = user32.CreateWindowExW(ex, CLS_NAME, "LDCoord", WS_POPUP,
                                           int(x), int(y), WIN_W, WIN_H,
                                           None, None, self.hinst, None)
        if not self.hwnd:
            user32.MessageBoxW(None, "创建悬浮窗失败", "LDCoord", 0x10)
            raise SystemExit(1)

        user32.SetWindowRgn(self.hwnd,
                            gdi32.CreateRoundRectRgn(0, 0, WIN_W + 1, WIN_H + 1, 14, 14), True)
        user32.SetLayeredWindowAttributes(self.hwnd, 0, ALPHA, 0x2)

        self.f_big = gdi32.CreateFontW(-24, 0, 0, 0, 700, 0, 0, 0, 134, 0, 0, 5, 0, "Consolas")
        self.f_small = gdi32.CreateFontW(-13, 0, 0, 0, 400, 0, 0, 0, 134, 0, 0, 5, 0, "Microsoft YaHei UI")
        self.f_title = gdi32.CreateFontW(-13, 0, 0, 0, 600, 0, 0, 0, 134, 0, 0, 5, 0, "Microsoft YaHei UI")

        self.cur_drag = user32.LoadCursorW(None, IDC_SIZEALL)   # 拖动时显示四向箭头

        # 热键必须由窗口所属线程注册。抢不到（被别的程序占着，错误码 1409）不能当没发生：
        # 穿透一开着就点不到窗口、也打不开菜单，只能去任务管理器杀进程。所以这里
        # 直接放弃穿透状态，宁可这次不穿透，也不把人关在门外。
        self.hotkey_ok = bool(user32.RegisterHotKey(
            self.hwnd, HK_THROUGH, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_F9))
        self.cfg_warn = "配置有错 · 未写盘" if _LOAD_ERROR else None
        self.hotkey_warn = None if self.hotkey_ok else "热键被占 · 穿透已禁用"
        if not self.hotkey_ok and self.cfg.get("click_through"):
            self.cfg["click_through"] = False
            ex_off = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
            user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex_off & ~WS_EX_TRANSPARENT)

        user32.ShowWindow(self.hwnd, SW_SHOWNA)
        user32.SetTimer(self.hwnd, 1, TICK_MS, None)
        self.start_click_watcher()

        if self.cfg_warn:
            self.flash("配置有错 · 已备份 .bad")
        elif self.hotkey_warn:
            self.flash("F9 被占 · 穿透已禁用")

    # ---------- 位置 / 穿透 ----------
    def move_top_right(self):
        """回到光标所在屏幕的右上角（多显示器时不跳到主屏去）"""
        x, y = default_pos()
        user32.SetWindowPos(self.hwnd, -1, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010)

    def toggle_through(self):
        st = not bool(self.cfg.get("click_through"))
        if st and not self.hotkey_ok:
            # 热键没注册上就没有回来的路：一开穿透，菜单和窗口都点不到了
            self.flash("热键被占 · 不开穿透")
            return
        self.cfg["click_through"] = st
        saved = save_cfg(self.cfg)
        ex = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        ex = (ex | WS_EX_TRANSPARENT) if st else (ex & ~WS_EX_TRANSPARENT)
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex)
        if st:
            self.flash("已开穿透（F9 关闭）" if saved else "已开穿透（未存盘）")
        else:
            self.flash("已关穿透" if saved else "已关穿透（未存盘）")

    # ---------- 换算 ----------
    def guest_size(self, root):
        """优先读雷电自己的配置（按实例名匹配分辨率），失败则用 config.json 里的兜底值。

        返回 (宽, 高, 是否来自配置)；第三项为 False 时界面会打问号，提示读数可能不准。
        """
        try:
            gw = int(self.cfg.get("guest_w") or 1280)
            gh = int(self.cfg.get("guest_h") or 720)
        except (TypeError, ValueError):
            gw, gh = 1280, 720
        if gw <= 0 or gh <= 0:
            gw, gh = 1280, 720
        if not self.cfg.get("auto_resolution", True):
            return gw, gh, False

        title = wnd_title(root)
        cached = self._res_cache.get(title)
        # 缓存 2 秒即过期：改分辨率 / 重启实例后不用重启悬浮窗
        if cached and time.time() - cached[1] < 2.0:
            return cached[0]

        res, exact = (gw, gh), False
        try:
            exe = exe_path_of(root)
            vms = os.path.join(os.path.dirname(exe), "vms", "config")
            for fn in os.listdir(vms):
                if not fn.endswith(".config"):
                    continue
                try:
                    with open(os.path.join(vms, fn), "r", encoding="utf-8") as f:
                        d = json.load(f)
                except Exception:
                    continue
                if d.get("statusSettings.playerName") == title and "advancedSettings.resolution" in d:
                    r = d["advancedSettings.resolution"]
                    w, hh = int(r["width"]), int(r["height"])
                    if w > 0 and hh > 0:
                        res, exact = (w, hh), True
                    break
        except Exception:
            pass

        out = (res[0], res[1], exact)
        self._res_cache[title] = (out, time.time())
        return out

    def guest_at(self, px, py):
        """把屏幕点 (px, py) 换算成模拟器内坐标。

        返回 (标题, 画面宽, 画面高, 是否来自配置, x, y, 是否在画面内)；
        鼠标不在雷电窗口上时返回 None。窗口工具栏、黑边、桌面都算"不在画面内"。
        """
        root = user32.GetAncestor(user32.WindowFromPoint(wt.POINT(px, py)), 2)
        if not root or root == self.hwnd or not is_ld_window(root):
            return None

        wr = wt.RECT()
        user32.GetWindowRect(root, ctypes.byref(wr))
        Ww, Wh = wr.right - wr.left, wr.bottom - wr.top
        gw, gh, exact = self.guest_size(root)

        # 雷电窗口版式（1280x771 / 1000x620 / 2200x1320 / 2400x620 四种尺寸，
        # 960x540 / 1024x768 / 1600x900 / 1920x1080 / 2560x1440 五种分辨率像素比对实测）：
        #   窗口宽 = 画面宽，窗口高 = 画面高 + 51；
        #   画面在【去掉工具栏与左右边框后的区域】里等比缩放并居中，多余部分补黑边。
        TOOLBAR = float(self.cfg.get("toolbar") or 52)
        BORDER = float(self.cfg.get("border") if self.cfg.get("border") is not None else 1)
        scale = self.cfg.get("scale")
        if not scale:
            avail_w = max(1.0, Ww - 2 * BORDER)
            avail_h = max(1.0, Wh - TOOLBAR)
            sw, sh = avail_w / float(gw), avail_h / float(gh)
            scale = sw if sw * gh <= avail_h else sh
            if scale <= 0.05:
                scale = 1.0
        scale = float(scale)

        x0 = wr.left + (Ww - gw * scale) / 2.0
        y0 = wr.top + TOOLBAR + (Wh - TOOLBAR - gh * scale) / 2.0
        gx = (px - x0) / scale + float(self.cfg.get("dx") or 0)
        gy = (py - y0) / scale + float(self.cfg.get("dy") or 0)

        if DEBUG:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write("cur=%d,%d win=%s box=%s scale=%.4f x0=%.1f y0=%.1f gx=%.1f gy=%.1f\n"
                        % (px, py, root, (wr.left, wr.top, Ww, Wh), scale, x0, y0, gx, gy))

        name = wnd_title(root)[:10] or "雷电模拟器"
        label = name + ("  %d×%d" % (gw, gh) if exact else "  %d×%d?" % (gw, gh))
        if not (0 <= gx < gw and 0 <= gy < gh):
            return (label, gw, gh, exact, 0, 0, False)

        # 边界钳位：鼠标停在最右一列时 gx 可能是 1279.6，round 成 1280 就越界了
        ix = min(gw - 1, max(0, int(round(gx))))
        iy = min(gh - 1, max(0, int(round(gy))))
        return (label, gw, gh, exact, ix, iy, True)

    def compute(self):
        """每帧算一次要显示的内容，顺序：锁定值 > 实时悬停 > 刚离开的残留 > 空"""
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        g = self.guest_at(pt.x, pt.y)

        self.cur_hit = None
        self.hover_text = None
        if g and g[6]:
            self.cur_hit = (g[0], g[4], g[5])
            self.hover_text = "悬停 %d,%d" % (g[4], g[5])
            self.last_live = (g[0], g[4], g[5], time.time())

        if self.lock_payload:
            # 已经锁定了：大号数字就是锁定值，鼠标再怎么动都不变（悬停值放在小字里）
            return self.lock_payload

        if self.cur_hit:
            return (self.cur_hit[0], str(self.cur_hit[1]), str(self.cur_hit[2]),
                    (self.cur_hit[1], self.cur_hit[2]))

        # 刚离开画面时保留上次读数一小段时间：否则鼠标从画面挪到悬浮窗的路上
        # 一旦经过桌面，读数就被清空，左键复制就变成空操作了。
        live = self.last_live
        if live and time.time() - live[3] < self.STALE_SEC:
            return (live[0] + "  (已离开)", str(live[1]), str(live[2]), (live[1], live[2]))

        if g:
            return (g[0] + "  画面外", "--", "--", None)
        return ("把鼠标移到模拟器窗口上", "--", "--", None)

    def latch(self, label, x, y):
        """锁定一个点：之后鼠标去哪都不影响读数"""
        same = bool(self.lock_payload) and self.lock_payload[3] == (x, y)
        self.lock_payload = (label + "  ·锁定", str(x), str(y), (x, y))
        self.payload = self.lock_payload          # 立刻上屏，不等下一帧
        self.last_live = (label, x, y, time.time())
        if same:
            return                                # 同一个点反复点击，不要一直闪提示
        if self.cfg.get("auto_copy"):
            set_clipboard("%d,%d" % (x, y))
            self.flash("已锁定并复制 %d,%d" % (x, y))
        else:
            self.flash("已锁定 %d,%d" % (x, y))

    def start_click_watcher(self):
        """按键监听线程（不装钩子、不注入，只读 GetAsyncKeyState）

        为什么不放在 WM_TIMER 里：SetTimer 的周期会被系统量化到 15.6ms（64Hz），
        按下与抬起都落在同一个间隔内的快点击会被漏掉；而且那时锁存用的是上一帧
        算出的坐标，快速移动鼠标时可能差出几十像素。这里 4ms 轮询一次，一发现
        按下就把它那一刻的光标位置随消息交给窗口线程去换算。
        """
        def loop():
            prev = False
            while not self._watch_stop.is_set():
                if self.cfg.get("lock_on_click", True):
                    st = user32.GetAsyncKeyState(VK_LBUTTON) & 0xFFFF
                    down = bool(st & 0x8000)
                    # 0x0001 位兜住"两次查询之间按下过"，down 边沿兜住持续按住
                    if (st & 0x0001) or (down and not prev):
                        pt = wt.POINT()
                        user32.GetCursorPos(ctypes.byref(pt))
                        user32.PostMessageW(self.hwnd, MSG_PRESS, pt.x, pt.y)
                    prev = down
                else:
                    prev = False
                self._watch_stop.wait(PRESS_POLL_MS / 1000.0)
        threading.Thread(target=loop, daemon=True).start()

    def latch_at(self, px, py):
        """按下那一刻落在画面上就锁存这个点（坐标是按键线程当场取的，不是缓存值）"""
        g = self.guest_at(px, py)
        if not g or not g[6]:
            return
        self.latch(g[0], g[4], g[5])

    def refresh(self):
        try:
            p = self.compute()
        except Exception:
            # 换算失败不该让整个悬浮窗崩掉（比如实例配置正好在被写入）
            return
        sig = (p, self.hover_text, self.flash_text)
        if sig != self._sig:
            self._sig = sig
            self.payload = p
            user32.InvalidateRect(self.hwnd, None, True)

    def tick(self):
        self.refresh()

    # ---------- 绘制 ----------
    def fit_label(self, hdc, label, max_w):
        """标题行按实际像素宽度截断：只删实例名，保留后面的分辨率后缀"""
        sz = wt.SIZE()
        name, sep, suffix = label.partition("  ")
        text = label
        for _ in range(len(label) + 4):
            gdi32.GetTextExtentPoint32W(hdc, text, len(text), ctypes.byref(sz))
            if sz.cx <= max_w or not text:
                break
            if name:
                name = name[:-1]
                text = name + sep + suffix
            else:
                text = text[:-1]
        return text

    def paint(self, hdc):
        # 注意：分层窗口 + SetLayeredWindowAttributes 时，从内存 DC BitBlt 不会上屏，
        # 必须直接画到窗口 DC（已实测验证）。
        brush = gdi32.CreateSolidBrush(COL_BG)
        rc = wt.RECT(0, 0, WIN_W, WIN_H)
        user32.FillRect(hdc, ctypes.byref(rc), brush)
        gdi32.DeleteObject(brush)

        gdi32.SetBkMode(hdc, TRANSPARENT_BK)
        title, xs, ys, _ = self.payload

        gdi32.SelectObject(hdc, self.f_title)
        gdi32.SetTextColor(hdc, COL_DIM)
        title = self.fit_label(hdc, title, WIN_W - 24)
        gdi32.TextOutW(hdc, 12, 8, title, len(title))

        gdi32.SelectObject(hdc, self.f_big)
        gdi32.SetTextColor(hdc, COL_X)
        gdi32.TextOutW(hdc, 10, 28, "X", 1)
        gdi32.TextOutW(hdc, 32, 28, xs, len(xs))
        gdi32.SetTextColor(hdc, COL_Y)
        gdi32.TextOutW(hdc, 116, 28, "Y", 1)
        gdi32.TextOutW(hdc, 138, 28, ys, len(ys))

        hint, color = self.hint()
        gdi32.SelectObject(hdc, self.f_small)
        gdi32.SetTextColor(hdc, color)
        gdi32.TextOutW(hdc, 12, 72, hint, len(hint))

    def hint(self):
        """底部小字：拖动中 > 临时提示 > 配置/热键警示 > 实时悬停 > 常规说明"""
        if self.dragging:
            return "拖动中…松手结束", COL_DIM
        if self.flash_text:
            return self.flash_text, COL_OK
        warn = self.cfg_warn or self.hotkey_warn
        if warn:
            return warn, COL_WARN
        if self.hover_text:
            return self.hover_text, COL_DIM
        if self.lock_payload or not self.cfg.get("lock_on_click", True):
            return "左键复制 · 右键菜单", COL_HINT
        return "在画面上单击 · 锁定坐标", COL_HINT

    # ---------- 行为 ----------
    def flash(self, text):
        self.flash_text = text
        user32.SetTimer(self.hwnd, 2, 900, None)
        user32.InvalidateRect(self.hwnd, None, False)

    def do_copy(self):
        if not self.payload[3]:
            self.flash("还没有坐标，先移到画面上")
            return
        ok = set_clipboard("%d,%d" % self.payload[3])
        self.flash("已复制到剪贴板" if ok else "剪贴板被别的程序占着")

    def clear_lock(self):
        self.lock_payload = None
        self.flash("已取消锁定")
        self.refresh()

    def menu_items(self):
        """右键菜单的 (命令 id, 文字)；id 0 表示分隔线。单独抽出来便于测试"""
        if self.cfg.get("click_through"):
            through = "取消鼠标穿透"
        elif self.hotkey_ok:
            through = "鼠标穿透"
        else:
            through = "鼠标穿透（热键被占，不可用）"
        return [
            (1, "复制坐标"),
            (5, "取消锁定（回到实时）"),
            (0, None),
            (2, through),
            (3, "回到右上角"),
            (0, None),
            (4, "退出"),
        ]

    def menu(self):
        h = user32.CreatePopupMenu()
        for cmd, label in self.menu_items():
            if cmd:
                user32.AppendMenuW(h, 0x0000, cmd, label)
            else:
                user32.AppendMenuW(h, 0x0800, 0, None)
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        cmd = user32.TrackPopupMenu(h, 0x0100, pt.x, pt.y, 0, self.hwnd, None)
        user32.DestroyMenu(h)
        if cmd == 1:
            self.do_copy()
        elif cmd == 2:
            self.toggle_through()
        elif cmd == 3:
            self.move_top_right()
        elif cmd == 4:
            user32.DestroyWindow(self.hwnd)
        elif cmd == 5:
            self.clear_lock()

    # ---------- 消息 ----------
    def _wndproc(self, hwnd, msg, wp, lp):
        if msg == 0x000F:  # WM_PAINT
            ps = PAINTSTRUCT()
            hdc = user32.BeginPaint(hwnd, ctypes.byref(ps))
            self.paint(hdc)
            user32.EndPaint(hwnd, ctypes.byref(ps))
            return 0
        if msg == 0x0014:  # WM_ERASEBKGND
            return 1
        if msg == 0x0113:  # WM_TIMER
            if wp == 2:
                user32.KillTimer(hwnd, 2)
                self.flash_text = None
                user32.InvalidateRect(hwnd, None, False)
            else:
                self.tick()
            return 0
        if msg == 0x0201:  # WM_LBUTTONDOWN：按下先记录起点，等移动超过阈值才算拖动
            self.drag_from = wt.POINT()
            user32.GetCursorPos(ctypes.byref(self.drag_from))
            r = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            self.drag_origin = (r.left, r.top)
            self.dragging = False
            user32.SetCapture(hwnd)
            return 0
        if msg == 0x0200 and self.drag_from is not None:  # WM_MOUSEMOVE
            pt = wt.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            dx, dy = pt.x - self.drag_from.x, pt.y - self.drag_from.y
            if not self.dragging and (abs(dx) > DRAG_SLOP or abs(dy) > DRAG_SLOP):
                self.dragging = True
                user32.SetCursor(self.cur_drag)
                user32.InvalidateRect(hwnd, None, False)   # 让"拖动中…"立刻出现在底部
            if self.dragging:
                user32.SetWindowPos(hwnd, -1, self.drag_origin[0] + dx, self.drag_origin[1] + dy,
                                    0, 0, 0x0001 | 0x0004 | 0x0010)
            return 0
        if msg == 0x0020:  # WM_SETCURSOR：拖动过程中保持四向箭头
            if self.dragging:
                user32.SetCursor(self.cur_drag)
                return 1
            return 0
        if msg == 0x0202:  # WM_LBUTTONUP：拖动过就是移动窗口，没拖动过就是复制
            was_drag = self.dragging
            self.drag_from = None
            self.dragging = False
            user32.ReleaseCapture()
            user32.SetCursor(user32.LoadCursorW(None, IDC_ARROW))
            if was_drag:
                # 只移动窗口，不写 config：位置只在这份运行里有效
                self.flash("位置已移动")
            else:
                self.do_copy()
            return 0
        if msg == 0x0215:  # WM_CAPTURECHANGED：捕获被抢走（比如弹出菜单）时收尾
            if self.drag_from is not None:
                user32.SetCursor(user32.LoadCursorW(None, IDC_ARROW))
            self.drag_from = None
            self.dragging = False
            return 0
        if msg == 0x0205:  # WM_RBUTTONUP
            self.menu()
            return 0
        if msg == 0x0312 and wp == HK_THROUGH:   # WM_HOTKEY：Ctrl+Alt+F9 切换穿透
            self.toggle_through()
            return 0
        if msg == MSG_PRESS:                     # 按键线程报告：左键按下，坐标在 wp/lp
            try:
                self.latch_at(signed32(wp), signed32(lp))
            except Exception:
                pass
            return 0
        if msg == 0x0084:  # WM_NCHITTEST
            return 1
        if msg == 0x0002:  # WM_DESTROY
            self._watch_stop.set()
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def run(self):
        # 把系统时钟精度提到 1ms：否则 time.sleep / SetTimer 会被量化到 15.6ms，
        # 按键线程的 4ms 轮询就变成 15.6ms，快点击会漏。退出时还原。
        try:
            winmm = ctypes.WinDLL("winmm")
            winmm.timeBeginPeriod(1)
        except Exception:
            winmm = None
        try:
            msg = wt.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            self._watch_stop.set()
            if winmm:
                try:
                    winmm.timeEndPeriod(1)
                except Exception:
                    pass


def main():
    # 单实例锁放在本会话命名空间：机器上另一个人登录后仍可自己跑一份
    kernel32.CreateMutexW(None, False, "Local\\LDCoordOverlaySingleInstance")
    if ctypes.get_last_error() == 183:   # ERROR_ALREADY_EXISTS
        return
    if DEBUG:
        try:
            open(LOG_PATH, "w").close()   # 每次启动清空，避免日志无限增长
        except Exception:
            pass
    Overlay().run()


if __name__ == "__main__":
    main()
