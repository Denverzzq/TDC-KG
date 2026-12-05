# -*- coding: utf-8 -*-
"""
阶段二 - 脚本 04：语境标注结果校验与多维统计汇总
读取：
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\冲突片段句子\\小说_布拉维坎集市冲突句子.json
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\冲突片段句子\\游戏_血腥男爵与呢喃山丘冲突句子.json
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\标注结果\\冲突片段_逐句情绪得分.json
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\杰洛特发言抽样\\小说_杰洛特对话抽样.jsonl
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\杰洛特发言抽样\\游戏_杰洛特对话与选项抽样.jsonl
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\标注_小说杰洛特.json
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\标注_游戏杰洛特.json
  - (可选) E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\人工抽检复核一致性.json
输出：
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\标注结果\\杰洛特发言_对象态度与说话风格.json
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2a_冲突片段逐句情绪得分.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2b_杰洛特说话风格构成对比.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2c_杰洛特对不同对象的态度统计.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2d_冲突片段情绪波动对比汇总.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2e_杰洛特说话风格控长对比.csv
说明：
  - 本脚本自动核验仅负责格式完整性、原句逐字一致与标签合法范围；
    语义级标注信度以独立盲审文件 `_cache/人工抽检复核一致性.json` 报告的 Cohen's kappa 为准。
"""

import csv
import json
from collections import Counter
from pathlib import Path
import numpy as np

BASE_DIR = Path(__file__).resolve().parents[2]
SAMPLE_DIR = BASE_DIR / "语料样本与标注结果"
CONFLICT_DIR = SAMPLE_DIR / "冲突片段句子"
GERALT_DIR = SAMPLE_DIR / "杰洛特发言抽样"
LABEL_DIR = SAMPLE_DIR / "标注结果"
STEPS_DIR = BASE_DIR / "重要的程序与步骤"
CACHE_DIR = STEPS_DIR / "_cache"
TABLES_DIR = STEPS_DIR / "统计数据表"

VALID_STYLES = ["哲理自辩", "冷面反讽", "讨价还价", "行动指令", "情绪宣泄", "常规对话/其他"]
VALID_POLARITIES = ["正面", "中性", "负面"]
VALID_TARGET_GROUPS = [
    "亲密同伴与希里",
    "委托人与平民",
    "权贵与政治势力",
    "怪物与敌对者",
    "同道与超自然存在",
    "自身原则与命运",
]
LEN_CONTROL_BINS = [
    ("10-20字", 10, 20),
    ("21-35字", 21, 35),
    ("36-61字", 36, 61),
    ("62-200字", 62, 200),
]


def load_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def dominant_style_label(items: list[dict]) -> str:
    """统计主导说话风格；若出现第一名并列，完整输出全部并列类别并加注（并列）。"""
    if not items:
        return "-"
    cnt = Counter(r["style"] for r in items)
    max_v = max(cnt.values())
    tops = [st for st in VALID_STYLES if cnt[st] == max_v]
    if len(tops) > 1:
        return " / ".join(tops) + "（并列）"
    return tops[0]


def validate_and_export_conflict() -> None:
    novel_raw = json.loads((CONFLICT_DIR / "小说_布拉维坎集市冲突句子.json").read_text(encoding="utf-8"))
    game_raw = json.loads((CONFLICT_DIR / "游戏_血腥男爵与呢喃山丘冲突句子.json").read_text(encoding="utf-8"))
    labeled = json.loads((LABEL_DIR / "冲突片段_逐句情绪得分.json").read_text(encoding="utf-8"))

    expected = novel_raw + game_raw
    assert len(labeled) == len(expected), f"冲突片段条数不符: {len(labeled)} != {len(expected)}"

    csv_rows = []
    by_corpus: dict[str, list[float]] = {"《猎魔人》小说": [], "《巫师3》游戏": []}

    for exp, got in zip(expected, labeled):
        assert got["corpus"] == exp["corpus"], f"corpus不符: {got}"
        assert got["seq"] == exp["seq"], f"seq不符: {got}"
        assert got["source_id"] == exp["source_id"], f"source_id不符: {got}"
        assert got["text"] == exp["text"], f"原文被修改: {got['text']} != {exp['text']}"
        sc = float(got["score"])
        assert -1.0 <= sc <= 1.0, f"score越界: {sc}"
        assert str(got["emotion_word"]).strip(), "emotion_word为空"
        assert str(got["emotion_label"]).strip(), "emotion_label为空"
        by_corpus[got["corpus"]].append(sc)

        csv_rows.append({
            "语料名称": got["corpus"],
            "片段场景": got["chapter"],
            "句序": got["seq"],
            "来源编号": got["source_id"],
            "核心情感词": got["emotion_word"],
            "情绪标签": got["emotion_label"],
            "情绪分值": round(sc, 2),
            "原始句子": got["text"],
        })

    write_csv(TABLES_DIR / "表5-2a_冲突片段逐句情绪得分.csv", csv_rows)

    summary_rows = []
    for corpus_name, scores in by_corpus.items():
        arr = np.array(scores, dtype=np.float64)
        n = len(scores)
        signs = [1 if s > 0 else (-1 if s < 0 else 0) for s in scores]
        non_zero_signs = [sg for sg in signs if sg != 0]
        sign_flips = sum(1 for i in range(1, len(non_zero_signs)) if non_zero_signs[i] != non_zero_signs[i - 1])
        adj_pairs = max(1, n - 1)
        nz_pairs = len(non_zero_signs) - 1
        norm_flip_adj = round(sign_flips * 100.0 / adj_pairs, 2)
        norm_flip_nz = round(sign_flips * 100.0 / nz_pairs, 2) if nz_pairs > 0 else 0.0
        mean_abs_step = float(np.mean(np.abs(np.diff(arr)))) if n > 1 else 0.0
        summary_rows.append({
            "语料名称": corpus_name,
            "有效句数": n,
            "情绪均值": round(float(arr.mean()), 4),
            "情绪中位数": round(float(np.median(arr)), 4),
            "情绪标准差": round(float(arr.std(ddof=1)), 4),
            "相邻句平均跳变幅度": round(mean_abs_step, 4),
            "正负极性反转次数": sign_flips,
            "归一化反转率(占相邻句对,%)": norm_flip_adj,
            "归一化反转率(占非零句对,%)": norm_flip_nz,
            "正值句占比(%)": round(float(np.mean(arr > 0) * 100.0), 2),
            "零值中性句占比(%)": round(float(np.mean(arr == 0) * 100.0), 2),
            "负值句占比(%)": round(float(np.mean(arr < 0) * 100.0), 2),
            "最低情绪分值": round(float(arr.min()), 2),
            "最高情绪分值": round(float(arr.max()), 2),
        })

    write_csv(TABLES_DIR / "表5-2d_冲突片段情绪波动对比汇总.csv", summary_rows)
    print("[脚本自动格式/原句/范围核验] 冲突片段逐句情绪通过：")
    for row in summary_rows:
        print(" ", row)


def export_length_controlled_styles(novel_lbl: list[dict], game_lbl: list[dict]) -> list[dict]:
    rows = []
    for bin_label, lo, hi in LEN_CONTROL_BINS:
        for corpus_name, lbl_list in [("《猎魔人》小说", novel_lbl), ("《巫师3》游戏", game_lbl)]:
            total_n = len(lbl_list)
            sub = [r for r in lbl_list if lo <= len(r["text"]) <= hi]
            cnt = len(sub)
            avg_len = round(float(np.mean([len(r["text"]) for r in sub])), 2) if cnt else 0.0
            style_cnt = Counter(r["style"] for r in sub)
            row = {
                "句长区间": bin_label,
                "语料名称": corpus_name,
                "样本轮次": cnt,
                "占该语料比重(%)": round(cnt * 100.0 / total_n, 2),
                "平均句长(字)": avg_len,
            }
            for st in VALID_STYLES:
                row[f"{st}(%)"] = round(style_cnt[st] * 100.0 / cnt, 2) if cnt else 0.0
            rows.append(row)
    write_csv(TABLES_DIR / "表5-2e_杰洛特说话风格控长对比.csv", rows)
    return rows


def report_blind_audit() -> None:
    audit_path = CACHE_DIR / "人工抽检复核一致性.json"
    if not audit_path.exists():
        print("[提示] 未找到 _cache/人工抽检复核一致性.json，跳过人工盲审信度汇总。")
        return
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    ad = audit["audit_design"]
    sr = audit["style_6class_reliability"]
    pr = audit["polarity_3class_reliability"]
    print(
        f"[人工独立盲审语义信度] 抽检 {ad['sample_size']}/{ad['total_population']} 轮"
        f"（{ad['sampling_ratio_pct']}%，小说 {ad['novel_sample_size']} + 游戏 {ad['game_sample_size']}）：\n"
        f"  - 6类说话风格：一致 {sr['matches']}/{sr['n']} ({sr['agreement_pct']}%)，"
        f"Cohen's kappa = {sr['cohens_kappa']} ({sr['landis_koch_level']})\n"
        f"  - 3类情感极性：一致 {pr['matches']}/{pr['n']} ({pr['agreement_pct']}%)，"
        f"Cohen's kappa = {pr['cohens_kappa']} ({pr['landis_koch_level']})"
    )


def validate_and_export_geralt() -> None:
    novel_raw = load_jsonl(GERALT_DIR / "小说_杰洛特对话抽样.jsonl")
    game_raw = load_jsonl(GERALT_DIR / "游戏_杰洛特对话与选项抽样.jsonl")

    merged_path = LABEL_DIR / "杰洛特发言_对象态度与说话风格.json"
    novel_cache = CACHE_DIR / "标注_小说杰洛特.json"
    game_cache = CACHE_DIR / "标注_游戏杰洛特.json"

    if novel_cache.exists() and game_cache.exists():
        novel_lbl = json.loads(novel_cache.read_text(encoding="utf-8"))
        game_lbl = json.loads(game_cache.read_text(encoding="utf-8"))
        merged = novel_lbl + game_lbl
        merged_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        merged = json.loads(merged_path.read_text(encoding="utf-8"))
        novel_lbl = [r for r in merged if r["corpus"] == "《猎魔人》小说"]
        game_lbl = [r for r in merged if r["corpus"] == "《巫师3》游戏"]

    for tag, raw_list, lbl_list in [("小说", novel_raw, novel_lbl), ("游戏", game_raw, game_lbl)]:
        assert len(lbl_list) == len(raw_list), f"{tag}标注数量不符: {len(lbl_list)} != {len(raw_list)}"
        for exp, got in zip(raw_list, lbl_list):
            assert got["sample_id"] == exp["sample_id"], f"{tag} sample_id不符: {got}"
            assert got["source_id"] == exp["source_id"], f"{tag} source_id不符: {got}"
            assert got["text"] == exp["text"], f"{tag} 原文不符: {got['text']} != {exp['text']}"
            assert got["style"] in VALID_STYLES, f"非法说话风格: {got['style']}"
            assert got["polarity"] in VALID_POLARITIES, f"非法极性: {got['polarity']}"
            assert got["target_group"] in VALID_TARGET_GROUPS, f"非法对象类别: {got['target_group']}"
            assert str(got["target"]).strip(), "target为空"
            assert str(got["evidence"]).strip(), "evidence为空"

    n_novel = len(novel_lbl)
    n_game = len(game_lbl)
    novel_style_cnt = Counter(r["style"] for r in novel_lbl)
    game_style_cnt = Counter(r["style"] for r in game_lbl)

    style_rows = []
    for st in VALID_STYLES:
        nc = novel_style_cnt[st]
        gc = game_style_cnt[st]
        npct = round(nc * 100.0 / n_novel, 2)
        gpct = round(gc * 100.0 / n_game, 2)
        style_rows.append({
            "说话风格": st,
            "小说频次": nc,
            "小说占比(%)": npct,
            "游戏频次": gc,
            "游戏占比(%)": gpct,
            "游戏减小说差值(百分点)": round(gpct - npct, 2),
        })
    write_csv(TABLES_DIR / "表5-2b_杰洛特说话风格构成对比.csv", style_rows)

    target_rows = []
    for corpus_name, lbl_list, total_n in [
        ("《猎魔人》小说", novel_lbl, n_novel),
        ("《巫师3》游戏", game_lbl, n_game),
    ]:
        for tg in VALID_TARGET_GROUPS:
            sub = [r for r in lbl_list if r["target_group"] == tg]
            cnt = len(sub)
            pos_c = sum(1 for r in sub if r["polarity"] == "正面")
            neu_c = sum(1 for r in sub if r["polarity"] == "中性")
            neg_c = sum(1 for r in sub if r["polarity"] == "负面")
            dom_style = dominant_style_label(sub)
            target_rows.append({
                "语料名称": corpus_name,
                "交互对象类别": tg,
                "发言轮次": cnt,
                "占该语料比重(%)": round(cnt * 100.0 / total_n, 2),
                "正面轮次": pos_c,
                "中性轮次": neu_c,
                "负面轮次": neg_c,
                "负面占比(%)": round(neg_c * 100.0 / cnt, 2) if cnt else 0.0,
                "主导说话风格": dom_style,
            })
    write_csv(TABLES_DIR / "表5-2c_杰洛特对不同对象的态度统计.csv", target_rows)

    len_ctrl_rows = export_length_controlled_styles(novel_lbl, game_lbl)

    print(f"[脚本自动格式/原句/范围核验] 杰洛特发言四元组通过（小说 {n_novel} 轮，游戏 {n_game} 轮）：")
    for row in style_rows:
        print(" ", row)
    print("对象态度与主导风格（已启用并列完整输出）：")
    for row in target_rows:
        print(" ", row)
    print("句长分层控长对比（表5-2e）：")
    for row in len_ctrl_rows:
        print(" ", row)
    report_blind_audit()


def main() -> None:
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    LABEL_DIR.mkdir(parents=True, exist_ok=True)
    validate_and_export_conflict()
    validate_and_export_geralt()


if __name__ == "__main__":
    main()
