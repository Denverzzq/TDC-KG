# -*- coding: utf-8 -*-
"""
读取：源文本及解包程序/词典与规则/witcher_dict.txt
输出：重要的程序与步骤/统计数据表/表2-2_分词词典前后对比.csv
"""

import csv
from pathlib import Path
import jieba

BASE_DIR = Path(r"E:\TDC&KG\阶段一")
DICT_PATH = BASE_DIR / "源文本及解包程序" / "词典与规则" / "witcher_dict.txt"
TABLES_DIR = BASE_DIR / "重要的程序与步骤" / "统计数据表"

SAMPLE_SENTENCES = [
    ("小说-专名与试炼", "利维亚的杰洛特经历青草试炼成为白狼，在布拉维坎遇见了伦芙芮。"),
    ("小说-译名与世界观", "范格堡的叶妮芙与辛特拉的希瑞因意外律与命运之剑而紧密相连。"),
    ("小说-势力与地点", "尼弗迦德大军逼近雅鲁加河，丹德里恩在百花谷记下了松鼠党的行踪。"),
    ("游戏-专名与法印", "杰洛特在凯尔莫罕用昆恩法印和银剑击退了狂猎骑士与食尸鬼。"),
    ("游戏-本地化口语", "老子在诺维格瑞的酒馆等你半天了，这点克朗打发叫花子呢？快点走吧！"),
    ("游戏-怪物委托", "白果园的告示板上贴着皇家狮鹫的委托，威伦的驼背泥沼还有鹿首精出没。"),
    ("游戏-角色译名差异", "叶奈法和希里在史凯利格群岛调查天球交会与上古之血的秘密。"),
    ("游戏-日常与炼金", "喝下燕子药水和猫药水，开启狩魔猎人感官，来一局昆特牌怎么样？"),
]


def main():
    TABLES_DIR.mkdir(parents=True, exist_ok=True)

    # 1. 未加载自定义词典前分词
    before_results = [list(jieba.cut(sent)) for _, sent in SAMPLE_SENTENCES]

    # 2. 加载自定义词典后分词（新建 Tokenizer 实例确保对比完全独立）
    tok = jieba.Tokenizer()
    tok.load_userdict(str(DICT_PATH))

    dict_entries = [
        ln.strip()
        for ln in DICT_PATH.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]

    rows = []
    for (tag, sent), seg_before in zip(SAMPLE_SENTENCES, before_results):
        seg_after = list(tok.cut(sent))
        rows.append({
            "case_type": tag,
            "sentence": sent,
            "before_userdict": " / ".join(seg_before),
            "after_userdict": " / ".join(seg_after),
            "before_token_count": len(seg_before),
            "after_token_count": len(seg_after),
        })

    out_csv = TABLES_DIR / "表2-2_分词词典前后对比.csv"
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"[+] 自定义词典共 {len(dict_entries)} 条，分词对比已写入 {out_csv}")
    for r in rows[:4]:
        print(f"  [{r['case_type']}]")
        print(f"    默认: {r['before_userdict']}")
        print(f"    词典: {r['after_userdict']}")


if __name__ == "__main__":
    main()
