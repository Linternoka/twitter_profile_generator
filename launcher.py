# -*- coding: utf-8 -*-
"""
独立桌面壳：后台启动本地服务，用 WebView2 原生窗口打开界面。
源码运行：python launcher.py [端口]
打包后  ：双击 exe（入口即此逻辑）

环境变量：
  TPG_NO_WINDOW=1  只起服务、不开窗口（自检/脚本用）
  TPG_BROWSER=1    强制用默认浏览器打开（WebView2 不可用时的退路）
"""
import ctypes
import os
import sys
import threading
import traceback
import webbrowser
from ctypes import wintypes

# PyInstaller --windowed 下 sys.stdout/stderr 是 None；loguru 等库一写日志就会报
# "Cannot log to objects of type 'NoneType'"，所以先兜住。
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import paths
from app import start_server, stop_server

WINDOW_TITLE = "推特用户画像生成器"

if os.name == "nt":
    _user32 = ctypes.windll.user32
    _user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _user32.FindWindowW.restype = wintypes.HWND
    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.GetWindowRect.restype = wintypes.BOOL
    _user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_uint]
    _user32.SetWindowPos.restype = wintypes.BOOL
    _user32.IsZoomed.argtypes = [wintypes.HWND]
    _user32.IsZoomed.restype = wintypes.BOOL
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    _user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_uint]
    _user32.MessageBoxW.restype = ctypes.c_int
else:
    _user32 = None

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010


def _find_window():
    """按标题找窗口，并用进程号确认是自己，避免同名窗口误匹配。"""
    if not _user32:
        return None
    h = _user32.FindWindowW(None, WINDOW_TITLE)
    if not h:
        return None
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    if pid.value != os.getpid():
        return None
    return h


def _log_error(text: str) -> None:
    try:
        os.makedirs(paths.user_dir(), exist_ok=True)
        with open(os.path.join(paths.user_dir(), "软件错误.log"), "a", encoding="utf-8") as f:
            f.write(text.rstrip() + "\n")
    except Exception:
        pass


def _open_window(url: str) -> None:
    """用 WebView2 打开无边框原生窗口；关闭窗口后返回。"""
    import webview

    class ShellApi:
        """给页面右上角的最小化/最大化/关闭按钮、标题栏拖动和边缘缩放用。"""
        def __init__(self):
            self._drag = None
            self._resize = None

        def _hwnd(self):
            h = win_ref.get("hwnd")
            if h:
                return h
            h = _find_window()
            win_ref["hwnd"] = h
            return h

        def minimize(self):
            w = win_ref.get("w")
            if w:
                w.minimize()

        def toggle_maximize(self):
            w = win_ref.get("w")
            h = self._hwnd()
            if not w or not h or not _user32:
                return False
            if _user32.IsZoomed(h):
                w.restore()
            else:
                w.maximize()
            return True

        def close_window(self):
            w = win_ref.get("w")
            if w:
                w.destroy()

        def drag_start(self, sx, sy):
            h = self._hwnd()
            if not h or not _user32:
                return
            if _user32.IsZoomed(h):
                w = win_ref.get("w")
                if w:
                    w.restore()
            r = wintypes.RECT()
            _user32.GetWindowRect(h, ctypes.byref(r))
            self._drag = (float(sx), float(sy), r.left, r.top)

        def drag_move(self, sx, sy):
            if not self._drag or not _user32:
                return
            h = self._hwnd()
            if not h:
                return
            x0, y0, left, top = self._drag
            x = int(round(left + float(sx) - x0))
            y = int(round(top + float(sy) - y0))
            _user32.SetWindowPos(h, 0, x, y, 0, 0,
                                 SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)

        def drag_end(self):
            self._drag = None

        def resize_start(self, edge, sx, sy):
            h = self._hwnd()
            if not h or not _user32 or _user32.IsZoomed(h):
                return
            r = wintypes.RECT()
            _user32.GetWindowRect(h, ctypes.byref(r))
            self._resize = (str(edge), float(sx), float(sy),
                            r.left, r.top, r.right, r.bottom)

        def resize_move(self, sx, sy):
            if not self._resize or not _user32:
                return
            h = self._hwnd()
            if not h:
                return
            edge, x0, y0, left, top, right, bottom = self._resize
            dx = float(sx) - x0
            dy = float(sy) - y0
            l, t, r, b = left, top, right, bottom
            if "w" in edge:
                l = int(round(left + dx))
            if "e" in edge:
                r = int(round(right + dx))
            if "n" in edge:
                t = int(round(top + dy))
            if "s" in edge:
                b = int(round(bottom + dy))
            # 最小尺寸（物理像素，约等于 980x640 逻辑尺寸在高 DPI 下略小）
            min_w, min_h = 900, 580
            if r - l < min_w:
                if "w" in edge:
                    l = r - min_w
                else:
                    r = l + min_w
            if b - t < min_h:
                if "n" in edge:
                    t = b - min_h
                else:
                    b = t + min_h
            _user32.SetWindowPos(h, 0, l, t, r - l, b - t,
                                 SWP_NOZORDER | SWP_NOACTIVATE)

        def resize_end(self):
            self._resize = None

    win_ref = {}
    api = ShellApi()
    shell_url = url + ("&" if "?" in url else "?") + "shell=native"
    w = webview.create_window(
        WINDOW_TITLE, shell_url,
        width=1180, height=860, min_size=(980, 640),
        background_color="#0f1011",
        text_select=True,
        frameless=True,
        easy_drag=False,
        js_api=api,
    )
    if not w:
        raise RuntimeError("WebView2 窗口创建失败")
    win_ref["w"] = w

    def _cache_hwnd():
        win_ref["hwnd"] = _find_window()

    webview.start(_cache_hwnd)


def main() -> int:
    port = 8001
    force = False
    for a in sys.argv[1:]:
        if a in ("--force", "-f"):
            force = True
        elif a.isdigit():
            port = int(a)
    server = start_server(port, force=force)
    if server is None:
        return 1
    url = f"http://127.0.0.1:{port}"
    no_window = os.environ.get("TPG_NO_WINDOW", "").strip() == "1"
    use_browser = os.environ.get("TPG_BROWSER", "").strip() == "1"
    try:
        if no_window:
            server.serve_forever()
            return 0
        if use_browser:
            webbrowser.open(url)
            server.serve_forever()
            return 0
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            _open_window(url)
        except Exception:
            # 无边框 WebView2 失败时不常驻一个后台服务：报错退出，用户可显式走浏览器模式
            _log_error("原生窗口启动失败：\n" + traceback.format_exc())
            if _user32:
                _user32.MessageBoxW(
                    None,
                    "原生窗口启动失败。\n可设置 TPG_BROWSER=1 用浏览器启动；"
                    "详情见用户数据目录的 软件错误.log。",
                    "推特用户画像生成器",
                    0x10,
                )
            return 1
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        stop_server(server)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        _log_error(traceback.format_exc())
        sys.exit(1)