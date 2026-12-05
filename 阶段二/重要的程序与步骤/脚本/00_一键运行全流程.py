# -*- coding: utf-8 -*-
"""
阶段二 - 脚本 00：一键运行阶段二全流程脚本
按顺序调用以下脚本完成 SnowNLP 分布与句长分层统计、极端分值人工核验汇总、
冲突片段与杰洛特样本提取、6类风格标注校验与多维统计、交互式与高清静态图表生成：
  1. 01_SnowNLP全篇情感趋势.py
  2. 02_SnowNLP情感打分偏差.py
  3. 03_冲突片段提取与杰洛特发言抽样.py
  4. 04_标注结果校验与统计.py
  5. 05_交互图表与静态图生成.py
"""

import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SCRIPTS = [
    "01_SnowNLP全篇情感趋势.py",
    "02_SnowNLP情感打分偏差.py",
    "03_冲突片段提取与杰洛特发言抽样.py",
    "04_标注结果校验与统计.py",
    "05_交互图表与静态图生成.py",
]


def main() -> None:
    for name in SCRIPTS:
        path = SCRIPT_DIR / name
        print(f"========== 正在执行：{name} ==========")
        subprocess.run([sys.executable, str(path)], check=True)
    print("阶段二全流程执行完毕。")


if __name__ == "__main__":
    main()
