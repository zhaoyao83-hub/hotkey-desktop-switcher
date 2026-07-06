#!/usr/bin/env python3
"""
Windows 虚拟桌面切换脚本（CLI + Tkinter GUI）。

- CLI 模式：自动尝试多组候选热键并打印“实际生效”组合
- GUI 模式：用户可自定义上一个/下一个/退出热键，并保存到本地配置文件
"""

import argparse
import ctypes
import json
import signal
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path
from queue import Empty, Queue
from typing import Callable, Optional

try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except Exception:  # pragma: no cover - 在无 tkinter 环境下回退到 CLI
    tk = None
    messagebox = None
    ttk = None


# Windows API 常量
WM_QUIT = 0x0012
WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
VK_F8 = 0x77
VK_F9 = 0x78
VK_F10 = 0x79
VK_F12 = 0x7B
VK_LEFT = 0x25
VK_RIGHT = 0x27
VK_Q = 0x51
VK_E = 0x45
VK_X = 0x58
VK_LWIN = 0x5B
VK_LCONTROL = 0xA2

# 热键 ID（在消息循环中用于区分“上一个 / 下一个 / 退出”）
HOTKEY_PREV = 1
HOTKEY_NEXT = 2
HOTKEY_EXIT = 3

CONFIG_PATH = Path(__file__).with_name("hotkey_config.json")
DEFAULT_GUI_CONFIG = {
    "prev_hotkey": "F8",
    "next_hotkey": "F9",
    "exit_hotkey": "F10",
}

# 切换热键候选（按顺序尝试）:
# (修饰键, 上一个桌面按键, 下一个桌面按键, 文案prev, 文案next)
HOTKEY_CANDIDATES = [
    (
        0,
        VK_F8,
        VK_F9,
        "F8",
        "F9",
    ),
    (
        MOD_CONTROL | MOD_ALT,
        VK_Q,
        VK_E,
        "Ctrl + Alt + Q",
        "Ctrl + Alt + E",
    ),
    (
        MOD_CONTROL | MOD_ALT,
        VK_LEFT,
        VK_RIGHT,
        "Ctrl + Alt + Left",
        "Ctrl + Alt + Right",
    ),
    (
        MOD_CONTROL | MOD_SHIFT | MOD_ALT,
        VK_LEFT,
        VK_RIGHT,
        "Ctrl + Shift + Alt + Left",
        "Ctrl + Shift + Alt + Right",
    ),
]

# 退出热键候选（按顺序尝试）: (修饰键, 按键, 文案)
EXIT_HOTKEY_CANDIDATES = [
    (0, VK_F10, "F10"),
    (0, VK_F12, "F12"),
    (MOD_CONTROL | MOD_ALT, VK_X, "Ctrl + Alt + X"),
]

MODIFIER_TOKEN_TO_FLAG = {
    "CTRL": MOD_CONTROL,
    "CONTROL": MOD_CONTROL,
    "ALT": MOD_ALT,
    "SHIFT": MOD_SHIFT,
    "WIN": MOD_WIN,
    "WINDOWS": MOD_WIN,
}

SPECIAL_KEY_TOKEN_TO_VK = {
    "LEFT": VK_LEFT,
    "RIGHT": VK_RIGHT,
    "UP": 0x26,
    "DOWN": 0x28,
    "SPACE": 0x20,
    "TAB": 0x09,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "ENTER": 0x0D,
    "BACKSPACE": 0x08,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
    "INSERT": 0x2D,
}

SPECIAL_VK_TO_DISPLAY = {
    VK_LEFT: "Left",
    VK_RIGHT: "Right",
    0x26: "Up",
    0x28: "Down",
    0x20: "Space",
    0x09: "Tab",
    0x1B: "Esc",
    0x0D: "Enter",
    0x08: "Backspace",
    0x2E: "Delete",
    0x24: "Home",
    0x23: "End",
    0x21: "PageUp",
    0x22: "PageDown",
    0x2D: "Insert",
}

MODIFIER_DISPLAY_ORDER = [
    (MOD_CONTROL, "Ctrl"),
    (MOD_ALT, "Alt"),
    (MOD_SHIFT, "Shift"),
    (MOD_WIN, "Win"),
]


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt_x", wintypes.LONG),
        ("pt_y", wintypes.LONG),
        ("lPrivate", wintypes.DWORD),
    ]


KEYEVENTF_KEYUP = 0x0002
INPUT_KEYBOARD = 1
ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", INPUTUNION)]


LPINPUT = ctypes.POINTER(INPUT)
user32.SendInput.argtypes = (wintypes.UINT, LPINPUT, ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
user32.PostThreadMessageW.argtypes = (
    wintypes.DWORD,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
)
user32.PostThreadMessageW.restype = wintypes.BOOL


def _default_logger(text: str) -> None:
    print(text, flush=True)


def _vk_to_display_name(vk: int) -> str:
    if ord("A") <= vk <= ord("Z"):
        return chr(vk)
    if ord("0") <= vk <= ord("9"):
        return chr(vk)
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x6F}"
    if vk in SPECIAL_VK_TO_DISPLAY:
        return SPECIAL_VK_TO_DISPLAY[vk]
    return f"VK_{vk}"


def _resolve_primary_key_token(token: str) -> int:
    if len(token) == 1 and token.isalnum():
        return ord(token.upper())

    if token.startswith("F") and token[1:].isdigit():
        value = int(token[1:])
        if 1 <= value <= 24:
            return 0x6F + value

    if token in SPECIAL_KEY_TOKEN_TO_VK:
        return SPECIAL_KEY_TOKEN_TO_VK[token]

    raise ValueError(f"不支持的主键: {token}")


def normalize_hotkey_text(hotkey_text: str) -> tuple[int, int, str]:
    """
    解析并标准化热键文本，返回:
    (modifiers, vk, normalized_text)
    """
    parts = [part.strip() for part in hotkey_text.split("+") if part.strip()]
    if not parts:
        raise ValueError("热键不能为空")

    modifiers = 0
    primary_vk: Optional[int] = None
    for part in parts:
        token = part.replace(" ", "").upper()
        if token in MODIFIER_TOKEN_TO_FLAG:
            modifiers |= MODIFIER_TOKEN_TO_FLAG[token]
            continue
        if primary_vk is not None:
            raise ValueError(f"只能有一个主键，检测到多余键: {part}")
        primary_vk = _resolve_primary_key_token(token)

    if primary_vk is None:
        raise ValueError("热键必须包含一个主键，例如 F8 或 Q")

    text_parts = [name for flag, name in MODIFIER_DISPLAY_ORDER if modifiers & flag]
    text_parts.append(_vk_to_display_name(primary_vk))
    normalized = " + ".join(text_parts)
    return modifiers, primary_vk, normalized


def load_gui_config() -> dict[str, str]:
    config = dict(DEFAULT_GUI_CONFIG)
    if not CONFIG_PATH.exists():
        return config

    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return config

        for key in config:
            value = raw.get(key)
            if isinstance(value, str) and value.strip():
                config[key] = value.strip()
    except Exception:
        return config

    return config


def save_gui_config(config: dict[str, str]) -> None:
    CONFIG_PATH.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _send_key(vk: int, key_up: bool = False) -> None:
    flags = KEYEVENTF_KEYUP if key_up else 0
    input_struct = INPUT(
        type=INPUT_KEYBOARD,
        union=INPUTUNION(
            ki=KEYBDINPUT(
                wVk=vk,
                wScan=0,
                dwFlags=flags,
                time=0,
                dwExtraInfo=0,
            )
        ),
    )
    sent = user32.SendInput(1, ctypes.byref(input_struct), ctypes.sizeof(INPUT))
    if sent != 1:
        error_code = ctypes.get_last_error()
        if error_code != 0:
            raise ctypes.WinError(error_code)
        raise RuntimeError("SendInput 返回 0（未提供系统错误码）")


def _send_key_legacy(vk: int, key_up: bool = False) -> None:
    flags = KEYEVENTF_KEYUP if key_up else 0
    user32.keybd_event(vk, 0, flags, 0)


def send_key_combo(vk_arrow: int) -> None:
    """
    发送 Win + Ctrl + Left/Right 组合键，实现虚拟桌面切换。
    """
    # 让触发热键先自然抬起，避免 Alt/Ctrl 仍处于按下状态导致组合键无效
    time.sleep(0.06)

    try:
        _send_key(VK_LWIN)
        _send_key(VK_LCONTROL)
        _send_key(vk_arrow)

        # 释放按键（逆序）
        _send_key(vk_arrow, key_up=True)
        _send_key(VK_LCONTROL, key_up=True)
        _send_key(VK_LWIN, key_up=True)
    except Exception:
        # 某些机器 SendInput 对结构体或权限更敏感，回退到 keybd_event。
        _send_key_legacy(VK_LWIN)
        _send_key_legacy(VK_LCONTROL)
        _send_key_legacy(vk_arrow)
        _send_key_legacy(vk_arrow, key_up=True)
        _send_key_legacy(VK_LCONTROL, key_up=True)
        _send_key_legacy(VK_LWIN, key_up=True)


def switch_desktop_async(
    vk_arrow: int,
    direction_text: str,
    logger: Optional[Callable[[str], None]] = None,
) -> None:
    sink = logger or _default_logger

    def worker() -> None:
        try:
            send_key_combo(vk_arrow)
            sink(f"已触发: 切换到{direction_text}桌面")
        except Exception as exc:
            sink(f"切换失败: {exc}")

    threading.Thread(target=worker, daemon=True).start()


def _register_hotkey_pair(modifiers: int, prev_vk: int, next_vk: int) -> bool:
    """
    尝试注册一组上/下桌面热键。
    """
    if not user32.RegisterHotKey(None, HOTKEY_PREV, modifiers, prev_vk):
        return False

    if not user32.RegisterHotKey(None, HOTKEY_NEXT, modifiers, next_vk):
        user32.UnregisterHotKey(None, HOTKEY_PREV)
        return False

    return True


def register_hotkeys() -> tuple[str, str]:
    """
    依次尝试注册“切换桌面”热键，直到成功。
    返回最终生效的两个热键文案（上一个/下一个）。
    """
    tried: list[str] = []
    for modifiers, prev_vk, next_vk, prev_text, next_text in HOTKEY_CANDIDATES:
        if _register_hotkey_pair(modifiers, prev_vk, next_vk):
            return prev_text, next_text
        tried.append(f"{prev_text}/{next_text}")

    raise RuntimeError(
        "没有可用的热键组合（可能都被占用）。已尝试: " + "、".join(tried)
    )


def register_exit_hotkey() -> str:
    """
    依次尝试注册退出热键，成功时返回最终生效的文案。
    """
    tried: list[str] = []
    for modifiers, vk, text in EXIT_HOTKEY_CANDIDATES:
        if user32.RegisterHotKey(None, HOTKEY_EXIT, modifiers, vk):
            return text
        tried.append(text)

    raise RuntimeError("退出热键不可用。已尝试: " + "、".join(tried))


def register_custom_hotkeys(
    prev_text: str,
    next_text: str,
    exit_text: str,
) -> tuple[str, str, str]:
    prev_mod, prev_vk, prev_hotkey_text = normalize_hotkey_text(prev_text)
    next_mod, next_vk, next_hotkey_text = normalize_hotkey_text(next_text)
    exit_mod, exit_vk, exit_hotkey_text = normalize_hotkey_text(exit_text)

    combos = {
        (prev_mod, prev_vk): "上一个桌面",
        (next_mod, next_vk): "下一个桌面",
        (exit_mod, exit_vk): "退出脚本",
    }
    if len(combos) != 3:
        raise ValueError("三个热键不能重复，请修改后重试")

    if not user32.RegisterHotKey(None, HOTKEY_PREV, prev_mod, prev_vk):
        raise RuntimeError(f"无法注册热键: {prev_hotkey_text}")

    if not user32.RegisterHotKey(None, HOTKEY_NEXT, next_mod, next_vk):
        user32.UnregisterHotKey(None, HOTKEY_PREV)
        raise RuntimeError(f"无法注册热键: {next_hotkey_text}")

    if not user32.RegisterHotKey(None, HOTKEY_EXIT, exit_mod, exit_vk):
        user32.UnregisterHotKey(None, HOTKEY_PREV)
        user32.UnregisterHotKey(None, HOTKEY_NEXT)
        raise RuntimeError(f"无法注册热键: {exit_hotkey_text}")

    return prev_hotkey_text, next_hotkey_text, exit_hotkey_text


def unregister_hotkeys() -> None:
    user32.UnregisterHotKey(None, HOTKEY_PREV)
    user32.UnregisterHotKey(None, HOTKEY_NEXT)
    user32.UnregisterHotKey(None, HOTKEY_EXIT)


def main_cli() -> int:
    try:
        prev_hotkey_text, next_hotkey_text = register_hotkeys()
        exit_hotkey_text = register_exit_hotkey()
    except Exception as exc:
        print(f"启动失败: {exc}")
        unregister_hotkeys()
        return 1

    print("Windows 桌面切换热键已启动（CLI 模式）。")
    print(f"{prev_hotkey_text} -> 上一个桌面")
    print(f"{next_hotkey_text} -> 下一个桌面")
    print(f"{exit_hotkey_text} -> 退出脚本")
    print("提示: 若与预期不一致，请以上述实际打印热键为准。")
    print("也可在控制台按 Ctrl + C 退出。")

    def handle_sigint(_sig, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, handle_sigint)

    msg = MSG()
    try:
        while True:
            result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if result == 0:
                break  # WM_QUIT
            if result == -1:
                print("消息循环异常退出。")
                return 1

            if msg.message == WM_HOTKEY:
                hotkey_id = msg.wParam
                if hotkey_id == HOTKEY_PREV:
                    switch_desktop_async(VK_LEFT, "上一个")
                elif hotkey_id == HOTKEY_NEXT:
                    switch_desktop_async(VK_RIGHT, "下一个")
                elif hotkey_id == HOTKEY_EXIT:
                    print("收到退出热键，正在停止...", flush=True)
                    user32.PostQuitMessage(0)

            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
    except KeyboardInterrupt:
        print("\n收到退出信号，正在停止...")
    finally:
        unregister_hotkeys()
        print("热键已取消注册。")

    return 0


class HotkeyRuntime:
    """
    GUI 模式下的热键注册和消息循环运行器（后台线程）。
    """

    def __init__(self, logger: Callable[[str], None]) -> None:
        self._logger = logger
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._lock = threading.Lock()
        self._running = False

    @property
    def running(self) -> bool:
        with self._lock:
            return self._running

    def start(self, config: dict[str, str]) -> None:
        with self._lock:
            if self._running:
                raise RuntimeError("监听已在运行中")
            self._running = True
            self._thread = threading.Thread(
                target=self._run_loop,
                args=(config,),
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        with self._lock:
            thread_id = self._thread_id
            thread = self._thread

        if thread_id:
            user32.PostThreadMessageW(thread_id, WM_QUIT, 0, 0)
        if thread and thread.is_alive():
            thread.join(timeout=2.0)

    def _run_loop(self, config: dict[str, str]) -> None:
        self._thread_id = int(kernel32.GetCurrentThreadId())
        msg = MSG()
        started = False
        try:
            prev, nxt, ext = register_custom_hotkeys(
                config["prev_hotkey"],
                config["next_hotkey"],
                config["exit_hotkey"],
            )
            started = True
            self._logger("Windows 桌面切换热键已启动（Tkinter 模式）。")
            self._logger(f"{prev} -> 上一个桌面")
            self._logger(f"{nxt} -> 下一个桌面")
            self._logger(f"{ext} -> 退出脚本")

            while True:
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result == 0:
                    break
                if result == -1:
                    self._logger("消息循环异常退出。")
                    break

                if msg.message == WM_HOTKEY:
                    hotkey_id = msg.wParam
                    if hotkey_id == HOTKEY_PREV:
                        switch_desktop_async(VK_LEFT, "上一个", logger=self._logger)
                    elif hotkey_id == HOTKEY_NEXT:
                        switch_desktop_async(VK_RIGHT, "下一个", logger=self._logger)
                    elif hotkey_id == HOTKEY_EXIT:
                        self._logger("收到退出热键，正在停止...")
                        user32.PostQuitMessage(0)

                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:
            self._logger(f"启动失败: {exc}")
        finally:
            unregister_hotkeys()
            if started:
                self._logger("热键已取消注册。")
            with self._lock:
                self._running = False
                self._thread = None
                self._thread_id = None


class HotkeyGuiApp:
    """
    Tkinter 配置界面：
    - 用户配置热键
    - 保存到 hotkey_config.json
    - 启停热键监听
    """

    POLL_MS = 120

    def __init__(self, root: "tk.Tk") -> None:
        self.root = root
        self.root.title("Windows 虚拟桌面切换器")
        self.root.geometry("660x460")
        self.root.minsize(620, 430)

        config = load_gui_config()
        self.prev_var = tk.StringVar(value=config["prev_hotkey"])
        self.next_var = tk.StringVar(value=config["next_hotkey"])
        self.exit_var = tk.StringVar(value=config["exit_hotkey"])
        self.status_var = tk.StringVar(value="状态：未启动")

        self._log_queue: Queue[str] = Queue()
        self._runtime = HotkeyRuntime(self._enqueue_log)

        self._build_ui()
        self._refresh_button_state()
        self._enqueue_log("已加载配置。可先保存，再点击“启动监听”。")
        self.root.after(self.POLL_MS, self._poll_log_queue)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=16)
        container.pack(fill="both", expand=True)

        title = ttk.Label(container, text="虚拟桌面热键配置", font=("Segoe UI", 13, "bold"))
        title.pack(anchor="w", pady=(0, 12))

        form = ttk.Frame(container)
        form.pack(fill="x")

        self._build_row(form, 0, "上一个桌面热键", self.prev_var)
        self._build_row(form, 1, "下一个桌面热键", self.next_var)
        self._build_row(form, 2, "退出脚本热键", self.exit_var)

        hint = ttk.Label(
            container,
            text="格式示例: F8、Ctrl + Alt + Q、Ctrl + Shift + Alt + Left",
            foreground="#666666",
        )
        hint.pack(anchor="w", pady=(10, 10))

        button_bar = ttk.Frame(container)
        button_bar.pack(fill="x")

        self.save_btn = ttk.Button(button_bar, text="保存配置", command=self._on_save)
        self.start_btn = ttk.Button(button_bar, text="启动监听", command=self._on_start)
        self.stop_btn = ttk.Button(button_bar, text="停止监听", command=self._on_stop)
        self.reset_btn = ttk.Button(button_bar, text="恢复默认", command=self._on_reset)

        self.save_btn.pack(side="left")
        self.start_btn.pack(side="left", padx=(8, 0))
        self.stop_btn.pack(side="left", padx=(8, 0))
        self.reset_btn.pack(side="left", padx=(8, 0))

        status = ttk.Label(container, textvariable=self.status_var)
        status.pack(anchor="w", pady=(12, 8))

        self.log_text = tk.Text(container, height=14, wrap="word", state="disabled")
        self.log_text.pack(fill="both", expand=True)

    def _build_row(
        self,
        parent: "ttk.Frame",
        row: int,
        label_text: str,
        value_var: "tk.StringVar",
    ) -> None:
        label = ttk.Label(parent, text=label_text, width=16)
        entry = ttk.Entry(parent, textvariable=value_var)
        label.grid(row=row, column=0, sticky="w", padx=(0, 10), pady=6)
        entry.grid(row=row, column=1, sticky="ew", pady=6)
        parent.grid_columnconfigure(1, weight=1)

    def _enqueue_log(self, text: str) -> None:
        self._log_queue.put(text)

    def _append_log(self, text: str) -> None:
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{timestamp}] {text}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _poll_log_queue(self) -> None:
        while True:
            try:
                text = self._log_queue.get_nowait()
            except Empty:
                break
            self._append_log(text)
        self._refresh_button_state()
        self.root.after(self.POLL_MS, self._poll_log_queue)

    def _normalize_inputs(self) -> dict[str, str]:
        _, _, prev = normalize_hotkey_text(self.prev_var.get())
        _, _, nxt = normalize_hotkey_text(self.next_var.get())
        _, _, ext = normalize_hotkey_text(self.exit_var.get())
        return {
            "prev_hotkey": prev,
            "next_hotkey": nxt,
            "exit_hotkey": ext,
        }

    def _on_save(self) -> None:
        try:
            config = self._normalize_inputs()
            if len(set(config.values())) != 3:
                raise ValueError("三个热键不能重复")
            save_gui_config(config)
            self.prev_var.set(config["prev_hotkey"])
            self.next_var.set(config["next_hotkey"])
            self.exit_var.set(config["exit_hotkey"])
            self._enqueue_log(f"配置已保存到: {CONFIG_PATH.name}")
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc))

    def _on_start(self) -> None:
        if self._runtime.running:
            return
        try:
            config = self._normalize_inputs()
            if len(set(config.values())) != 3:
                raise ValueError("三个热键不能重复")
            save_gui_config(config)
            self._runtime.start(config)
            self._enqueue_log("正在启动监听...")
        except Exception as exc:
            messagebox.showerror("启动失败", str(exc))
        finally:
            self._refresh_button_state()

    def _on_stop(self) -> None:
        self._runtime.stop()
        self._refresh_button_state()

    def _on_reset(self) -> None:
        self.prev_var.set(DEFAULT_GUI_CONFIG["prev_hotkey"])
        self.next_var.set(DEFAULT_GUI_CONFIG["next_hotkey"])
        self.exit_var.set(DEFAULT_GUI_CONFIG["exit_hotkey"])
        self._enqueue_log("已恢复为默认热键。")

    def _refresh_button_state(self) -> None:
        running = self._runtime.running
        self.start_btn.configure(state=("disabled" if running else "normal"))
        self.stop_btn.configure(state=("normal" if running else "disabled"))
        self.status_var.set("状态：监听中" if running else "状态：未启动")

    def _on_close(self) -> None:
        self._runtime.stop()
        self.root.destroy()


def main_gui() -> int:
    if tk is None:
        print("当前环境不可用 tkinter，请安装/启用 tkinter，或使用 --cli 模式运行。")
        return 1

    root = tk.Tk()
    HotkeyGuiApp(root)
    root.mainloop()
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Windows 虚拟桌面热键切换工具")
    parser.add_argument(
        "--cli",
        action="store_true",
        help="使用原命令行模式（自动尝试候选热键）",
    )
    return parser.parse_args()


def main() -> int:
    if sys.platform != "win32":
        print("该脚本仅支持 Windows。")
        return 1

    args = parse_args()
    if args.cli:
        return main_cli()
    return main_gui()


if __name__ == "__main__":
    raise SystemExit(main())
