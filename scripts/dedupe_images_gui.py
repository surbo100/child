#!/usr/bin/env python3
"""dedupe_images.py를 위한 간단한 GUI 런처(Tkinter)."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


class DedupeGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("중복 사진 정리 GUI")
        self.geometry("900x650")

        self.root_dir = tk.StringVar()
        self.reference_dir = tk.StringVar()
        self.trash_dir = tk.StringVar(value=str(Path.cwd() / "_dedupe_trash"))
        self.recursive = tk.BooleanVar(value=True)
        self.skip_near = tk.BooleanVar(value=False)
        self.mode = tk.StringVar(value="dry-run")
        self.near_threshold = tk.IntVar(value=6)

        self.run_btn: ttk.Button | None = None
        self._build_widgets()

    def _build_widgets(self) -> None:
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="로컬 이미지 폴더").grid(row=0, column=0, sticky="w")
        ttk.Entry(frm, textvariable=self.root_dir, width=80).grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(frm, text="선택", command=self._pick_root).grid(row=0, column=2)

        ttk.Label(frm, text="reference 폴더 (선택)").grid(row=1, column=0, sticky="w")
        ttk.Entry(frm, textvariable=self.reference_dir, width=80).grid(row=1, column=1, sticky="ew", padx=6)
        ttk.Button(frm, text="선택", command=self._pick_reference).grid(row=1, column=2)

        ttk.Label(frm, text="모드").grid(row=2, column=0, sticky="w", pady=(10, 0))
        mode_combo = ttk.Combobox(frm, textvariable=self.mode, values=["dry-run", "move", "delete"], state="readonly")
        mode_combo.grid(row=2, column=1, sticky="w", padx=6, pady=(10, 0))

        ttk.Label(frm, text="유사 판별 임계값").grid(row=3, column=0, sticky="w")
        ttk.Spinbox(frm, from_=0, to=64, textvariable=self.near_threshold, width=10).grid(row=3, column=1, sticky="w", padx=6)

        ttk.Checkbutton(frm, text="하위 폴더 포함 (--recursive)", variable=self.recursive).grid(row=4, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(frm, text="유사 비교 생략 (--skip-near)", variable=self.skip_near).grid(row=5, column=0, columnspan=2, sticky="w")

        ttk.Label(frm, text="휴지통 폴더 (mode=move)").grid(row=6, column=0, sticky="w")
        ttk.Entry(frm, textvariable=self.trash_dir, width=80).grid(row=6, column=1, sticky="ew", padx=6)
        ttk.Button(frm, text="선택", command=self._pick_trash).grid(row=6, column=2)

        self.run_btn = ttk.Button(frm, text="실행", command=self._run)
        self.run_btn.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(14, 8))

        ttk.Label(frm, text="실행 로그").grid(row=8, column=0, sticky="w")
        self.output = tk.Text(frm, height=22, wrap="word")
        self.output.grid(row=9, column=0, columnspan=3, sticky="nsew")

        scrollbar = ttk.Scrollbar(frm, orient="vertical", command=self.output.yview)
        scrollbar.grid(row=9, column=3, sticky="ns")
        self.output.configure(yscrollcommand=scrollbar.set)

        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(9, weight=1)

    def _pick_root(self) -> None:
        path = filedialog.askdirectory(title="로컬 이미지 폴더 선택")
        if path:
            self.root_dir.set(path)

    def _pick_reference(self) -> None:
        path = filedialog.askdirectory(title="reference 폴더 선택")
        if path:
            self.reference_dir.set(path)

    def _pick_trash(self) -> None:
        path = filedialog.askdirectory(title="휴지통 폴더 선택")
        if path:
            self.trash_dir.set(path)

    def _resolve_cli_script_path(self) -> Path:
        # PyInstaller(onefile) 실행 시에는 임시 폴더(_MEIPASS)에 포함된 파일을 우선 사용
        if getattr(sys, "frozen", False):
            bundle_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
            return bundle_dir / "dedupe_images.py"
        return Path(__file__).with_name("dedupe_images.py")

    def _build_command(self) -> list[str]:
        root = self.root_dir.get().strip()
        if not root:
            raise ValueError("로컬 이미지 폴더를 선택하세요.")

        script_path = self._resolve_cli_script_path()
        if not script_path.exists():
            raise ValueError(f"스크립트를 찾을 수 없습니다: {script_path}")

        cmd = [sys.executable, str(script_path), root, "--mode", self.mode.get(), "--near-threshold", str(self.near_threshold.get())]

        if self.recursive.get():
            cmd.append("--recursive")
        if self.skip_near.get():
            cmd.append("--skip-near")

        reference = self.reference_dir.get().strip()
        if reference:
            cmd.extend(["--reference-dir", reference])

        if self.mode.get() == "move":
            trash = self.trash_dir.get().strip()
            if not trash:
                raise ValueError("move 모드에서는 휴지통 폴더를 입력하세요.")
            cmd.extend(["--trash-dir", trash])

        return cmd

    def _append_output(self, text: str) -> None:
        self.output.insert("end", text)
        self.output.see("end")

    def _set_running(self, running: bool) -> None:
        if self.run_btn is not None:
            self.run_btn.configure(state="disabled" if running else "normal")

    def _run(self) -> None:
        try:
            cmd = self._build_command()
        except ValueError as exc:
            messagebox.showerror("입력 오류", str(exc))
            return

        self.output.delete("1.0", "end")
        self._append_output("실행 명령:\n" + " ".join(cmd) + "\n\n")
        self._set_running(True)

        def worker() -> None:
            env = dict(os.environ)
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
                stdout = proc.stdout or ""
                stderr = proc.stderr or ""
                exit_line = f"\n[종료 코드] {proc.returncode}\n"
                self.after(0, lambda: self._append_output(stdout + stderr + exit_line))
            except Exception as exc:  # pragma: no cover
                self.after(0, lambda: self._append_output(f"실행 실패: {exc}\n"))
            finally:
                self.after(0, lambda: self._set_running(False))

        threading.Thread(target=worker, daemon=True).start()


def main() -> None:
    app = DedupeGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
