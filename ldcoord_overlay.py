# -*- coding: utf-8 -*-
"""
LDCoord —— 雷电模拟器坐标悬浮窗（纯 Win32 + ctypes，无需任何第三方库）

用法：鼠标移到雷电模拟器窗口的画面上，悬浮窗实时显示模拟器内坐标（默认 1280x720）。
  · 左键单击悬浮窗 = 复制 "x,y" 到剪贴板
  · 按住拖动 = 移动悬浮窗位置（位置会记住）
  · 右键 = 菜单（鼠标穿透 / 回右上角 / 退出）
  · Ctrl+Alt+F9 = 切换鼠标穿透（穿透后只能用这个热键恢复）

同目录 config.json 会自动生成，坐标有固定偏差时可微调 dx / dy。
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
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
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.InvalidateRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT), ctypes.c_bool]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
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
user32.SetCapture.argtypes = [wt.HWND]
user32.ReleaseCapture.argtypes = []
user32.GetSystemMetrics.argtypes = [ctypes.c_int]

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

WS_POPUP = 0x80000000
WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x8, 0x80, 0x80000, 0x20
SW_SHOWNA = 8
GWL_EXSTYLE = -20
SRCCOPY = 0x00CC0020
TRANSPARENT_BK = 1
VK_F9 = 0x78
MOD_ALT, MOD_CONTROL = 0x0001, 0x0002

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
}


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    raw = {}
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cfg.update(raw)
    except Exception:
        pass
    # 兼容旧键名：早期 config.example.json 写的是 top_bar，代码读的是 toolbar
    if isinstance(raw, dict) and raw.get("top_bar") and "toolbar" not in raw:
        try:
            cfg["toolbar"] = float(raw["top_bar"])
        except (TypeError, ValueError):
            pass
    return cfg


def save_cfg(cfg):
    try:
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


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
    return bool(hwnd) and exe_name_of(hwnd) in ("dnplayer.exe", "dnmultiplayer.exe")


def wnd_title(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def client_box(hwnd):
    cr = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(cr))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, cr.right - cr.left, cr.bottom - cr.top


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
        self.drag_start = None
        self.drag_origin = None
        self.moved = False
        self.payload = ("把鼠标移到模拟器窗口上", "--", "--", None)
        self.copy_flash = False
        self._res_cache = {}
        self.last_live = None

        self.hinst = kernel32.GetModuleHandleW(None)
        self._proc = WNDPROC(self._wndproc)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = self.hinst
        wc.hCursor = user32.LoadCursorW(None, 32512)
        wc.lpszClassName = CLS_NAME
        user32.RegisterClassW(ctypes.byref(wc))

        ex = WS_EX_TOPMOST | WS_EX_LAYERED | WS_EX_TOOLWINDOW
        if self.cfg.get("click_through"):
            ex |= WS_EX_TRANSPARENT

        x, y = self.cfg.get("x"), self.cfg.get("y")
        if x is None or y is None:
            x, y = user32.GetSystemMetrics(0) - WIN_W - 40, 90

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

        user32.RegisterHotKey(self.hwnd, 1, MOD_CONTROL | MOD_ALT, VK_F9)
        user32.ShowWindow(self.hwnd, SW_SHOWNA)
        user32.SetTimer(self.hwnd, 1, 40, None)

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

    def compute(self):
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        root = user32.GetAncestor(user32.WindowFromPoint(pt), 2)
        if root == self.hwnd:
            return self.payload  # 鼠标在自己身上，保持上一次读数

        if not is_ld_window(root):
            # 刚离开画面时保留上次读数一小段时间：否则鼠标从画面挪到悬浮窗的路上
            # 一旦经过桌面，读数就被清空，左键复制就变成空操作了。
            live = self.last_live
            if live and time.time() - live[3] < self.STALE_SEC:
                return (live[0] + "  (已离开)", str(live[1]), str(live[2]), (live[1], live[2]))
            return ("把鼠标移到模拟器窗口上", "--", "--", None)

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
        gx = (pt.x - x0) / scale + float(self.cfg.get("dx") or 0)
        gy = (pt.y - y0) / scale + float(self.cfg.get("dy") or 0)

        if DEBUG:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write("cur=%d,%d win=%s box=%s scale=%.4f x0=%.1f y0=%.1f gx=%.1f gy=%.1f\n"
                        % (pt.x, pt.y, root, (wr.left, wr.top, Ww, Wh), scale, x0, y0, gx, gy))

        name = wnd_title(root)[:10] or "雷电模拟器"
        if not (0 <= gx < gw and 0 <= gy < gh):
            return (name + "  画面外", "--", "--", None)

        # 边界钳位：鼠标停在最右一列时 gx 可能是 1279.6，round 成 1280 就越界了
        ix = min(gw - 1, max(0, int(round(gx))))
        iy = min(gh - 1, max(0, int(round(gy))))
        label = name + ("  %d×%d" % (gw, gh) if exact else "  %d×%d?" % (gw, gh))
        self.last_live = (name, ix, iy, time.time())
        return (label, str(ix), str(iy), (ix, iy))

    def refresh(self):
        try:
            p = self.compute()
        except Exception:
            # 换算失败不该让整个悬浮窗崩掉（比如实例配置正好在被写入）
            return
        if p != self.payload:
            self.payload = p
            user32.InvalidateRect(self.hwnd, None, True)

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

        hint = "已复制到剪贴板" if self.copy_flash else "左键复制 · 右键菜单"
        gdi32.SelectObject(hdc, self.f_small)
        gdi32.SetTextColor(hdc, COL_OK if self.copy_flash else COL_HINT)
        gdi32.TextOutW(hdc, 12, 72, hint, len(hint))

    # ---------- 行为 ----------
    def do_copy(self):
        if self.payload[3]:
            set_clipboard("%d,%d" % self.payload[3])
            self.copy_flash = True
            user32.SetTimer(self.hwnd, 2, 900, None)
            user32.InvalidateRect(self.hwnd, None, False)

    def toggle_through(self):
        st = not bool(self.cfg.get("click_through"))
        self.cfg["click_through"] = st
        save_cfg(self.cfg)
        ex = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        ex = (ex | WS_EX_TRANSPARENT) if st else (ex & ~WS_EX_TRANSPARENT)
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex)

    def remember_pos(self):
        r = wt.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(r))
        self.cfg["x"], self.cfg["y"] = r.left, r.top
        save_cfg(self.cfg)

    def menu(self):
        h = user32.CreatePopupMenu()
        user32.AppendMenuW(h, 0x0000, 1, "复制坐标")
        user32.AppendMenuW(h, 0x0000, 2, "取消鼠标穿透" if self.cfg.get("click_through") else "鼠标穿透")
        user32.AppendMenuW(h, 0x0000, 3, "回到右上角")
        user32.AppendMenuW(h, 0x0800, 0, None)
        user32.AppendMenuW(h, 0x0000, 4, "退出")
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        cmd = user32.TrackPopupMenu(h, 0x0100, pt.x, pt.y, 0, self.hwnd, None)
        user32.DestroyMenu(h)
        if cmd == 1:
            self.do_copy()
        elif cmd == 2:
            self.toggle_through()
        elif cmd == 3:
            user32.SetWindowPos(self.hwnd, -1, user32.GetSystemMetrics(0) - WIN_W - 40, 90,
                                0, 0, 0x0001 | 0x0004 | 0x0010)
            self.remember_pos()
        elif cmd == 4:
            self.remember_pos()
            user32.DestroyWindow(self.hwnd)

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
                self.copy_flash = False
                user32.InvalidateRect(hwnd, None, False)
            else:
                self.refresh()
            return 0
        if msg == 0x0201:  # WM_LBUTTONDOWN
            self.drag_start = wt.POINT()
            user32.GetCursorPos(ctypes.byref(self.drag_start))
            r = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            self.drag_origin = (r.left, r.top)
            self.moved = False
            user32.SetCapture(hwnd)
            return 0
        if msg == 0x0200 and self.drag_start is not None:  # WM_MOUSEMOVE
            pt = wt.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            dx, dy = pt.x - self.drag_start.x, pt.y - self.drag_start.y
            if abs(dx) > 3 or abs(dy) > 3:
                self.moved = True
            user32.SetWindowPos(hwnd, -1, self.drag_origin[0] + dx, self.drag_origin[1] + dy,
                                0, 0, 0x0001 | 0x0004 | 0x0010)
            return 0
        if msg == 0x0202:  # WM_LBUTTONUP
            user32.ReleaseCapture()
            if not self.moved:
                self.do_copy()
            self.drag_start = None
            self.remember_pos()
            return 0
        if msg == 0x0205:  # WM_RBUTTONUP
            self.menu()
            return 0
        if msg == 0x0312 and wp == 1:  # WM_HOTKEY
            self.toggle_through()
            return 0
        if msg == 0x0084:  # WM_NCHITTEST
            return 1
        if msg == 0x0002:  # WM_DESTROY
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def run(self):
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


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
