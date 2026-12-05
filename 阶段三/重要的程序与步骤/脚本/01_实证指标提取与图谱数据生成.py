# -*- coding: utf-8 -*-
"""
阶段三 · 脚本 01：实证指标提取、图谱自检与核心枢纽排行生成

功能：
1. 实时读取阶段一、阶段二统计数据表 CSV，提取全部实证指标；
2. 依据四层节点本体（媒介成因 / 用词特征 / 受众画像 / 实证依据）与三条有向关系
   （媒介成因约束用词特征 / 用词特征折射受众画像 / 用词特征依据实证依据），
   生成《猎魔人》小说（28 节点）与《巫师3：狂猎》游戏（30 节点）两套节点与边 CSV；
3. 生成《表6-1_跨媒介因果归因图谱本体定义表.csv》；
4. 执行轻量图谱自检（无重复 ID、参照完整、层级与关系规则合规、0 孤立节点、Kahn 拓扑排序 DAG 无环校验）；
5. 直接计算并输出《表6-2_核心枢纽节点出度与入度排行表.csv》。

输出编码：统一采用 utf-8-sig，兼容 Excel 与 Python 后续脚本直接读取。
"""

from __future__ import annotations

import csv
import json
import math
import re
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple


ROOT = Path(__file__).resolve().parents[3]
STAGE1_TABLES = ROOT / "阶段一" / "重要的程序与步骤" / "统计数据表"
STAGE1_CLEAN_CORPUS = ROOT / "阶段一" / "源文本及解包程序" / "清洗后语料"
STAGE2_TABLES = ROOT / "阶段二" / "重要的程序与步骤" / "统计数据表"

STAGE3_ROOT = ROOT / "阶段三"
OUT_GRAPH_DIR = STAGE3_ROOT / "图谱节点与边数据"
OUT_TABLE_DIR = STAGE3_ROOT / "重要的程序与步骤" / "统计数据表"

ALLOWED_NODE_TYPES = {"媒介成因", "用词特征", "受众画像", "实证依据"}
CORE_NODE_TYPES = {"媒介成因", "用词特征", "受众画像"}
ALLOWED_REL_RULES = {
    "媒介成因约束用词特征": ("约束", "核心因果层", "媒介成因", "用词特征"),
    "用词特征折射受众画像": ("折射", "核心因果层", "用词特征", "受众画像"),
    "用词特征依据实证依据": ("依据", "实证锚定层", "用词特征", "实证依据"),
}


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"缺少必需实证数据源文件：{path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv_rows(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def fnum(val: str) -> float:
    return float(val)


def inum(val: str) -> int:
    return int(float(val))


def fisher_exact_two_sided(a: int, b: int, c: int, d: int) -> float:
    """标准库实现 2x2 列联表双侧 Fisher 精确检验（基于超几何分布精确概率求和）。"""
    r1 = a + b
    r2 = c + d
    c1 = a + c
    n = r1 + r2
    denom = math.comb(n, c1)

    def pmf(x: int) -> float:
        return (math.comb(r1, x) * math.comb(r2, c1 - x)) / denom

    p_obs = pmf(a)
    lo = max(0, c1 - r2)
    hi = min(r1, c1)
    p_val = sum(pmf(x) for x in range(lo, hi + 1) if pmf(x) <= p_obs + 1e-12)
    return min(1.0, p_val)


def fmt_p(p: float) -> str:
    """按惯例格式化 Fisher p 值：p<0.001 保留 5 位小数，其余保留 3 位小数。"""
    return f"{p:.5f}" if p < 0.001 else f"{p:.3f}"


def fmt_p_short(p: float) -> str:
    """紧凑标签用 p 值格式化：p<0.001 显示 p<0.001，否则显示 p=0.xxx。"""
    return "p<0.001" if p < 0.001 else f"p={fmt_p(p)}"


def extract_empirical_metrics() -> Dict[str, Any]:
    """实时从阶段一、二统计表 CSV 提取全部实证指标。"""
    m: Dict[str, Any] = {}

    # 0. 语料库规模统计 (表2-1，用于基于原始计数精确计算主题词每十万字率)
    t21 = read_csv_rows(STAGE1_TABLES / "表2-1_语料库规模统计.csv")
    corpus_chars: Dict[str, int] = {}
    for r in t21:
        c_name = r["corpus"]
        if "小说纯正文" in c_name:
            corpus_chars["novel"] = inum(r["clean_chars_with_punct"])
        elif "游戏主干对白" in c_name:
            corpus_chars["game"] = inum(r["clean_chars_with_punct"])
    m["corpus_chars"] = corpus_chars

    # 1. 句长基本指标 (表3-1a) 与区间分布 (表3-1b，基于原始计数求和再算占比避免舍入误差)
    t31a = read_csv_rows(STAGE1_TABLES / "表3-1a_句长基本指标.csv")
    for r in t31a:
        key = (
            "novel" if "猎魔人" in r["corpus"] else "game",
            "full" if "全字符" in r["metric_unit"] else "hanzi",
        )
        m[f"sl_{key[0]}_{key[1]}"] = {
            "count": inum(r["count"]),
            "mean": fnum(r["mean"]),
            "median": fnum(r["median"]),
            "std": fnum(r["std"]),
            "p90": fnum(r["p90"]),
            "p95": fnum(r["p95"]),
            "max": inum(r["max"]),
        }

    t31b = read_csv_rows(STAGE1_TABLES / "表3-1b_句长区间分布.csv")
    bins = {r["bin"]: r for r in t31b}
    sl_novel_total = sum(inum(r["novel_count"]) for r in t31b)
    sl_game_total = sum(inum(r["game_count"]) for r in t31b)
    m["sl_novel_gt20_pct"] = round(
        (
            inum(bins["21-30字"]["novel_count"])
            + inum(bins["31-50字"]["novel_count"])
            + inum(bins[">50字"]["novel_count"])
        )
        / sl_novel_total
        * 100.0,
        2,
    )
    m["sl_novel_gt30_pct"] = round(
        (inum(bins["31-50字"]["novel_count"]) + inum(bins[">50字"]["novel_count"]))
        / sl_novel_total
        * 100.0,
        2,
    )
    m["sl_novel_le10_pct"] = round(
        (inum(bins["1-5字"]["novel_count"]) + inum(bins["6-10字"]["novel_count"]))
        / sl_novel_total
        * 100.0,
        2,
    )
    m["sl_game_le10_pct"] = round(
        (inum(bins["1-5字"]["game_count"]) + inum(bins["6-10字"]["game_count"]))
        / sl_game_total
        * 100.0,
        2,
    )
    m["sl_game_gt20_pct"] = round(
        (
            inum(bins["21-30字"]["game_count"])
            + inum(bins["31-50字"]["game_count"])
            + inum(bins[">50字"]["game_count"])
        )
        / sl_game_total
        * 100.0,
        2,
    )
    m["sl_game_gt30_pct"] = round(
        (inum(bins["31-50字"]["game_count"]) + inum(bins[">50字"]["game_count"]))
        / sl_game_total
        * 100.0,
        2,
    )

    # 2. 单轮对话长度 (表3-2)
    t32 = read_csv_rows(STAGE1_TABLES / "表3-2_单轮对话长度.csv")
    for r in t32:
        k = "novel" if "猎魔人" in r["corpus"] else "game"
        m[f"turn_{k}"] = {
            "count": inum(r["count"]),
            "mean": fnum(r["mean"]),
            "median": fnum(r["median"]),
            "std": fnum(r["std"]),
            "p90": fnum(r["p90"]),
            "p95": fnum(r["p95"]),
            "max": inum(r["max"]),
        }

    # 3. 标点每万字率 (表3-3)
    t33 = read_csv_rows(STAGE1_TABLES / "表3-3_标点每万字率.csv")
    punct_map = {}
    for r in t33:
        p = r["punctuation"]
        if p.startswith("感叹号"):
            pk = "excl"
        elif p.startswith("问号"):
            pk = "quest"
        elif p.startswith("省略号"):
            pk = "ellip"
        elif p.startswith("破折号"):
            pk = "dash"
        elif p.startswith("逗号"):
            pk = "comma"
        elif p.startswith("句号"):
            pk = "period"
        else:
            continue
        nv = fnum(r["novel_per_10k_chars"])
        gv = fnum(r["game_per_10k_chars"])
        punct_map[pk] = {
            "novel_chars": nv,
            "game_chars": gv,
            "ratio_g_n": fnum(r["ratio_game_vs_novel_chars"]),
            "ratio_n_g": round(nv / gv, 2),
            "novel_hanzi": fnum(r["novel_per_10k_hanzi"]),
            "game_hanzi": fnum(r["game_per_10k_hanzi"]),
        }
    m["punct"] = punct_map

    # 4. 词汇多样性 TTR/STTR 与齐普夫定律
    t_ttr = read_csv_rows(STAGE1_TABLES / "表_词汇多样性TTR与STTR.csv")
    for r in t_ttr:
        k = "novel" if "猎魔人" in r["corpus"] else "game"
        m[f"ttr_{k}"] = {
            "all_tokens": inum(r["all_tokens"]),
            "all_types": inum(r["all_types"]),
            "all_sttr": fnum(r["all_sttr_1000"]),
            "content_sttr": fnum(r["content_sttr_1000"]),
        }

    t_zipf = read_csv_rows(STAGE1_TABLES / "表_齐普夫定律拟合指标.csv")
    for r in t_zipf:
        k = "novel" if "猎魔人" in r["corpus"] else "game"
        m[f"zipf_{k}"] = {
            "alpha_all": fnum(r["zipf_alpha_all"]),
            "r2_all": fnum(r["zipf_r2_all"]),
            "alpha_body": fnum(r["zipf_alpha_body_10_5000"]),
            "r2_body": fnum(r["zipf_r2_body_10_5000"]),
            "top10_pct": fnum(r["top10_token_share_pct"]),
            "top100_pct": fnum(r["top100_token_share_pct"]),
            "hapax_pct": fnum(r["hapax_vocab_pct"]),
        }

    # 5. TF-IDF Top20 去人名 (表3-4b)
    t34b = read_csv_rows(STAGE1_TABLES / "表3-4b_TFIDF_Top20_去人名.csv")
    novel_tfidf = {r["novel_word"]: fnum(r["novel_advantage"]) for r in t34b}
    game_tfidf = {r["game_word"]: fnum(r["game_advantage"]) for r in t34b}
    m["tfidf_novel"] = novel_tfidf
    m["tfidf_game"] = game_tfidf

    # 6. 先验指定主题词频 (表_先验指定主题词频，按原始计数求和再除以表2-1清洗后总字符数)
    t_theme = read_csv_rows(STAGE1_TABLES / "表_先验指定主题词频.csv")
    theme_sum: Dict[str, Dict[str, float]] = {}
    theme_words: Dict[str, Dict[str, Dict[str, float]]] = {}
    for r in t_theme:
        cat = r["category"]
        w = r["word"]
        theme_sum.setdefault(
            cat, {"novel_cnt": 0, "game_cnt": 0, "novel_100k": 0.0, "game_100k": 0.0}
        )
        theme_sum[cat]["novel_cnt"] += inum(r["novel_count"])
        theme_sum[cat]["game_cnt"] += inum(r["game_count"])
        theme_words.setdefault(cat, {})[w] = {
            "novel_cnt": inum(r["novel_count"]),
            "game_cnt": inum(r["game_count"]),
            "novel_100k": fnum(r["novel_per_100k_chars"]),
            "game_100k": fnum(r["game_per_100k_chars"]),
            "ratio_g_n": fnum(r["ratio_game_vs_novel"]),
        }
    novel_clean_chars = corpus_chars["novel"]
    game_clean_chars = corpus_chars["game"]
    for cat, vals in theme_sum.items():
        novel_rate = vals["novel_cnt"] / novel_clean_chars * 100000.0
        game_rate = vals["game_cnt"] / game_clean_chars * 100000.0
        vals["novel_100k"] = round(novel_rate, 2)
        vals["game_100k"] = round(game_rate, 2)
        vals["ratio_n_g"] = round(novel_rate / game_rate, 2)
        vals["ratio_g_n"] = round(game_rate / novel_rate, 2)
    m["theme_sum"] = theme_sum
    m["theme_words"] = theme_words

    # 7. 四大核心词窗口共现 Top10 (表3-5_四大核心词窗口共现Top10.csv，为脚本05最终口径)
    t35 = read_csv_rows(STAGE1_TABLES / "表3-5_四大核心词窗口共现Top10.csv")
    cooc: Dict[str, Dict[str, Any]] = {}
    for r in t35:
        c = r["concept"]
        cooc.setdefault(
            c,
            {
                "novel_freq": inum(r["novel_concept_freq_in_sents"]),
                "game_freq": inum(r["game_concept_freq_in_sents"]),
                "novel_top": [],
                "game_top": [],
            },
        )
        cooc[c]["novel_top"].append((r["novel_neighbor"], inum(r["novel_cooccur_count"])))
        cooc[c]["game_top"].append((r["game_neighbor"], inum(r["game_cooccur_count"])))
    m["cooc"] = cooc

    # 8. 六类粗话去噪对比 (表4-1a)
    t41a = read_csv_rows(STAGE1_TABLES / "表4-1a_六类粗话去噪对比.csv")
    prof = {}
    for r in t41a:
        prof[r["category"]] = {
            "novel_clean": inum(r["novel_clean"]),
            "novel_10k": fnum(r["novel_clean_per_10k"]),
            "game_clean": inum(r["game_clean"]),
            "game_10k": fnum(r["game_clean_per_10k"]),
            "ratio_g_n": r["ratio_game_vs_novel"],
        }
    m["profanity"] = prof

    # 9. 游戏三层文本分工 (表4-2)
    t42 = read_csv_rows(STAGE1_TABLES / "表4-2_游戏三层文本分工.csv")
    layers = {}
    for r in t42:
        name = r["layer"].strip()
        if "主干剧情对白" in name:
            lk = "dialogue"
        elif "任务日志长篇叙述" in name:
            lk = "journal_long"
        elif "任务目标短指令" in name:
            lk = "journal_short"
        elif "任务日志全集" in name:
            lk = "journal_all"
        elif "书籍文献与信件" in name:
            lk = "books"
        else:
            continue
        layers[lk] = {
            "items": inum(r["items"]),
            "chars": inum(r["chars_with_punct"]),
            "mean_asl": fnum(r["mean_asl"]),
            "excl_10k": fnum(r["excl_per_10k"]),
            "quest_10k": fnum(r["quest_per_10k"]),
            "sttr": fnum(r["sttr_1000"]),
        }
    m["layers"] = layers

    # 10. 阶段二：杰洛特说话风格构成 (表5-2b)
    t52b = read_csv_rows(STAGE2_TABLES / "表5-2b_杰洛特说话风格构成对比.csv")
    styles = {}
    novel_style_total = 0
    game_style_total = 0
    for r in t52b:
        st = r["说话风格"]
        nf = inum(r["小说频次"])
        gf = inum(r["游戏频次"])
        novel_style_total += nf
        game_style_total += gf
        styles[st] = {
            "novel_cnt": nf,
            "novel_pct": fnum(r["小说占比(%)"]),
            "game_cnt": gf,
            "game_pct": fnum(r["游戏占比(%)"]),
            "diff_pp": fnum(r["游戏减小说差值(百分点)"]),
        }
    m["styles"] = styles
    m["style_totals"] = {"novel": novel_style_total, "game": game_style_total}

    # 11. 阶段二：杰洛特对不同对象的态度 (表5-2c)
    t52c = read_csv_rows(STAGE2_TABLES / "表5-2c_杰洛特对不同对象的态度统计.csv")
    att: Dict[str, Dict[str, Any]] = {"novel": {}, "game": {}}
    for r in t52c:
        k = "novel" if "猎魔人" in r["语料名称"] else "game"
        att[k][r["交互对象类别"]] = {
            "turns": inum(r["发言轮次"]),
            "share_pct": fnum(r["占该语料比重(%)"]),
            "neg_turns": inum(r["负面轮次"]),
            "neg_pct": fnum(r["负面占比(%)"]),
            "dom_style": r["主导说话风格"],
        }
    m["attitude"] = att

    # 12. 阶段二：冲突片段情绪波动对比 (表5-2d)
    t52d = read_csv_rows(STAGE2_TABLES / "表5-2d_冲突片段情绪波动对比汇总.csv")
    conf = {}
    for r in t52d:
        k = "novel" if "猎魔人" in r["语料名称"] else "game"
        sents = inum(r["有效句数"])
        flips = inum(r["正负极性反转次数"])
        flip_rate_nz = fnum(r["归一化反转率(占非零句对,%)"])
        pos_pct = fnum(r["正值句占比(%)"])
        conf[k] = {
            "sents": sents,
            "mean": fnum(r["情绪均值"]),
            "median": fnum(r["情绪中位数"]),
            "std": fnum(r["情绪标准差"]),
            "jump": fnum(r["相邻句平均跳变幅度"]),
            "flips": flips,
            "adj_pairs": sents - 1,
            "nz_pairs": round(flips / (flip_rate_nz / 100.0)),
            "pos_cnt": round(sents * pos_pct / 100.0),
            "flip_rate_all": fnum(r["归一化反转率(占相邻句对,%)"]),
            "flip_rate_nz": flip_rate_nz,
            "pos_pct": pos_pct,
            "neg_pct": fnum(r["负值句占比(%)"]),
        }
    m["conflict"] = conf

    # 13. 阶段二：杰洛特说话风格控长对比 (表5-2e)
    t52e = read_csv_rows(STAGE2_TABLES / "表5-2e_杰洛特说话风格控长对比.csv")
    ctrl: Dict[str, Dict[str, Any]] = {"novel": {}, "game": {}}
    for r in t52e:
        k = "novel" if "猎魔人" in r["语料名称"] else "game"
        turns = inum(r["样本轮次"])
        phil_pct = fnum(r["哲理自辩(%)"])
        irony_pct = fnum(r["冷面反讽(%)"])
        ctrl[k][r["句长区间"]] = {
            "turns": turns,
            "share_pct": fnum(r["占该语料比重(%)"]),
            "mean_len": fnum(r["平均句长(字)"]),
            "phil_cnt": round(turns * phil_pct / 100.0),
            "phil_pct": phil_pct,
            "irony_cnt": round(turns * irony_pct / 100.0),
            "irony_pct": irony_pct,
            "normal_pct": fnum(r["常规对话/其他(%)"]),
        }
    m["ctrl_len"] = ctrl

    # 14. 动态统计游戏主干对白清洗版中 >61 字轮次数
    game_dialogue_jsonl = STAGE1_CLEAN_CORPUS / "游戏_主干对白清洗版.jsonl"
    if not game_dialogue_jsonl.exists():
        raise FileNotFoundError(f"缺少游戏主干对白清洗语料：{game_dialogue_jsonl}")
    game_gt61_count = 0
    with game_dialogue_jsonl.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if len(rec.get("text", "")) > 61:
                game_gt61_count += 1
    m["game_gt61_count"] = game_gt61_count

    # 15. 现场动态计算全部双侧 Fisher 精确检验 p 值
    cf_n, cf_g = conf["novel"], conf["game"]
    n_tot, g_tot = novel_style_total, game_style_total
    n_ir = styles["冷面反讽"]["novel_cnt"]
    g_ir = styles["冷面反讽"]["game_cnt"]
    n_ph = styles["哲理自辩"]["novel_cnt"]
    g_ph = styles["哲理自辩"]["game_cnt"]
    n_ip = n_ir + n_ph
    g_ip = g_ir + g_ph
    n_norm = styles["常规对话/其他"]["novel_cnt"]
    g_norm = styles["常规对话/其他"]["game_cnt"]
    nob_n = att["novel"]["权贵与政治势力"]
    nob_g = att["game"]["权贵与政治势力"]

    m["fisher"] = {
        "conflict_pos": fisher_exact_two_sided(
            cf_n["pos_cnt"],
            cf_n["sents"] - cf_n["pos_cnt"],
            cf_g["pos_cnt"],
            cf_g["sents"] - cf_g["pos_cnt"],
        ),
        "conflict_flip_all": fisher_exact_two_sided(
            cf_n["flips"],
            cf_n["adj_pairs"] - cf_n["flips"],
            cf_g["flips"],
            cf_g["adj_pairs"] - cf_g["flips"],
        ),
        "conflict_flip_nz": fisher_exact_two_sided(
            cf_n["flips"],
            cf_n["nz_pairs"] - cf_n["flips"],
            cf_g["flips"],
            cf_g["nz_pairs"] - cf_g["flips"],
        ),
        "irony_phil": fisher_exact_two_sided(n_ip, n_tot - n_ip, g_ip, g_tot - g_ip),
        "normal": fisher_exact_two_sided(n_norm, n_tot - n_norm, g_norm, g_tot - g_norm),
        "irony": fisher_exact_two_sided(n_ir, n_tot - n_ir, g_ir, g_tot - g_ir),
        "phil": fisher_exact_two_sided(n_ph, n_tot - n_ph, g_ph, g_tot - g_ph),
        "nobles_neg": fisher_exact_two_sided(
            nob_n["neg_turns"],
            nob_n["turns"] - nob_n["neg_turns"],
            nob_g["neg_turns"],
            nob_g["turns"] - nob_g["neg_turns"],
        ),
    }

    return m


def build_novel_graph(m: Dict[str, Any]):
    media = "《猎魔人》小说"

    # 便捷读取变量
    sl_n = m["sl_novel_full"]
    sl_nh = m["sl_novel_hanzi"]
    sl_g = m["sl_game_full"]
    tr_n = m["turn_novel"]
    tr_g = m["turn_game"]
    p = m["punct"]
    ttr_n, ttr_g = m["ttr_novel"], m["ttr_game"]
    z_n, z_g = m["zipf_novel"], m["zipf_game"]
    tf_n = m["tfidf_novel"]
    th_phil = m["theme_sum"]["哲理宿命类"]
    th_phil_w = m["theme_words"]["哲理宿命类"]
    co_fate = m["cooc"]["命运"]
    co_choice = m["cooc"]["选择"]
    co_mon = m["cooc"]["怪物"]
    pr_tot = m["profanity"]["【六类汇总】"]
    pr_laozi = m["profanity"]["老子系"]
    pr_bast = m["profanity"]["混蛋/杂碎系"]
    cf_n, cf_g = m["conflict"]["novel"], m["conflict"]["game"]
    st = m["styles"]
    att_n, att_g = m["attitude"]["novel"], m["attitude"]["game"]
    cl_n, cl_g = m["ctrl_len"]["novel"], m["ctrl_len"]["game"]
    fi = m["fisher"]

    n_tot, g_tot = m["style_totals"]["novel"], m["style_totals"]["game"]
    n_ir, g_ir = st["冷面反讽"]["novel_cnt"], st["冷面反讽"]["game_cnt"]
    n_ph, g_ph = st["哲理自辩"]["novel_cnt"], st["哲理自辩"]["game_cnt"]
    n_ip, g_ip = n_ir + n_ph, g_ir + g_ph
    n_norm, g_norm = st["常规对话/其他"]["novel_cnt"], st["常规对话/其他"]["game_cnt"]
    nob_n, nob_g = att_n["权贵与政治势力"], att_g["权贵与政治势力"]
    laozi_actual = pr_laozi["game_clean"] + 3

    p_pos = fmt_p(fi["conflict_pos"])
    p_flip = fmt_p(fi["conflict_flip_all"])
    p_flip_nz = fmt_p(fi["conflict_flip_nz"])
    p_ip = fmt_p(fi["irony_phil"])
    p_norm = fmt_p(fi["normal"])
    p_norm_short = fmt_p_short(fi["normal"])
    p_ir = fmt_p(fi["irony"])
    p_ph = fmt_p(fi["phil"])
    p_nob = fmt_p(fi["nobles_neg"])

    novel_irony_phil_pct = round(n_ip / n_tot * 100.0, 2)
    game_irony_phil_pct = round(g_ip / g_tot * 100.0, 2)
    novel_ge36_pct = round(
        (cl_n["36-61字"]["turns"] + cl_n["62-200字"]["turns"]) / n_tot * 100.0,
        2,
    )

    nodes: List[Dict[str, str]] = [
        # ---- 媒介成因 (4) ----
        {
            "node_id": "NC1",
            "label": "纸面慢读与节奏自控",
            "node_type": "媒介成因",
            "media": media,
            "stage_source": "跨阶段机制",
            "evidence_table": "关联表3-1a/b、表3-2、表3-3、TTR/Zipf、主题词频、表5-2b/c/e",
            "summary": "纸质/纯文本阅读不受屏幕字幕限宽与语音播放时长制约，读者可自主调节停顿、回读与思辨节奏。",
            "metric_value": "上位出度枢纽（覆盖6项用词特征）",
            "detail": "小说载体允许读者随时停顿回味，不对单句宽度与单轮发言时长施加硬上限，在当前归纳框架内覆盖长句、长轮次、细密标点、全词表低重复分散度、宿命哲理与主角深度自辩6项特征。",
        },
        {
            "node_id": "NC2",
            "label": "固定线性剧情与旁观视角",
            "node_type": "媒介成因",
            "media": media,
            "stage_source": "跨阶段机制",
            "evidence_table": "关联主题词频、表3-5、表5-2b/c/d/e",
            "summary": "叙事走向由作者单向既定，读者处于不可干预剧情的书外旁观位，角色人设与悲剧冲突无需迁就玩家分支选择。",
            "metric_value": "核心成因（覆盖4项用词特征）",
            "detail": "不可改写的线性悲剧结构强化宿命感与伦理两难，容许冲突片段保持低沉氛围（个案描述观察，未达0.05统计显著），也有助于杰洛特维持鲜明反讽与哲理思辨的固定人设（但需结合发言长度结构混杂效应理解）。",
        },
        {
            "node_id": "NC3",
            "label": "文学翻译忠实原著",
            "node_type": "媒介成因",
            "media": media,
            "stage_source": "阶段一机制",
            "evidence_table": "关联表3-3、TTR/Zipf、表4-1a",
            "summary": "遵循文学译本书面规范，保留欧化句法标点节奏并克制本土口语归化（受体裁不对称与无原文对照边界约束）。",
            "metric_value": "语体成因（覆盖3项用词特征）",
            "detail": f"重庆出版社中文译本遵循文学译本书面规范，保留欧化从句标点与破折号插入语，减少口语高频套语复用，且完全避免“老子系”等中国本土市井自称。须注意两项前置边界：①小说为旁白+对白混合体裁，旁白少用粗话与情绪标点，会自然稀释全篇万字率（对比游戏100%纯人物对白）；②缺少波兰语/英语原文对照，因此仅“老子系”为零（对比游戏表列净频{pr_laozi['game_clean']}次，另被去噪误删3条真实粗口，实际约{laozi_actual}次）可直接体现译本克制本土口语归化，粗话总密度与标点倍比需与体裁稀释效应一并理解。",
        },
        {
            "node_id": "NC4",
            "label": "第三人称书面叙述",
            "node_type": "媒介成因",
            "media": media,
            "stage_source": "跨阶段机制",
            "evidence_table": "关联表3-1a/b、表3-4b、表5-2d",
            "summary": "缺乏视听画面与配音表情通道，全部动作、微表情、环境氛围与心理活动均需借第三人称书面旁白显性编码。",
            "metric_value": "叙事成因（覆盖3项用词特征）",
            "detail": "文字须独立承担画面呈现与心理转述职能，既拉长叙述句并加大句长起伏，也使动作心理描写词在TF-IDF中突出，并在冲突个案中借旁白渲染呈现较大的相邻句情绪跳变幅度。",
        },
        # ---- 用词特征 (10) ----
        {
            "node_id": "NF01",
            "label": "句长偏长且起伏大",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-1a、表3-1b",
            "summary": "全篇平均句长显著高于游戏，标准差接近游戏的1.7倍，超20字中长句占比超过三成。",
            "metric_value": f"均{sl_n['mean']:.2f}字 / SD={sl_n['std']:.2f} / >20字{m['sl_novel_gt20_pct']:.2f}%",
            "detail": f"表3-1a：小说全字符均句长{sl_n['mean']:.2f}字（纯汉字{sl_nh['mean']:.2f}字）、中位数{sl_n['median']:.1f}字、SD={sl_n['std']:.2f}、P95={sl_n['p95']:.1f}字（对比游戏均{sl_g['mean']:.2f}字、SD={sl_g['std']:.2f}）；表3-1b：>20字占{m['sl_novel_gt20_pct']:.2f}%、>30字占{m['sl_novel_gt30_pct']:.2f}%。",
        },
        {
            "node_id": "NF02",
            "label": "单轮对话篇幅长",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "表3-2、表5-2e",
            "summary": "直接引语单轮均值与长尾极值远超游戏，主角抽样中近四分之一轮次为62-200字长篇发言。",
            "metric_value": f"单轮均{tr_n['mean']:.2f}字 / 主角62-200字占{cl_n['62-200字']['share_pct']:.2f}%",
            "detail": f"表3-2：小说引号直接引语（n={tr_n['count']}）均长{tr_n['mean']:.2f}字、SD={tr_n['std']:.2f}、P95={tr_n['p95']:.1f}字、最大{tr_n['max']}字（对比游戏均{tr_g['mean']:.2f}字、P95={tr_g['p95']:.1f}字；注：游戏表3-2最大值{tr_g['max']}字系解包脚本extract_w3strings.py的150字分流切分阈值）；表5-2e：小说杰洛特62-200字占{cl_n['62-200字']['share_pct']:.2f}%（均长{cl_n['62-200字']['mean_len']:.2f}字）。",
        },
        {
            "node_id": "NF03",
            "label": "逗号与破折号密集",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-3",
            "summary": "逗号与破折号每万字使用率显著领先，以句内递进、插入语与思辨停顿取代情绪化感叹标点。",
            "metric_value": f"逗号{p['comma']['novel_chars']:.2f}/万字 / 破折号{p['dash']['novel_chars']:.2f}/万字({p['dash']['ratio_n_g']:.2f}倍)",
            "detail": f"表3-3：小说逗号{p['comma']['novel_chars']:.2f}/万全字符（为游戏{p['comma']['ratio_n_g']:.2f}倍）、破折号{p['dash']['novel_chars']:.2f}/万全字符（为游戏{p['dash']['ratio_n_g']:.2f}倍），而感叹号仅{p['excl']['novel_chars']:.2f}/万字符。",
        },
        {
            "node_id": "NF04",
            "label": "全词分散、高频复用更低",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标",
            "summary": "全词表千词窗口STTR更高、齐普夫主体区间斜率更平缓且Top100高频词占比更低；但双字以上实词STTR、全词表齐普夫斜率与一次词占比则呈反向格局。",
            "metric_value": f"全词STTR={ttr_n['all_sttr']:.4f} / 主体α={z_n['alpha_body']:.4f} / Top100占{z_n['top100_pct']:.2f}%（实词STTR={ttr_n['content_sttr']:.4f}）",
            "detail": f"表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标：小说全词表STTR={ttr_n['all_sttr']:.4f}（高于游戏{ttr_g['all_sttr']:.4f}）、主体区间(r=10–5000)齐普夫斜率α={z_n['alpha_body']:.4f}（R²={z_n['r2_body']:.4f}，缓于游戏{z_g['alpha_body']:.4f}）、Top100词占{z_n['top100_pct']:.2f}%（低于游戏{z_g['top100_pct']:.2f}%）；同时如实披露反向指标：双字及以上实词STTR小说{ttr_n['content_sttr']:.4f}低于游戏{ttr_g['content_sttr']:.4f}，全词表齐普夫斜率小说{z_n['alpha_all']:.4f}高于游戏{z_g['alpha_all']:.4f}，一次词占比小说{z_n['hapax_pct']:.2f}%低于游戏{z_g['hapax_pct']:.2f}%。",
        },
        {
            "node_id": "NF05",
            "label": "动作与心理描写词突出",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-4b",
            "summary": "去人名TF-IDF优势榜中，身体动作、神态目光与内心独白描写实词高度集中。",
            "metric_value": f"沉默({tf_n['沉默']:.4f}) / 双眼({tf_n['双眼']:.4f}) / 抬起({tf_n['抬起']:.4f}) / 心想({tf_n['心想']:.4f})",
            "detail": f"表3-4b（去人名TF-IDF Top20）：剔除分词技术残片后，小说显著优势实词集中于动作、神态与心理描写，含“沉默”(优势{tf_n['沉默']:.4f})、“双眼”({tf_n['双眼']:.4f})、“双手”({tf_n['双手']:.4f})、“抬起”({tf_n['抬起']:.4f})、“起身”({tf_n['起身']:.4f})、“说道”({tf_n['说道']:.4f})、“语气”({tf_n['语气']:.4f})、“目光”({tf_n['目光']:.4f})、“心想”({tf_n['心想']:.4f})。",
        },
        {
            "node_id": "NF06",
            "label": "命运与哲理词高频",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表_先验指定主题词频",
            "summary": "“命运、预言、理性、虚无、宿命”等哲理宿命词密度接近游戏的4倍，构成核心母题底色。",
            "metric_value": f"哲理宿命类{th_phil['novel_100k']:.2f}/十万字(游戏{th_phil['ratio_n_g']:.2f}倍)",
            "detail": f"表_先验指定主题词频：小说哲理宿命类5词共{th_phil['novel_cnt']}次、{th_phil['novel_100k']:.2f}/十万字（按原始总频数{th_phil['novel_cnt']}精确计，为游戏{th_phil['game_100k']:.2f}/十万字的{th_phil['ratio_n_g']:.2f}倍），其中“命运”{th_phil_w['命运']['novel_100k']:.2f}、“预言”{th_phil_w['预言']['novel_100k']:.2f}、“理性”{th_phil_w['理性']['novel_100k']:.2f}、“虚无”{th_phil_w['虚无']['novel_100k']:.2f}、“宿命”{th_phil_w['宿命']['novel_100k']:.2f}。",
        },
        {
            "node_id": "NF07",
            "label": "核心词多连伦理与两难",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-5",
            "summary": "“命运、选择、怪物”在窗口共现中紧密锚定“希瑞、世界、正确、小恶、人类”等存在论与道德两难语境。",
            "metric_value": f"命运→希瑞({co_fate['novel_top'][0][1]})/世界({co_fate['novel_top'][1][1]}) / 选择→正确({co_choice['novel_top'][1][1]})/小恶({co_choice['novel_top'][4][1]})",
            "detail": f"表3-5_四大核心词窗口共现Top10：小说“命运”({co_fate['novel_freq']}次)Top共现为希瑞({co_fate['novel_top'][0][1]})、世界({co_fate['novel_top'][1][1]})、相信({co_fate['novel_top'][2][1]})、之子({co_fate['novel_top'][4][1]})；“选择”({co_choice['novel_freq']}次)共现做出({co_choice['novel_top'][0][1]})、正确({co_choice['novel_top'][1][1]})、小恶({co_choice['novel_top'][4][1]})、没得({co_choice['novel_top'][8][1]})；“怪物”({co_mon['novel_freq']}次)共现人类({co_mon['novel_top'][5][1]})。",
        },
        {
            "node_id": "NF08",
            "label": "粗话克制、不用本土自称",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表4-1a",
            "summary": "去噪后六类粗话每万字率低于游戏一半且“老子系”为零（总密度受旁白稀释与无原文对照约束，仅“老子系”直接反映本土归化克制）。",
            "metric_value": f"粗话{pr_tot['novel_10k']:.2f}/万字 / 老子系{pr_laozi['novel_clean']}次",
            "detail": f"表4-1a_六类粗话去噪对比：小说去噪后六类粗话共{pr_tot['novel_clean']}次、{pr_tot['novel_10k']:.3f}/万字（游戏为{pr_tot['game_10k']:.3f}/万字、{pr_tot['ratio_g_n']}倍）；“老子系”小说净频{pr_laozi['novel_clean']}次（游戏表列净频{pr_laozi['game_clean']}次，另被去噪误删3条真实粗口，实际约{laozi_actual}次）；“混蛋/杂碎系”小说{pr_bast['novel_10k']:.3f}/万字（游戏{pr_bast['game_10k']:.3f}/万字）。方法论边界：①体裁不对称：小说为旁白+对白混合，旁白少用粗话会自然稀释全篇万字率，而游戏主干对白为100%纯人物对白；②缺少波兰语/英语原文对照，因此仅“老子系”为零可直接体现文学译本克制本土口语归化，总密度倍比需与纯对白体裁效应一并理解。",
        },
        {
            "node_id": "NF09",
            "label": "冲突段持续低沉、起伏大",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段二",
            "evidence_table": "表5-2d",
            "summary": f"单片段道德两难个案（小说{cf_n['sents']}句 vs 游戏{cf_g['sents']}句）中情绪均值偏低、负值句占八成半、相邻句落差较大（Fisher检验未达p<0.05，仅作描述线索）。",
            "metric_value": f"均分{cf_n['mean']:.4f} / 负句{cf_n['neg_pct']:.2f}% / 跳变{cf_n['jump']:.4f} / 反转{cf_n['flip_rate_all']:.2f}%",
            "detail": f"表5-2d（单片段描述性个案观察，小说《勿以恶小》布拉维坎集市尾声n={cf_n['sents']}句，对比游戏单分支n={cf_g['sents']}句）：小说情绪均值{cf_n['mean']:.4f}（中位数{cf_n['median']:.3f}，游戏{cf_g['mean']:.4f}），负值句占{cf_n['neg_pct']:.2f}%（正值句{cf_n['pos_cnt']}/{cf_n['sents']}={cf_n['pos_pct']:.2f}%），相邻句平均跳变{cf_n['jump']:.4f}（游戏{cf_g['jump']:.4f}），归一化正负反转率{cf_n['flips']}/{cf_n['adj_pairs']}={cf_n['flip_rate_all']:.2f}%（非零句对{cf_n['flips']}/{cf_n['nz_pairs']}={cf_n['flip_rate_nz']:.2f}%）。统计边界：双侧Fisher精确检验显示正值句占比（{cf_n['pos_cnt']}/{cf_n['sents']} vs {cf_g['pos_cnt']}/{cf_g['sents']}，p={p_pos}）与归一化反转率（{cf_n['flips']}/{cf_n['adj_pairs']} vs {cf_g['flips']}/{cf_g['adj_pairs']}，p={p_flip}；非零句对p={p_flip_nz}）均未达p<0.05统计显著性，仅作单片段描述性观察线索。",
        },
        {
            "node_id": "NF10",
            "label": "主角多冷面反讽与哲理自辩",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段二",
            "evidence_table": "表5-2b、表5-2c、表5-2e",
            "summary": f"杰洛特发言中冷面反讽+哲理自辩合并占比显著高于游戏（{novel_irony_phil_pct:.2f}% vs {game_irony_phil_pct:.2f}%，Fisher p={p_ip}）、常规对话显著更低（p={p_norm}），但单项占比与权贵负面均未达0.05显著性且受句长混杂。",
            "metric_value": f"反讽+哲理{novel_irony_phil_pct:.2f}%(p={p_ip}) / 常规对话{st['常规对话/其他']['novel_pct']:.2f}%({p_norm_short})",
            "detail": f"表5-2b（n={n_tot}轮 vs 游戏n={g_tot}轮）：统计显著差异为小说冷面反讽+哲理自辩合并占比更高（{n_ip}/{n_tot}={novel_irony_phil_pct:.2f}% vs {g_ip}/{g_tot}={game_irony_phil_pct:.2f}%，双侧Fisher p={p_ip}）及常规对话更低（{n_norm}/{n_tot}={st['常规对话/其他']['novel_pct']:.2f}% vs {g_norm}/{g_tot}={st['常规对话/其他']['game_pct']:.2f}%，p={p_norm}）；单项冷面反讽（{n_ir}/{n_tot}={st['冷面反讽']['novel_pct']:.2f}% vs {g_ir}/{g_tot}={st['冷面反讽']['game_pct']:.2f}%，p={p_ir}）、单项哲理自辩（{n_ph}/{n_tot}={st['哲理自辩']['novel_pct']:.2f}% vs {g_ph}/{g_tot}={st['哲理自辩']['game_pct']:.2f}%，p={p_ph}）与表5-2c对权贵负面占比（{nob_n['neg_turns']}/{nob_n['turns']}={nob_n['neg_pct']:.2f}% vs {nob_g['neg_turns']}/{nob_g['turns']}={nob_g['neg_pct']:.2f}%，p={p_nob}）均未达0.05显著性。控长混杂边界（表5-2e）：在36-61字同长区间游戏哲理自辩占{cl_g['36-61字']['phil_pct']:.2f}%（{cl_g['36-61字']['phil_cnt']}/{cl_g['36-61字']['turns']}，高于小说{cl_n['36-61字']['phil_cnt']}/{cl_n['36-61字']['turns']}={cl_n['36-61字']['phil_pct']:.2f}%），10-20字内游戏冷面反讽{cl_g['10-20字']['irony_pct']:.2f}%亦接近小说{cl_n['10-20字']['irony_pct']:.2f}%，说明风格占比变化受发言长度结构混杂影响，不能单一归因于人设去锋芒。",
        },
        # ---- 受众画像 (4, 文本反推的隐含受众预设 implied audience) ----
        {
            "node_id": "NA1",
            "label": "慢节奏思辨与文学留白",
            "node_type": "受众画像",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "由表3-3、TTR/Zipf、主题词频、表3-5、表5-2b/c/d/e联合折射",
            "summary": "由文本特征反推的隐含读者预设：偏好从容沉浸的慢阅读节奏，乐于在含蓄反讽、宿命哲理与沉郁余韵中咀嚼文学留白（非真实读者调研实测心理）。",
            "metric_value": "上位入度枢纽（汇聚6项跨阶段文本线索）",
            "detail": "本节点属文本反推的隐含受众预设（implied audience，无读者实测调研）。在当前归纳框架内，破折号停顿、较低套语复用的全词分散度、哲理母题、伦理两难、冲突个案低沉氛围与主角反讽思辨6项文本线索共同汇聚于该上位维度。",
        },
        {
            "node_id": "NA2",
            "label": "书外旁观与道德审视",
            "node_type": "受众画像",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "由主题词频、表3-5、表5-2b/c/d/e联合折射",
            "summary": "由文本特征反推的隐含读者预设：习惯以置身事外的旁观视角审视角色在既定宿命中的道德两难与冷峻批判立场（非实测读者心理）。",
            "metric_value": "核心预设（汇聚4项跨阶段文本线索）",
            "detail": "属文本反推的隐含受众预设（implied audience）。在不可改写的线性叙事中，宿命母题、“小恶”伦理共现、冲突个案悲剧基调与主角反讽思辨共同指向旁观审视的隐含读者定位。",
        },
        {
            "node_id": "NA3",
            "label": "习惯长段阅读与细节品味",
            "node_type": "受众画像",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "由表3-1a/b、表3-2、表3-3、TTR/Zipf、表3-4b、表5-2e联合折射",
            "summary": "由文本特征反推的隐含读者预设：具备较高书面长句与大段对白阅读耐力，习惯依托动作神态与心理描写在脑海补白画面（非实测读者心理）。",
            "metric_value": "次级入度枢纽（汇聚5项文本线索）",
            "detail": "属文本反推的隐含受众预设（implied audience）。超20字中长句、长轮次独白、逗号破折号层叠、较低高频词复用与动作心理描写词5项线索共同指向较高的书面阅读耐力预设。",
        },
        {
            "node_id": "NA4",
            "label": "接受鲜明固定的主角性格",
            "node_type": "受众画像",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "由表3-2、表4-1a、表5-2b/c/e联合折射",
            "summary": "由文本特征反推的隐含读者预设：接纳作者塑造的独立、尖锐、克制本土粗口归化的既定杰洛特人格（非实测读者心理）。",
            "metric_value": "人格预设（汇聚3项跨阶段文本线索）",
            "detail": "属文本反推的隐含受众预设（implied audience）。主角在长篇独白中的立场铺陈、零“老子系”本土粗俗自称以及较高的反讽+哲理合并占比（受句长结构混杂），共同勾勒出接纳既定强主角性格的隐含读者定位。",
        },
        # ---- 实证依据 (10, 一一对应 NF01~NF10) ----
        {
            "node_id": "NE01",
            "label": f"均句长{sl_n['mean']:.2f}字 / >20字占{m['sl_novel_gt20_pct']:.2f}%",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-1a_句长基本指标、表3-1b_句长区间分布",
            "summary": f"表3-1a：小说全字符均句长{sl_n['mean']:.2f}字(纯汉字{sl_nh['mean']:.2f}字)、中位数{sl_n['median']:.1f}字、SD={sl_n['std']:.2f}、P95={sl_n['p95']:.1f}字、最大{sl_n['max']}字；表3-1b：>20字占{m['sl_novel_gt20_pct']:.2f}%、>30字占{m['sl_novel_gt30_pct']:.2f}%。",
            "metric_value": f"mean={sl_n['mean']:.2f}, std={sl_n['std']:.2f}, gt20={m['sl_novel_gt20_pct']:.2f}%",
            "detail": f"出处：阶段一 表3-1a、表3-1b。小说{sl_n['count']:,}句全字符均值{sl_n['mean']:.2f}字（游戏{sl_g['mean']:.2f}字），标准差{sl_n['std']:.2f}（游戏{sl_g['std']:.2f}）；>20字长句占比{m['sl_novel_gt20_pct']:.2f}%（游戏{m['sl_game_gt20_pct']:.2f}%），>30字占比{m['sl_novel_gt30_pct']:.2f}%（游戏{m['sl_game_gt30_pct']:.2f}%）。",
        },
        {
            "node_id": "NE02",
            "label": f"单轮均{tr_n['mean']:.2f}字 / 长发言{cl_n['62-200字']['share_pct']:.2f}%",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "表3-2_单轮对话长度、表5-2e_杰洛特说话风格控长对比",
            "summary": f"表3-2：小说引号直接引语(n={tr_n['count']})均长{tr_n['mean']:.2f}字、SD={tr_n['std']:.2f}、P95={tr_n['p95']:.1f}字、最大{tr_n['max']}字；表5-2e：主角62-200字占{cl_n['62-200字']['share_pct']:.2f}%(均{cl_n['62-200字']['mean_len']:.2f}字)，36-61字占{cl_n['36-61字']['share_pct']:.2f}%。",
            "metric_value": f"turn_mean={tr_n['mean']:.2f}, p95={tr_n['p95']:.1f}, geralt_62_200={cl_n['62-200字']['share_pct']:.2f}%",
            "detail": f"出处：阶段一 表3-2、阶段二 表5-2e。小说单轮直接引语均长{tr_n['mean']:.2f}字（游戏{tr_g['mean']:.2f}字），P95达{tr_n['p95']:.1f}字（游戏{tr_g['p95']:.1f}字）；主角抽样中≥36字轮次合计{novel_ge36_pct:.2f}%，其中62-200字占{cl_n['62-200字']['share_pct']:.2f}%（游戏95轮终样恰为0轮，受上游10-120字筛样边界与样本量限制）。",
        },
        {
            "node_id": "NE03",
            "label": f"逗号{p['comma']['novel_chars']:.2f} / 破折号{p['dash']['novel_chars']:.2f}(/万字)",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-3_标点每万字率",
            "summary": f"表3-3：小说逗号{p['comma']['novel_chars']:.2f}/万全字符({p['comma']['novel_hanzi']:.2f}/万汉字，为游戏{p['comma']['ratio_n_g']:.2f}倍)，破折号{p['dash']['novel_chars']:.2f}/万全字符({p['dash']['novel_hanzi']:.2f}/万汉字，为游戏{p['dash']['ratio_n_g']:.2f}倍)。",
            "metric_value": f"comma={p['comma']['novel_chars']:.2f}, dash={p['dash']['novel_chars']:.2f} ({p['dash']['ratio_n_g']:.2f}x)",
            "detail": f"出处：阶段一 表3-3_标点每万字率。小说逗号{p['comma']['novel_chars']:.2f}/万字符（游戏{p['comma']['game_chars']:.2f}），破折号{p['dash']['novel_chars']:.2f}/万字符（游戏{p['dash']['game_chars']:.2f}，小说达{p['dash']['ratio_n_g']:.2f}倍）；感叹号{p['excl']['novel_chars']:.2f}、问号{p['quest']['novel_chars']:.2f}、省略号{p['ellip']['novel_chars']:.2f}均显著低于游戏。",
        },
        {
            "node_id": "NE04",
            "label": f"全词STTR {ttr_n['all_sttr']:.4f} / 主体α={z_n['alpha_body']:.4f}",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标",
            "summary": f"表_词汇多样性TTR与STTR：全词STTR={ttr_n['all_sttr']:.4f}（双字以上实词STTR={ttr_n['content_sttr']:.4f}低于游戏{ttr_g['content_sttr']:.4f}）；表_齐普夫定律拟合指标：主体α(10–5000)={z_n['alpha_body']:.4f}、Top100占{z_n['top100_pct']:.2f}%（全词α={z_n['alpha_all']:.4f}、一次词{z_n['hapax_pct']:.2f}%）。",
            "metric_value": f"all_STTR={ttr_n['all_sttr']:.4f}, content_STTR={ttr_n['content_sttr']:.4f}, alpha_body={z_n['alpha_body']:.4f}, top100={z_n['top100_pct']:.2f}%",
            "detail": f"出处：阶段一 表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标。小说全词STTR={ttr_n['all_sttr']:.4f}（高于游戏{ttr_g['all_sttr']:.4f}），词表{ttr_n['all_types']}（游戏{ttr_g['all_types']}），主体区间(r=10–5000)齐普夫斜率α={z_n['alpha_body']:.4f}（R²={z_n['r2_body']:.4f}，缓于游戏{z_g['alpha_body']:.4f}），Top100占比{z_n['top100_pct']:.2f}%（低于游戏{z_g['top100_pct']:.2f}%）；同时如实披露反向指标：双字及以上实词STTR小说{ttr_n['content_sttr']:.4f}低于游戏{ttr_g['content_sttr']:.4f}，全词表齐普夫斜率小说{z_n['alpha_all']:.4f}高于游戏{z_g['alpha_all']:.4f}，一次词占比小说{z_n['hapax_pct']:.2f}%低于游戏{z_g['hapax_pct']:.2f}%。",
        },
        {
            "node_id": "NE05",
            "label": "TF-IDF: 沉默/双眼/抬起/心想",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-4b_TFIDF_Top20_去人名",
            "summary": f"表3-4b去人名TF-IDF优势实词：沉默({tf_n['沉默']:.4f})、双眼({tf_n['双眼']:.4f})、双手({tf_n['双手']:.4f})、抬起({tf_n['抬起']:.4f})、起身({tf_n['起身']:.4f})、语气({tf_n['语气']:.4f})、目光({tf_n['目光']:.4f})、心想({tf_n['心想']:.4f})。",
            "metric_value": f"沉默={tf_n['沉默']:.4f}, 双眼={tf_n['双眼']:.4f}, 抬起={tf_n['抬起']:.4f}, 心想={tf_n['心想']:.4f}",
            "detail": f"出处：阶段一 表3-4b_TFIDF_Top20_去人名。去除分词技术残片后，小说前20优势实词集中体现动作、神态与心理描写：沉默(rank5, 优势{tf_n['沉默']:.4f})、双眼(rank8, {tf_n['双眼']:.4f})、双手(rank9, {tf_n['双手']:.4f})、抬起(rank10, {tf_n['抬起']:.4f})、起身(rank14, {tf_n['起身']:.4f})、说道(rank15, {tf_n['说道']:.4f})、语气(rank16, {tf_n['语气']:.4f})、目光(rank17, {tf_n['目光']:.4f})、心想(rank19, {tf_n['心想']:.4f})。",
        },
        {
            "node_id": "NE06",
            "label": f"哲理宿命词{th_phil['novel_100k']:.2f}/十万字({th_phil['ratio_n_g']:.2f}倍)",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表_先验指定主题词频",
            "summary": f"表_先验指定主题词频：哲理宿命类5词合计{th_phil['novel_cnt']}次、{th_phil['novel_100k']:.2f}/十万字(游戏{th_phil['game_100k']:.2f}，小说达{th_phil['ratio_n_g']:.2f}倍)，含命运{th_phil_w['命运']['novel_100k']:.2f}、预言{th_phil_w['预言']['novel_100k']:.2f}。",
            "metric_value": f"phil={th_phil['novel_100k']:.2f}/100k ({th_phil['ratio_n_g']:.2f}x), 命运={th_phil_w['命运']['novel_100k']:.2f}",
            "detail": f"出处：阶段一 表_先验指定主题词频。小说哲理宿命类共{th_phil['novel_cnt']}次（{th_phil['novel_100k']:.2f}/十万字，按原始总频数{th_phil['novel_cnt']}精确计），为游戏（{th_phil['game_cnt']}次、{th_phil['game_100k']:.2f}/十万字）的{th_phil['ratio_n_g']:.2f}倍：命运({th_phil_w['命运']['novel_cnt']}次)、预言({th_phil_w['预言']['novel_cnt']}次)、理性({th_phil_w['理性']['novel_cnt']}次)、虚无({th_phil_w['虚无']['novel_cnt']}次)、宿命({th_phil_w['宿命']['novel_cnt']}次)。",
        },
        {
            "node_id": "NE07",
            "label": "命运→希瑞/世界 / 选择→正确/小恶",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-5_四大核心词窗口共现Top10",
            "summary": f"表3-5：命运({co_fate['novel_freq']}次)共现希瑞({co_fate['novel_top'][0][1]})/世界({co_fate['novel_top'][1][1]})/相信({co_fate['novel_top'][2][1]})；选择({co_choice['novel_freq']}次)共现做出({co_choice['novel_top'][0][1]})/正确({co_choice['novel_top'][1][1]})/小恶({co_choice['novel_top'][4][1]})；怪物({co_mon['novel_freq']}次)共现人类({co_mon['novel_top'][5][1]})。",
            "metric_value": f"命运→希瑞({co_fate['novel_top'][0][1]}), 选择→正确({co_choice['novel_top'][1][1]})/小恶({co_choice['novel_top'][4][1]})",
            "detail": f"出处：阶段一 表3-5_四大核心词窗口共现Top10。小说“命运”({co_fate['novel_freq']}次)高频共现希瑞({co_fate['novel_top'][0][1]})、世界({co_fate['novel_top'][1][1]})、相信({co_fate['novel_top'][2][1]})、之子({co_fate['novel_top'][4][1]})；“选择”({co_choice['novel_freq']}次)共现做出({co_choice['novel_top'][0][1]})、正确({co_choice['novel_top'][1][1]})、小恶({co_choice['novel_top'][4][1]})、没得({co_choice['novel_top'][8][1]})、只能({co_choice['novel_top'][9][1]})；“怪物”({co_mon['novel_freq']}次)共现人类({co_mon['novel_top'][5][1]})。",
        },
        {
            "node_id": "NE08",
            "label": f"粗话{pr_tot['novel_10k']:.2f}/万字 / 老子系{pr_laozi['novel_clean']}次",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表4-1a_六类粗话去噪对比",
            "summary": f"表4-1a：小说去噪后六类粗话{pr_tot['novel_clean']}次({pr_tot['novel_10k']:.3f}/万字，游戏为其{pr_tot['ratio_g_n']}倍)；“老子系”去噪后为{pr_laozi['novel_clean']}次（需结合旁白稀释体裁效应与无原文对照边界理解）。",
            "metric_value": f"prof={pr_tot['novel_10k']:.3f}/10k, laozi={pr_laozi['novel_clean']}",
            "detail": f"出处：阶段一 表4-1a_六类粗话去噪对比。小说去噪后粗话{pr_tot['novel_clean']}次、{pr_tot['novel_10k']:.3f}/万字（对比游戏{pr_tot['game_clean']}次、{pr_tot['game_10k']:.3f}/万字，倍比{pr_tot['ratio_g_n']}）；“老子系”小说净频{pr_laozi['novel_clean']}次（游戏表列净频{pr_laozi['game_clean']}次，另被去噪误删3条真实粗口，实际约{laozi_actual}次），“混蛋/杂碎系”{pr_bast['novel_10k']:.3f}/万字。边界说明：小说为旁白+对白混合体裁（旁白自然稀释全篇万字率），且无波兰语/英语原文对照，故仅“老子系”为零可直接反映译本克制本土口语归化，总密度倍比需与纯对白体裁效应一并理解。",
        },
        {
            "node_id": "NE09",
            "label": f"均分{cf_n['mean']:.2f} / 负句{cf_n['neg_pct']:.2f}% / 跳变{cf_n['jump']:.2f}",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段二",
            "evidence_table": "表5-2d_冲突片段情绪波动对比汇总",
            "summary": f"表5-2d单片段个案(n={cf_n['sents']}句)：均值{cf_n['mean']:.4f}、负值句{cf_n['neg_pct']:.2f}%、跳变{cf_n['jump']:.4f}、反转率{cf_n['flip_rate_all']:.2f}%（双侧Fisher正值句p={p_pos}、反转率p={p_flip}，未达p<0.05，仅作描述线索）。",
            "metric_value": f"mean={cf_n['mean']:.4f}, neg={cf_n['neg_pct']:.2f}%, jump={cf_n['jump']:.4f}, flip={cf_n['flip_rate_all']:.2f}% (Fisher p={p_flip})",
            "detail": f"出处：阶段二 表5-2d_冲突片段情绪波动对比汇总（单片段描述性个案观察）。小说《勿以恶小》布拉维坎集市尾声(n={cf_n['sents']}句)均值{cf_n['mean']:.4f}（游戏单分支n={cf_g['sents']}句均值{cf_g['mean']:.4f}）、负值句{cf_n['neg_pct']:.2f}%（正值{cf_n['pos_cnt']}/{cf_n['sents']}={cf_n['pos_pct']:.2f}%）、相邻句跳变{cf_n['jump']:.4f}（游戏{cf_g['jump']:.4f}）、归一化反转率{cf_n['flips']}/{cf_n['adj_pairs']}={cf_n['flip_rate_all']:.2f}%（非零句对{cf_n['flips']}/{cf_n['nz_pairs']}={cf_n['flip_rate_nz']:.2f}%）。双侧Fisher精确检验显示正值句占比（{cf_n['pos_cnt']}/{cf_n['sents']} vs {cf_g['pos_cnt']}/{cf_g['sents']}，p={p_pos}）与归一化反转率（{cf_n['flips']}/{cf_n['adj_pairs']} vs {cf_g['flips']}/{cf_g['adj_pairs']}，p={p_flip}；非零句对p={p_flip_nz}）均未达p<0.05显著性，仅作描述性观察线索。",
        },
        {
            "node_id": "NE10",
            "label": f"反讽+哲理{novel_irony_phil_pct:.2f}%(p={p_ip}) / 常规{st['常规对话/其他']['novel_pct']:.2f}%",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段二",
            "evidence_table": "表5-2b、表5-2c、表5-2e",
            "summary": f"表5-2b(n={n_tot})：反讽+哲理合并{novel_irony_phil_pct:.2f}%（Fisher p={p_ip}显著高于游戏{game_irony_phil_pct:.2f}%），常规对话{st['常规对话/其他']['novel_pct']:.2f}%（p={p_norm}显著更低）；单项反讽(p={p_ir})、单项哲理(p={p_ph})与权贵负面(p={p_nob})均不显著，且表5-2e显示受句长结构混杂。",
            "metric_value": f"irony+phil={novel_irony_phil_pct:.2f}% (p={p_ip}), normal={st['常规对话/其他']['novel_pct']:.2f}% (p={p_norm})",
            "detail": f"出处：阶段二 表5-2b、表5-2c、表5-2e。小说杰洛特（n={n_tot}轮）冷面反讽{n_ir}轮({st['冷面反讽']['novel_pct']:.2f}%)、哲理自辩{n_ph}轮({st['哲理自辩']['novel_pct']:.2f}%)，合并占{novel_irony_phil_pct:.2f}%（双侧Fisher p={p_ip}显著高于游戏{game_irony_phil_pct:.2f}%），常规对话{n_norm}轮({st['常规对话/其他']['novel_pct']:.2f}%，p={p_norm}显著低于游戏{st['常规对话/其他']['game_pct']:.2f}%)；而单项冷面反讽(p={p_ir})、单项哲理自辩(p={p_ph})与表5-2c对权贵负面{nob_n['neg_turns']}/{nob_n['turns']}({nob_n['neg_pct']:.2f}% vs 游戏{nob_g['neg_turns']}/{nob_g['turns']}={nob_g['neg_pct']:.2f}%，p={p_nob})均未达0.05显著性。另据表5-2e控长检验，36-61字同长区间游戏哲理自辩{cl_g['36-61字']['phil_pct']:.2f}%({cl_g['36-61字']['phil_cnt']}/{cl_g['36-61字']['turns']})高于小说{cl_n['36-61字']['phil_pct']:.2f}%({cl_n['36-61字']['phil_cnt']}/{cl_n['36-61字']['turns']})，10-20字内冷面反讽{cl_g['10-20字']['irony_pct']:.2f}%接近小说{cl_n['10-20字']['irony_pct']:.2f}%，表明风格占比差异受发言长度结构混杂。",
        },
    ]

    # ---- 连边：核心因果层 + 实证锚定层 ----
    core_edges = [
        # NC1 (out=6)
        ("NC1", "NF01", "媒介成因约束用词特征", "纸面阅读无字幕宽度与语音时长上限，容许展开复杂长句及长短交错节奏。"),
        ("NC1", "NF02", "媒介成因约束用词特征", "读者可自主停顿与回读，支持人物单轮大段论述而不打断阅读体验。"),
        ("NC1", "NF03", "媒介成因约束用词特征", "慢读节奏容许通过高密度逗号分句与破折号插入语建构细密语意层次。"),
        ("NC1", "NF04", "媒介成因约束用词特征", "纸面慢读不必迁就即时听觉解码，可放缓高频头部词集中并维持较高的全词表分散度。"),
        ("NC1", "NF06", "媒介成因约束用词特征", "充裕的慢读思考窗口，支持文本反复展开“命运、预言、理性、虚无”等抽象思辨母题。"),
        ("NC1", "NF10", "媒介成因约束用词特征", "宽松的阅读篇幅与自控节奏，使杰洛特迂回的冷面反讽与长段哲理自辩得以完整铺陈。"),
        # NC2 (out=4)
        ("NC2", "NF06", "媒介成因约束用词特征", "固定不可逆的线性宿命架构，使“命运、宿命、预言”成为贯穿全篇的核心高频母题。"),
        ("NC2", "NF07", "媒介成因约束用词特征", "读者无法介入改写剧情，角色面对“正确、小恶、没得/只能选择”的伦理两难凸显为共现焦点。"),
        ("NC2", "NF09", "媒介成因约束用词特征", f"线性悲剧冲突无需照顾玩家即时操作反馈，个案片段呈现持续低沉基调（均分{cf_n['mean']:.2f}；单片段描述观察，正值句p={p_pos}与反转率p={p_flip}均未达0.05显著）。"),
        ("NC2", "NF10", "媒介成因约束用词特征", f"主角人设既定且无需让位分支选择，反讽+哲理合并占比显著更高（{novel_irony_phil_pct:.2f}%，p={p_ip}）；须注意风格占比同时受句长结构混杂，对权贵负面（{nob_n['neg_pct']:.2f}%，p={p_nob}）仅作描述参考。"),
        # NC3 (out=3)
        ("NC3", "NF03", "媒介成因约束用词特征", f"书面文学译本保留欧化逗号从句与破折号插入停顿（破折号达游戏{p['dash']['ratio_n_g']:.2f}倍；无原文对照且同时受旁白+对白体裁构成影响）。"),
        ("NC3", "NF04", "媒介成因约束用词特征", "出版级文学翻译遵循书面语体规范，减少口语高频套语反复复用，推高全词STTR并保持较平缓的齐普夫主体词频分布。"),
        ("NC3", "NF08", "媒介成因约束用词特征", "在无原文对照且旁白会自然稀释全篇万字率的前提下，仅“老子系”本土自称为零可直接体现文学译本克制本土口语归化，粗话总密度倍比需与体裁差异一并理解。"),
        # NC4 (out=3)
        ("NC4", "NF01", "媒介成因约束用词特征", "第三人称书面旁白须承担景物、动作与心理复合叙述，显著拉长平均句长并扩大句长标准差。"),
        ("NC4", "NF05", "媒介成因约束用词特征", "缺乏视听画面通道，神态、动作与内心活动全赖文字显性编码，推高“沉默、双眼、抬起、心想”的TF-IDF优势。"),
        ("NC4", "NF09", "媒介成因约束用词特征", f"第三人称叙述在对话间隙穿插压迫环境与心理震荡描写，在冲突个案中呈现较大相邻句情绪跳变幅度（{cf_n['jump']:.4f}；单片段描述观察）。"),
        # Features -> NA1 (in=6)
        ("NF03", "NA1", "用词特征折射受众画像", "密集逗号与破折号营造的句内停顿与文学留白，折射隐含读者偏爱从容咀嚼行文节奏与弦外之音的预设。"),
        ("NF04", "NA1", "用词特征折射受众画像", "更高全词STTR与更平缓的齐普夫主体分布，折射隐含读者具备较高书面审美耐力与低套语复用偏好的预设。"),
        ("NF06", "NA1", "用词特征折射受众画像", f"哲理宿命词密度达游戏{th_phil['ratio_n_g']:.2f}倍，折射隐含读者偏好抽象思辨与宏大命运议题的预设。"),
        ("NF07", "NA1", "用词特征折射受众画像", "核心词紧连“世界、相信、正确、小恶”，折射隐含读者乐于在道德灰区中反复思辨留白的预设。"),
        ("NF09", "NA1", "用词特征折射受众画像", f"冲突个案呈现持续低沉与较低反转率（描述性线索，Fisher p={p_flip}未达显著），折射隐含读者耐受沉郁文学余韵的预设。"),
        ("NF10", "NA1", "用词特征折射受众画像", f"主角反讽+哲理合并占比显著更高（{novel_irony_phil_pct:.2f}%，p={p_ip}；含句长结构混杂），折射隐含读者欣赏含蓄讽喻与哲理思辨的预设。"),
        # Features -> NA2 (in=4)
        ("NF06", "NA2", "用词特征折射受众画像", "高频“命运、预言”强化历史宿命感，折射隐含读者以书外旁观视角凝视人物挣扎的预设。"),
        ("NF07", "NA2", "用词特征折射受众画像", "“小恶、没得选择、怪物/人类”共现，折射隐含读者站在旁观席审视伦理困境的预设。"),
        ("NF09", "NA2", "用词特征折射受众画像", f"冲突个案负值句占{cf_n['neg_pct']:.2f}%与较大相邻句落差（描述性线索，正值句p={p_pos}未达显著），折射隐含旁观者体味悲剧张力的预设。"),
        ("NF10", "NA2", "用词特征折射受众画像", f"主角反讽+哲理合并占比显著更高（p={p_ip}），叠加对权贵负面{nob_n['neg_pct']:.2f}%的描述观察（p={p_nob}未达显著），折射隐含读者旁观道德审视的预设。"),
        # Features -> NA3 (in=5)
        ("NF01", "NA3", "用词特征折射受众画像", f"偏长且起伏大的句式结构（>20字占{m['sl_novel_gt20_pct']:.2f}%），折射隐含读者习惯长句解码与复杂书面语阅读的预设。"),
        ("NF02", "NA3", "用词特征折射受众画像", f"单轮均长{tr_n['mean']:.2f}字且主角超61字长发言占{cl_n['62-200字']['share_pct']:.2f}%，折射隐含读者耐受大段人物长对话的预设。"),
        ("NF03", "NA3", "用词特征折射受众画像", "密集逗号与破折号组织的层叠细节，折射隐含读者习惯在长段落中细品修饰与语意转折的预设。"),
        ("NF04", "NA3", "用词特征折射受众画像", "较高的全词分散度与更低的高频头部词占比，折射隐含读者看重书面语行文变化与文本信息密度的预设。"),
        ("NF05", "NA3", "用词特征折射受众画像", "突出的动作、神态与心理描写词，折射隐含读者依托精细文字细节在脑中还原画面与情绪的预设。"),
        # Features -> NA4 (in=3)
        ("NF02", "NA4", "用词特征折射受众画像", "主角在长轮次发言中充分表达独立主张，折射隐含读者接受强主体性既定主角的预设。"),
        ("NF08", "NA4", "用词特征折射受众画像", "零“老子系”本土粗俗自称与相对克制的书面粗话尺度（兼含旁白稀释效应），折射隐含读者认可沉稳克制白狼格调的预设。"),
        ("NF10", "NA4", "用词特征折射受众画像", f"反讽+哲理合并占主角发言{novel_irony_phil_pct:.2f}%（p={p_ip}；含句长结构混杂），折射隐含读者欣赏锋芒鲜明既定人格的预设。"),
    ]

    rels: List[Dict[str, str]] = []
    idx = 1
    for src, tgt, rtype, rat in core_edges:
        rshort = "约束" if rtype == "媒介成因约束用词特征" else "折射"
        rels.append(
            {
                "rel_id": f"NR{idx:02d}",
                "source": src,
                "target": tgt,
                "rel_type": rtype,
                "rel_short": rshort,
                "layer_scope": "核心因果层",
                "media": media,
                "rationale": rat,
            }
        )
        idx += 1

    # 实证锚定层 (10 条：NF01->NE01 .. NF10->NE10)
    for i in range(1, 11):
        fid = f"NF{i:02d}"
        eid = f"NE{i:02d}"
        fnode = next(n for n in nodes if n["node_id"] == fid)
        enode = next(n for n in nodes if n["node_id"] == eid)
        rels.append(
            {
                "rel_id": f"NR{idx:02d}",
                "source": fid,
                "target": eid,
                "rel_type": "用词特征依据实证依据",
                "rel_short": "依据",
                "layer_scope": "实证锚定层",
                "media": media,
                "rationale": f"以{enode['evidence_table']}实测数据（{enode['label']}）作为“{fnode['label']}”的量化实证锚点。",
            }
        )
        idx += 1

    return nodes, rels


def build_game_graph(m: Dict[str, Any]):
    media = "《巫师3》游戏"

    sl_g = m["sl_game_full"]
    sl_gh = m["sl_game_hanzi"]
    sl_n = m["sl_novel_full"]
    tr_g = m["turn_game"]
    tr_n = m["turn_novel"]
    p = m["punct"]
    ttr_g, ttr_n = m["ttr_game"], m["ttr_novel"]
    z_g, z_n = m["zipf_game"], m["zipf_novel"]
    tf_g = m["tfidf_game"]
    th_act = m["theme_sum"]["催促行动类"]
    th_act_w = m["theme_words"]["催促行动类"]
    th_mer = m["theme_sum"]["佣兵交易类"]
    th_mer_w = m["theme_words"]["佣兵交易类"]
    co_choice = m["cooc"]["选择"]
    co_mon = m["cooc"]["怪物"]
    co_rew = m["cooc"]["报酬"]
    pr_tot = m["profanity"]["【六类汇总】"]
    pr_laozi = m["profanity"]["老子系"]
    pr_bast = m["profanity"]["混蛋/杂碎系"]
    pr_fart = m["profanity"]["屁/狗屁系"]
    ly = m["layers"]
    cf_g, cf_n = m["conflict"]["game"], m["conflict"]["novel"]
    st = m["styles"]
    att_g, att_n = m["attitude"]["game"], m["attitude"]["novel"]
    cl_g, cl_n = m["ctrl_len"]["game"], m["ctrl_len"]["novel"]
    fi = m["fisher"]
    gt61 = m["game_gt61_count"]

    n_tot, g_tot = m["style_totals"]["novel"], m["style_totals"]["game"]
    n_ir, g_ir = st["冷面反讽"]["novel_cnt"], st["冷面反讽"]["game_cnt"]
    n_ph, g_ph = st["哲理自辩"]["novel_cnt"], st["哲理自辩"]["game_cnt"]
    n_ip, g_ip = n_ir + n_ph, g_ir + g_ph
    n_norm, g_norm = st["常规对话/其他"]["novel_cnt"], st["常规对话/其他"]["game_cnt"]
    nob_n, nob_g = att_n["权贵与政治势力"], att_g["权贵与政治势力"]
    laozi_actual = pr_laozi["game_clean"] + 3

    p_pos = fmt_p(fi["conflict_pos"])
    p_flip = fmt_p(fi["conflict_flip_all"])
    p_flip_nz = fmt_p(fi["conflict_flip_nz"])
    p_ip = fmt_p(fi["irony_phil"])
    p_norm = fmt_p(fi["normal"])
    p_norm_short = fmt_p_short(fi["normal"])
    p_ir = fmt_p(fi["irony"])
    p_ph = fmt_p(fi["phil"])
    p_nob = fmt_p(fi["nobles_neg"])

    game_normal_sole_dom_cnt = sum(1 for v in att_g.values() if v["dom_style"] == "常规对话/其他")
    game_normal_any_dom_cnt = sum(1 for v in att_g.values() if "常规对话/其他" in v["dom_style"])
    novel_irony_phil_pct = round(n_ip / n_tot * 100.0, 2)
    game_irony_phil_pct = round(g_ip / g_tot * 100.0, 2)
    books_wan = ly["books"]["chars"] / 10000.0

    nodes: List[Dict[str, str]] = [
        # ---- 媒介成因 (4) ----
        {
            "node_id": "GC1",
            "label": "多通道操作与字幕限宽",
            "node_type": "媒介成因",
            "media": media,
            "stage_source": "跨阶段机制",
            "evidence_table": "关联表3-1a/b、表3-2、表3-3、TTR/Zipf、主题词频、表4-2、表5-2b/c/e",
            "summary": "玩家须同步处理画面、语音与操作输入，底部字幕行宽与单轮停留时长受界面约束。",
            "metric_value": "上位出度枢纽（覆盖7项用词特征）",
            "detail": "多通道并行交互与屏幕字幕宽度约束，在当前归纳框架内覆盖短句化、单轮篇幅压缩、高密度情绪标点、高频词集中、全语料短促行动词、主角常规对话偏多以及主干对白与书信日志解耦7项特征。",
        },
        {
            "node_id": "GC2",
            "label": "任务推进与分支选择",
            "node_type": "媒介成因",
            "media": media,
            "stage_source": "跨阶段机制",
            "evidence_table": "关联表3-4b、主题词频、表3-5、表5-2b/c/d/e",
            "summary": "开放世界RPG以NPC对话树、猎魔委托接单议价、大地图探索与道德分支选择作为核心玩法循环。",
            "metric_value": "次级出度枢纽（覆盖5项用词特征）",
            "detail": f"任务驱动与交互分支机制推高全量对白中的寒暄办事词与交易催促词，将核心词锚定到“两个/要么、附近/巢穴、谈谈/报酬”，在冲突个案中呈现较高正负反转率（描述性线索，Fisher p={p_flip}未达显著），并与主角常规对话占比翻倍相关（但需注意句长结构混杂，不能单一归因于去锋芒）。",
        },
        {
            "node_id": "GC3",
            "label": "配音听感本地化",
            "node_type": "媒介成因",
            "media": media,
            "stage_source": "阶段一机制",
            "evidence_table": "关联表3-3、TTR/Zipf、表3-4b、表4-1a",
            "summary": "对白面向实时听觉演绎与口语代入感，中文配音本地化强调市井接地气与语调起伏（受体裁不对称与无原文对照约束）。",
            "metric_value": "语体成因（覆盖4项用词特征）",
            "detail": f"口语演出与本地化配音大量启用感叹号、问号与省略号标示重音停顿，复用高频口语词与寒暄句式，并高频使用“老子系”本土口语自称（表列净频{pr_laozi['game_clean']}次，另被去噪误删3条真实粗口，实际约{laozi_actual}次，小说{pr_laozi['novel_clean']}次）。须注意两项前置边界：①体裁不对称：游戏主干对白为100%纯人物对白，而小说为旁白+对白混合（旁白会自然稀释全篇粗话与情绪标点万字率）；②缺少波兰语/英语原文对照，因此仅“老子系”可直接体现中文配音本地化的本土口语归化倾向，粗话总密度倍比（{pr_tot['ratio_g_n']}倍）与标点倍比需与纯对白体裁效应一并理解。",
        },
        {
            "node_id": "GC4",
            "label": "对白、日志与书信分工",
            "node_type": "媒介成因",
            "media": media,
            "stage_source": "阶段一机制",
            "evidence_table": "关联表3-1a/b、表4-2",
            "summary": "游戏文本分层专项节点：通过界面分层将即时对话与可暂停查阅的任务日志、书籍文献解耦（粒度窄于GC1/GC2上位成因）。",
            "metric_value": "游戏文本分层专项节点（覆盖2项用词特征）",
            "detail": "本节点属游戏文本分层专项补充节点，粒度窄于GC1、GC2等上位成因，不宜仅凭出度数值做简单排比。其刻画游戏将厚重典籍、信件与长篇任务叙述剥离至菜单图层的架构机制，既使主干对白维持短句节奏，也形成对白口语化、日志书信书面化的内部双轨格局。",
        },
        # ---- 用词特征 (11) ----
        {
            "node_id": "GF01",
            "label": "短句为主、很少长句",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-1a、表3-1b",
            "summary": f"主干对白均句长压缩至约10字，10字以内短句超六成，超过20字占{m['sl_game_gt20_pct']:.2f}%、超过30字的长句占比仅{m['sl_game_gt30_pct']:.2f}%。",
            "metric_value": f"均{sl_g['mean']:.2f}字 / ≤10字{m['sl_game_le10_pct']:.2f}% / >30字{m['sl_game_gt30_pct']:.2f}%",
            "detail": f"表3-1a：游戏主干对白全字符均句长{sl_g['mean']:.2f}字（纯汉字{sl_gh['mean']:.2f}字）、中位数{sl_g['median']:.1f}字、SD={sl_g['std']:.2f}、P95={sl_g['p95']:.1f}字（对比小说均{sl_n['mean']:.2f}字）；表3-1b：≤10字占{m['sl_game_le10_pct']:.2f}%，>20字占{m['sl_game_gt20_pct']:.2f}%，>30字仅占{m['sl_game_gt30_pct']:.2f}%。",
        },
        {
            "node_id": "GF02",
            "label": "单轮发言短、抽样偏短句",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "表3-2、表5-2e",
            "summary": "主干对白单轮均值显著短于小说，主角抽样中10-20字短轮次占近三分之二（150字分流阈值与上游不对称筛样边界已单列注明）。",
            "metric_value": f"单轮均{tr_g['mean']:.2f}字 / 主角10-20字占{cl_g['10-20字']['share_pct']:.2f}%",
            "detail": f"表3-2：游戏主干对白单条轮次（n={tr_g['count']}）均长{tr_g['mean']:.2f}字、中位数{tr_g['median']:.1f}字、P95={tr_g['p95']:.1f}字（对比小说均{tr_n['mean']:.2f}字、P95={tr_n['p95']:.1f}字）；注：表3-2所见最大值{tr_g['max']}字系解包脚本extract_w3strings.py的分流切分阈值，非游戏媒介原生限宽证据。表5-2e：主角抽样（n={g_tot}轮）10-20字占{cl_g['10-20字']['share_pct']:.2f}%、21-35字占{cl_g['21-35字']['share_pct']:.2f}%、36-61字占{cl_g['36-61字']['share_pct']:.2f}%；主干对白全集中>61字仍有{gt61:,}条，{g_tot}轮终样中62-200字恰为{cl_g['62-200字']['turns']}轮，受上游不对称筛样边界（小说12-200字 vs 游戏10-120字）与小样本限制，不能据此推断游戏绝对不存在主角长独白。",
        },
        {
            "node_id": "GF03",
            "label": "叹号、问号与省略号激增",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-3",
            "summary": "感叹号、省略号与问号每万字密度均达小说的2.5倍至3.2倍，承担强口语语气与停顿指示功能。",
            "metric_value": f"叹号{p['excl']['game_chars']:.2f}({p['excl']['ratio_g_n']:.2f}倍) / 省略{p['ellip']['game_chars']:.2f}({p['ellip']['ratio_g_n']:.2f}倍) / 问号{p['quest']['game_chars']:.2f}({p['quest']['ratio_g_n']:.2f}倍)",
            "detail": f"表3-3：游戏感叹号{p['excl']['game_chars']:.2f}/万字符（小说{p['excl']['ratio_g_n']:.3f}倍）、省略号{p['ellip']['game_chars']:.2f}/万字符（{p['ellip']['ratio_g_n']:.3f}倍）、问号{p['quest']['game_chars']:.2f}/万字符（{p['quest']['ratio_g_n']:.3f}倍），破折号降至{p['dash']['game_chars']:.2f}/万字符（小说{p['dash']['ratio_g_n']:.3f}倍）。",
        },
        {
            "node_id": "GF04",
            "label": "高频常用词高度集中",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标",
            "summary": "全词表STTR低于小说，齐普夫主体区间斜率更陡，前100个高频常用词占据总词次近半壁。",
            "metric_value": f"全词STTR={ttr_g['all_sttr']:.4f} / 主体α={z_g['alpha_body']:.4f} / Top100占{z_g['top100_pct']:.2f}%",
            "detail": f"表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标：游戏全词STTR={ttr_g['all_sttr']:.4f}（低于小说{ttr_n['all_sttr']:.4f}），主体区间(r=10–5000)齐普夫斜率α={z_g['alpha_body']:.4f}（R²={z_g['r2_body']:.4f}，陡于小说{z_n['alpha_body']:.4f}），Top100词占{z_g['top100_pct']:.2f}%（高出小说{round(z_g['top100_pct'] - z_n['top100_pct'], 2):.2f}个百分点）；同时注明：游戏双字及以上实词STTR={ttr_g['content_sttr']:.4f}高于小说{ttr_n['content_sttr']:.4f}、全词表斜率α={z_g['alpha_all']:.4f}低于小说{z_n['alpha_all']:.4f}、一次词占比{z_g['hapax_pct']:.2f}%高于小说{z_n['hapax_pct']:.2f}%。",
        },
        {
            "node_id": "GF05",
            "label": "寒暄与办事交互词突出",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-4b",
            "summary": "去人名TF-IDF优势榜前列被“你好、再见、谢谢、看看、帮忙、办法”等对话树开闭与办事词占据。",
            "metric_value": f"你好({tf_g['你好']:.4f}) / 再见({tf_g['再见']:.4f}) / 谢谢({tf_g['谢谢']:.4f}) / 帮忙({tf_g['帮忙']:.4f})",
            "detail": f"表3-4b（去人名TF-IDF Top20）：游戏榜首集中为寒暄与交互办事词，含“你好”(优势{tf_g['你好']:.4f})、“再见”({tf_g['再见']:.4f})、“谢谢”({tf_g['谢谢']:.4f})、“看看”({tf_g['看看']:.4f})、“怪物”({tf_g['怪物']:.4f})、“事情”({tf_g['事情']:.4f})、“看来”({tf_g['看来']:.4f})、“帮忙”({tf_g['帮忙']:.4f})、“办法”({tf_g['办法']:.4f})。",
        },
        {
            "node_id": "GF06",
            "label": "催促行动与佣兵交易词多",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表_先验指定主题词频",
            "summary": f"游戏全量主干对白（含大量NPC台词）中催促行动类与佣兵交易类词群密度均为小说的{th_act['ratio_g_n']:.2f}倍；阶段二主角个体抽样中同类风格占比反而低于小说。",
            "metric_value": f"催促{th_act['game_100k']:.2f}({th_act['ratio_g_n']:.2f}倍) / 交易{th_mer['game_100k']:.2f}({th_mer['ratio_g_n']:.2f}倍)",
            "detail": f"表_先验指定主题词频：游戏全量主干对白中催促行动类{th_act['game_cnt']}次、{th_act['game_100k']:.2f}/十万字（小说{th_act['novel_100k']:.2f}，{th_act['ratio_g_n']:.2f}倍，其中“快点”{th_act_w['快点']['ratio_g_n']:.2f}倍、“怎么回事”{th_act_w['怎么回事']['ratio_g_n']:.2f}倍）；佣兵交易类{th_mer['game_cnt']}次、{th_mer['game_100k']:.2f}/十万字（小说{th_mer['novel_100k']:.2f}，{th_mer['ratio_g_n']:.2f}倍，其中“报酬”{th_mer_w['报酬']['ratio_g_n']:.2f}倍、“委托”{th_mer_w['委托']['ratio_g_n']:.2f}倍）。跨阶段差异说明：上述统计范围为包含大量NPC台词的游戏全量主干对白；而在阶段二杰洛特本人发言抽样（表5-2b）中，游戏“行动指令”（{st['行动指令']['game_pct']:.2f}% vs 小说{st['行动指令']['novel_pct']:.2f}%）和“讨价还价”（{st['讨价还价']['game_pct']:.2f}% vs 小说{st['讨价还价']['novel_pct']:.2f}%）占比反而低于小说，反映全语料任务推进氛围与主角个体发言被常规对话稀释之间的跨阶段差异。",
        },
        {
            "node_id": "GF07",
            "label": "核心词多连地点、议价与二选一",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-5",
            "summary": "“选择、怪物、报酬”窗口共现紧贴“两个/要么、附近/出没/巢穴、谈谈/委托/领取”等可操作任务语义。",
            "metric_value": f"选择→两个({co_choice['game_top'][0][1]})/要么({co_choice['game_top'][1][1]}) / 报酬→谈谈({co_rew['game_top'][0][1]}) / 怪物→附近/出没/巢穴",
            "detail": f"表3-5_四大核心词窗口共现Top10：游戏“选择”({co_choice['game_freq']}次)Top共现为两个({co_choice['game_top'][0][1]})、要么({co_choice['game_top'][1][1]})；“怪物”({co_mon['game_freq']}次)共现解决({co_mon['game_top'][1][1]})、附近({co_mon['game_top'][5][1]})、出没({co_mon['game_top'][6][1]})、巢穴({co_mon['game_top'][7][1]})；“报酬”({co_rew['game_freq']}次)共现谈谈({co_rew['game_top'][0][1]})、丰厚({co_rew['game_top'][1][1]})、委托({co_rew['game_top'][2][1]})、领取({co_rew['game_top'][4][1]})。",
        },
        {
            "node_id": "GF08",
            "label": "粗话翻倍、常用本土口语",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表4-1a",
            "summary": f"去噪后六类粗话每万字率为小说{pr_tot['ratio_g_n']}倍且“老子系”高频涌现（总密度倍比含纯对白体裁效应且无原文对照，仅“老子系”直接体现中文配音本土归化）。",
            "metric_value": f"粗话{pr_tot['game_10k']:.2f}/万字({pr_tot['ratio_g_n']}倍) / 老子系{pr_laozi['game_clean']}次",
            "detail": f"表4-1a_六类粗话去噪对比：游戏去噪后六类粗话{pr_tot['game_clean']}次、{pr_tot['game_10k']:.3f}/万字（为小说{pr_tot['novel_10k']:.3f}/万字的{pr_tot['ratio_g_n']}倍）；“老子系”表列净频{pr_laozi['game_clean']}次（{pr_laozi['game_10k']:.3f}/万字，小说{pr_laozi['novel_clean']}次；另被去噪误删3条真实粗口，实际约{laozi_actual}次），“混蛋/杂碎系”{pr_bast['game_10k']:.3f}/万字（{pr_bast['ratio_g_n']}倍），“屁/狗屁系”{pr_fart['game_10k']:.3f}/万字（{pr_fart['ratio_g_n']}倍）。方法论边界：①体裁不对称：游戏主干对白为100%纯人物对白，小说为旁白+对白混合（旁白少用粗话会自然稀释全篇万字率）；②缺少波兰语/英语原文对照，因此仅“老子系”可直接体现中文配音本地化的本土口语归化倾向，粗话总密度{pr_tot['ratio_g_n']}倍需与纯对白体裁效应一并理解。",
        },
        {
            "node_id": "GF09",
            "label": "冲突段正负切换更频",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段二",
            "evidence_table": "表5-2d",
            "summary": f"单片段道德两难个案（游戏单分支{cf_g['sents']}句 vs 小说{cf_n['sents']}句）中情绪均值略高、正值句与正负反转率数值偏高（Fisher检验均未达p<0.05，仅作描述线索）。",
            "metric_value": f"均分{cf_g['mean']:.4f} / 正句{cf_g['pos_pct']:.2f}% / 反转率{cf_g['flip_rate_all']:.2f}%",
            "detail": f"表5-2d（单片段描述性个案观察，游戏威伦《呢喃山丘与林中夫人》单分支对峙n={cf_g['sents']}句，对比小说n={cf_n['sents']}句）：游戏冲突段情绪均值{cf_g['mean']:.4f}（小说{cf_n['mean']:.4f}），正值句占{cf_g['pos_cnt']}/{cf_g['sents']}={cf_g['pos_pct']:.2f}%（小说{cf_n['pos_cnt']}/{cf_n['sents']}={cf_n['pos_pct']:.2f}%），正负极性反转{cf_g['flips']}次、归一化反转率{cf_g['flips']}/{cf_g['adj_pairs']}={cf_g['flip_rate_all']:.2f}%（非零句对{cf_g['flips']}/{cf_g['nz_pairs']}={cf_g['flip_rate_nz']:.2f}%，小说为{cf_n['flips']}/{cf_n['adj_pairs']}={cf_n['flip_rate_all']:.2f}%与{cf_n['flips']}/{cf_n['nz_pairs']}={cf_n['flip_rate_nz']:.2f}%）。统计边界：双侧Fisher精确检验显示正值句占比（{cf_n['pos_cnt']}/{cf_n['sents']} vs {cf_g['pos_cnt']}/{cf_g['sents']}，p={p_pos}）与归一化反转率（{cf_n['flips']}/{cf_n['adj_pairs']} vs {cf_g['flips']}/{cf_g['adj_pairs']}，p={p_flip}；非零句对p={p_flip_nz}）均未达p<0.05统计显著性，仅作单片段描述性观察线索。",
        },
        {
            "node_id": "GF10",
            "label": "主角多常规对话、语气偏平和",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段二",
            "evidence_table": "表5-2b、表5-2c、表5-2e",
            "summary": f"杰洛特常规对话占比显著翻倍（{st['常规对话/其他']['game_pct']:.2f}% vs {st['常规对话/其他']['novel_pct']:.2f}%，Fisher p={p_norm}）、反讽+哲理合并占比显著降低（p={p_ip}），但单项与权贵负面均未达0.05显著性且受发言长度结构混杂。",
            "metric_value": f"常规对话{st['常规对话/其他']['game_pct']:.2f}%({p_norm_short}) / 反讽+哲理{game_irony_phil_pct:.2f}%(p={p_ip})",
            "detail": f"表5-2b（n={g_tot}轮 vs 小说n={n_tot}轮）：统计显著差异为游戏常规对话/其他占比翻倍（{g_norm}/{g_tot}={st['常规对话/其他']['game_pct']:.2f}% vs {n_norm}/{n_tot}={st['常规对话/其他']['novel_pct']:.2f}%，双侧Fisher p={p_norm}）及冷面反讽+哲理自辩合并占比更低（{g_ip}/{g_tot}={game_irony_phil_pct:.2f}% vs {n_ip}/{n_tot}={novel_irony_phil_pct:.2f}%，p={p_ip}）；而单项冷面反讽（{g_ir}/{g_tot}={st['冷面反讽']['game_pct']:.2f}% vs {n_ir}/{n_tot}={st['冷面反讽']['novel_pct']:.2f}%，p={p_ir}）、单项哲理自辩（{g_ph}/{g_tot}={st['哲理自辩']['game_pct']:.2f}% vs {n_ph}/{n_tot}={st['哲理自辩']['novel_pct']:.2f}%，p={p_ph}）以及表5-2c对权贵负面（{nob_g['neg_turns']}/{nob_g['turns']}={nob_g['neg_pct']:.2f}% vs {nob_n['neg_turns']}/{nob_n['turns']}={nob_n['neg_pct']:.2f}%，p={p_nob}）均未达0.05显著性；表5-2c中6类对象有{game_normal_sole_dom_cnt}类唯一主导、全部{game_normal_any_dom_cnt}类均以常规对话/其他为唯一或并列主导。控长混杂边界（表5-2e）：在36-61字同长区间游戏哲理自辩占{cl_g['36-61字']['phil_pct']:.2f}%（{cl_g['36-61字']['phil_cnt']}/{cl_g['36-61字']['turns']}，高于小说{cl_n['36-61字']['phil_cnt']}/{cl_n['36-61字']['turns']}={cl_n['36-61字']['phil_pct']:.2f}%），10-20字内冷面反讽{cl_g['10-20字']['irony_pct']:.2f}%亦接近小说{cl_n['10-20字']['irony_pct']:.2f}%，说明风格占比变化受发言长度结构混杂影响，不能单一归因于“为玩家选择去锋芒”。",
        },
        {
            "node_id": "GF11",
            "label": "对白简短、日志书信偏书面",
            "node_type": "用词特征",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表4-2",
            "summary": f"游戏内部呈现显著双轨分化：主干对白高度短句口语化，而长篇任务日志与{books_wan:.2f}万字书籍信件则回归长句低叹号的书面语体。",
            "metric_value": f"对白{ly['dialogue']['mean_asl']:.2f}字 vs 长日志{ly['journal_long']['mean_asl']:.2f}字 / 书信{ly['books']['mean_asl']:.2f}字(STTR {ly['books']['sttr']:.4f})",
            "detail": f"表4-2_游戏三层文本分工：主干对白均句长{ly['dialogue']['mean_asl']:.2f}字、叹号{ly['dialogue']['excl_10k']:.2f}/万字、STTR={ly['dialogue']['sttr']:.4f}；任务日志全集未拆分时STTR={ly['journal_all']['sttr']:.4f}（略低于对白），拆分为短目标指令（STTR={ly['journal_short']['sttr']:.4f}）与长篇任务叙述（均句长{ly['journal_long']['mean_asl']:.2f}字、叹号仅{ly['journal_long']['excl_10k']:.2f}/万字、STTR={ly['journal_long']['sttr']:.4f}）；书籍信件共{books_wan:.2f}万字、均句长{ly['books']['mean_asl']:.2f}字、叹号{ly['books']['excl_10k']:.2f}/万字、STTR高达{ly['books']['sttr']:.4f}，构成{ly['journal_short']['sttr']:.4f} < {ly['dialogue']['sttr']:.4f} < {ly['journal_long']['sttr']:.4f} < {ly['books']['sttr']:.4f}四级STTR阶梯。",
        },
        # ---- 受众画像 (4, 文本反推的隐含受众预设 implied audience) ----
        {
            "node_id": "GA1",
            "label": "即时行动与低阅读负荷偏好",
            "node_type": "受众画像",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "由表3-1a/b、表3-2、TTR/Zipf、表3-4b、主题词频、表4-2、表5-2b/c/e联合折射",
            "summary": "由文本特征反推的隐含玩家预设：偏好一眼即懂、节奏明快的短句交互与清晰行动指引，避免主线操作被冗长文本拖慢（非实测玩家心理）。",
            "metric_value": "上位入度枢纽（汇聚7项跨阶段文本线索）",
            "detail": "本节点属文本反推的隐含受众预设（implied audience，无玩家实测调研）。在当前归纳框架内，短句、短轮次、高常用词集中度、办事交互词、全语料催促行动词、主角常规对话偏多与对白轻量化分工7项文本线索汇聚于该上位维度。",
        },
        {
            "node_id": "GA2",
            "label": "亲手做选择并代入主角",
            "node_type": "受众画像",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "由主题词频、表3-5、表5-2b/c/d/e联合折射",
            "summary": "由文本特征反推的隐含玩家预设：期待作为参与主体接单议价、在分支节点做出二选一决策，并在更常规平和的主角基线中代入选择（非实测玩家心理）。",
            "metric_value": "次级入度枢纽（汇聚4项跨阶段文本线索）",
            "detail": f"属文本反推的隐含受众预设（implied audience）。全语料佣兵交易词、“两个/要么”分支共现、冲突个案反转线索（描述观察，p={p_flip}）与主角常规对话显著增多（p={p_norm}，含句长混杂）共同指向参与决策的隐含玩家定位。",
        },
        {
            "node_id": "GA3",
            "label": "看重临场听感与口语代入感",
            "node_type": "受众画像",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "由表3-3、表3-4b、表4-1a、表5-2d联合折射",
            "summary": "由文本特征反推的隐含玩家预设：看重配音语气的鲜活张力、日常寒暄的生活感与本土市井口语听觉代入（非实测玩家心理）。",
            "metric_value": "次级入度枢纽（汇聚4项跨阶段文本线索）",
            "detail": f"属文本反推的隐含受众预设（implied audience）。高密度叹号/问号/省略号（含纯对白体裁效应）、日常寒暄词、“老子系”本土口语归化与冲突个案情绪拉锯线索（p={p_flip}）共同指向临场听感与口语代入预设。",
        },
        {
            "node_id": "GA4",
            "label": "按需点开日志书信细读",
            "node_type": "受众画像",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "由表4-2专项折射",
            "summary": "游戏文本分层专项细分节点：刻画隐含玩家中愿在间隙点开日志与典籍细读高密度书面设定的菜单阅读需求（粒度窄于GA1等上位维度）。",
            "metric_value": "游戏文本分层专项节点（汇聚1项文本线索）",
            "detail": f"本节点属游戏文本分层专项细分节点（隐含受众预设），粒度窄于GA1等上位维度，不宜与GA1(7)做简单数量强弱排比。由阶段一表4-2专项折射：{books_wan:.2f}万字书籍信件与将任务日志拆分为短指令/长篇叙述后所得的四级STTR阶梯（{ly['journal_short']['sttr']:.4f} < {ly['dialogue']['sttr']:.4f} < {ly['journal_long']['sttr']:.4f} < {ly['books']['sttr']:.4f}；未拆分全集为{ly['journal_all']['sttr']:.4f}），体现主线交互与菜单细读两类场景的分层预设。",
        },
        # ---- 实证依据 (11, 一一对应 GF01~GF11) ----
        {
            "node_id": "GE01",
            "label": f"均句长{sl_g['mean']:.2f}字 / ≤10字占{m['sl_game_le10_pct']:.2f}%",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-1a_句长基本指标、表3-1b_句长区间分布",
            "summary": f"表3-1a：游戏全字符均句长{sl_g['mean']:.2f}字(纯汉字{sl_gh['mean']:.2f}字)、中位数{sl_g['median']:.1f}字、SD={sl_g['std']:.2f}、P95={sl_g['p95']:.1f}字；表3-1b：≤10字占{m['sl_game_le10_pct']:.2f}%，>20字占{m['sl_game_gt20_pct']:.2f}%，>30字仅占{m['sl_game_gt30_pct']:.2f}%。",
            "metric_value": f"mean={sl_g['mean']:.2f}, le10={m['sl_game_le10_pct']:.2f}%, gt20={m['sl_game_gt20_pct']:.2f}%, gt30={m['sl_game_gt30_pct']:.2f}%",
            "detail": f"出处：阶段一 表3-1a、表3-1b。游戏{sl_g['count']:,}句全字符均句长{sl_g['mean']:.2f}字（小说{sl_n['mean']:.2f}字）、SD={sl_g['std']:.2f}（小说{sl_n['std']:.2f}）；1-10字短句占{m['sl_game_le10_pct']:.2f}%（小说{m['sl_novel_le10_pct']:.2f}%），>20字占{m['sl_game_gt20_pct']:.2f}%（小说{m['sl_novel_gt20_pct']:.2f}%），>30字长句仅{m['sl_game_gt30_pct']:.2f}%（小说{m['sl_novel_gt30_pct']:.2f}%）。",
        },
        {
            "node_id": "GE02",
            "label": f"单轮均{tr_g['mean']:.2f}字 / 主角10-20字占{cl_g['10-20字']['share_pct']:.2f}%",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一+阶段二",
            "evidence_table": "表3-2_单轮对话长度、表5-2e_杰洛特说话风格控长对比",
            "summary": f"表3-2：游戏单轮对白(n={tr_g['count']})均长{tr_g['mean']:.2f}字、中位数{tr_g['median']:.1f}字、P95={tr_g['p95']:.1f}字（{tr_g['max']}字最大值为extract_w3strings.py分流切分阈值）；表5-2e：主角终样10-20字占{cl_g['10-20字']['share_pct']:.2f}%、21-35字占{cl_g['21-35字']['share_pct']:.2f}%（上游筛样小说12-200字 vs 游戏10-120字）。",
            "metric_value": f"turn_mean={tr_g['mean']:.2f}, p95={tr_g['p95']:.1f}, geralt_10_20={cl_g['10-20字']['share_pct']:.2f}%",
            "detail": f"出处：阶段一 表3-2、阶段二 表5-2e。游戏单条对话均长{tr_g['mean']:.2f}字（小说{tr_n['mean']:.2f}字），P95为{tr_g['p95']:.1f}字（小说{tr_n['p95']:.1f}字）；注：表3-2所见{tr_g['max']}字为解包脚本extract_w3strings.py的分流切分阈值，非游戏媒介限宽证据。主角抽样（n={g_tot}）10-20字占{cl_g['10-20字']['share_pct']:.2f}%、21-35字占{cl_g['21-35字']['share_pct']:.2f}%、36-61字占{cl_g['36-61字']['share_pct']:.2f}%；主干对白全集中>61字仍有{gt61:,}条，{g_tot}轮终样中62-200字恰为{cl_g['62-200字']['turns']}轮受上游不对称筛样边界（小说12-200字 vs 游戏10-120字）与小样本限制。",
        },
        {
            "node_id": "GE03",
            "label": f"叹号{p['excl']['ratio_g_n']:.2f}倍 / 省略{p['ellip']['ratio_g_n']:.2f}倍 / 问号{p['quest']['ratio_g_n']:.2f}倍",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-3_标点每万字率",
            "summary": f"表3-3：游戏感叹号{p['excl']['game_chars']:.2f}/万字符({p['excl']['ratio_g_n']:.3f}倍)、问号{p['quest']['game_chars']:.2f}({p['quest']['ratio_g_n']:.3f}倍)、省略号{p['ellip']['game_chars']:.2f}({p['ellip']['ratio_g_n']:.3f}倍)；破折号仅{p['dash']['game_chars']:.2f}({p['dash']['ratio_g_n']:.3f}倍)。",
            "metric_value": f"excl={p['excl']['ratio_g_n']:.3f}x, ellip={p['ellip']['ratio_g_n']:.3f}x, quest={p['quest']['ratio_g_n']:.3f}x",
            "detail": f"出处：阶段一 表3-3_标点每万字率。游戏感叹号{p['excl']['game_chars']:.2f}/万全字符（小说{p['excl']['novel_chars']:.2f}，{p['excl']['ratio_g_n']:.3f}倍）、问号{p['quest']['game_chars']:.2f}（小说{p['quest']['novel_chars']:.2f}，{p['quest']['ratio_g_n']:.3f}倍）、省略号{p['ellip']['game_chars']:.2f}（小说{p['ellip']['novel_chars']:.2f}，{p['ellip']['ratio_g_n']:.3f}倍）；破折号仅{p['dash']['game_chars']:.2f}。",
        },
        {
            "node_id": "GE04",
            "label": f"全词STTR {ttr_g['all_sttr']:.4f} / Top100占{z_g['top100_pct']:.2f}%",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标",
            "summary": f"表_词汇多样性TTR与STTR：全词STTR={ttr_g['all_sttr']:.4f}（双字以上实词STTR={ttr_g['content_sttr']:.4f}高于小说{ttr_n['content_sttr']:.4f}）；表_齐普夫定律拟合指标：主体α(10–5000)={z_g['alpha_body']:.4f}(R²={z_g['r2_body']:.4f})，Top100词占{z_g['top100_pct']:.2f}%、Top10占{z_g['top10_pct']:.2f}%。",
            "metric_value": f"all_STTR={ttr_g['all_sttr']:.4f}, content_STTR={ttr_g['content_sttr']:.4f}, alpha_body={z_g['alpha_body']:.4f}, top100={z_g['top100_pct']:.2f}%",
            "detail": f"出处：阶段一 表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标。游戏全词STTR={ttr_g['all_sttr']:.4f}（低于小说{ttr_n['all_sttr']:.4f}），主体区间(r=10–5000)齐普夫斜率α={z_g['alpha_body']:.4f}（陡于小说{z_n['alpha_body']:.4f}），Top100占比{z_g['top100_pct']:.2f}%（高出小说{round(z_g['top100_pct'] - z_n['top100_pct'], 2):.2f}个百分点）；另注明三项反向指标：双字及以上实词STTR游戏{ttr_g['content_sttr']:.4f}高于小说{ttr_n['content_sttr']:.4f}、全词表齐普夫斜率游戏{z_g['alpha_all']:.4f}低于小说{z_n['alpha_all']:.4f}、一次词占比{z_g['hapax_pct']:.2f}%高于小说{z_n['hapax_pct']:.2f}%。",
        },
        {
            "node_id": "GE05",
            "label": "TF-IDF: 你好/再见/谢谢/帮忙",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-4b_TFIDF_Top20_去人名",
            "summary": f"表3-4b去人名TF-IDF优势词：你好({tf_g['你好']:.4f})、再见({tf_g['再见']:.4f})、谢谢({tf_g['谢谢']:.4f})、看看({tf_g['看看']:.4f})、怪物({tf_g['怪物']:.4f})、事情({tf_g['事情']:.4f})、帮忙({tf_g['帮忙']:.4f})、办法({tf_g['办法']:.4f})。",
            "metric_value": f"你好={tf_g['你好']:.4f}, 再见={tf_g['再见']:.4f}, 谢谢={tf_g['谢谢']:.4f}, 帮忙={tf_g['帮忙']:.4f}",
            "detail": f"出处：阶段一 表3-4b_TFIDF_Top20_去人名。游戏前20优势词中寒暄与办事交互词霸榜：你好(rank1, 优势{tf_g['你好']:.4f})、再见(rank2, {tf_g['再见']:.4f})、谢谢(rank4, {tf_g['谢谢']:.4f})、看看(rank5, {tf_g['看看']:.4f})、怪物(rank7, {tf_g['怪物']:.4f})、事情(rank9, {tf_g['事情']:.4f})、看来(rank11, {tf_g['看来']:.4f})、帮忙(rank15, {tf_g['帮忙']:.4f})、办法(rank17, {tf_g['办法']:.4f})。",
        },
        {
            "node_id": "GE06",
            "label": f"催促{th_act['game_100k']:.2f} / 交易{th_mer['game_100k']:.2f}(均{th_act['ratio_g_n']:.2f}倍)",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表_先验指定主题词频",
            "summary": f"表_先验指定主题词频（游戏全量主干对白含NPC）：催促行动类{th_act['game_100k']:.2f}/十万字({th_act['ratio_g_n']:.2f}倍)、佣兵交易类{th_mer['game_100k']:.2f}/十万字({th_mer['ratio_g_n']:.2f}倍)；另在阶段二主角抽样(表5-2b)中游戏行动指令与讨价还价占比低于小说。",
            "metric_value": f"act={th_act['game_100k']:.2f}({th_act['ratio_g_n']:.2f}x), mer={th_mer['game_100k']:.2f}({th_mer['ratio_g_n']:.2f}x)",
            "detail": f"出处：阶段一 表_先验指定主题词频。游戏全量主干对白（含大量NPC台词）中催促行动类共{th_act['game_cnt']}次、{th_act['game_100k']:.2f}/十万字（小说{th_act['novel_100k']:.2f}，{th_act['ratio_g_n']:.2f}倍，快点达{th_act_w['快点']['ratio_g_n']:.2f}倍）；佣兵交易类共{th_mer['game_cnt']}次、{th_mer['game_100k']:.2f}/十万字（小说{th_mer['novel_100k']:.2f}，{th_mer['ratio_g_n']:.2f}倍，报酬{th_mer_w['报酬']['ratio_g_n']:.2f}倍、委托{th_mer_w['委托']['ratio_g_n']:.2f}倍）。跨阶段差异：在阶段二杰洛特本人发言抽样（表5-2b）中，游戏“行动指令”（{st['行动指令']['game_pct']:.2f}% vs 小说{st['行动指令']['novel_pct']:.2f}%）和“讨价还价”（{st['讨价还价']['game_pct']:.2f}% vs 小说{st['讨价还价']['novel_pct']:.2f}%）占比反而低于小说，反映全语料任务推进氛围与主角个体发言被常规对话稀释之间的差异。",
        },
        {
            "node_id": "GE07",
            "label": "选择→两个/要么 / 报酬→谈谈/委托",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表3-5_四大核心词窗口共现Top10",
            "summary": f"表3-5：选择({co_choice['game_freq']}次)共现两个({co_choice['game_top'][0][1]})/要么({co_choice['game_top'][1][1]})；怪物({co_mon['game_freq']}次)共现附近({co_mon['game_top'][5][1]})/出没({co_mon['game_top'][6][1]})/巢穴({co_mon['game_top'][7][1]})；报酬({co_rew['game_freq']}次)共现谈谈({co_rew['game_top'][0][1]})/委托({co_rew['game_top'][2][1]})。",
            "metric_value": f"选择→两个({co_choice['game_top'][0][1]})/要么({co_choice['game_top'][1][1]}), 报酬→谈谈({co_rew['game_top'][0][1]})",
            "detail": f"出处：阶段一 表3-5_四大核心词窗口共现Top10。游戏“选择”({co_choice['game_freq']}次)共现两个({co_choice['game_top'][0][1]})、要么({co_choice['game_top'][1][1]})；“怪物”({co_mon['game_freq']}次)共现猎魔人({co_mon['game_top'][0][1]})、解决({co_mon['game_top'][1][1]})、杀手({co_mon['game_top'][2][1]})、附近({co_mon['game_top'][5][1]})、出没({co_mon['game_top'][6][1]})、巢穴({co_mon['game_top'][7][1]})；“报酬”({co_rew['game_freq']}次)共现谈谈({co_rew['game_top'][0][1]})、丰厚({co_rew['game_top'][1][1]})、委托({co_rew['game_top'][2][1]})、领取({co_rew['game_top'][4][1]})。",
        },
        {
            "node_id": "GE08",
            "label": f"粗话{pr_tot['game_10k']:.2f}/万字({pr_tot['ratio_g_n']}倍) / 老子{pr_laozi['game_clean']}次",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表4-1a_六类粗话去噪对比",
            "summary": f"表4-1a：游戏去噪后六类粗话{pr_tot['game_clean']}次({pr_tot['game_10k']:.3f}/万字，为小说{pr_tot['ratio_g_n']}倍)；“老子系”表列净频{pr_laozi['game_clean']}次(另被去噪误删3条真实粗口，实际约{laozi_actual}次)（需结合纯对白体裁效应与无原文对照边界理解）。",
            "metric_value": f"prof={pr_tot['game_10k']:.3f}/10k ({pr_tot['ratio_g_n']}x), laozi={pr_laozi['game_clean']}",
            "detail": f"出处：阶段一 表4-1a_六类粗话去噪对比。游戏去噪后粗话{pr_tot['game_clean']}次、{pr_tot['game_10k']:.3f}/万字（小说{pr_tot['novel_10k']:.3f}/万字，倍比{pr_tot['ratio_g_n']}）；本土口语“老子系”表列净频{pr_laozi['game_clean']}次（小说{pr_laozi['novel_clean']}次；另被去噪误删3条真实粗口，实际约{laozi_actual}次），“混蛋/杂碎系”{pr_bast['game_10k']:.3f}/万字（{pr_bast['ratio_g_n']}倍），“屁/狗屁系”{pr_fart['game_10k']:.3f}/万字（{pr_fart['ratio_g_n']}倍）。边界说明：游戏主干对白为100%纯人物对白（无旁白稀释）且无波兰语/英语原文对照，因此仅“老子系”可直接体现中文配音本地化的本土口语归化倾向，总密度{pr_tot['ratio_g_n']}倍需与体裁效应一并理解。",
        },
        {
            "node_id": "GE09",
            "label": f"均分{cf_g['mean']:.2f} / 正负反转率{cf_g['flip_rate_all']:.2f}%",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段二",
            "evidence_table": "表5-2d_冲突片段情绪波动对比汇总",
            "summary": f"表5-2d单片段个案(n={cf_g['sents']}句)：均值{cf_g['mean']:.4f}、正值句{cf_g['pos_pct']:.2f}%、反转率{cf_g['flip_rate_all']:.2f}%(非零{cf_g['flip_rate_nz']:.2f}%)（双侧Fisher正值句p={p_pos}、反转率p={p_flip}，未达p<0.05，仅作描述线索）。",
            "metric_value": f"mean={cf_g['mean']:.4f}, pos={cf_g['pos_pct']:.2f}%, flip={cf_g['flip_rate_all']:.2f}% (Fisher p={p_flip})",
            "detail": f"出处：阶段二 表5-2d_冲突片段情绪波动对比汇总（单片段描述性个案观察）。游戏威伦《呢喃山丘与林中夫人》单分支对峙(n={cf_g['sents']}句)情绪均值{cf_g['mean']:.4f}（小说n={cf_n['sents']}句均值{cf_n['mean']:.4f}）、正值句{cf_g['pos_cnt']}/{cf_g['sents']}={cf_g['pos_pct']:.2f}%（小说{cf_n['pos_cnt']}/{cf_n['sents']}={cf_n['pos_pct']:.2f}%）、正负极性反转{cf_g['flips']}次、归一化反转率{cf_g['flips']}/{cf_g['adj_pairs']}={cf_g['flip_rate_all']:.2f}%（非零句对{cf_g['flips']}/{cf_g['nz_pairs']}={cf_g['flip_rate_nz']:.2f}%，小说{cf_n['flips']}/{cf_n['adj_pairs']}={cf_n['flip_rate_all']:.2f}%与{cf_n['flips']}/{cf_n['nz_pairs']}={cf_n['flip_rate_nz']:.2f}%）。双侧Fisher精确检验显示正值句占比（p={p_pos}）与归一化反转率（p={p_flip}；非零句对p={p_flip_nz}）均未达p<0.05显著性，仅作单片段描述性观察线索。",
        },
        {
            "node_id": "GE10",
            "label": f"常规对话{st['常规对话/其他']['game_pct']:.2f}%({p_norm_short}) / 反讽+哲理{game_irony_phil_pct:.2f}%",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段二",
            "evidence_table": "表5-2b、表5-2c、表5-2e",
            "summary": f"表5-2b(n={g_tot})：常规对话{st['常规对话/其他']['game_pct']:.2f}%（Fisher p={p_norm}显著翻倍）、反讽+哲理合并{game_irony_phil_pct:.2f}%（p={p_ip}显著更低）；单项反讽(p={p_ir})、单项哲理(p={p_ph})与权贵负面(p={p_nob})均不显著，且表5-2e显示受句长结构混杂。",
            "metric_value": f"normal={st['常规对话/其他']['game_pct']:.2f}% (p={p_norm}), irony+phil={game_irony_phil_pct:.2f}% (p={p_ip})",
            "detail": f"出处：阶段二 表5-2b、表5-2c、表5-2e。游戏杰洛特（n={g_tot}轮）常规对话/其他{g_norm}轮({st['常规对话/其他']['game_pct']:.2f}%，较小说{st['常规对话/其他']['novel_pct']:.2f}%显著翻倍，双侧Fisher p={p_norm})，反讽+哲理合并{g_ip}轮({game_irony_phil_pct:.2f}%，p={p_ip}显著低于小说{novel_irony_phil_pct:.2f}%)；单项冷面反讽(p={p_ir})、单项哲理自辩(p={p_ph})及表5-2c对权贵负面{nob_g['neg_turns']}/{nob_g['turns']}({nob_g['neg_pct']:.2f}% vs 小说{nob_n['neg_turns']}/{nob_n['turns']}={nob_n['neg_pct']:.2f}%，p={p_nob})均未达0.05显著性；表5-2c中{game_normal_sole_dom_cnt}类唯一主导、全部{game_normal_any_dom_cnt}类均以常规对话/其他为唯一或并列主导。另据表5-2e控长检验，36-61字同长区间游戏哲理自辩占{cl_g['36-61字']['phil_pct']:.2f}%({cl_g['36-61字']['phil_cnt']}/{cl_g['36-61字']['turns']}，高于小说{cl_n['36-61字']['phil_cnt']}/{cl_n['36-61字']['turns']}={cl_n['36-61字']['phil_pct']:.2f}%)，10-20字内冷面反讽{cl_g['10-20字']['irony_pct']:.2f}%接近小说{cl_n['10-20字']['irony_pct']:.2f}%，表明风格占比变化受发言长度结构混杂，不能单一归因于“为玩家选择去锋芒”。",
        },
        {
            "node_id": "GE11",
            "label": f"对白{ly['dialogue']['mean_asl']:.1f}字 vs 日志{ly['journal_long']['mean_asl']:.1f} / 书信{ly['books']['mean_asl']:.1f}字",
            "node_type": "实证依据",
            "media": media,
            "stage_source": "阶段一",
            "evidence_table": "表4-2_游戏三层文本分工",
            "summary": f"表4-2：主干对白均{ly['dialogue']['mean_asl']:.2f}字(STTR={ly['dialogue']['sttr']:.4f})；任务日志拆分后短指令STTR={ly['journal_short']['sttr']:.4f}、长篇叙述均{ly['journal_long']['mean_asl']:.2f}字(STTR={ly['journal_long']['sttr']:.4f})（未拆分全集STTR={ly['journal_all']['sttr']:.4f}）；书籍信件{books_wan:.2f}万字、均{ly['books']['mean_asl']:.2f}字(STTR={ly['books']['sttr']:.4f})，构成四级STTR阶梯。",
            "metric_value": f"dial={ly['dialogue']['mean_asl']:.2f}, journal_long={ly['journal_long']['mean_asl']:.2f}, books={books_wan:.2f}万字/{ly['books']['mean_asl']:.2f}字, STTR={ly['journal_short']['sttr']:.4f}<{ly['dialogue']['sttr']:.4f}<{ly['journal_long']['sttr']:.4f}<{ly['books']['sttr']:.4f}",
            "detail": f"出处：阶段一 表4-2_游戏三层文本分工。主干剧情对白（{ly['dialogue']['items']}条）均句长{ly['dialogue']['mean_asl']:.2f}字、叹号{ly['dialogue']['excl_10k']:.2f}/万字、STTR={ly['dialogue']['sttr']:.4f}；任务日志全集（{ly['journal_all']['items']}条）未拆分时STTR={ly['journal_all']['sttr']:.4f}（略低于对白{ly['dialogue']['sttr']:.4f}），拆分为短目标指令（{ly['journal_short']['items']}条，均{ly['journal_short']['mean_asl']:.2f}字，STTR={ly['journal_short']['sttr']:.4f}）与长篇任务叙述（{ly['journal_long']['items']}条，均{ly['journal_long']['mean_asl']:.2f}字、叹号仅{ly['journal_long']['excl_10k']:.2f}/万字、STTR={ly['journal_long']['sttr']:.4f}）；书籍文献与信件（{ly['books']['items']}条、共{books_wan:.2f}万字）均句长{ly['books']['mean_asl']:.2f}字、叹号{ly['books']['excl_10k']:.2f}/万字、STTR升至{ly['books']['sttr']:.4f}，形成{ly['journal_short']['sttr']:.4f} < {ly['dialogue']['sttr']:.4f} < {ly['journal_long']['sttr']:.4f} < {ly['books']['sttr']:.4f}四级STTR阶梯。",
        },
    ]

    # ---- 连边：核心因果层 + 实证锚定层 ----
    core_edges = [
        # GC1 (out=7)
        ("GC1", "GF01", "媒介成因约束用词特征", f"屏幕字幕限宽与视听操作并行，迫使主干对白高度短句化（均{sl_g['mean']:.2f}字，≤10字占{m['sl_game_le10_pct']:.2f}%）。"),
        ("GC1", "GF02", "媒介成因约束用词特征", f"多通道交互与镜头切分压缩单轮停留时长，使主干对白单轮均长降至{tr_g['mean']:.2f}字，主角抽样中10-20字短轮次占{cl_g['10-20字']['share_pct']:.2f}%。"),
        ("GC1", "GF03", "媒介成因约束用词特征", "字幕篇幅极短，须借高密度叹号、问号与省略号快速传达语气与悬念，替代长段书面铺垫。"),
        ("GC1", "GF04", "媒介成因约束用词特征", f"边操作边扫读要求极低解码负荷，促使词表向高频常用词高度集中（Top100占{z_g['top100_pct']:.2f}%）。"),
        ("GC1", "GF06", "媒介成因约束用词特征", f"实时交互推进节奏在全量主干对白（含NPC）中频繁触发“走吧、好吧、等等、快点”等短促行动提示词（{th_act['ratio_g_n']:.2f}倍）。"),
        ("GC1", "GF10", "媒介成因约束用词特征", f"10-20字短轮次占主角抽样{cl_g['10-20字']['share_pct']:.2f}%，短句结构本身也会推高简明常规对话占比（{st['常规对话/其他']['game_pct']:.2f}%，Fisher p={p_norm}；表5-2e提示存在句长混杂效应）。"),
        ("GC1", "GF11", "媒介成因约束用词特征", "主干对白受多通道限宽约束，倒逼厚重设定与任务长文剥离至可暂停查阅的日志与书信层。"),
        # GC2 (out=5)
        ("GC2", "GF05", "媒介成因约束用词特征", "NPC对话树开闭与任务接交循环，使“你好、再见、谢谢、帮忙、办法”占据TF-IDF前列。"),
        ("GC2", "GF06", "媒介成因约束用词特征", f"接取委托、谈价与追查目标的玩法闭环，推高全量主干对白（含NPC）中催促行动类（{th_act['ratio_g_n']:.2f}倍）与佣兵交易类（{th_mer['ratio_g_n']:.2f}倍）词频（阶段二主角抽样中同类风格占比反而低于小说）。"),
        ("GC2", "GF07", "媒介成因约束用词特征", "分支选项、地图寻怪与砍价机制，使“选择→两个/要么、怪物→附近/巢穴、报酬→谈谈/委托”紧密共现。"),
        ("GC2", "GF09", "媒介成因约束用词特征", f"交互式冲突个案中呈现较高正负极性反转率（{cf_g['flip_rate_all']:.2f}% vs 小说{cf_n['flip_rate_all']:.2f}%；单片段描述性线索，双侧Fisher p={p_flip}未达0.05显著）。"),
        ("GC2", "GF10", "媒介成因约束用词特征", f"分支交互环境下主角常规对话显著翻倍（{st['常规对话/其他']['game_pct']:.2f}%，p={p_norm}）、反讽+哲理合并降至{game_irony_phil_pct:.2f}%（p={p_ip}）；但表5-2e显示受句长结构混杂，权贵负面变化（p={p_nob}）亦未达显著，不可单一归因于“去锋芒”。"),
        # GC3 (out=4)
        ("GC3", "GF03", "媒介成因约束用词特征", f"语音配音演出以标点指示重音、反问与气息停顿，感叹号（{p['excl']['ratio_g_n']:.2f}倍）、省略号（{p['ellip']['ratio_g_n']:.2f}倍）与问号（{p['quest']['ratio_g_n']:.2f}倍）高于小说；须同时计入游戏100%纯对白（无旁白稀释）的体裁效应且无原文对照。"),
        ("GC3", "GF04", "媒介成因约束用词特征", f"口语配音追求顺口易懂，高频复用生活常用词，拉陡齐普夫主体斜率（α={z_g['alpha_body']:.4f}）。"),
        ("GC3", "GF05", "媒介成因约束用词特征", "口语化配音本地化强调自然日常寒暄与会话衔接，凸显“你好、再见、谢谢、看看、看来”等交互词。"),
        ("GC3", "GF08", "媒介成因约束用词特征", f"在无原文对照且游戏为100%纯对白（无旁白稀释）前提下，粗话总密度倍比（{pr_tot['ratio_g_n']}倍）包含纯对白体裁效应，仅“老子系”本土口语自称（表列净频{pr_laozi['game_clean']}次，另被去噪误删3条真实粗口，实际约{laozi_actual}次，小说{pr_laozi['novel_clean']}次）可直接体现中文配音本地化的归化倾向。"),
        # GC4 (out=2)
        ("GC4", "GF01", "媒介成因约束用词特征", f"专项分层机制：背景说明被卸载至日志与书籍层，使主干对白得以轻装维持短句快节奏（均{sl_g['mean']:.2f}字）。"),
        ("GC4", "GF11", "媒介成因约束用词特征", f"专项分层机制：菜单化三层文本架构形成主干对白（{ly['dialogue']['mean_asl']:.2f}字）与长篇日志（{ly['journal_long']['mean_asl']:.2f}字）、书信（{ly['books']['mean_asl']:.2f}字）的语体分化。"),
        # Features -> GA1 (in=7)
        ("GF01", "GA1", "用词特征折射受众画像", f"≤10字短句占{m['sl_game_le10_pct']:.2f}%且极少长句，折射隐含玩家偏好低负荷快速扫读、避免操作节奏被文字打断的预设。"),
        ("GF02", "GA1", "用词特征折射受众画像", f"单轮均长仅{tr_g['mean']:.2f}字且主角抽样以10-20字短句为主（{cl_g['10-20字']['share_pct']:.2f}%），折射隐含玩家期待紧凑对白交换的预设。"),
        ("GF04", "GA1", "用词特征折射受众画像", "高频常用词占近半且全词STTR偏低，折射隐含玩家偏好低认知门槛、即时理解口语的预设。"),
        ("GF05", "GA1", "用词特征折射受众画像", "“帮忙、办法、事情、看看”等办事交互词突出，折射隐含玩家聚焦高效确认任务目标与即刻行动的预设。"),
        ("GF06", "GA1", "用词特征折射受众画像", f"游戏全量主干对白中催促行动与佣兵交易词均为小说{th_act['ratio_g_n']:.2f}倍，折射隐含玩家看重明确行动指引与任务回报的预设（主角抽样中同类风格占比低于小说）。"),
        ("GF10", "GA1", "用词特征折射受众画像", f"主角半数以上发言为常规对话（{st['常规对话/其他']['game_pct']:.2f}%，p={p_norm}），折射隐含玩家需要高效务实情境推进的预设。"),
        ("GF11", "GA1", "用词特征折射受众画像", "主干对白极简而将厚重说明后置至可选菜单，折射隐含玩家希望主流程保持低阅读负荷的预设。"),
        # Features -> GA2 (in=4)
        ("GF06", "GA2", "用词特征折射受众画像", "全量主干对白中“委托、报酬、克朗”等交易词高频出现，折射隐含玩家参与接单议价、掌控猎魔人生涯的预设。"),
        ("GF07", "GA2", "用词特征折射受众画像", "“选择→两个/要么”与“报酬→谈谈/领取”共现，折射隐含玩家在关键节点亲手抉择的参与预设。"),
        ("GF09", "GA2", "用词特征折射受众画像", f"冲突个案正负情绪反转率偏高（{cf_g['flip_rate_all']:.2f}%，单片段描述线索，Fisher p={p_flip}未达显著），折射隐含玩家期待交互带来局势回应的预设。"),
        ("GF10", "GA2", "用词特征折射受众画像", f"主角常规对话显著翻倍（p={p_norm}）、反讽+哲理合并下降（p={p_ip}；含句长结构混杂，权贵负面p={p_nob}未达显著），折射隐含玩家偏好中性留白以代入决策的预设。"),
        # Features -> GA3 (in=4)
        ("GF03", "GA3", "用词特征折射受众画像", "叹号、问号、省略号高密度出现（兼含纯对白体裁效应），折射隐含玩家依赖语气起伏与停顿张力获得实时听觉临场感的预设。"),
        ("GF05", "GA3", "用词特征折射受众画像", "“你好、再见、谢谢”等高频日常寒暄词，折射隐含玩家看重与NPC当面交谈在场感的预设。"),
        ("GF08", "GA3", "用词特征折射受众画像", "高频“老子系”本土口语归化及纯对白中的粗话密度，折射隐含玩家偏爱粗粝接地气本土听觉代入感的预设。"),
        ("GF09", "GA3", "用词特征折射受众画像", f"冲突个案中的正负情绪切换线索（反转率{cf_g['flip_rate_all']:.2f}%，Fisher p={p_flip}未达显著），折射隐含玩家看重紧贴情境临场体验的预设。"),
        # Features -> GA4 (in=1)
        ("GF11", "GA4", "用词特征折射受众画像", f"专项分层线索：长篇日志（{ly['journal_long']['mean_asl']:.2f}字）与{books_wan:.2f}万字书籍信件（{ly['books']['mean_asl']:.2f}字，STTR {ly['books']['sttr']:.4f}）保留书面深度，折射隐含玩家中愿按需点开细读世界观的菜单阅读预设。"),
    ]

    rels: List[Dict[str, str]] = []
    idx = 1
    for src, tgt, rtype, rat in core_edges:
        rshort = "约束" if rtype == "媒介成因约束用词特征" else "折射"
        rels.append(
            {
                "rel_id": f"GR{idx:02d}",
                "source": src,
                "target": tgt,
                "rel_type": rtype,
                "rel_short": rshort,
                "layer_scope": "核心因果层",
                "media": media,
                "rationale": rat,
            }
        )
        idx += 1

    # 实证锚定层 (11 条：GF01->GE01 .. GF11->GE11)
    for i in range(1, 12):
        fid = f"GF{i:02d}"
        eid = f"GE{i:02d}"
        fnode = next(n for n in nodes if n["node_id"] == fid)
        enode = next(n for n in nodes if n["node_id"] == eid)
        rels.append(
            {
                "rel_id": f"GR{idx:02d}",
                "source": fid,
                "target": eid,
                "rel_type": "用词特征依据实证依据",
                "rel_short": "依据",
                "layer_scope": "实证锚定层",
                "media": media,
                "rationale": f"以{enode['evidence_table']}实测数据（{enode['label']}）作为“{fnode['label']}”的量化实证锚点。",
            }
        )
        idx += 1

    return nodes, rels


def build_ontology_table(novel_nodes, novel_rels, game_nodes, game_rels) -> List[Dict[str, Any]]:
    def cnt_n(nodes, ntype):
        return sum(1 for n in nodes if n["node_type"] == ntype)

    def cnt_r(rels, rtype):
        return sum(1 for r in rels if r["rel_type"] == rtype)

    rows = [
        {
            "元素类别": "节点类型",
            "名称": "媒介成因",
            "简标或编码前缀": "NC / GC",
            "起止层级": "第1层（起点机制层）",
            "是否计入核心度统计": "是（统计出度 k_out）",
            "小说侧数量": cnt_n(novel_nodes, "媒介成因"),
            "游戏侧数量": cnt_n(game_nodes, "媒介成因"),
            "合计数量": cnt_n(novel_nodes, "媒介成因") + cnt_n(game_nodes, "媒介成因"),
            "定义与建图规则": "决定文本生产与接收形态的媒介制度、交互通道、叙事架构与翻译/本地化机制（含NC1/GC1等上位成因与GC4游戏文本分层专项节点）；仅发出“约束”边，无入边。",
        },
        {
            "元素类别": "节点类型",
            "名称": "用词特征",
            "简标或编码前缀": "NF / GF",
            "起止层级": "第2层（核心表征中介层）",
            "是否计入核心度统计": "是（连接成因与画像）",
            "小说侧数量": cnt_n(novel_nodes, "用词特征"),
            "游戏侧数量": cnt_n(game_nodes, "用词特征"),
            "合计数量": cnt_n(novel_nodes, "用词特征") + cnt_n(game_nodes, "用词特征"),
            "定义与建图规则": "来自阶段一文本特征统计与阶段二情绪/人设分析的可验证语言现象；每项特征须至少有1条成因入边、1条画像出边，且有且仅有1条实证依据出边。",
        },
        {
            "元素类别": "节点类型",
            "名称": "受众画像",
            "简标或编码前缀": "NA / GA",
            "起止层级": "第3层（隐含受众预设层）",
            "是否计入核心度统计": "是（统计入度 k_in）",
            "小说侧数量": cnt_n(novel_nodes, "受众画像"),
            "游戏侧数量": cnt_n(game_nodes, "受众画像"),
            "合计数量": cnt_n(novel_nodes, "受众画像") + cnt_n(game_nodes, "受众画像"),
            "定义与建图规则": "由文本用词特征反推的隐含受众预设（implied audience，因无真实读者/玩家调研不直接断言为实测心理；含NA1/GA1等上位维度与GA4游戏分层专项节点）；仅接收“折射”边，无出边。",
        },
        {
            "元素类别": "节点类型",
            "名称": "实证依据",
            "简标或编码前缀": "NE / GE",
            "起止层级": "第4层（量化数据锚定层）",
            "是否计入核心度统计": "否（仅作数据可审计锚点）",
            "小说侧数量": cnt_n(novel_nodes, "实证依据"),
            "游戏侧数量": cnt_n(game_nodes, "实证依据"),
            "合计数量": cnt_n(novel_nodes, "实证依据") + cnt_n(game_nodes, "实证依据"),
            "定义与建图规则": "与“用词特征”一一对应，实时抽取自阶段一/二统计 CSV，承载核心实测数值与精确表号出处。",
        },
        {
            "元素类别": "关系类型",
            "名称": "媒介成因约束用词特征",
            "简标或编码前缀": "约束（NR / GR）",
            "起止层级": "媒介成因 → 用词特征",
            "是否计入核心度统计": "是（核心因果层）",
            "小说侧数量": cnt_r(novel_rels, "媒介成因约束用词特征"),
            "游戏侧数量": cnt_r(game_rels, "媒介成因约束用词特征"),
            "合计数量": cnt_r(novel_rels, "媒介成因约束用词特征") + cnt_r(game_rels, "媒介成因约束用词特征"),
            "定义与建图规则": "研究者基于前两阶段实测特征归纳整理的概念归因连边（非统计因果推断或无监督网络挖掘），出度衡量当前归纳框架内各成因覆盖的实证特征项数。",
        },
        {
            "元素类别": "关系类型",
            "名称": "用词特征折射受众画像",
            "简标或编码前缀": "折射（NR / GR）",
            "起止层级": "用词特征 → 受众画像",
            "是否计入核心度统计": "是（核心因果层）",
            "小说侧数量": cnt_r(novel_rels, "用词特征折射受众画像"),
            "游戏侧数量": cnt_r(game_rels, "用词特征折射受众画像"),
            "合计数量": cnt_r(novel_rels, "用词特征折射受众画像") + cnt_r(game_rels, "用词特征折射受众画像"),
            "定义与建图规则": "研究者基于实测特征归纳的概念折射连边，入度衡量当前归纳框架内各隐含受众预设维度汇聚的文本线索项数。",
        },
        {
            "元素类别": "关系类型",
            "名称": "用词特征依据实证依据",
            "简标或编码前缀": "依据（NR / GR）",
            "起止层级": "用词特征 → 实证依据",
            "是否计入核心度统计": "否（实证锚定层）",
            "小说侧数量": cnt_r(novel_rels, "用词特征依据实证依据"),
            "游戏侧数量": cnt_r(game_rels, "用词特征依据实证依据"),
            "合计数量": cnt_r(novel_rels, "用词特征依据实证依据") + cnt_r(game_rels, "用词特征依据实证依据"),
            "定义与建图规则": "将每项用词特征一对一锚定到阶段一/二统计表实测数据，确保图谱可追溯、可复核；不计入成因出度与画像入度。",
        },
    ]
    return rows


def check_dag_kahn(node_ids: List[str], edges: List[Tuple[str, str]]) -> Tuple[bool, List[str]]:
    """使用 Kahn 拓扑排序验证有向图无环（DAG）。"""
    adj: Dict[str, List[str]] = defaultdict(list)
    indeg: Dict[str, int] = {nid: 0 for nid in node_ids}
    for u, v in edges:
        if u == v:
            return False, []
        adj[u].append(v)
        indeg[v] += 1

    q = deque(sorted(nid for nid, d in indeg.items() if d == 0))
    order: List[str] = []
    while q:
        curr = q.popleft()
        order.append(curr)
        for nxt in sorted(adj[curr]):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)

    return len(order) == len(node_ids), order


def parse_table_tokens(raw: str) -> Set[str]:
    """解析节点 evidence_table 字段为标准化统计表标识集合（用于成因/画像与特征表号对齐自检）。"""
    tokens: Set[str] = set()
    # 匹配如 表3-1a/b、表5-2b/c/d/e、表3-2、表4-1a
    for m_obj in re.finditer(r"表(\d+-\d+)([a-z](?:/[a-z])*)?", raw):
        base = m_obj.group(1)
        suffixes = m_obj.group(2)
        if suffixes:
            for ch in suffixes.split("/"):
                tokens.add(f"表{base}{ch}")
        else:
            tokens.add(f"表{base}")
    if "TTR" in raw or "词汇多样性" in raw:
        tokens.add("TTR")
    if "Zipf" in raw or "齐普夫" in raw:
        tokens.add("Zipf")
    if "主题词频" in raw:
        tokens.add("主题词频")
    return tokens


def validate_graph(
    media_name: str,
    nodes: List[Dict[str, str]],
    rels: List[Dict[str, str]],
) -> Dict[str, Any]:
    """执行轻量图谱自检：无重复ID、字段非空、参照完整、层级合规、表号联动对齐、0孤立节点、DAG无环。"""
    errors: List[str] = []

    for idx, n in enumerate(nodes, 1):
        for k, v in n.items():
            if v is None or str(v).strip() == "":
                errors.append(f"节点第{idx}行({n.get('node_id')})字段 {k} 为空")
            elif str(v).strip().lower() in {"nan", "none", "null"}:
                errors.append(f"节点第{idx}行({n.get('node_id')})字段 {k} 含非法空值 {v}")
    for idx, r in enumerate(rels, 1):
        for k, v in r.items():
            if v is None or str(v).strip() == "":
                errors.append(f"边第{idx}行({r.get('rel_id')})字段 {k} 为空")

    node_map: Dict[str, Dict[str, str]] = {}
    for n in nodes:
        nid = n["node_id"]
        if nid in node_map:
            errors.append(f"重复 node_id: {nid}")
        if n["node_type"] not in ALLOWED_NODE_TYPES:
            errors.append(f"非法 node_type: {nid} -> {n['node_type']}")
        node_map[nid] = n

    rel_ids = set()
    edge_keys = set()
    in_deg_full: Dict[str, int] = defaultdict(int)
    out_deg_full: Dict[str, int] = defaultdict(int)
    in_deg_core: Dict[str, int] = defaultdict(int)
    out_deg_core: Dict[str, int] = defaultdict(int)
    evid_out_from_feat: Dict[str, int] = defaultdict(int)
    evid_in_to_evid: Dict[str, int] = defaultdict(int)

    for r in rels:
        rid = r["rel_id"]
        if rid in rel_ids:
            errors.append(f"重复 rel_id: {rid}")
        rel_ids.add(rid)
        ek = (r["source"], r["target"], r["rel_type"])
        if ek in edge_keys:
            errors.append(f"重复有向边: {ek}")
        edge_keys.add(ek)

        u, v, rt = r["source"], r["target"], r["rel_type"]
        if u not in node_map:
            errors.append(f"边 {rid} 起点不存在: {u}")
            continue
        if v not in node_map:
            errors.append(f"边 {rid} 终点不存在: {v}")
            continue
        if rt not in ALLOWED_REL_RULES:
            errors.append(f"边 {rid} 非法 rel_type: {rt}")
            continue

        exp_short, exp_scope, exp_src_t, exp_tgt_t = ALLOWED_REL_RULES[rt]
        if r["rel_short"] != exp_short:
            errors.append(f"边 {rid} rel_short 应为 {exp_short}，实际 {r['rel_short']}")
        if r["layer_scope"] != exp_scope:
            errors.append(f"边 {rid} layer_scope 应为 {exp_scope}，实际 {r['layer_scope']}")
        if node_map[u]["node_type"] != exp_src_t or node_map[v]["node_type"] != exp_tgt_t:
            errors.append(
                f"边 {rid} 起止层级违规: {u}({node_map[u]['node_type']}) -> {v}({node_map[v]['node_type']})"
            )

        out_deg_full[u] += 1
        in_deg_full[v] += 1
        if r["layer_scope"] == "核心因果层":
            out_deg_core[u] += 1
            in_deg_core[v] += 1
        else:
            evid_out_from_feat[u] += 1
            evid_in_to_evid[v] += 1

    for n in nodes:
        nid, nt = n["node_id"], n["node_type"]
        if nt == "用词特征":
            if evid_out_from_feat[nid] != 1:
                errors.append(f"用词特征 {nid} 依据出边数应为1，实际 {evid_out_from_feat[nid]}")
            if in_deg_core[nid] < 1 or out_deg_core[nid] < 1:
                errors.append(f"用词特征 {nid} 缺少约束入边或折射出边")
        elif nt == "实证依据":
            if evid_in_to_evid[nid] != 1 or out_deg_full[nid] != 0:
                errors.append(f"实证依据 {nid} 应恰有1条入边且0条出边")
        elif nt == "媒介成因":
            if out_deg_core[nid] < 1 or in_deg_full[nid] != 0:
                errors.append(f"媒介成因 {nid} 应≥1条出边且0条入边")
        elif nt == "受众画像":
            if in_deg_core[nid] < 1 or out_deg_full[nid] != 0:
                errors.append(f"受众画像 {nid} 应≥1条入边且0条出边")

    # 校验全部成因/画像节点的 evidence_table 与所连用词特征的表号集合严格一致
    cause_feats: Dict[str, List[str]] = defaultdict(list)
    aud_feats: Dict[str, List[str]] = defaultdict(list)
    for r in rels:
        if r["rel_type"] == "媒介成因约束用词特征":
            cause_feats[r["source"]].append(r["target"])
        elif r["rel_type"] == "用词特征折射受众画像":
            aud_feats[r["target"]].append(r["source"])

    for n in nodes:
        nid, nt = n["node_id"], n["node_type"]
        if nt in {"媒介成因", "受众画像"}:
            linked_fids = cause_feats[nid] if nt == "媒介成因" else aud_feats[nid]
            expected_tables: Set[str] = set()
            for fid in linked_fids:
                expected_tables |= parse_table_tokens(node_map[fid]["evidence_table"])
            actual_tables = parse_table_tokens(n["evidence_table"])
            if actual_tables != expected_tables:
                missing = sorted(expected_tables - actual_tables)
                extra = sorted(actual_tables - expected_tables)
                errors.append(
                    f"{nt} {nid} evidence_table 未与所连特征对齐（漏标={missing}，多余={extra}）"
                )

    isolated_full = [n["node_id"] for n in nodes if (in_deg_full[n["node_id"]] + out_deg_full[n["node_id"]]) == 0]
    core_nodes = [n for n in nodes if n["node_type"] in CORE_NODE_TYPES]
    isolated_core = [n["node_id"] for n in core_nodes if (in_deg_core[n["node_id"]] + out_deg_core[n["node_id"]]) == 0]
    if isolated_full:
        errors.append(f"全图存在孤立节点: {isolated_full}")
    if isolated_core:
        errors.append(f"核心子图存在孤立节点: {isolated_core}")

    dag_full_ok, _ = check_dag_kahn([n["node_id"] for n in nodes], [(r["source"], r["target"]) for r in rels])
    dag_core_ok, _ = check_dag_kahn(
        [n["node_id"] for n in core_nodes],
        [(r["source"], r["target"]) for r in rels if r["layer_scope"] == "核心因果层"],
    )
    if not dag_full_ok:
        errors.append("全图未通过 Kahn DAG 无环校验")
    if not dag_core_ok:
        errors.append("核心子图未通过 Kahn DAG 无环校验")

    if errors:
        msg = "\n  - ".join(errors)
        raise AssertionError(f"[{media_name}] 图谱自检失败（{len(errors)}项错误）：\n  - {msg}")

    return {
        "media": media_name,
        "dag_full_ok": dag_full_ok,
        "dag_core_ok": dag_core_ok,
        "isolated_full": len(isolated_full),
        "isolated_core": len(isolated_core),
    }


def compute_hub_rankings(
    media_name: str,
    nodes: List[Dict[str, str]],
    rels: List[Dict[str, str]],
) -> List[Dict[str, Any]]:
    """计算核心枢纽节点（媒介成因出度、受众画像入度）排行表数据（不含实证锚定边）。"""
    node_map = {n["node_id"]: n for n in nodes}
    n_feat = sum(1 for n in nodes if n["node_type"] == "用词特征")
    core_rels = [r for r in rels if r["layer_scope"] == "核心因果层"]

    cause_targets: Dict[str, List[str]] = defaultdict(list)
    aud_sources: Dict[str, List[str]] = defaultdict(list)
    for r in core_rels:
        if r["rel_type"] == "媒介成因约束用词特征":
            cause_targets[r["source"]].append(r["target"])
        elif r["rel_type"] == "用词特征折射受众画像":
            aud_sources[r["target"]].append(r["source"])

    cause_nodes = sorted(
        [n for n in nodes if n["node_type"] == "媒介成因"],
        key=lambda x: (-len(cause_targets[x["node_id"]]), x["node_id"]),
    )
    aud_nodes = sorted(
        [n for n in nodes if n["node_type"] == "受众画像"],
        key=lambda x: (-len(aud_sources[x["node_id"]]), x["node_id"]),
    )

    def summarize_stages(feat_ids: List[str]) -> Tuple[str, str]:
        s1_only = 0
        s2_only = 0
        both = 0
        for fid in feat_ids:
            st = node_map[fid]["stage_source"]
            if st == "阶段一":
                s1_only += 1
            elif st == "阶段二":
                s2_only += 1
            else:
                both += 1
        has_s1 = (s1_only + both) > 0
        has_s2 = (s2_only + both) > 0
        if has_s1 and has_s2:
            stage_label = "阶段一+阶段二"
            parts = []
            if s1_only:
                parts.append(f"阶段一{s1_only}项")
            if both:
                parts.append(f"双阶段联合{both}项")
            if s2_only:
                parts.append(f"阶段二{s2_only}项")
            desc = "跨阶段线索（" + " + ".join(parts) + "）"
        elif has_s1:
            stage_label = "阶段一"
            desc = f"阶段一单阶段线索（{s1_only}项）"
        else:
            stage_label = "阶段二"
            desc = f"阶段二单阶段线索（{s2_only}项）"
        return stage_label, desc

    ranking_rows: List[Dict[str, Any]] = []

    prev_deg = None
    curr_rank = 0
    for idx, cn in enumerate(cause_nodes, 1):
        cid = cn["node_id"]
        fids = sorted(cause_targets[cid])
        deg = len(fids)
        if deg != prev_deg:
            curr_rank = idx
            prev_deg = deg
        pct = round(deg / n_feat * 100, 1)
        st_label, st_desc = summarize_stages(fids)
        feat_str = "；".join(f"{fid} {node_map[fid]['label']}" for fid in fids)
        ranking_rows.append(
            {
                "媒介语料": media_name,
                "节点类型": "媒介成因",
                "排行": curr_rank,
                "节点ID": cid,
                "节点名称": cn["label"],
                "核心度数类型": "出度 (k_out)",
                "核心度数": deg,
                "特征覆盖/线索占比(%)": f"{pct:.1f}",
                "关联实证阶段": st_label,
                "跨阶段线索说明": st_desc,
                "关联用词特征列表": feat_str,
            }
        )

    prev_deg = None
    curr_rank = 0
    for idx, an in enumerate(aud_nodes, 1):
        aid = an["node_id"]
        fids = sorted(aud_sources[aid])
        deg = len(fids)
        if deg != prev_deg:
            curr_rank = idx
            prev_deg = deg
        pct = round(deg / n_feat * 100, 1)
        st_label, st_desc = summarize_stages(fids)
        feat_str = "；".join(f"{fid} {node_map[fid]['label']}" for fid in fids)
        ranking_rows.append(
            {
                "媒介语料": media_name,
                "节点类型": "受众画像",
                "排行": curr_rank,
                "节点ID": aid,
                "节点名称": an["label"],
                "核心度数类型": "入度 (k_in)",
                "核心度数": deg,
                "特征覆盖/线索占比(%)": f"{pct:.1f}",
                "关联实证阶段": st_label,
                "跨阶段线索说明": st_desc,
                "关联用词特征列表": feat_str,
            }
        )

    return ranking_rows


def main() -> None:
    metrics = extract_empirical_metrics()
    novel_nodes, novel_rels = build_novel_graph(metrics)
    game_nodes, game_rels = build_game_graph(metrics)

    # 轻量图谱自检（无重复ID、参照完整、层级合规、0孤立节点、Kahn DAG无环校验）
    v_novel = validate_graph("《猎魔人》小说", novel_nodes, novel_rels)
    v_game = validate_graph("《巫师3》游戏", game_nodes, game_rels)

    ontology_rows = build_ontology_table(novel_nodes, novel_rels, game_nodes, game_rels)
    ranking_rows = compute_hub_rankings("《猎魔人》小说", novel_nodes, novel_rels) + compute_hub_rankings(
        "《巫师3》游戏", game_nodes, game_rels
    )

    node_fields = [
        "node_id",
        "label",
        "node_type",
        "media",
        "stage_source",
        "evidence_table",
        "summary",
        "metric_value",
        "detail",
    ]
    rel_fields = [
        "rel_id",
        "source",
        "target",
        "rel_type",
        "rel_short",
        "layer_scope",
        "media",
        "rationale",
    ]
    ont_fields = [
        "元素类别",
        "名称",
        "简标或编码前缀",
        "起止层级",
        "是否计入核心度统计",
        "小说侧数量",
        "游戏侧数量",
        "合计数量",
        "定义与建图规则",
    ]
    rank_fields = [
        "媒介语料",
        "节点类型",
        "排行",
        "节点ID",
        "节点名称",
        "核心度数类型",
        "核心度数",
        "特征覆盖/线索占比(%)",
        "关联实证阶段",
        "跨阶段线索说明",
        "关联用词特征列表",
    ]

    write_csv_rows(OUT_GRAPH_DIR / "nodes_小说归因.csv", node_fields, novel_nodes)
    write_csv_rows(OUT_GRAPH_DIR / "rels_小说归因.csv", rel_fields, novel_rels)
    write_csv_rows(OUT_GRAPH_DIR / "nodes_游戏归因.csv", node_fields, game_nodes)
    write_csv_rows(OUT_GRAPH_DIR / "rels_游戏归因.csv", rel_fields, game_rels)
    write_csv_rows(
        OUT_TABLE_DIR / "表6-1_跨媒介因果归因图谱本体定义表.csv", ont_fields, ontology_rows
    )
    write_csv_rows(
        OUT_TABLE_DIR / "表6-2_核心枢纽节点出度与入度排行表.csv", rank_fields, ranking_rows
    )

    print("=== 脚本 01 执行与图谱自检全部 PASS ===")
    print(f"小说侧：节点 {len(novel_nodes)} 个，有向边 {len(novel_rels)} 条")
    print(f"游戏侧：节点 {len(game_nodes)} 个，有向边 {len(game_rels)} 条")
    for v in (v_novel, v_game):
        print(
            f"[自检 PASS] {v['media']}: 全图DAG={v['dag_full_ok']}, 核心子图DAG={v['dag_core_ok']}, "
            f"全图孤立={v['isolated_full']}, 核心孤立={v['isolated_core']}"
        )
    print(f"已输出：{OUT_GRAPH_DIR / 'nodes_小说归因.csv'}")
    print(f"已输出：{OUT_GRAPH_DIR / 'rels_小说归因.csv'}")
    print(f"已输出：{OUT_GRAPH_DIR / 'nodes_游戏归因.csv'}")
    print(f"已输出：{OUT_GRAPH_DIR / 'rels_游戏归因.csv'}")
    print(f"已输出：{OUT_TABLE_DIR / '表6-1_跨媒介因果归因图谱本体定义表.csv'}")
    print(f"已输出：{OUT_TABLE_DIR / '表6-2_核心枢纽节点出度与入度排行表.csv'}")


if __name__ == "__main__":
    main()
