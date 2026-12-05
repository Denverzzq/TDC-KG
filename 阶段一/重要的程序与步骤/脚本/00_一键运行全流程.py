# -*- coding: utf-8 -*-
"""
阶段一 - 脚本 00：一键按顺序执行全部实证分析脚本（01～07）。
"""

import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(r"E:\TDC&KG\阶段一\重要的程序与步骤\脚本")
SCRIPTS = [
    "01_语料清洗与体量核算.py",
    "02_词典分词对比.py",
    "03_句长标点与三层文本统计.py",
    "04_词频_TFIDF_齐普夫拟合.py",
    "05_主题词_指代消歧_粗话去噪.py",
    "06_白狼轮廓词云生成.py",
    "07_ECharts交互图表与静态图生成.py",
]


def main():
    for s in SCRIPTS:
        p = SCRIPTS_DIR / s
        print(f"\n{'='*60}\n>>> Running {s}\n{'='*60}")
        res = subprocess.run([sys.executable, str(p)], check=True)
        if res.returncode != 0:
            raise SystemExit(res.returncode)
    print("\n[+] 阶段一全部 7 个脚本执行完毕！")


if __name__ == "__main__":
    main()
