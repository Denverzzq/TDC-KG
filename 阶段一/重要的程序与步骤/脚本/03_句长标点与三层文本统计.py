# -*- coding: utf-8 -*-
"""
读取：
  - 源文本及解包程序/清洗后语料/小说_去版权目录纯正文.txt
  - 源文本及解包程序/清洗后语料/游戏_主干对白清洗版.jsonl、游戏_任务日志清洗版.jsonl、游戏_书籍信件清洗版.jsonl
  - 源文本及解包程序/词典与规则/witcher_dict.txt
输出（重要的程序与步骤/统计数据表/）：
  - 表3-1a_句长基本指标.csv & 表3-1b_句长区间分布.csv
  - 表3-2_单轮对话长度.csv
  - 表3-3_标点每万字率.csv
  - 表4-2_游戏三层文本分工.csv
"""

import csv
import json
import re
from pathlib import Path
import numpy as np
import jieba

BASE_DIR = Path(r"E:\TDC&KG\阶段一")
CORPUS_DIR = BASE_DIR / "源文本及解包程序" / "清洗后语料"
DICT_PATH = BASE_DIR / "源文本及解包程序" / "词典与规则" / "witcher_dict.txt"
TABLES_DIR = BASE_DIR / "重要的程序与步骤" / "统计数据表"

HANZI_RE = re.compile(r"[\u4e00-\u9fff]")
VALID_WORD_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9·]+$")
# 按句末终止符或换行切句（保留省略号作句末分隔，剔除纯符号碎片）
SENT_SPLIT_RE = re.compile(r"(?:[。！？!?]+|……+|…+|\n+)")
QUOTE_STRIP_CHARS = " \t\r\n“”\"'‘’「」『』（）()"

BINS = [
    ("1-5字", 1, 5),
    ("6-10字", 6, 10),
    ("11-15字", 11, 15),
    ("16-20字", 16, 20),
    ("21-30字", 21, 30),
    ("31-50字", 31, 50),
    (">50字", 51, 10**9),
]


def split_sentences(text: str) -> list[str]:
    """切分有效句子，要求至少包含 1 个汉字或字母数字。"""
    raw_parts = SENT_SPLIT_RE.split(text)
    sents = []
    for p in raw_parts:
        s = p.strip(QUOTE_STRIP_CHARS)
        if not s:
            continue
        if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", s):
            continue
        sents.append(s)
    return sents


def calc_length_summary(lengths: list[int]) -> dict:
    arr = np.array(lengths, dtype=np.float64)
    return {
        "count": int(arr.size),
        "mean": round(float(arr.mean()), 2),
        "median": round(float(np.median(arr)), 2),
        "std": round(float(arr.std(ddof=1)), 2),
        "p90": round(float(np.percentile(arr, 90)), 2),
        "p95": round(float(np.percentile(arr, 95)), 2),
        "max": int(arr.max()),
    }


def compute_sttr(tokens: list[str], chunk_size: int = 1000) -> float:
    """计算标准化类符-形符比 STTR（每 1,000 词计算一次 TTR 取均值，消除跨层文本长度差异）。"""
    if len(tokens) < chunk_size:
        return len(set(tokens)) / len(tokens) if tokens else 0.0
    ratios = []
    for i in range(0, len(tokens) - chunk_size + 1, chunk_size):
        seg = tokens[i : i + chunk_size]
        ratios.append(len(set(seg)) / chunk_size)
    return float(np.mean(ratios))


def count_puncts(text: str) -> dict:
    """统计 6 类核心标点绝对频次。"""
    return {
        "感叹号(！/!)": len(re.findall(r"[！!]", text)),
        "问号(？/?)": len(re.findall(r"[？?]", text)),
        "省略号(……/…)": len(re.findall(r"…+|\.{3,}", text)),
        "破折号(——/—)": len(re.findall(r"——+|—+", text)),
        "逗号(，/,)": len(re.findall(r"[，,]", text)),
        "句号(。)": text.count("。"),
    }


def load_jsonl_texts(path: Path) -> list[dict]:
    items = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(json.loads(line))
    return items


def main():
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    tok = jieba.Tokenizer()
    tok.load_userdict(str(DICT_PATH))

    novel_text = (CORPUS_DIR / "小说_去版权目录纯正文.txt").read_text(encoding="utf-8")
    dlg_items = load_jsonl_texts(CORPUS_DIR / "游戏_主干对白清洗版.jsonl")
    jrn_items = load_jsonl_texts(CORPUS_DIR / "游戏_任务日志清洗版.jsonl")
    book_items = load_jsonl_texts(CORPUS_DIR / "游戏_书籍信件清洗版.jsonl")

    dlg_text = "\n".join(x["text"] for x in dlg_items if x["text"])

    # 1. 句长分布（小说 vs 游戏主干对白）
    novel_sents = split_sentences(novel_text)
    game_sents = split_sentences(dlg_text)

    novel_sl_chars = [len(s) for s in novel_sents]
    game_sl_chars = [len(s) for s in game_sents]
    novel_sl_hanzi = [len(HANZI_RE.findall(s)) for s in novel_sents]
    game_sl_hanzi = [len(HANZI_RE.findall(s)) for s in game_sents]

    sl_rows = [
        {"corpus": "《猎魔人》小说纯正文", "metric_unit": "全字符(含句内标点)", **calc_length_summary(novel_sl_chars)},
        {"corpus": "《巫师3》主干对白", "metric_unit": "全字符(含句内标点)", **calc_length_summary(game_sl_chars)},
        {"corpus": "《猎魔人》小说纯正文", "metric_unit": "纯汉字字符", **calc_length_summary(novel_sl_hanzi)},
        {"corpus": "《巫师3》主干对白", "metric_unit": "纯汉字字符", **calc_length_summary(game_sl_hanzi)},
    ]
    with (TABLES_DIR / "表3-1a_句长基本指标.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sl_rows[0].keys()))
        w.writeheader()
        w.writerows(sl_rows)

    bin_rows = []
    n_total_s = len(novel_sl_chars)
    g_total_s = len(game_sl_chars)
    for label, lo, hi in BINS:
        nc = sum(1 for x in novel_sl_chars if lo <= x <= hi)
        gc = sum(1 for x in game_sl_chars if lo <= x <= hi)
        bin_rows.append({
            "bin": label,
            "novel_count": nc,
            "novel_pct": round(nc / n_total_s * 100, 2),
            "game_count": gc,
            "game_pct": round(gc / g_total_s * 100, 2),
            "diff_pct_points": round((gc / g_total_s - nc / n_total_s) * 100, 2),
        })
    with (TABLES_DIR / "表3-1b_句长区间分布.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(bin_rows[0].keys()))
        w.writeheader()
        w.writerows(bin_rows)

    # 2. 单轮对话长度（游戏单条 [ID] 对白 vs 小说双引号内直接引语）
    game_turn_lens = [len(re.sub(r"\s+", "", x["text"])) for x in dlg_items if x["text"].strip()]
    novel_quotes = [
        len(re.sub(r"\s+", "", q))
        for q in re.findall(r"“([^”\n]+)”", novel_text)
        if re.search(r"[\u4e00-\u9fff]", q)
    ]
    turn_rows = [
        {
            "corpus": "《巫师3》单条对话轮次([ID]单位)",
            **calc_length_summary(game_turn_lens),
            "notes": "受 extract_w3strings.py >150 字分流限制，上限<=150字",
        },
        {
            "corpus": "《猎魔人》小说引号直接引语(对照)",
            **calc_length_summary(novel_quotes),
            "notes": "提取中文双引号“...”内人物单轮话语段作跨媒介对照",
        },
    ]
    with (TABLES_DIR / "表3-2_单轮对话长度.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(turn_rows[0].keys()))
        w.writeheader()
        w.writerows(turn_rows)

    # 3. 标点每万字率对比
    n_char_base = len(novel_text.replace("\n", "").replace("\r", ""))
    g_char_base = len(dlg_text.replace("\n", "").replace("\r", ""))
    n_hanzi_base = len(HANZI_RE.findall(novel_text))
    g_hanzi_base = len(HANZI_RE.findall(dlg_text))

    n_p = count_puncts(novel_text)
    g_p = count_puncts(dlg_text)

    punct_rows = []
    for k in n_p:
        nr = n_p[k] / n_char_base * 10000
        gr = g_p[k] / g_char_base * 10000
        nr_hz = n_p[k] / n_hanzi_base * 10000
        gr_hz = g_p[k] / g_hanzi_base * 10000
        punct_rows.append({
            "punctuation": k,
            "novel_count": n_p[k],
            "game_count": g_p[k],
            "novel_per_10k_chars": round(nr, 2),
            "game_per_10k_chars": round(gr, 2),
            "ratio_game_vs_novel_chars": round(gr / nr, 3) if nr > 0 else None,
            "novel_per_10k_hanzi": round(nr_hz, 2),
            "game_per_10k_hanzi": round(gr_hz, 2),
            "ratio_game_vs_novel_hanzi": round(gr_hz / nr_hz, 3) if nr_hz > 0 else None,
        })
    with (TABLES_DIR / "表3-3_标点每万字率.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(punct_rows[0].keys()))
        w.writeheader()
        w.writerows(punct_rows)

    # 4. 游戏三层文本分工对比（含任务日志内部“短指令 vs 长篇叙述”拆分，补齐 STTR 且按条目逐条分词与脚本 04 口径完全一致）
    jrn_short = [x["text"] for x in jrn_items if x["text"].strip() and len(x["text"]) <= 150]
    jrn_long = [x["text"] for x in jrn_items if x["text"].strip() and len(x["text"]) > 150]

    layers = [
        ("主干剧情对白（01_dialogues）", [x["text"] for x in dlg_items if x["text"].strip()]),
        ("任务日志全集（02_quest_journal）", [x["text"] for x in jrn_items if x["text"].strip()]),
        ("  ├─ 任务目标短指令（<=150字）", jrn_short),
        ("  └─ 任务日志长篇叙述（>150字）", jrn_long),
        ("书籍文献与信件（03_books_and_letters）", [x["text"] for x in book_items if x["text"].strip()]),
    ]

    layer_rows = []
    for name, texts in layers:
        joined = "\n".join(texts)
        sents = split_sentences(joined)
        sl_arr = [len(s) for s in sents]
        c_base = len(joined.replace("\n", "").replace("\r", ""))
        hz_base = len(HANZI_RE.findall(joined))
        p_counts = count_puncts(joined)
        # 按条目逐条分词（与脚本 04 对游戏主干对白的分词口径 100% 一致）
        words = []
        for t in texts:
            words.extend(w for w in tok.cut(t) if VALID_WORD_RE.match(w))
        ttr = len(set(words)) / len(words) if words else 0.0
        sttr = compute_sttr(words, chunk_size=1000)
        layer_rows.append({
            "layer": name,
            "items": len(texts),
            "chars_with_punct": c_base,
            "hanzi_chars": hz_base,
            "sentences": len(sents),
            "mean_asl": round(float(np.mean(sl_arr)), 2) if sl_arr else 0,
            "median_sl": round(float(np.median(sl_arr)), 2) if sl_arr else 0,
            "excl_per_10k": round(p_counts["感叹号(！/!)"] / c_base * 10000, 2) if c_base else 0,
            "quest_per_10k": round(p_counts["问号(？/?)"] / c_base * 10000, 2) if c_base else 0,
            "comma_per_10k": round(p_counts["逗号(，/,)"] / c_base * 10000, 2) if c_base else 0,
            "period_per_10k": round(p_counts["句号(。)"] / c_base * 10000, 2) if c_base else 0,
            "tokens": len(words),
            "types": len(set(words)),
            "sttr_1000": round(sttr, 4),
            "ttr_raw_length_sensitive": round(ttr, 4),
        })

    with (TABLES_DIR / "表4-2_游戏三层文本分工.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(layer_rows[0].keys()))
        w.writeheader()
        w.writerows(layer_rows)

    print("[+] 脚本 03 完成！句长、单轮对话、标点密度与三层文本统计（含 STTR）已输出至", TABLES_DIR)


if __name__ == "__main__":
    main()
