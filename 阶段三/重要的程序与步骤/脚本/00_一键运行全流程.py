# -*- coding: utf-8 -*-
"""
阶段三 · 脚本 00：一键运行阶段三全流程脚本

按顺序执行：
  1. 01_实证指标提取与图谱数据生成.py
  2. 02_图谱ECharts与高清图绘制.py

特性：
  - 基于 __file__ 定位脚本目录，支持从任意当前工作目录直接运行；
  - 任一步骤失败即刻打印错误并以非零退出码终止；
  - 自动检测当前 Python 解释器是否具备 matplotlib（若默认系统 Python 缺失则尝试回退至本机 Anaconda Python）。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
SCRIPTS = [
    "01_实证指标提取与图谱数据生成.py",
    "02_图谱ECharts与高清图绘制.py",
]


def select_python_executable() -> str:
    """优先使用当前解释器；若缺失 matplotlib，则探测常见本机 scientific Python 路径。"""
    candidates = [
        sys.executable,
        str(Path.home() / "anaconda3" / "python.exe"),
        str(Path.home() / "miniconda3" / "python.exe"),
    ]
    for exe in candidates:
        if not Path(exe).exists():
            continue
        probe = subprocess.run(
            [exe, "-c", "import matplotlib"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if probe.returncode == 0:
            return exe
    return sys.executable


def main() -> None:
    python_exe = select_python_executable()
    print(f"使用 Python 解释器：{python_exe}", flush=True)

    for idx, name in enumerate(SCRIPTS, start=1):
        path = SCRIPT_DIR / name
        if not path.exists():
            print(f"[ERROR] 缺少步骤脚本：{path}", file=sys.stderr, flush=True)
            sys.exit(1)
        print(f"\n========== [{idx}/{len(SCRIPTS)}] 正在执行：{name} ==========", flush=True)
        res = subprocess.run([python_exe, str(path)], cwd=str(SCRIPT_DIR))
        if res.returncode != 0:
            print(f"[ERROR] 脚本 {name} 执行失败，退出码：{res.returncode}", file=sys.stderr, flush=True)
            sys.exit(res.returncode)

    print("\n阶段三全流程（01 → 02）全部执行成功。", flush=True)


if __name__ == "__main__":
    main()
