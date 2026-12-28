"""校园易物 Windows 安装程序（完整 onedir 客户端 + 桌面/开始菜单快捷方式）。

用法（开发/自动化）：
  python tools/installer_gui.py --silent --dir <安装目录> --payload <payload.zip> [--no-shortcuts]
正式打包后的安装 exe 默认从自身内嵌 payload.zip 读取，不需要参数。
"""
from __future__ import annotations

import argparse
import base64
import os
import shutil
import subprocess
import sys
import threading
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from version import APP_VERSION  # noqa: E402

APP_NAME = "校园易物"
DEFAULT_DIR = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "Programs" / "CampusTrade"


def frozen_bytes_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", ROOT / "dist" / "installer_payload"))


def default_payload() -> Path:
    return frozen_bytes_dir() / "payload.zip"


def _ps_single(value: str) -> str:
    return value.replace("'", "''")


def create_shortcuts(exe: Path, target_dir: Path) -> None:
    """用 Windows Script Host 创建桌面与开始菜单快捷方式。"""
    script = "\n".join([
        "$ErrorActionPreference='Stop'",
        f"$exe = '{_ps_single(str(exe))}'",
        f"$dir = '{_ps_single(str(target_dir))}'",
        "$ws = New-Object -ComObject WScript.Shell",
        "$desktop = [Environment]::GetFolderPath('Desktop')",
        "$s = $ws.CreateShortcut((Join-Path $desktop '校园易物.lnk'))",
        "$s.TargetPath = $exe; $s.WorkingDirectory = $dir; $s.IconLocation = $exe + ',0'; $s.Save()",
        "$programs = [Environment]::GetFolderPath('Programs')",
        "$folder = Join-Path $programs '校园易物'",
        "New-Item -ItemType Directory -Path $folder -Force | Out-Null",
        "$s2 = $ws.CreateShortcut((Join-Path $folder '校园易物.lnk'))",
        "$s2.TargetPath = $exe; $s2.WorkingDirectory = $dir; $s2.IconLocation = $exe + ',0'; $s2.Save()",
    ])
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
        check=True, timeout=45, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def install_to(target: Path, payload: Path, shortcuts: bool = True) -> Path:
    """解压完整客户端本机文件（onomdir），返回可启动的 CampusTrade.exe。"""
    target = Path(target).expanduser().resolve()
    if target.exists() and not target.is_dir():
        raise RuntimeError(f"安装目录不是文件夹：{target}")
    if not Path(payload).is_file():
        raise RuntimeError("找不到安装负载 payload.zip，安装包不完整。")
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(payload) as zf:
        for name in zf.namelist():
            if name.startswith("/") or ".." in Path(name).parts:
                raise RuntimeError("安装负载包含非法路径")
        zf.extractall(target)
    exe = target / "CampusTrade.exe"
    if not exe.is_file():
        raise RuntimeError("安装后没有找到 CampusTrade.exe，安装失败。")
    if shortcuts:
        create_shortcuts(exe, target)
    return exe


class InstallerApp:
    def __init__(self, root, payload: Path):
        import tkinter as tk
        from tkinter import ttk
        self.tk = tk
        self.ttk = ttk
        self.root = root
        self.payload = Path(payload)
        self.busy = False
        root.title(f"{APP_NAME} 安装程序 V{APP_VERSION}")
        root.geometry("620x380")
        root.minsize(620, 380)
        root.resizable(False, False)
        frame = tk.Frame(root, padx=24, pady=20)
        frame.pack(fill="both", expand=True)

        tk.Label(frame, text=f"安装 {APP_NAME}  V{APP_VERSION}", font=("Microsoft YaHei UI", 18, "bold"),
                 anchor="w").pack(fill="x")
        tk.Label(frame, anchor="w", justify="left", wraplength=560,
                 text="将把完整客户端程序（CampusTrade.exe 及运行库文件）安装到本机。\n"
                      "安装完成后通过桌面快捷方式、开始菜单或安装目录下的 CampusTrade.exe 访问程序。").pack(fill="x", pady=(12, 16))

        tk.Label(frame, text="安装目录", anchor="w").pack(fill="x")
        row = tk.Frame(frame)
        row.pack(fill="x", pady=(4, 12))
        self.path_var = tk.StringVar(value=str(DEFAULT_DIR))
        self.path_entry = tk.Entry(row, textvariable=self.path_var, font=("Microsoft YaHei UI", 10))
        self.path_entry.pack(side="left", fill="x", expand=True)
        self.browse_btn = tk.Button(row, text="浏览…", command=self.browse)
        self.browse_btn.pack(side="left", padx=(8, 0))

        self.progress = ttk.Progressbar(frame, mode="indeterminate")
        self.progress.pack(fill="x", pady=(6, 8))
        self.status = tk.Label(frame, text="准备安装完整程序本体。", anchor="w", fg="#535B60")
        self.status.pack(fill="x")
        self.install_btn = tk.Button(frame, text="安装", font=("Microsoft YaHei UI", 11, "bold"),
                                     bg="#FFE329", activebackground="#FFE329", command=self.start_install)
        self.install_btn.pack(anchor="e", pady=(16, 0))
        self.quit_btn = tk.Button(frame, text="取消", command=root.destroy)
        self.quit_btn.pack(anchor="e", pady=(6, 0))

    def browse(self):
        from tkinter import filedialog
        chosen = filedialog.askdirectory(initialdir=self.path_var.get() or str(DEFAULT_DIR))
        if chosen:
            self.path_var.set(chosen)

    def start_install(self):
        from tkinter import messagebox
        if self.busy:
            return
        target = Path(self.path_var.get().strip())
        if not str(target) or target == Path("."):
            messagebox.showwarning("安装目录", "请选择安装目录。")
            return
        if (target / "CampusTrade.exe").exists():
            if not messagebox.askokcancel("覆盖安装", f"{target}\n已经安装过校园易物，是否覆盖安装程序文件？"):
                return
        self.busy = True
        self.install_btn.configure(state="disabled")
        self.browse_btn.configure(state="disabled")
        self.path_entry.configure(state="disabled")
        self.progress.start(12)
        self.status.configure(text="正在安装完整程序文件，请稍候…")
        threading.Thread(target=self._worker, args=(target,), daemon=True).start()

    def _worker(self, target: Path):
        try:
            exe = install_to(target, self.payload, shortcuts=True)
        except Exception as exc:  # noqa: BLE001
            self.root.after(0, self._failed, str(exc))
        else:
            self.root.after(0, self._done, exe)

    def _failed(self, message: str):
        from tkinter import messagebox
        self.busy = False
        self.progress.stop()
        self.install_btn.configure(state="normal")
        self.browse_btn.configure(state="normal")
        self.path_entry.configure(state="normal")
        self.status.configure(text="安装失败。")
        messagebox.showerror("安装失败", f"无法完成安装：\n{message}")

    def _done(self, exe: Path):
        from tkinter import messagebox
        self.busy = False
        self.progress.stop()
        self.install_btn.configure(state="normal")
        self.browse_btn.configure(state="normal")
        self.path_entry.configure(state="normal")
        self.status.configure(text=f"安装完成：{exe}")
        if messagebox.askyesno("安装完成", f"校园易物已安装到：\n{exe.parent}\n\n是否立即启动？"):
            try:
                subprocess.Popen([str(exe)], cwd=str(exe.parent))
            except Exception as exc:  # noqa: BLE001
                messagebox.showwarning("启动失败", str(exc))
        self.root.destroy()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--silent", action="store_true", help="无界面安装（自动化用）")
    parser.add_argument("--dir", default=str(DEFAULT_DIR), help="安装目录")
    parser.add_argument("--payload", default=None, help="payload.zip 路径（开发时用）")
    parser.add_argument("--no-shortcuts", action="store_true", help="不创建快捷方式（测试用）")
    args = parser.parse_args(argv)
    payload = Path(args.payload) if args.payload else default_payload()
    if args.silent:
        try:
            exe = install_to(Path(args.dir), payload, shortcuts=not args.no_shortcuts)
            print(f"installed: {exe}")
            return 0
        except Exception as exc:  # noqa: BLE001
            print(f"install failed: {exc}", file=sys.stderr)
            return 1
    import tkinter as tk
    root = tk.Tk()
    InstallerApp(root, payload)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
