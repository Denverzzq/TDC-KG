# -*- coding: utf-8 -*-
"""
阶段二 - 脚本 01：SnowNLP 全篇情感分布、小说百阶段线性趋势与句长分层统计
读取：
  - E:\\TDC&KG\\阶段一\\源文本及解包程序\\清洗后语料\\小说_去版权目录纯正文.txt
  - E:\\TDC&KG\\阶段一\\源文本及解包程序\\清洗后语料\\游戏_主干对白清洗版.jsonl
输出：
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-1a_SnowNLP全篇情感汇总.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-1b_SnowNLP百阶段情感趋势.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-1e_SnowNLP分值分布与句长分层对比.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\小说_句子情感得分.jsonl
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\游戏_句子情感得分.jsonl
说明：
  - 《猎魔人》小说具有统一线性章节顺序，保留百阶段叙事进度（1%-100%）统计；
  - 《巫师3》解包 String ID 顺序实为开发录入、DLC（石之心/血与酒）与补丁追加顺序，
    并非统一剧情时间线，因此取消游戏百阶段时间轴对齐，改以全篇分值 10 区间分布与
    6 档句长分层对比呈现两部作品的真实统计差异。
"""

import csv
import json
import re
import time
from pathlib import Path
import numpy as np
from snownlp import SnowNLP

STAGE1_CORPUS_DIR = Path(r"E:\TDC&KG\阶段一\源文本及解包程序\清洗后语料")
BASE_DIR = Path(r"E:\TDC&KG\阶段二")
STEPS_DIR = BASE_DIR / "重要的程序与步骤"
TABLES_DIR = STEPS_DIR / "统计数据表"
CACHE_DIR = STEPS_DIR / "_cache"

SENT_SPLIT_RE = re.compile(r"(?:[。！？!?]+|……+|…+|\n+)")
QUOTE_STRIP_CHARS = " \t\r\n“”\"'‘’「」『』（）()"
VALID_CHAR_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")

SCORE_BINS = [
    ("[0.0,0.1)", 0.0, 0.1, False),
    ("[0.1,0.2)", 0.1, 0.2, False),
    ("[0.2,0.3)", 0.2, 0.3, False),
    ("[0.3,0.4)", 0.3, 0.4, False),
    ("[0.4,0.5)", 0.4, 0.5, False),
    ("[0.5,0.6)", 0.5, 0.6, False),
    ("[0.6,0.7)", 0.6, 0.7, False),
    ("[0.7,0.8)", 0.7, 0.8, False),
    ("[0.8,0.9)", 0.8, 0.9, False),
    ("[0.9,1.0]", 0.9, 1.0, True),
]

LEN_BINS = [
    ("1-5字", 1, 5),
    ("6-10字", 6, 10),
    ("11-20字", 11, 20),
    ("21-40字", 21, 40),
    ("41-80字", 41, 80),
    ("81+字", 81, 10**9),
]


def split_sentences(text: str) -> list[str]:
    """与阶段一保持完全一致的切句口径，保证句数可跨阶段直接对照。"""
    raw_parts = SENT_SPLIT_RE.split(text)
    sents = []
    for part in raw_parts:
        s = part.strip(QUOTE_STRIP_CHARS)
        if not s or not VALID_CHAR_RE.search(s):
            continue
        sents.append(s)
    return sents


def score_sentence(text: str) -> float:
    """调用原版 SnowNLP 计算 [0, 1] 正向情感概率，异常短串兜底返回 0.5。"""
    try:
        val = float(SnowNLP(text).sentiments)
        if np.isnan(val):
            return 0.5
        return round(val, 6)
    except Exception:
        return 0.5


def load_novel_sentences() -> list[dict]:
    txt = (STAGE1_CORPUS_DIR / "小说_去版权目录纯正文.txt").read_text(encoding="utf-8")
    sents = split_sentences(txt)
    return [{"idx": i + 1, "source_id": f"novel_{i + 1}", "text": s} for i, s in enumerate(sents)]


def load_game_sentences() -> list[dict]:
    records = []
    sent_idx = 0
    with (STAGE1_CORPUS_DIR / "游戏_主干对白清洗版.jsonl").open("r", encoding="utf-8") as f:
        for line in f:
            obj = json.loads(line)
            dlg_id = obj["id"]
            for s in split_sentences(obj["text"]):
                sent_idx += 1
                records.append({"idx": sent_idx, "source_id": str(dlg_id), "text": s})
    return records


def cache_matches(cached: list[dict], records: list[dict]) -> bool:
    if len(cached) != len(records):
        return False
    if not records:
        return True
    check_indices = sorted({0, len(records) // 4, len(records) // 2, (3 * len(records)) // 4, len(records) - 1})
    for idx in check_indices:
        if cached[idx].get("source_id") != records[idx]["source_id"] or cached[idx].get("text") != records[idx]["text"]:
            return False
    return True


def compute_or_load_scores(tag: str, records: list[dict], cache_path: Path) -> list[dict]:
    if cache_path.exists():
        cached = []
        with cache_path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    cached.append(json.loads(line))
        if cache_matches(cached, records):
            print(f"[{tag}] 命中有效缓存：{len(cached)} 句")
            return cached
        print(f"[{tag}] 缓存句数或内容不匹配（缓存 {len(cached)} 句 vs 当前 {len(records)} 句），开始重新计算...")

    t0 = time.time()
    scored = []
    total = len(records)
    with cache_path.open("w", encoding="utf-8") as f:
        for i, rec in enumerate(records, 1):
            sc = score_sentence(rec["text"])
            row = {**rec, "score": sc}
            scored.append(row)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if i % 20000 == 0 or i == total:
                elapsed = time.time() - t0
                print(f"[{tag}] 已计算 {i}/{total} 句 ({elapsed:.1f}s)")
    return scored


def summarize_corpus(
    corpus_name: str,
    scored: list[dict],
    linear_timeline: bool,
    num_stages: int = 100,
) -> tuple[dict, list[dict]]:
    scores = np.array([r["score"] for r in scored], dtype=np.float64)
    lengths = np.array([len(r["text"]) for r in scored], dtype=np.int64)
    n = len(scores)
    stage_rows = []
    stage_means = []
    stage_vars = []

    if linear_timeline:
        edges = np.linspace(0, n, num_stages + 1, dtype=int)
        for stage_i in range(num_stages):
            lo, hi = int(edges[stage_i]), int(edges[stage_i + 1])
            sub = scores[lo:hi]
            s_mean = float(sub.mean())
            s_med = float(np.median(sub))
            s_std = float(sub.std(ddof=1)) if len(sub) > 1 else 0.0
            s_var = float(sub.var(ddof=1)) if len(sub) > 1 else 0.0
            low_ratio = float(np.mean(sub < 0.2) * 100.0)
            high_ratio = float(np.mean(sub > 0.8) * 100.0)
            stage_means.append(s_mean)
            stage_vars.append(s_var)
            stage_rows.append({
                "语料名称": corpus_name,
                "阶段序号": stage_i + 1,
                "叙事进度(%)": stage_i + 1,
                "阶段句数": len(sub),
                "情感均值": round(s_mean, 4),
                "情感中位数": round(s_med, 4),
                "阶段内标准差": round(s_std, 4),
                "阶段内方差": round(s_var, 4),
                "低分句占比(<0.2,%)": round(low_ratio, 2),
                "高分句占比(>0.8,%)": round(high_ratio, 2),
                "口径说明": "仅小说按线性叙事进度等分100阶段；游戏String ID序非叙事时间线，不纳入百阶段横轴对齐",
            })

    mean_val = float(scores.mean())
    median_val = float(np.median(scores))
    summary = {
        "语料名称": corpus_name,
        "有效句数": n,
        "平均句长(字)": round(float(lengths.mean()), 2),
        "21字以上长句占比(%)": round(float(np.mean(lengths >= 21) * 100.0), 2),
        "情感均值": round(mean_val, 4),
        "情感中位数": round(median_val, 4),
        "均值减中位数(偏态差值)": round(mean_val - median_val, 4),
        "全篇标准差": round(float(scores.std(ddof=1)), 4),
        "全篇方差": round(float(scores.var(ddof=1)), 4),
        "第一四分位数(Q1)": round(float(np.percentile(scores, 25)), 4),
        "第三四分位数(Q3)": round(float(np.percentile(scores, 75)), 4),
        "P10分位数": round(float(np.percentile(scores, 10)), 4),
        "P90分位数": round(float(np.percentile(scores, 90)), 4),
        "低分区间占比(<0.3,%)": round(float(np.mean(scores < 0.3) * 100.0), 2),
        "中分区间占比(0.3-0.7,%)": round(float(np.mean((scores >= 0.3) & (scores <= 0.7)) * 100.0), 2),
        "高分区间占比(>0.7,%)": round(float(np.mean(scores > 0.7) * 100.0), 2),
        "极低分占比(<0.1,%)": round(float(np.mean(scores < 0.1) * 100.0), 2),
        "极高分占比(>=0.9,%)": round(float(np.mean(scores >= 0.9) * 100.0), 2),
        "线性叙事百阶段间均值方差": round(float(np.var(stage_means, ddof=1)), 6) if linear_timeline else "不适用(非线性叙事轴)",
        "线性叙事百阶段内平均方差": round(float(np.mean(stage_vars)), 4) if linear_timeline else "不适用(非线性叙事轴)",
    }
    return summary, stage_rows


def build_distribution_and_length_rows(corpus_name: str, scored: list[dict]) -> list[dict]:
    scores = np.array([r["score"] for r in scored], dtype=np.float64)
    lengths = np.array([len(r["text"]) for r in scored], dtype=np.int64)
    total = len(scores)
    rows: list[dict] = []

    for label, lo, hi, inclusive_hi in SCORE_BINS:
        if inclusive_hi:
            mask = (scores >= lo) & (scores <= hi)
        else:
            mask = (scores >= lo) & (scores < hi)
        sub_s = scores[mask]
        sub_l = lengths[mask]
        cnt = int(mask.sum())
        rows.append({
            "维度类型": "分值区间分布",
            "语料名称": corpus_name,
            "分组区间": label,
            "句数": cnt,
            "句数占比(%)": round(cnt * 100.0 / total, 2),
            "情感均值": round(float(sub_s.mean()), 4) if cnt else 0.0,
            "情感中位数": round(float(np.median(sub_s)), 4) if cnt else 0.0,
            "极低分占比(<0.1,%)": round(float(np.mean(sub_s < 0.1) * 100.0), 2) if cnt else 0.0,
            "极高分占比(>=0.9,%)": round(float(np.mean(sub_s >= 0.9) * 100.0), 2) if cnt else 0.0,
            "平均句长(字)": round(float(sub_l.mean()), 2) if cnt else 0.0,
        })

    for label, lo, hi in LEN_BINS:
        mask = (lengths >= lo) & (lengths <= hi)
        sub_s = scores[mask]
        sub_l = lengths[mask]
        cnt = int(mask.sum())
        rows.append({
            "维度类型": "句长分层统计",
            "语料名称": corpus_name,
            "分组区间": label,
            "句数": cnt,
            "句数占比(%)": round(cnt * 100.0 / total, 2),
            "情感均值": round(float(sub_s.mean()), 4) if cnt else 0.0,
            "情感中位数": round(float(np.median(sub_s)), 4) if cnt else 0.0,
            "极低分占比(<0.1,%)": round(float(np.mean(sub_s < 0.1) * 100.0), 2) if cnt else 0.0,
            "极高分占比(>=0.9,%)": round(float(np.mean(sub_s >= 0.9) * 100.0), 2) if cnt else 0.0,
            "平均句长(字)": round(float(sub_l.mean()), 2) if cnt else 0.0,
        })

    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    novel_records = load_novel_sentences()
    game_records = load_game_sentences()

    novel_scored = compute_or_load_scores("小说纯正文", novel_records, CACHE_DIR / "小说_句子情感得分.jsonl")
    game_scored = compute_or_load_scores("游戏主干对白", game_records, CACHE_DIR / "游戏_句子情感得分.jsonl")

    novel_summary, novel_stages = summarize_corpus("《猎魔人》小说纯正文", novel_scored, linear_timeline=True)
    game_summary, _ = summarize_corpus("《巫师3》主干对白", game_scored, linear_timeline=False)

    dist_len_rows = (
        build_distribution_and_length_rows("《猎魔人》小说纯正文", novel_scored)
        + build_distribution_and_length_rows("《巫师3》主干对白", game_scored)
    )

    write_csv(TABLES_DIR / "表5-1a_SnowNLP全篇情感汇总.csv", [novel_summary, game_summary])
    write_csv(TABLES_DIR / "表5-1b_SnowNLP百阶段情感趋势.csv", novel_stages)
    write_csv(TABLES_DIR / "表5-1e_SnowNLP分值分布与句长分层对比.csv", dist_len_rows)

    print("全篇情感汇总：")
    for row in (novel_summary, game_summary):
        print(row)

    # 句长结构加权反事实检验：若游戏采用小说的句长分布，其预期均值为多少
    novel_len_rows = [r for r in dist_len_rows if r["维度类型"] == "句长分层统计" and "小说" in r["语料名称"]]
    game_len_rows = {r["分组区间"]: r for r in dist_len_rows if r["维度类型"] == "句长分层统计" and "巫师3" in r["语料名称"]}
    cf_game_mean = sum((r["句数占比(%)"] / 100.0) * game_len_rows[r["分组区间"]]["情感均值"] for r in novel_len_rows)
    raw_gap = novel_summary["情感均值"] - game_summary["情感均值"]
    explained_by_len = cf_game_mean - game_summary["情感均值"]
    print(f"句长结构反事实检验：游戏原均值={game_summary['情感均值']:.4f}，按小说句长加权后游戏预期均值={cf_game_mean:.4f}，"
          f"句长分布差异单独可解释均值差 {explained_by_len:.4f}/{raw_gap:.4f} ({explained_by_len / raw_gap * 100:.1f}%)")


if __name__ == "__main__":
    main()
