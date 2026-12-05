# -*- coding: utf-8 -*-
r"""
阶段三 · 脚本 02：跨媒介因果归因图谱 ECharts 交互图表与 300 DPI 高清静态图绘制

读取：
  - E:\TDC&KG\阶段三\图谱节点与边数据\nodes_小说归因.csv
  - E:\TDC&KG\阶段三\图谱节点与边数据\rels_小说归因.csv
  - E:\TDC&KG\阶段三\图谱节点与边数据\nodes_游戏归因.csv
  - E:\TDC&KG\阶段三\图谱节点与边数据\rels_游戏归因.csv
  - E:\TDC&KG\阶段三\重要的程序与步骤\统计数据表\表6-2_核心枢纽节点出度与入度排行表.csv

输出：
  - E:\TDC&KG\阶段三\图谱可视化与Echarts_html\图6-1_小说用词差异因果归因图谱.html
  - E:\TDC&KG\阶段三\图谱可视化与Echarts_html\图6-2_游戏用词差异因果归因图谱.html
  - E:\TDC&KG\阶段三\图谱可视化与Echarts_html\图6-3_双媒介核心枢纽度对比.html
  - E:\TDC&KG\阶段三\图谱可视化与Echarts_html\00_全部交互图表总览.html
  - E:\TDC&KG\阶段三\图谱可视化与Echarts_html\高清图\图6-1_小说用词差异因果归因图谱.png
  - E:\TDC&KG\阶段三\图谱可视化与Echarts_html\高清图\图6-2_游戏用词差异因果归因图谱.png
  - E:\TDC&KG\阶段三\图谱可视化与Echarts_html\高清图\图6-3_双媒介核心枢纽度对比.png
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.path import Path as MplPath


# 路径定位：兼容从任意工作目录直接运行
STAGE3_ROOT = Path(__file__).resolve().parents[2]
GRAPH_DIR = STAGE3_ROOT / "图谱节点与边数据"
TABLES_DIR = STAGE3_ROOT / "重要的程序与步骤" / "统计数据表"
OUT_HTML_DIR = STAGE3_ROOT / "图谱可视化与Echarts_html"
OUT_HD_DIR = OUT_HTML_DIR / "高清图"

# 与阶段一、二一致的核心配色体系
NOVEL_PRIMARY = "#8C2D19"
NOVEL_LIGHT = "#D98C73"
GAME_PRIMARY = "#1D4E89"
GAME_LIGHT = "#6CA0DC"
NEU_GRAY = "#6C757D"

THEMES: Dict[str, Dict[str, str]] = {
    "novel": {
        "name": "《猎魔人》小说",
        "short_name": "小说",
        "primary": "#8C2D19",
        "primary_dark": "#5F1B0E",
        "primary_med": "#B85B40",
        "primary_soft": "#FDF2EE",
        "primary_header": "#F8E5DE",
        "feature_border": "#CC7D64",
        "feature_tag": "#9E3B24",
        "audience_hub": "#6D2E46",
        "audience_hub_dark": "#4B1B2E",
        "audience_border": "#8F4A62",
        "audience_soft": "#FBF1F4",
        "audience_header": "#F4E2E8",
        "edge_constraint_hub": "#8C2D19",
        "edge_constraint": "#C26F55",
        "edge_reflect_hub": "#6D2E46",
        "edge_reflect": "#A96E82",
        "hub_badge_text": "#FFE5A3",
        "hub_sub_text": "#FBE8E2",
        "aud_sub_text": "#F8E5EC",
    },
    "game": {
        "name": "《巫师3：狂猎》游戏",
        "short_name": "游戏",
        "primary": "#1D4E89",
        "primary_dark": "#11325A",
        "primary_med": "#477EB8",
        "primary_soft": "#EEF5FC",
        "primary_header": "#E0ECF9",
        "feature_border": "#6CA0DC",
        "feature_tag": "#245C9B",
        "audience_hub": "#155A6C",
        "audience_hub_dark": "#0D3D4A",
        "audience_border": "#2C7B8F",
        "audience_soft": "#ECF7F9",
        "audience_header": "#DCF0F4",
        "edge_constraint_hub": "#1D4E89",
        "edge_constraint": "#588EC7",
        "edge_reflect_hub": "#155A6C",
        "edge_reflect": "#5899A9",
        "hub_badge_text": "#FFE8A8",
        "hub_sub_text": "#E1EEFA",
        "aud_sub_text": "#DCF3F7",
    },
}

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"未找到输入数据文件：{path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def shorten_table_ref(raw: str) -> str:
    """将实证依据的 evidence_table 精炼为卡片内可展示的紧凑表号出处。"""
    s = raw.strip()
    s = s.replace("表3-1a_句长基本指标、表3-1b_句长区间分布", "表3-1a/b")
    s = s.replace("表3-2_单轮对话长度、表5-2e_杰洛特说话风格控长对比", "表3-2 / 表5-2e")
    s = s.replace("表3-3_标点每万字率", "表3-3")
    s = s.replace("表_词汇多样性TTR与STTR、表_齐普夫定律拟合指标", "TTR/STTR · Zipf表")
    s = s.replace("表3-4b_TFIDF_Top20_去人名", "表3-4b (TF-IDF)")
    s = s.replace("表_先验指定主题词频", "先验主题词频表")
    s = s.replace("表3-5_四大核心词窗口共现Top10", "表3-5 (窗口共现)")
    s = s.replace("表4-1a_六类粗话去噪对比", "表4-1a (粗话去噪)")
    s = s.replace("表5-2d_冲突片段情绪波动对比汇总", "表5-2d (冲突波动)")
    s = s.replace("表5-2b、表5-2c、表5-2e", "表5-2b/c/e (主角风格)")
    s = s.replace("表5-2b、表5-2c", "表5-2b/c (主角风格)")
    s = s.replace("表4-2_游戏三层文本分工", "表4-2 (三层分工)")
    if len(s) > 22:
        s = re.sub(r"_[^、/]+", "", s)
    return s


def short_stage_tag(stage_source: str) -> str:
    if "阶段一+阶段二" in stage_source:
        return "一+二"
    if "阶段二" in stage_source:
        return "二"
    if "阶段一" in stage_source:
        return "一"
    return "跨"


def prepare_graph_model(
    nodes: List[Dict[str, str]],
    rels: List[Dict[str, str]],
) -> Dict[str, Any]:
    """组织节点分组、计算核心层出入度并对齐实证依据节点顺序。"""
    node_map = {n["node_id"]: dict(n) for n in nodes}

    core_out: Dict[str, int] = defaultdict(int)
    core_in: Dict[str, int] = defaultdict(int)
    out_edges: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    in_edges: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    feature_to_evidence: Dict[str, str] = {}

    for r in rels:
        u, v = r["source"], r["target"]
        out_edges[u].append(r)
        in_edges[v].append(r)
        if r["layer_scope"] == "核心因果层":
            core_out[u] += 1
            core_in[v] += 1
        elif r["rel_short"] == "依据":
            feature_to_evidence[u] = v

    causes = [n for n in nodes if n["node_type"] == "媒介成因"]
    features = [n for n in nodes if n["node_type"] == "用词特征"]
    audiences = [n for n in nodes if n["node_type"] == "受众画像"]

    # 成因按核心出度降序，画像按核心入度降序
    causes.sort(key=lambda x: (-core_out[x["node_id"]], x["node_id"]))
    audiences.sort(key=lambda x: (-core_in[x["node_id"]], x["node_id"]))
    # 实证依据与用词特征严格逐行对齐
    evidences = [node_map[feature_to_evidence[f["node_id"]]] for f in features]

    n_feat = len(features)
    for n in nodes:
        nid = n["node_id"]
        node_map[nid]["core_out"] = core_out[nid]
        node_map[nid]["core_in"] = core_in[nid]
        if n["node_type"] == "媒介成因":
            node_map[nid]["coverage_pct"] = round(core_out[nid] / n_feat * 100.0, 1)
        elif n["node_type"] == "受众画像":
            node_map[nid]["coverage_pct"] = round(core_in[nid] / n_feat * 100.0, 1)
        else:
            node_map[nid]["coverage_pct"] = 0.0

    # 标记头号枢纽
    max_cause_out = max(core_out[c["node_id"]] for c in causes)
    max_aud_in = max(core_in[a["node_id"]] for a in audiences)
    for c in causes:
        node_map[c["node_id"]]["is_hub"] = core_out[c["node_id"]] == max_cause_out
    for a in audiences:
        node_map[a["node_id"]]["is_hub"] = core_in[a["node_id"]] == max_aud_in
    for f in features:
        node_map[f["node_id"]]["is_hub"] = False
    for e in evidences:
        node_map[e["node_id"]]["is_hub"] = False

    core_rels = [r for r in rels if r["layer_scope"] == "核心因果层"]
    ev_rels = [r for r in rels if r["layer_scope"] == "实证锚定层"]
    n_total = len(nodes)
    l_total = len(rels)
    n_core = len(causes) + len(features) + len(audiences)
    l_core = len(core_rels)

    return {
        "node_map": node_map,
        "causes": [node_map[x["node_id"]] for x in causes],
        "features": [node_map[x["node_id"]] for x in features],
        "audiences": [node_map[x["node_id"]] for x in audiences],
        "evidences": [node_map[x["node_id"]] for x in evidences],
        "rels": rels,
        "core_rels": core_rels,
        "ev_rels": ev_rels,
        "head_cause": node_map[causes[0]["node_id"]],
        "head_audience": node_map[audiences[0]["node_id"]],
        "stats": {
            "n_total": n_total,
            "l_total": l_total,
            "n_core": n_core,
            "l_core": l_core,
            "n_cause": len(causes),
            "n_feat": n_feat,
            "n_aud": len(audiences),
            "n_evid": len(evidences),
            "n_constraint": sum(1 for r in rels if r["rel_short"] == "约束"),
            "n_reflect": sum(1 for r in rels if r["rel_short"] == "折射"),
            "n_ev": len(ev_rels),
        },
    }


# =============================================================================
# 一、Matplotlib 300 DPI 高清静态图绘制（图6-1、图6-2、图6-3）
# =============================================================================


def draw_bezier_arrow(
    ax: plt.Axes,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    color: str,
    lw: float,
    alpha: float,
    zorder: float,
    mutation_scale: float = 10.0,
) -> None:
    """绘制从左卡片右边界平滑过渡到右卡片左边界的三次贝塞尔有向弧线。"""
    x0, y0 = p0
    x1, y1 = p1
    dx = x1 - x0
    c1 = (x0 + dx * 0.45, y0)
    c2 = (x1 - dx * 0.45, y1)
    verts = [p0, c1, c2, p1]
    codes = [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4]
    path = MplPath(verts, codes)
    arrow = FancyArrowPatch(
        path=path,
        arrowstyle="-|>",
        mutation_scale=mutation_scale,
        color=color,
        linewidth=lw,
        alpha=alpha,
        zorder=zorder,
        shrinkA=0,
        shrinkB=0,
        joinstyle="round",
        capstyle="round",
    )
    ax.add_patch(arrow)


def draw_causal_graph_png(
    model: Dict[str, Any],
    theme_key: str,
    fig_no: str,
    out_path: Path,
) -> None:
    """绘制四列分层有向因果归因图谱（300 DPI 高清 PNG）。"""
    th = THEMES[theme_key]
    st = model["stats"]
    causes = model["causes"]
    features = model["features"]
    audiences = model["audiences"]
    evidences = model["evidences"]
    rels = model["rels"]
    node_map = model["node_map"]

    n_rows = len(features)
    fig_h = 11.4 if n_rows <= 10 else 12.1
    fig, ax = plt.subplots(figsize=(19.2, fig_h), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # 1. 顶部标题与规模枢纽副标题
    title_text = (
        f"{fig_no}  《猎魔人》原著小说用词差异四层因果归因图谱"
        if theme_key == "novel"
        else f"{fig_no}  《巫师3：狂猎》游戏用词差异四层因果归因图谱"
    )
    hc = model["head_cause"]
    ha = model["head_audience"]
    subtitle_text = (
        f"{st['n_total']} 节点（{st['n_cause']}成因 / {st['n_feat']}特征 / {st['n_aud']}画像 / {st['n_evid']}实证）｜ "
        f"{st['l_total']} 条边（核心因果 {st['l_core']} 条）｜ "
        f"头号成因：{hc['node_id']}（出度 {hc['core_out']}，{hc['coverage_pct']:.1f}%）｜ "
        f"头号画像：{ha['node_id']}（入度 {ha['core_in']}，{ha['coverage_pct']:.1f}%）"
    )
    ax.text(
        50.0, 97.6, title_text,
        ha="center", va="center", fontsize=17.0, fontweight="bold", color="#1B263B",
    )
    ax.text(
        50.0, 94.3, subtitle_text,
        ha="center", va="center", fontsize=10.2, color="#4A5568",
    )

    # 2. 四列几何参数
    col1_x, col1_w = 1.4, 17.6
    col2_x, col2_w = 26.8, 20.6
    col3_x, col3_w = 55.2, 17.6
    col4_x, col4_w = 76.4, 22.2

    # 顶部四列分组表头卡片
    headers = [
        (col1_x, col1_w, f"① 媒介成因（4项 · 出度降序）", th["primary_header"], th["primary"]),
        (col2_x, col2_w, f"② 用词特征（{n_rows}项 · 阶段一+二实证）", "#F5F7FA", "#334155"),
        (col3_x, col3_w, f"③ 受众画像（4项 · 入度降序）", th["audience_header"], th["audience_hub"]),
        (col4_x, col4_w, f"④ 实证依据（{n_rows}项 · ②虚线锚定）", "#F1F3F6", "#4B5563"),
    ]
    header_y, header_h = 87.8, 3.6
    for hx, hw, htxt, hbg, hfg in headers:
        pill = FancyBboxPatch(
            (hx, header_y), hw, header_h,
            boxstyle="round,pad=0.15,rounding_size=0.6",
            facecolor=hbg, edgecolor=hfg, linewidth=1.0, alpha=0.95, zorder=3,
        )
        ax.add_patch(pill)
        ax.text(
            hx + hw / 2.0, header_y + header_h / 2.0, htxt,
            ha="center", va="center", fontsize=9.8, fontweight="bold", color=hfg, zorder=4,
        )

    # 表头之间的流程引导短标签（仅置于核心因果三列之间，避免第3、4列间产生误导）
    ax.text(
        (col1_x + col1_w + col2_x) / 2.0, header_y + header_h / 2.0,
        f"约束 ({st['n_constraint']}) →",
        ha="center", va="center", fontsize=8.6, fontweight="bold", color=th["primary"],
    )
    ax.text(
        (col2_x + col2_w + col3_x) / 2.0, header_y + header_h / 2.0,
        f"折射 ({st['n_reflect']}) →",
        ha="center", va="center", fontsize=8.6, fontweight="bold", color=th["audience_hub"],
    )

    # 3. 计算全部节点精确坐标
    y_top_row = 82.0
    y_bot_row = 10.6
    row_step = (y_top_row - y_bot_row) / (n_rows - 1)
    feat_h = 5.45 if n_rows <= 10 else 5.05
    big_h = 11.2
    big_ys = [73.4, 54.6, 35.8, 17.0]

    boxes: Dict[str, Dict[str, float]] = {}
    for idx, c in enumerate(causes):
        cy = big_ys[idx]
        boxes[c["node_id"]] = {
            "x": col1_x, "y": cy - big_h / 2.0, "w": col1_w, "h": big_h, "cy": cy,
        }
    for idx, f in enumerate(features):
        cy = y_top_row - idx * row_step
        boxes[f["node_id"]] = {
            "x": col2_x, "y": cy - feat_h / 2.0, "w": col2_w, "h": feat_h, "cy": cy,
        }
    for idx, a in enumerate(audiences):
        cy = big_ys[idx]
        boxes[a["node_id"]] = {
            "x": col3_x, "y": cy - big_h / 2.0, "w": col3_w, "h": big_h, "cy": cy,
        }
    for idx, e in enumerate(evidences):
        cy = y_top_row - idx * row_step
        boxes[e["node_id"]] = {
            "x": col4_x, "y": cy - feat_h / 2.0, "w": col4_w, "h": feat_h, "cy": cy,
        }

    # 4. 先绘制底层“依据”水平虚线（zorder=1.0，置于第3列不透明卡片下方）
    for r in model["ev_rels"]:
        bf = boxes[r["source"]]
        be = boxes[r["target"]]
        y_line = bf["cy"]
        x_start = bf["x"] + bf["w"] + 0.1
        x_end = be["x"] - 0.35
        ax.plot(
            [x_start, x_end], [y_line, y_line],
            linestyle=(0, (3.2, 2.8)), color="#94A3B8", linewidth=0.95, alpha=0.45, zorder=1.0,
        )
        # 在实证卡片左侧加微型指向箭头
        ax.plot(
            [x_end], [y_line],
            marker=">", markersize=3.8, color="#94A3B8", alpha=0.65, zorder=1.2,
        )

    # 5. 绘制核心因果边（约束、折射），端口按目标/源高度有序分摊避免挤成一点
    def compute_port_offsets(edge_list: List[Dict[str, str]]) -> Tuple[Dict[str, float], Dict[str, float]]:
        out_groups: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        in_groups: Dict[str, List[Dict[str, str]]] = defaultdict(list)
        for r in edge_list:
            out_groups[r["source"]].append(r)
            in_groups[r["target"]].append(r)

        start_y: Dict[str, float] = {}
        end_y: Dict[str, float] = {}

        for u, grp in out_groups.items():
            grp.sort(key=lambda r: -boxes[r["target"]]["cy"])
            bu = boxes[u]
            span = min(bu["h"] * 0.52, 4.4 if bu["h"] > 8 else 2.2)
            k = len(grp)
            for i, r in enumerate(grp):
                frac = 0.0 if k == 1 else (0.5 - i / (k - 1))
                start_y[r["rel_id"]] = bu["cy"] + frac * span

        for v, grp in in_groups.items():
            grp.sort(key=lambda r: -boxes[r["source"]]["cy"])
            bv = boxes[v]
            span = min(bv["h"] * 0.52, 4.4 if bv["h"] > 8 else 2.0)
            k = len(grp)
            for i, r in enumerate(grp):
                frac = 0.0 if k == 1 else (0.5 - i / (k - 1))
                end_y[r["rel_id"]] = bv["cy"] + frac * span

        return start_y, end_y

    constraint_edges = [r for r in model["core_rels"] if r["rel_short"] == "约束"]
    reflect_edges = [r for r in model["core_rels"] if r["rel_short"] == "折射"]

    c_sy, c_ey = compute_port_offsets(constraint_edges)
    # 先画非枢纽边，再画枢纽高亮边
    for is_hub_pass in (False, True):
        for r in constraint_edges:
            is_hub_edge = node_map[r["source"]]["is_hub"]
            if is_hub_edge != is_hub_pass:
                continue
            bu = boxes[r["source"]]
            bv = boxes[r["target"]]
            draw_bezier_arrow(
                ax,
                (bu["x"] + bu["w"] + 0.12, c_sy[r["rel_id"]]),
                (bv["x"] - 0.18, c_ey[r["rel_id"]]),
                color=th["edge_constraint_hub"] if is_hub_edge else th["edge_constraint"],
                lw=1.75 if is_hub_edge else 1.05,
                alpha=0.82 if is_hub_edge else 0.45,
                zorder=2.6 if is_hub_edge else 2.0,
                mutation_scale=11.0 if is_hub_edge else 9.0,
            )

    r_sy, r_ey = compute_port_offsets(reflect_edges)
    for is_hub_pass in (False, True):
        for r in reflect_edges:
            is_hub_edge = node_map[r["target"]]["is_hub"]
            if is_hub_edge != is_hub_pass:
                continue
            bu = boxes[r["source"]]
            bv = boxes[r["target"]]
            draw_bezier_arrow(
                ax,
                (bu["x"] + bu["w"] + 0.12, r_sy[r["rel_id"]]),
                (bv["x"] - 0.18, r_ey[r["rel_id"]]),
                color=th["edge_reflect_hub"] if is_hub_edge else th["edge_reflect"],
                lw=1.70 if is_hub_edge else 1.05,
                alpha=0.80 if is_hub_edge else 0.44,
                zorder=2.6 if is_hub_edge else 2.0,
                mutation_scale=11.0 if is_hub_edge else 9.0,
            )

    # 6. 绘制四列节点卡片（zorder=4.0 起，完全盖住底层虚线）
    # 6a. 第1列：媒介成因
    for c in causes:
        b = boxes[c["node_id"]]
        is_hub = c["is_hub"]
        if is_hub:
            shadow = FancyBboxPatch(
                (b["x"] + 0.25, b["y"] - 0.30), b["w"], b["h"],
                boxstyle="round,pad=0.1,rounding_size=0.9",
                facecolor="#000000", edgecolor="none", alpha=0.10, zorder=3.6,
            )
            ax.add_patch(shadow)
            card = FancyBboxPatch(
                (b["x"], b["y"]), b["w"], b["h"],
                boxstyle="round,pad=0.1,rounding_size=0.9",
                facecolor=th["primary"], edgecolor=th["primary_dark"],
                linewidth=2.2, zorder=4.0,
            )
            ax.add_patch(card)
            cx = b["x"] + b["w"] / 2.0
            ax.text(
                cx, b["cy"] + 3.25, f"★ 头号出度枢纽 · {c['node_id']}",
                ha="center", va="center", fontsize=8.6, fontweight="bold",
                color=th["hub_badge_text"], zorder=5.0,
            )
            ax.text(
                cx, b["cy"] + 0.15, c["label"],
                ha="center", va="center", fontsize=11.2, fontweight="bold",
                color="#FFFFFF", zorder=5.0,
            )
            ax.text(
                cx, b["cy"] - 3.15,
                f"核心出度 k_out = {c['core_out']}（覆盖 {c['coverage_pct']:.1f}% 特征）",
                ha="center", va="center", fontsize=8.4, color=th["hub_sub_text"], zorder=5.0,
            )
        else:
            card = FancyBboxPatch(
                (b["x"], b["y"]), b["w"], b["h"],
                boxstyle="round,pad=0.1,rounding_size=0.9",
                facecolor=th["primary_soft"], edgecolor=th["primary"],
                linewidth=1.4, zorder=4.0,
            )
            ax.add_patch(card)
            cx = b["x"] + b["w"] / 2.0
            ax.text(
                cx, b["cy"] + 3.20, f"{c['node_id']} · 媒介成因",
                ha="center", va="center", fontsize=8.4, fontweight="bold",
                color=th["primary"], zorder=5.0,
            )
            ax.text(
                cx, b["cy"] + 0.15, c["label"],
                ha="center", va="center", fontsize=10.3, fontweight="bold",
                color="#1F2937", zorder=5.0,
            )
            ax.text(
                cx, b["cy"] - 3.10,
                f"出度 k_out = {c['core_out']}（覆盖 {c['coverage_pct']:.1f}% 特征）",
                ha="center", va="center", fontsize=8.2, color="#4B5563", zorder=5.0,
            )

    # 6b. 第2列：用词特征
    for f in features:
        b = boxes[f["node_id"]]
        card = FancyBboxPatch(
            (b["x"], b["y"]), b["w"], b["h"],
            boxstyle="round,pad=0.06,rounding_size=0.65",
            facecolor="#FFFFFF", edgecolor=th["feature_border"],
            linewidth=1.25, zorder=4.0,
        )
        ax.add_patch(card)
        # 左侧编号胶囊
        pill_w = 3.15
        pill_h = b["h"] - 1.15
        id_pill = FancyBboxPatch(
            (b["x"] + 0.45, b["cy"] - pill_h / 2.0), pill_w, pill_h,
            boxstyle="round,pad=0.04,rounding_size=0.45",
            facecolor=th["feature_tag"], edgecolor="none", zorder=4.5,
        )
        ax.add_patch(id_pill)
        ax.text(
            b["x"] + 0.45 + pill_w / 2.0, b["cy"], f["node_id"],
            ha="center", va="center", fontsize=7.9, fontweight="bold",
            color="#FFFFFF", zorder=5.0,
        )
        # 特征名称
        ax.text(
            b["x"] + 4.05, b["cy"], f["label"],
            ha="left", va="center", fontsize=9.15, fontweight="bold",
            color="#1E293B", zorder=5.0,
        )
        # 右侧微型阶段标记
        stag = short_stage_tag(f["stage_source"])
        stag_w = 2.05 if len(stag) > 1 else 1.45
        stag_bg = "#FEF3C7" if stag == "二" else ("#E0F2FE" if stag == "一+二" else "#F1F5F9")
        stag_fg = "#92400E" if stag == "二" else ("#075985" if stag == "一+二" else "#64748B")
        st_pill = FancyBboxPatch(
            (b["x"] + b["w"] - stag_w - 0.45, b["cy"] - 1.25), stag_w, 2.5,
            boxstyle="round,pad=0.04,rounding_size=0.35",
            facecolor=stag_bg, edgecolor="none", zorder=4.5,
        )
        ax.add_patch(st_pill)
        ax.text(
            b["x"] + b["w"] - stag_w / 2.0 - 0.45, b["cy"], stag,
            ha="center", va="center", fontsize=7.0, fontweight="bold",
            color=stag_fg, zorder=5.0,
        )

    # 6c. 第3列：受众画像（完全不透明卡片，zorder=4.0 干净遮挡背后水平虚线）
    for a in audiences:
        b = boxes[a["node_id"]]
        is_hub = a["is_hub"]
        # 白色微扩描边底座，让经过背后间隙的虚线与卡片边缘留出干净视觉隔离
        halo = FancyBboxPatch(
            (b["x"] - 0.25, b["y"] - 0.25), b["w"] + 0.50, b["h"] + 0.50,
            boxstyle="round,pad=0.1,rounding_size=1.0",
            facecolor="#FFFFFF", edgecolor="none", alpha=0.96, zorder=3.5,
        )
        ax.add_patch(halo)
        if is_hub:
            shadow = FancyBboxPatch(
                (b["x"] + 0.25, b["y"] - 0.30), b["w"], b["h"],
                boxstyle="round,pad=0.1,rounding_size=0.9",
                facecolor="#000000", edgecolor="none", alpha=0.10, zorder=3.7,
            )
            ax.add_patch(shadow)
            card = FancyBboxPatch(
                (b["x"], b["y"]), b["w"], b["h"],
                boxstyle="round,pad=0.1,rounding_size=0.9",
                facecolor=th["audience_hub"], edgecolor=th["audience_hub_dark"],
                linewidth=2.2, zorder=4.0,
            )
            ax.add_patch(card)
            cx = b["x"] + b["w"] / 2.0
            ax.text(
                cx, b["cy"] + 3.25, f"★ 头号入度枢纽 · {a['node_id']}",
                ha="center", va="center", fontsize=8.6, fontweight="bold",
                color=th["hub_badge_text"], zorder=5.0,
            )
            ax.text(
                cx, b["cy"] + 0.15, a["label"],
                ha="center", va="center", fontsize=11.0, fontweight="bold",
                color="#FFFFFF", zorder=5.0,
            )
            ax.text(
                cx, b["cy"] - 3.15,
                f"核心入度 k_in = {a['core_in']}（汇聚 {a['coverage_pct']:.1f}% 线索）",
                ha="center", va="center", fontsize=8.4, color=th["aud_sub_text"], zorder=5.0,
            )
        else:
            card = FancyBboxPatch(
                (b["x"], b["y"]), b["w"], b["h"],
                boxstyle="round,pad=0.1,rounding_size=0.9",
                facecolor=th["audience_soft"], edgecolor=th["audience_border"],
                linewidth=1.4, zorder=4.0,
            )
            ax.add_patch(card)
            cx = b["x"] + b["w"] / 2.0
            ax.text(
                cx, b["cy"] + 3.20, f"{a['node_id']} · 受众画像",
                ha="center", va="center", fontsize=8.4, fontweight="bold",
                color=th["audience_hub"], zorder=5.0,
            )
            ax.text(
                cx, b["cy"] + 0.15, a["label"],
                ha="center", va="center", fontsize=10.2, fontweight="bold",
                color="#1F2937", zorder=5.0,
            )
            ax.text(
                cx, b["cy"] - 3.10,
                f"入度 k_in = {a['core_in']}（汇聚 {a['coverage_pct']:.1f}% 线索）",
                ha="center", va="center", fontsize=8.2, color="#4B5563", zorder=5.0,
            )

    # 6d. 第4列：实证依据
    for e in evidences:
        b = boxes[e["node_id"]]
        card = FancyBboxPatch(
            (b["x"], b["y"]), b["w"], b["h"],
            boxstyle="round,pad=0.06,rounding_size=0.6",
            facecolor="#F8FAFC", edgecolor="#CBD5E1",
            linewidth=1.0, zorder=4.0,
        )
        ax.add_patch(card)
        # 左侧竖向色条
        accent = FancyBboxPatch(
            (b["x"] + 0.12, b["y"] + 0.45), 0.36, b["h"] - 0.90,
            boxstyle="round,pad=0.01,rounding_size=0.15",
            facecolor="#94A3B8", edgecolor="none", zorder=4.5,
        )
        ax.add_patch(accent)
        short_ref = shorten_table_ref(e["evidence_table"])
        dy_line = 1.18 if n_rows <= 10 else 1.08
        lbl_fs = 8.35 if len(e["label"]) <= 26 else 7.65
        ax.text(
            b["x"] + 0.85, b["cy"] + dy_line, f"{e['node_id']}  ·  {short_ref}",
            ha="left", va="center", fontsize=7.45, fontweight="bold",
            color="#64748B", zorder=5.0,
        )
        ax.text(
            b["x"] + 0.85, b["cy"] - dy_line, e["label"],
            ha="left", va="center", fontsize=lbl_fs, fontweight="normal",
            color="#1E293B", zorder=5.0,
        )

    # 7. 底部图例条与来源注释
    legend_bg = FancyBboxPatch(
        (1.4, 2.7), 97.2, 3.4,
        boxstyle="round,pad=0.08,rounding_size=0.6",
        facecolor="#F8FAFC", edgecolor="#E2E8F0", linewidth=0.9, zorder=3.0,
    )
    ax.add_patch(legend_bg)

    ly = 4.4
    # 图例项 1：枢纽节点
    ax.add_patch(
        FancyBboxPatch(
            (2.8, ly - 0.75), 1.8, 1.5,
            boxstyle="round,pad=0.02,rounding_size=0.3",
            facecolor=th["primary"], edgecolor=th["primary_dark"], lw=1.2, zorder=4,
        )
    )
    ax.text(5.2, ly, "实心高亮卡片：头号出度/入度枢纽", ha="left", va="center", fontsize=8.5, color="#334155", zorder=4)

    # 图例项 2：约束实线
    ax.annotate(
        "", xy=(25.5, ly), xytext=(22.3, ly),
        arrowprops=dict(arrowstyle="-|>", color=th["edge_constraint_hub"], lw=1.8), zorder=4,
    )
    ax.text(26.1, ly, "实线（约束）：媒介成因 → 用词特征（枢纽连线加粗）", ha="left", va="center", fontsize=8.5, color="#334155", zorder=4)

    # 图例项 3：折射实线
    ax.annotate(
        "", xy=(54.0, ly), xytext=(50.8, ly),
        arrowprops=dict(arrowstyle="-|>", color=th["edge_reflect_hub"], lw=1.8), zorder=4,
    )
    ax.text(54.6, ly, "实线（折射）：用词特征 → 受众画像（枢纽连线加粗）", ha="left", va="center", fontsize=8.5, color="#334155", zorder=4)

    # 图例项 4：依据虚线
    ax.plot([79.0, 81.8], [ly, ly], linestyle=(0, (3.2, 2.5)), color="#94A3B8", lw=1.1, zorder=4)
    ax.plot([81.8], [ly], marker=">", markersize=4.0, color="#94A3B8", zorder=4)
    ax.text(82.5, ly, "水平虚线（依据）：锚定实测数据", ha="left", va="center", fontsize=8.5, color="#475569", zorder=4)

    # 右侧阶段标签小说明 + 底注
    if theme_key == "novel":
        footnote = (
            "注：核心因果连边为基于阶段一、二实测数据的归纳归因（非算法因果发现），受众层为文本隐含受众预设；"
            "右侧「一」「二」「一+二」标示来源阶段，水平虚线仅作锚定不计核心度数，已通过 DAG 无环与零孤立校验。"
        )
    else:
        footnote = (
            "注：核心因果连边为基于阶段一、二实测数据的归纳归因（非算法因果发现），受众层为文本隐含受众预设，"
            "GC4/GA4 为游戏分层专项节点；水平虚线仅作锚定不计核心度数，已通过 DAG 无环与零孤立校验。"
        )
    ax.text(
        50.0, 1.25, footnote,
        ha="center", va="center", fontsize=8.0, color="#64748B",
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.subplots_adjust(left=0.005, right=0.995, top=0.995, bottom=0.005)
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


def draw_hub_comparison_png(
    t62_rows: List[Dict[str, str]],
    out_path: Path,
) -> None:
    """绘制图6-3：双媒介核心枢纽节点出度（媒介成因）与入度（受众画像）对比 300 DPI 高清图。"""
    novel_causes = [r for r in t62_rows if "小说" in r["媒介语料"] and r["节点类型"] == "媒介成因"]
    game_causes = [r for r in t62_rows if "游戏" in r["媒介语料"] and r["节点类型"] == "媒介成因"]
    novel_auds = [r for r in t62_rows if "小说" in r["媒介语料"] and r["节点类型"] == "受众画像"]
    game_auds = [r for r in t62_rows if "游戏" in r["媒介语料"] and r["节点类型"] == "受众画像"]

    for grp in (novel_causes, game_causes, novel_auds, game_auds):
        grp.sort(key=lambda r: (int(r["排行"]), r["节点ID"]))

    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(18.0, 8.2), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    # 顶部标题与结论副标题
    fig.text(
        0.5, 0.946,
        "图6-3  双媒介归因图谱核心枢纽节点出度（媒介成因）与入度（受众画像）排行对比",
        ha="center", va="center", fontsize=16.5, fontweight="bold", color="#1B263B",
    )
    fig.text(
        0.5, 0.898,
        "结论 1（左）：载体形态与交互约束覆盖特征最广（NC1 60.0% vs GC1 63.6%）   ｜   "
        "结论 2（右）：隐含受众预设线索集中于核心维度（NA1 60.0% vs GA1 63.6%）",
        ha="center", va="center", fontsize=10.3, color="#475569",
    )

    # 纵轴位置：上方4条为小说，中间虚线分隔，下方4条为游戏
    y_novel = [8.2, 7.1, 6.0, 4.9]
    y_game = [3.0, 1.9, 0.8, -0.3]
    y_all = y_novel + y_game

    novel_shades_cause = ["#8C2D19", "#BC5D43", "#CE7E66", "#DC9B87"]
    game_shades_cause = ["#1D4E89", "#467BB7", "#6B9CD2", "#90B8E4"]
    novel_shades_aud = ["#6D2E46", "#9D556F", "#B6768D", "#CA96A8"]
    game_shades_aud = ["#155A6C", "#3A8194", "#63A3B3", "#8BBEC9"]

    def plot_panel(
        ax: plt.Axes,
        n_rows: List[Dict[str, str]],
        g_rows: List[Dict[str, str]],
        n_colors: List[str],
        g_colors: List[str],
        panel_title: str,
        x_label: str,
        hub_tag_prefix: str,
    ) -> None:
        ax.set_facecolor("#FFFFFF")
        all_rows = n_rows + g_rows
        all_colors = n_colors + g_colors

        vals = [int(r["核心度数"]) for r in all_rows]
        pcts = [float(r["特征覆盖/线索占比(%)"]) for r in all_rows]
        ylabels = [f"[{r['节点ID']}] {r['节点名称']}" for r in all_rows]
        is_hubs = [int(r["排行"]) == 1 for r in all_rows]
        stages = [r["关联实证阶段"] for r in all_rows]

        # 浅色分组底带增强可读性
        ax.axhspan(4.35, 9.25, facecolor="#FDF7F5", alpha=0.55, zorder=0)
        ax.axhspan(-0.85, 3.95, facecolor="#F3F8FD", alpha=0.55, zorder=0)
        ax.axhline(4.15, color="#CBD5E1", linestyle="--", linewidth=1.1, zorder=1)

        # 分组小标题（靠右对齐在背景带上方，绝不与条形或标签重叠）
        ax.text(
            10.45, 8.92, "《猎魔人》小说（基数：10项用词特征）",
            ha="right", va="center", fontsize=9.3, fontweight="bold", color=NOVEL_PRIMARY, zorder=3,
        )
        ax.text(
            10.45, 3.66, "《巫师3：狂猎》游戏（基数：11项用词特征）",
            ha="right", va="center", fontsize=9.3, fontweight="bold", color=GAME_PRIMARY, zorder=3,
        )

        bars = ax.barh(
            y_all, vals, height=0.64, color=all_colors, edgecolor="none", zorder=3,
        )
        # 头号枢纽加粗描边
        for bar, hub, col in zip(bars, is_hubs, all_colors):
            if hub:
                bar.set_edgecolor("#1E293B")
                bar.set_linewidth(1.3)

        for y_pos, val, pct, hub, col, stg in zip(y_all, vals, pcts, is_hubs, all_colors, stages):
            cross_mark = "跨阶段" if "+" in stg else "阶段一"
            if hub:
                txt = f" {val} ({pct:.1f}%)  ★{hub_tag_prefix}"
                ax.text(
                    val + 0.12, y_pos, txt,
                    ha="left", va="center", fontsize=9.3, fontweight="bold", color=col, zorder=4,
                )
            else:
                txt = f" {val} ({pct:.1f}%) · {cross_mark}"
                ax.text(
                    val + 0.12, y_pos, txt,
                    ha="left", va="center", fontsize=8.7, color="#334155", zorder=4,
                )

        ax.set_yticks(y_all)
        ax.set_yticklabels(ylabels, fontsize=9.5, color="#1E293B")
        for tick_lbl, hub, r in zip(ax.get_yticklabels(), is_hubs, all_rows):
            if hub:
                tick_lbl.set_fontweight("bold")
                tick_lbl.set_color(NOVEL_PRIMARY if "小说" in r["媒介语料"] else GAME_PRIMARY)

        ax.set_xlim(0, 10.75)
        ax.set_ylim(-0.95, 9.35)
        ax.set_xticks(range(0, 9))
        ax.set_xlabel(x_label, fontsize=10.2, fontweight="bold", color="#334155", labelpad=8)
        ax.set_title(panel_title, fontsize=12.2, fontweight="bold", color="#1B263B", pad=12)

        ax.grid(axis="x", linestyle=":", color="#CBD5E1", alpha=0.8, zorder=1)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#94A3B8")
        ax.spines["bottom"].set_color("#94A3B8")
        ax.tick_params(axis="y", length=0, pad=6)
        ax.tick_params(axis="x", labelsize=9.2, colors="#475569")

    plot_panel(
        ax_l,
        novel_causes,
        game_causes,
        novel_shades_cause,
        game_shades_cause,
        "A. 媒介成因出度排行（特征覆盖排行 · 结论1）",
        "核心出度 k_out（覆盖用词特征项数）",
        "出度首位",
    )
    plot_panel(
        ax_r,
        novel_auds,
        game_auds,
        novel_shades_aud,
        game_shades_aud,
        "B. 受众画像入度排行（汇聚文本线索排行 · 结论2）",
        "核心入度 k_in（汇聚文本线索项数）",
        "入度首位",
    )

    plt.subplots_adjust(left=0.175, right=0.975, top=0.822, bottom=0.132, wspace=0.52)

    fig.text(
        0.5, 0.032,
        "注：核心连边为基于阶段一、二实测特征的归纳汇总（非算法因果发现），受众节点为文本隐含受众预设，GC4/GA4 为专项细分节点；星标为各媒介首位出度/入度节点。",
        ha="center", va="center", fontsize=8.8, color="#64748B",
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)


# =============================================================================
# 二、ECharts 交互图表配置构建（图6-1、图6-2、图6-3）
# =============================================================================


def build_echarts_graph_option(
    model: Dict[str, Any],
    theme_key: str,
    fig_no: str,
) -> Dict[str, Any]:
    """生成四列分层有向因果归因图谱的 ECharts 5 Option（开启邻接高亮与完整悬停明细）。"""
    th = THEMES[theme_key]
    causes = model["causes"]
    features = model["features"]
    audiences = model["audiences"]
    evidences = model["evidences"]
    node_map = model["node_map"]
    st = model["stats"]

    n_rows = len(features)
    # 逻辑坐标系（ECharts layout: 'none'，原点左上角，y向下增大）
    x_cols = [115, 425, 735, 1072]
    y_top, y_bot = 82, 650 if n_rows <= 10 else 695
    y_step = (y_bot - y_top) / (n_rows - 1)
    y_bigs = [148, 294, 440, 586] if n_rows <= 10 else [158, 314, 470, 626]

    categories = [
        {"name": "媒介成因", "itemStyle": {"color": th["primary"]}},
        {"name": "用词特征", "itemStyle": {"color": th["feature_tag"]}},
        {"name": "受众画像", "itemStyle": {"color": th["audience_hub"]}},
        {"name": "实证依据", "itemStyle": {"color": "#64748B"}},
    ]

    e_nodes: List[Dict[str, Any]] = []

    # Col 1: 媒介成因
    for idx, c in enumerate(causes):
        is_hub = c["is_hub"]
        if is_hub:
            label_text = f"{{hub|★ 头号枢纽 · {c['node_id']}}}\n{{titleW|{c['label']}}}\n{{subW|k_out={c['core_out']} ({c['coverage_pct']:.1f}%)}}"
            item_style = {
                "color": th["primary"],
                "borderColor": th["primary_dark"],
                "borderWidth": 2.6,
                "shadowBlur": 12,
                "shadowColor": "rgba(0,0,0,0.16)",
            }
        else:
            label_text = f"{{idC|{c['node_id']} · 媒介成因}}\n{{titleD|{c['label']}}}\n{{subD|k_out={c['core_out']} ({c['coverage_pct']:.1f}%)}}"
            item_style = {
                "color": th["primary_soft"],
                "borderColor": th["primary"],
                "borderWidth": 1.6,
            }
        e_nodes.append({
            "id": c["node_id"],
            "name": c["node_id"],
            "x": x_cols[0],
            "y": y_bigs[idx],
            "category": 0,
            "symbol": "roundRect",
            "symbolSize": [196, 68],
            "itemStyle": item_style,
            "label": {"show": True, "formatter": label_text},
            "meta": c,
        })

    # Col 2: 用词特征
    for idx, f in enumerate(features):
        y_pos = round(y_top + idx * y_step, 1)
        stag = short_stage_tag(f["stage_source"])
        label_text = f"{{tagF|{f['node_id']}}} {{feat|{f['label']}}} {{stg|[{stag}]}}"
        e_nodes.append({
            "id": f["node_id"],
            "name": f["node_id"],
            "x": x_cols[1],
            "y": y_pos,
            "category": 1,
            "symbol": "roundRect",
            "symbolSize": [242, 38],
            "itemStyle": {
                "color": "#FFFFFF",
                "borderColor": th["feature_border"],
                "borderWidth": 1.4,
            },
            "label": {"show": True, "formatter": label_text},
            "meta": f,
        })

    # Col 3: 受众画像
    for idx, a in enumerate(audiences):
        is_hub = a["is_hub"]
        if is_hub:
            label_text = f"{{hub|★ 头号枢纽 · {a['node_id']}}}\n{{titleW|{a['label']}}}\n{{subW|k_in={a['core_in']} ({a['coverage_pct']:.1f}%)}}"
            item_style = {
                "color": th["audience_hub"],
                "borderColor": th["audience_hub_dark"],
                "borderWidth": 2.6,
                "shadowBlur": 12,
                "shadowColor": "rgba(0,0,0,0.16)",
            }
        else:
            label_text = f"{{idA|{a['node_id']} · 受众画像}}\n{{titleD|{a['label']}}}\n{{subD|k_in={a['core_in']} ({a['coverage_pct']:.1f}%)}}"
            item_style = {
                "color": th["audience_soft"],
                "borderColor": th["audience_border"],
                "borderWidth": 1.6,
            }
        e_nodes.append({
            "id": a["node_id"],
            "name": a["node_id"],
            "x": x_cols[2],
            "y": y_bigs[idx],
            "category": 2,
            "symbol": "roundRect",
            "symbolSize": [196, 68],
            "itemStyle": item_style,
            "label": {"show": True, "formatter": label_text},
            "meta": a,
        })

    # Col 4: 实证依据（同行水平对齐）
    for idx, e in enumerate(evidences):
        y_pos = round(y_top + idx * y_step, 1)
        ref_short = shorten_table_ref(e["evidence_table"])
        label_text = f"{{evId|{e['node_id']} · {ref_short}}}\n{{evVal|{e['label']}}}"
        e_nodes.append({
            "id": e["node_id"],
            "name": e["node_id"],
            "x": x_cols[3],
            "y": y_pos,
            "category": 3,
            "symbol": "roundRect",
            "symbolSize": [286, 42],
            "itemStyle": {
                "color": "#F8FAFC",
                "borderColor": "#CBD5E1",
                "borderWidth": 1.1,
            },
            "label": {"show": True, "formatter": label_text},
            "meta": e,
        })

    pos_y = {n["id"]: n["y"] for n in e_nodes}

    # 连边
    e_links: List[Dict[str, Any]] = []
    for r in model["rels"]:
        u, v = r["source"], r["target"]
        dy = pos_y[v] - pos_y[u]
        if r["rel_short"] == "约束":
            is_hub = node_map[u]["is_hub"]
            curv = 0.09 if dy > 15 else (-0.09 if dy < -15 else 0.03)
            line_style = {
                "color": th["edge_constraint_hub"] if is_hub else th["edge_constraint"],
                "width": 2.3 if is_hub else 1.3,
                "opacity": 0.78 if is_hub else 0.45,
                "curveness": curv,
            }
            sym_size = [0, 8]
        elif r["rel_short"] == "折射":
            is_hub = node_map[v]["is_hub"]
            curv = 0.09 if dy > 15 else (-0.09 if dy < -15 else 0.03)
            line_style = {
                "color": th["edge_reflect_hub"] if is_hub else th["edge_reflect"],
                "width": 2.2 if is_hub else 1.3,
                "opacity": 0.76 if is_hub else 0.44,
                "curveness": curv,
            }
            sym_size = [0, 8]
        else:
            # 依据边：水平细虚线
            line_style = {
                "color": "#94A3B8",
                "width": 1.1,
                "type": "dashed",
                "opacity": 0.36,
                "curveness": 0,
            }
            sym_size = [0, 6]

        e_links.append({
            "source": u,
            "target": v,
            "symbol": ["none", "arrow"],
            "symbolSize": sym_size,
            "lineStyle": line_style,
            "meta": {
                "rel_id": r["rel_id"],
                "rel_type": r["rel_type"],
                "rel_short": r["rel_short"],
                "layer_scope": r["layer_scope"],
                "source_label": f"[{u}] {node_map[u]['label']}",
                "target_label": f"[{v}] {node_map[v]['label']}",
                "rationale": r["rationale"],
            },
        })

    # 顶部分列提示文字（放在坐标系内作为图内标题条）
    hc = model["head_cause"]
    ha = model["head_audience"]
    title_text = (
        f"{fig_no} 《猎魔人》小说用词差异四层因果归因图谱"
        if theme_key == "novel"
        else f"{fig_no} 《巫师3：狂猎》游戏用词差异四层因果归因图谱"
    )
    subtext = (
        f"{st['n_total']} 节点（{st['n_cause']}成因 / {st['n_feat']}特征 / {st['n_aud']}画像 / {st['n_evid']}实证）｜ "
        f"{st['l_total']} 条边（核心因果 {st['l_core']} 条）｜ "
        f"头号成因：{hc['node_id']}（出度 {hc['core_out']}，{hc['coverage_pct']:.1f}%）｜ "
        f"头号画像：{ha['node_id']}（入度 {ha['core_in']}，{ha['coverage_pct']:.1f}%）"
    )

    option: Dict[str, Any] = {
        "backgroundColor": "#FFFFFF",
        "title": {
            "text": title_text,
            "subtext": subtext,
            "left": "center",
            "top": 6,
            "textStyle": {"fontSize": 16, "fontWeight": "bold", "color": "#1B263B"},
            "subtextStyle": {"fontSize": 11.5, "color": "#5C6773"},
        },
        "legend": {
            "top": 52,
            "left": "center",
            "itemWidth": 14,
            "itemHeight": 10,
            "textStyle": {"fontSize": 12, "color": "#334155"},
            "data": ["媒介成因", "用词特征", "受众画像", "实证依据"],
        },
        "tooltip": {
            "trigger": "item",
            "confine": True,
            "backgroundColor": "rgba(255,255,255,0.97)",
            "borderColor": th["primary"],
            "borderWidth": 1,
            "padding": [10, 14],
            "textStyle": {"color": "#1F2937", "fontSize": 12.5},
            "extraCssText": "max-width:400px; white-space:normal; line-height:1.65; box-shadow:0 4px 16px rgba(0,0,0,0.12);",
        },
        "series": [
            {
                "name": th["name"],
                "type": "graph",
                "layout": "none",
                "roam": True,
                "scaleLimit": {"min": 0.6, "max": 2.4},
                "top": 86,
                "bottom": 18,
                "left": 36,
                "right": 56,
                "categories": categories,
                "data": e_nodes,
                "links": e_links,
                "edgeSymbol": ["none", "arrow"],
                "edgeSymbolSize": [0, 8],
                "label": {
                    "show": True,
                    "position": "inside",
                    "rich": {
                        "hub": {"fontSize": 10, "fontWeight": "bold", "color": th["hub_badge_text"], "lineHeight": 16},
                        "titleW": {"fontSize": 12.5, "fontWeight": "bold", "color": "#FFFFFF", "lineHeight": 20},
                        "subW": {"fontSize": 10.5, "color": th["hub_sub_text"], "lineHeight": 16},
                        "idC": {"fontSize": 10, "fontWeight": "bold", "color": th["primary"], "lineHeight": 16},
                        "idA": {"fontSize": 10, "fontWeight": "bold", "color": th["audience_hub"], "lineHeight": 16},
                        "titleD": {"fontSize": 12, "fontWeight": "bold", "color": "#1F2937", "lineHeight": 20},
                        "subD": {"fontSize": 10.5, "color": "#4B5563", "lineHeight": 16},
                        "tagF": {
                            "fontSize": 10, "fontWeight": "bold", "color": "#FFFFFF",
                            "backgroundColor": th["feature_tag"], "borderRadius": 3, "padding": [2, 5],
                        },
                        "feat": {"fontSize": 11.5, "fontWeight": "bold", "color": "#1E293B", "padding": [0, 3]},
                        "stg": {"fontSize": 9.5, "color": "#64748B"},
                        "evId": {"fontSize": 9.5, "fontWeight": "bold", "color": "#64748B", "lineHeight": 15, "align": "left"},
                        "evVal": {"fontSize": 10.0, "color": "#1E293B", "lineHeight": 16, "align": "left"},
                    },
                },
                "emphasis": {
                    "focus": "adjacency",
                    "lineStyle": {"width": 3.2, "opacity": 1.0},
                },
                "blur": {
                    "itemStyle": {"opacity": 0.16},
                    "lineStyle": {"opacity": 0.05},
                    "label": {"opacity": 0.25},
                },
            }
        ],
    }
    return option


def build_echarts_hub_options(t62_rows: List[Dict[str, str]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """生成图6-3（双媒介核心枢纽度对比）左右双面板 ECharts Option。"""
    novel_causes = sorted(
        [r for r in t62_rows if "小说" in r["媒介语料"] and r["节点类型"] == "媒介成因"],
        key=lambda r: (int(r["排行"]), r["节点ID"]),
    )
    game_causes = sorted(
        [r for r in t62_rows if "游戏" in r["媒介语料"] and r["节点类型"] == "媒介成因"],
        key=lambda r: (int(r["排行"]), r["节点ID"]),
    )
    novel_auds = sorted(
        [r for r in t62_rows if "小说" in r["媒介语料"] and r["节点类型"] == "受众画像"],
        key=lambda r: (int(r["排行"]), r["节点ID"]),
    )
    game_auds = sorted(
        [r for r in t62_rows if "游戏" in r["媒介语料"] and r["节点类型"] == "受众画像"],
        key=lambda r: (int(r["排行"]), r["节点ID"]),
    )

    def make_bar_option(
        n_rows: List[Dict[str, str]],
        g_rows: List[Dict[str, str]],
        n_cols: List[str],
        g_cols: List[str],
        title: str,
        x_name: str,
        hub_tag: str,
    ) -> Dict[str, Any]:
        # ECharts yAxis category 默认自下而上，故反转顺序使小说排行1在最上方
        ordered_rows = list(reversed(g_rows)) + list(reversed(n_rows))
        ordered_cols = list(reversed(g_cols)) + list(reversed(n_cols))

        y_cats = [f"[{r['节点ID']}] {r['节点名称']}" for r in ordered_rows]
        data_items = []
        for r, col in zip(ordered_rows, ordered_cols):
            val = int(r["核心度数"])
            pct = float(r["特征覆盖/线索占比(%)"])
            is_hub = int(r["排行"]) == 1
            data_items.append({
                "value": val,
                "itemStyle": {
                    "color": col,
                    "borderColor": "#1E293B" if is_hub else "transparent",
                    "borderWidth": 1.6 if is_hub else 0,
                    "borderRadius": [0, 4, 4, 0],
                },
                "label": {
                    "show": True,
                    "position": "right",
                    "formatter": f"{val} ({pct:.1f}%) ★" if is_hub else f"{val} ({pct:.1f}%)",
                    "fontWeight": "bold" if is_hub else "normal",
                    "color": col if is_hub else "#334155",
                    "fontSize": 11.5 if is_hub else 11,
                },
                "meta": r,
            })

        return {
            "backgroundColor": "#FFFFFF",
            "title": {
                "text": title,
                "left": "center",
                "top": 6,
                "textStyle": {"fontSize": 14, "fontWeight": "bold", "color": "#1B263B"},
            },
            "tooltip": {
                "trigger": "item",
                "confine": True,
                "backgroundColor": "rgba(255,255,255,0.97)",
                "borderColor": "#94A3B8",
                "borderWidth": 1,
                "padding": [10, 14],
                "textStyle": {"color": "#1F2937", "fontSize": 12.5},
                "extraCssText": "max-width:380px; white-space:normal; line-height:1.65; box-shadow:0 4px 16px rgba(0,0,0,0.12);",
            },
            "grid": {"left": 188, "right": 96, "top": 48, "bottom": 42},
            "xAxis": {
                "type": "value",
                "name": x_name,
                "nameLocation": "middle",
                "nameGap": 26,
                "nameTextStyle": {"fontSize": 11.5, "fontWeight": "bold", "color": "#475569"},
                "max": 9,
                "interval": 1,
                "splitLine": {"lineStyle": {"type": "dashed", "color": "#E2E8F0"}},
            },
            "yAxis": {
                "type": "category",
                "data": y_cats,
                "axisLine": {"lineStyle": {"color": "#94A3B8"}},
                "axisTick": {"show": False},
                "axisLabel": {"fontSize": 11.5, "color": "#1E293B"},
            },
            "series": [
                {
                    "name": hub_tag,
                    "type": "bar",
                    "barWidth": 24,
                    "data": data_items,
                    "markLine": {
                        "silent": True,
                        "symbol": "none",
                        "lineStyle": {"type": "dashed", "color": "#94A3B8", "width": 1.2},
                        "label": {"show": False},
                        "data": [{"yAxis": 3.5}],
                    },
                }
            ],
        }

    opt_left = make_bar_option(
        novel_causes,
        game_causes,
        ["#8C2D19", "#BC5D43", "#CE7E66", "#DC9B87"],
        ["#1D4E89", "#467BB7", "#6B9CD2", "#90B8E4"],
        "A. 媒介成因出度排行（特征覆盖排行 · 结论1）",
        "核心出度 k_out（覆盖用词特征项数）",
        "核心覆盖出度",
    )
    opt_right = make_bar_option(
        novel_auds,
        game_auds,
        ["#6D2E46", "#9D556F", "#B6768D", "#CA96A8"],
        ["#155A6C", "#3A8194", "#63A3B3", "#8BBEC9"],
        "B. 受众画像入度排行（汇聚文本线索排行 · 结论2）",
        "核心入度 k_in（汇聚文本线索项数）",
        "核心汇聚入度",
    )
    return opt_left, opt_right


# =============================================================================
# 三、HTML 页面生成器（独立单图 + 00_全部交互图表总览）
# =============================================================================

GRAPH_TOOLTIP_JS = r"""
function formatGraphTooltip(p) {
  if (p.dataType === 'node') {
    const m = (p.data && p.data.meta) || {};
    let degLine = '';
    if (m.node_type === '媒介成因') {
      degLine = `<div><b>核心出度：</b>k_out = <b>${m.core_out}</b>（覆盖 ${m.coverage_pct}% 特征）${m.is_hub ? ' <span style="color:#8C2D19;font-weight:700;">★ 出度首位</span>' : ''}</div>`;
    } else if (m.node_type === '受众画像') {
      degLine = `<div><b>核心入度：</b>k_in = <b>${m.core_in}</b>（汇聚 ${m.coverage_pct}% 文本线索）${m.is_hub ? ' <span style="color:#1D4E89;font-weight:700;">★ 入度首位</span>' : ''}</div>`;
    } else if (m.node_type === '用词特征') {
      degLine = `<div><b>核心连接：</b>受 <b>${m.core_in}</b> 项成因约束 → 折射 <b>${m.core_out}</b> 项受众画像</div>`;
    }
    return `
      <div style="font-size:13.5px;font-weight:700;color:#1B263B;margin-bottom:4px;">[${m.node_id || p.name}] ${m.label || ''}</div>
      <div style="color:#475569;font-size:11.5px;margin-bottom:6px;">层级：<b>${m.node_type || ''}</b> ｜ 媒介：${m.media || ''} ｜ 阶段：${m.stage_source || ''}</div>
      ${degLine}
      <div><b>表号出处：</b>${m.evidence_table || ''}</div>
      <div><b>实测指标：</b><span style="color:#0F172A;font-weight:600;">${m.metric_value || ''}</span></div>
      <div style="margin-top:5px;padding-top:5px;border-top:1px dashed #E2E8F0;color:#334155;">${m.detail || m.summary || ''}</div>
    `;
  }
  if (p.dataType === 'edge') {
    const m = (p.data && p.data.meta) || {};
    return `
      <div style="font-size:13px;font-weight:700;color:#1B263B;margin-bottom:4px;">${m.rel_id || ''} · ${m.rel_type || ''}</div>
      <div style="font-size:12px;color:#334155;margin-bottom:5px;"><b>${m.source_label || ''}</b> → <b>${m.target_label || ''}</b></div>
      <div style="font-size:11.5px;color:#64748B;margin-bottom:5px;">归属层级：${m.layer_scope || ''}</div>
      <div style="padding-top:5px;border-top:1px dashed #E2E8F0;color:#1F2937;"><b>判定依据：</b>${m.rationale || ''}</div>
    `;
  }
  return '';
}
"""

BAR_TOOLTIP_JS = r"""
function formatHubBarTooltip(p) {
  const m = (p.data && p.data.meta) || {};
  return `
    <div style="font-size:13.5px;font-weight:700;color:#1B263B;margin-bottom:4px;">[${m['节点ID'] || ''}] ${m['节点名称'] || ''}</div>
    <div style="font-size:11.5px;color:#475569;margin-bottom:5px;">${m['媒介语料'] || ''} ｜ ${m['节点类型'] || ''} ｜ 第 <b>${m['排行'] || ''}</b> 名</div>
    <div><b>${m['核心度数类型'] || '核心度数'}：</b><b>${m['核心度数'] || ''}</b>（占比 <b>${m['特征覆盖/线索占比(%)'] || ''}%</b>）</div>
    <div><b>关联阶段：</b>${m['跨阶段线索说明'] || m['关联实证阶段'] || ''}</div>
    <div style="margin-top:5px;padding-top:5px;border-top:1px dashed #E2E8F0;color:#334155;"><b>关联用词特征：</b>${m['关联用词特征列表'] || ''}</div>
  `;
}
"""


def write_standalone_graph_html(
    filename: str,
    page_title: str,
    option: Dict[str, Any],
    caption: str,
    note: str,
    height: int = 760,
) -> None:
    opt_json = json.dumps(option, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{page_title}</title>
  <script src="echarts.min.js"></script>
  <style>
    body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; background: #ffffff; color: #222; margin: 20px auto; max-width: 1360px; padding: 0 16px 32px; }}
    .panel {{ border: 1px solid #e6e8ec; border-radius: 10px; padding: 14px 14px 10px; background: #fff; box-shadow: 0 1px 6px rgba(0,0,0,0.03); }}
    .toolbar {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; padding: 4px 10px 8px; border-bottom: 1px solid #f1f5f9; margin-bottom: 6px; font-size: 12.5px; color: #475569; }}
    .toolbar button {{ background: #f8fafc; border: 1px solid #cbd5e1; color: #1e293b; border-radius: 6px; padding: 4px 10px; font-size: 12px; cursor: pointer; }}
    .toolbar button:hover {{ background: #e2e8f0; }}
    .chart-box {{ width: 100%; height: {height}px; }}
    .fig-caption {{ text-align: center; font-size: 14.5px; font-weight: 600; color: #1b263b; margin-top: 14px; line-height: 1.5; }}
    .fig-note {{ text-align: center; font-size: 12.5px; color: #5c6773; margin-top: 6px; line-height: 1.6; }}
  </style>
</head>
<body>
  <div class="panel">
    <div class="toolbar">
      <span>交互提示：悬停任意节点自动高亮一阶邻接因果链并淡化其余节点；悬停连边可查看完整判定依据；滚轮可缩放画布。</span>
      <div>
        <button id="btnReset">重置视角</button>
      </div>
    </div>
    <div id="graphChart" class="chart-box"></div>
  </div>
  <div class="fig-caption">{caption}</div>
  <div class="fig-note">{note}</div>
  <script>
    {GRAPH_TOOLTIP_JS}
    const ch = echarts.init(document.getElementById('graphChart'));
    const opt = {opt_json};
    opt.tooltip.formatter = formatGraphTooltip;
    ch.setOption(opt);
    document.getElementById('btnReset').addEventListener('click', () => ch.setOption(opt, true));
    window.addEventListener('resize', () => ch.resize());
  </script>
</body>
</html>
"""
    (OUT_HTML_DIR / filename).write_text(html, encoding="utf-8")


def write_standalone_hub_html(
    filename: str,
    page_title: str,
    opt_left: Dict[str, Any],
    opt_right: Dict[str, Any],
    caption: str,
    note: str,
) -> None:
    left_json = json.dumps(opt_left, ensure_ascii=False)
    right_json = json.dumps(opt_right, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{page_title}</title>
  <script src="echarts.min.js"></script>
  <style>
    body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; background: #ffffff; color: #222; margin: 24px auto; max-width: 1320px; padding: 0 16px 32px; }}
    .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
    .panel {{ border: 1px solid #e6e8ec; border-radius: 10px; padding: 14px 12px 10px; background: #fff; box-shadow: 0 1px 6px rgba(0,0,0,0.03); }}
    .chart-box {{ width: 100%; height: 470px; }}
    .fig-caption {{ text-align: center; font-size: 14.5px; font-weight: 600; color: #1b263b; margin-top: 14px; line-height: 1.5; }}
    .fig-note {{ text-align: center; font-size: 12.5px; color: #5c6773; margin-top: 6px; line-height: 1.6; }}
    @media (max-width: 960px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <div class="grid-2">
    <div class="panel"><div id="cLeft" class="chart-box"></div></div>
    <div class="panel"><div id="cRight" class="chart-box"></div></div>
  </div>
  <div class="fig-caption">{caption}</div>
  <div class="fig-note">{note}</div>
  <script>
    {BAR_TOOLTIP_JS}
    const charts = [];
    (() => {{
      const ch = echarts.init(document.getElementById('cLeft'));
      const opt = {left_json};
      opt.tooltip.formatter = formatHubBarTooltip;
      ch.setOption(opt);
      charts.push(ch);
    }})();
    (() => {{
      const ch = echarts.init(document.getElementById('cRight'));
      const opt = {right_json};
      opt.tooltip.formatter = formatHubBarTooltip;
      ch.setOption(opt);
      charts.push(ch);
    }})();
    window.addEventListener('resize', () => charts.forEach(c => c.resize()));
  </script>
</body>
</html>
"""
    (OUT_HTML_DIR / filename).write_text(html, encoding="utf-8")


def write_overview_html(
    novel_model: Dict[str, Any],
    game_model: Dict[str, Any],
    opt_g1: Dict[str, Any],
    opt_g2: Dict[str, Any],
    opt_h_left: Dict[str, Any],
    opt_h_right: Dict[str, Any],
    t62_rows: List[Dict[str, str]],
) -> None:
    ns = novel_model["stats"]
    gs = game_model["stats"]
    nhc = novel_model["head_cause"]
    nha = novel_model["head_audience"]
    ghc = game_model["head_cause"]
    gha = game_model["head_audience"]

    t62_trs = []
    for r in t62_rows:
        is_hub = int(r["排行"]) == 1
        rank_badge = f"<span class='badge-hub'>★ 第{r['排行']}名</span>" if is_hub else f"第{r['排行']}名"
        t62_trs.append(
            f"<tr>"
            f"<td><b>{r['媒介语料']}</b></td>"
            f"<td>{r['节点类型']}</td>"
            f"<td>{rank_badge}</td>"
            f"<td><b>{r['节点ID']}</b></td>"
            f"<td style='text-align:left;'>{r['节点名称']}</td>"
            f"<td>{r['核心度数类型']}</td>"
            f"<td><b>{r['核心度数']}</b></td>"
            f"<td>{r['特征覆盖/线索占比(%)']}%</td>"
            f"<td>{r['关联实证阶段']}</td>"
            f"<td style='text-align:left;'>{r['跨阶段线索说明']}</td>"
            f"</tr>"
        )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>阶段三：跨媒介用词差异因果归因图谱与核心枢纽交互总览</title>
  <script src="echarts.min.js"></script>
  <style>
    body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; background: #f7f8fa; color: #222; margin: 0; padding: 24px 16px 48px; }}
    .wrap {{ max-width: 1340px; margin: 0 auto; }}
    header {{ text-align: center; margin-bottom: 22px; }}
    header h1 {{ font-size: 22px; margin: 0 0 8px; color: #1b263b; }}
    header p {{ font-size: 13px; color: #555; margin: 0; line-height: 1.6; }}
    .nav-links {{ display: flex; justify-content: center; flex-wrap: wrap; gap: 10px; margin-top: 12px; }}
    .nav-links a {{ text-decoration: none; font-size: 12.5px; color: #1d4e89; background: #fff; border: 1px solid #d7e3f3; padding: 5px 12px; border-radius: 999px; transition: all .15s; }}
    .nav-links a:hover {{ background: #eef5fc; border-color: #1d4e89; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 20px; }}
    .kpi-card {{ background: #fff; border: 1px solid #e6e8ec; border-radius: 9px; padding: 14px 16px; box-shadow: 0 1px 4px rgba(0,0,0,0.03); border-top: 3px solid #6c757d; }}
    .kpi-card.novel {{ border-top-color: #8C2D19; }}
    .kpi-card.game {{ border-top-color: #1D4E89; }}
    .kpi-card.aud-n {{ border-top-color: #6D2E46; }}
    .kpi-card.aud-g {{ border-top-color: #155A6C; }}
    .kpi-label {{ font-size: 12px; color: #64748b; margin-bottom: 5px; }}
    .kpi-val {{ font-size: 18px; font-weight: 700; color: #1b263b; margin-bottom: 4px; }}
    .kpi-sub {{ font-size: 12px; color: #475569; line-height: 1.5; }}
    .card {{ background: #fff; border: 1px solid #e6e8ec; border-radius: 10px; padding: 18px 18px 14px; margin-bottom: 22px; box-shadow: 0 1px 4px rgba(0,0,0,0.03); }}
    .card-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; padding-bottom: 8px; border-bottom: 1px solid #f1f5f9; }}
    .card-head h2 {{ font-size: 15.5px; color: #1b263b; margin: 0; }}
    .card-head .actions {{ display: flex; gap: 8px; align-items: center; }}
    .card-head a, .card-head button {{ font-size: 12px; color: #334155; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 3px 10px; text-decoration: none; cursor: pointer; }}
    .card-head a:hover, .card-head button:hover {{ background: #e2e8f0; }}
    .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
    .sub-panel {{ border: 1px solid #f0f2f5; border-radius: 8px; padding: 8px 8px 4px; }}
    .chart-box {{ width: 100%; }}
    .fig-caption {{ text-align: center; font-size: 14px; font-weight: 600; color: #222; margin-top: 10px; line-height: 1.5; }}
    .fig-note {{ text-align: center; font-size: 12px; color: #5c6773; margin-top: 5px; line-height: 1.55; }}
    table.metrics {{ width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 6px; }}
    table.metrics th, table.metrics td {{ border: 1px solid #e6e8ec; padding: 8px 10px; text-align: center; }}
    table.metrics th {{ background: #f8fafc; color: #1e293b; font-weight: 600; }}
    table.metrics tr:hover {{ background: #fafcff; }}
    .badge-hub {{ display: inline-block; background: #fef3c7; color: #92400e; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 999px; }}
    @media (max-width: 1000px) {{ .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }} .grid-2 {{ grid-template-columns: 1fr; }} }}
    @media (max-width: 600px) {{ .kpi-grid {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>《猎魔人》原著与《巫师3：狂猎》跨媒介用词差异因果归因图谱交互总览</h1>
      <p>阶段三离线交互展板（全部节点、连边与核心枢纽统计均直接源自阶段一、二实证统计表，双图均通过 DAG 无环与零孤立校验）</p>
      <div class="nav-links">
        <a href="图6-1_小说用词差异因果归因图谱.html" target="_blank">打开独立页：图6-1 小说归因图谱 ↗</a>
        <a href="图6-2_游戏用词差异因果归因图谱.html" target="_blank">打开独立页：图6-2 游戏归因图谱 ↗</a>
        <a href="图6-3_双媒介核心枢纽度对比.html" target="_blank">打开独立页：图6-3 核心枢纽对比 ↗</a>
      </div>
    </header>

    <section class="kpi-grid">
      <div class="kpi-card novel">
        <div class="kpi-label">小说出度首位成因（媒介成因出度枢纽）</div>
        <div class="kpi-val">{nhc['node_id']} · 出度 {nhc['core_out']} ({nhc['coverage_pct']:.1f}%)</div>
        <div class="kpi-sub">{nhc['label']}<br/>{ns['n_total']} 节点（{ns['n_cause']}成因/{ns['n_feat']}特征/{ns['n_aud']}画像/{ns['n_evid']}实证）｜ {ns['l_total']} 条边</div>
      </div>
      <div class="kpi-card game">
        <div class="kpi-label">游戏出度首位成因（媒介成因出度枢纽）</div>
        <div class="kpi-val">{ghc['node_id']} · 出度 {ghc['core_out']} ({ghc['coverage_pct']:.1f}%)</div>
        <div class="kpi-sub">{ghc['label']}<br/>{gs['n_total']} 节点（{gs['n_cause']}成因/{gs['n_feat']}特征/{gs['n_aud']}画像/{gs['n_evid']}实证）｜ {gs['l_total']} 条边</div>
      </div>
      <div class="kpi-card aud-n">
        <div class="kpi-label">小说入度首位画像（受众画像入度枢纽）</div>
        <div class="kpi-val">{nha['node_id']} · 入度 {nha['core_in']} ({nha['coverage_pct']:.1f}%)</div>
        <div class="kpi-sub">{nha['label']}<br/>核心因果 {ns['l_core']} 条（约束 {ns['n_constraint']} / 折射 {ns['n_reflect']}）｜ 跨阶段线索</div>
      </div>
      <div class="kpi-card aud-g">
        <div class="kpi-label">游戏入度首位画像（受众画像入度枢纽）</div>
        <div class="kpi-val">{gha['node_id']} · 入度 {gha['core_in']} ({gha['coverage_pct']:.1f}%)</div>
        <div class="kpi-sub">{gha['label']}<br/>核心因果 {gs['l_core']} 条（约束 {gs['n_constraint']} / 折射 {gs['n_reflect']}）｜ 跨阶段线索</div>
      </div>
    </section>

    <section class="card">
      <div class="card-head">
        <h2>图6-1 《猎魔人》原著小说用词差异四层因果归因图谱</h2>
        <div class="actions">
          <button id="resetG1">重置视角</button>
          <a href="图6-1_小说用词差异因果归因图谱.html" target="_blank">全屏打开 ↗</a>
        </div>
      </div>
      <div id="c61" class="chart-box" style="height:720px;"></div>
      <div class="fig-caption">图6-1 《猎魔人》小说用词差异四层因果归因图谱（28 节点、44 条有向边；核心因果 34 条）</div>
      <div class="fig-note">注：核心因果连边为基于阶段一、二实测数据的归纳归因（非算法因果发现），受众层为文本隐含受众预设；悬停节点或连边可查看实证依据与边界说明。</div>
    </section>

    <section class="card">
      <div class="card-head">
        <h2>图6-2 《巫师3：狂猎》游戏用词差异四层因果归因图谱</h2>
        <div class="actions">
          <button id="resetG2">重置视角</button>
          <a href="图6-2_游戏用词差异因果归因图谱.html" target="_blank">全屏打开 ↗</a>
        </div>
      </div>
      <div id="c62" class="chart-box" style="height:760px;"></div>
      <div class="fig-caption">图6-2 《巫师3：狂猎》游戏用词差异四层因果归因图谱（30 节点、45 条有向边；核心因果 34 条）</div>
      <div class="fig-note">注：核心因果连边为基于阶段一、二实测数据的归纳归因（非算法因果发现），受众层为文本隐含受众预设，GC4/GA4 为游戏文本分层专项节点；悬停节点可查看边界说明。</div>
    </section>

    <section class="card">
      <div class="card-head">
        <h2>图6-3 双媒介核心枢纽节点出度（媒介成因）与入度（受众画像）排行对比</h2>
        <div class="actions">
          <a href="图6-3_双媒介核心枢纽度对比.html" target="_blank">全屏打开 ↗</a>
        </div>
      </div>
      <div class="grid-2">
        <div class="sub-panel"><div id="c63L" class="chart-box" style="height:450px;"></div></div>
        <div class="sub-panel"><div id="c63R" class="chart-box" style="height:450px;"></div></div>
      </div>
      <div class="fig-caption">图6-3 双媒介核心枢纽节点出度与入度对比（支撑结论 1 与结论 2）</div>
      <div class="fig-note">注：核心连边为基于阶段一、二实测特征的归纳汇总（非算法因果发现），受众节点为文本隐含受众预设，GC4/GA4 为专项细分节点；悬停任意条形可查看关联特征清单。</div>
    </section>

    <section class="card">
      <div class="card-head">
        <h2>核心枢纽节点出度与入度排行摘要</h2>
      </div>
      <div style="overflow-x:auto;">
        <table class="metrics">
          <thead>
            <tr>
              <th>媒介语料</th><th>节点类型</th><th>排行</th><th>节点 ID</th>
              <th>节点名称</th><th>核心度数类型</th><th>核心度数</th>
              <th>覆盖/线索占比</th><th>关联实证阶段</th><th>跨阶段线索说明</th>
            </tr>
          </thead>
          <tbody>
            {''.join(t62_trs)}
          </tbody>
        </table>
      </div>
    </section>
  </div>
  <script>
    {GRAPH_TOOLTIP_JS}
    {BAR_TOOLTIP_JS}
    const charts = [];

    const opt61 = {json.dumps(opt_g1, ensure_ascii=False)};
    opt61.tooltip.formatter = formatGraphTooltip;
    const ch61 = echarts.init(document.getElementById('c61'));
    ch61.setOption(opt61);
    charts.push(ch61);
    document.getElementById('resetG1').addEventListener('click', () => ch61.setOption(opt61, true));

    const opt62 = {json.dumps(opt_g2, ensure_ascii=False)};
    opt62.tooltip.formatter = formatGraphTooltip;
    const ch62 = echarts.init(document.getElementById('c62'));
    ch62.setOption(opt62);
    charts.push(ch62);
    document.getElementById('resetG2').addEventListener('click', () => ch62.setOption(opt62, true));

    const opt63L = {json.dumps(opt_h_left, ensure_ascii=False)};
    opt63L.tooltip.formatter = formatHubBarTooltip;
    const ch63L = echarts.init(document.getElementById('c63L'));
    ch63L.setOption(opt63L);
    charts.push(ch63L);

    const opt63R = {json.dumps(opt_h_right, ensure_ascii=False)};
    opt63R.tooltip.formatter = formatHubBarTooltip;
    const ch63R = echarts.init(document.getElementById('c63R'));
    ch63R.setOption(opt63R);
    charts.push(ch63R);

    window.addEventListener('resize', () => charts.forEach(c => c.resize()));
  </script>
</body>
</html>
"""
    (OUT_HTML_DIR / "00_全部交互图表总览.html").write_text(html, encoding="utf-8")


def main() -> None:
    OUT_HTML_DIR.mkdir(parents=True, exist_ok=True)
    OUT_HD_DIR.mkdir(parents=True, exist_ok=True)

    # 1. 读取数据
    novel_nodes = read_csv_rows(GRAPH_DIR / "nodes_小说归因.csv")
    novel_rels = read_csv_rows(GRAPH_DIR / "rels_小说归因.csv")
    game_nodes = read_csv_rows(GRAPH_DIR / "nodes_游戏归因.csv")
    game_rels = read_csv_rows(GRAPH_DIR / "rels_游戏归因.csv")
    t62_rows = read_csv_rows(TABLES_DIR / "表6-2_核心枢纽节点出度与入度排行表.csv")

    novel_model = prepare_graph_model(novel_nodes, novel_rels)
    game_model = prepare_graph_model(game_nodes, game_rels)

    # 2. 生成 3 张 300 DPI 高清 PNG
    png_61 = OUT_HD_DIR / "图6-1_小说用词差异因果归因图谱.png"
    png_62 = OUT_HD_DIR / "图6-2_游戏用词差异因果归因图谱.png"
    png_63 = OUT_HD_DIR / "图6-3_双媒介核心枢纽度对比.png"

    draw_causal_graph_png(novel_model, "novel", "图6-1", png_61)
    draw_causal_graph_png(game_model, "game", "图6-2", png_62)
    draw_hub_comparison_png(t62_rows, png_63)

    # 3. 生成 ECharts Option 与独立 HTML + 总览 HTML
    opt_g1 = build_echarts_graph_option(novel_model, "novel", "图6-1")
    opt_g2 = build_echarts_graph_option(game_model, "game", "图6-2")
    opt_h_left, opt_h_right = build_echarts_hub_options(t62_rows)

    write_standalone_graph_html(
        "图6-1_小说用词差异因果归因图谱.html",
        "图6-1 《猎魔人》小说用词差异因果归因图谱",
        opt_g1,
        "图6-1  《猎魔人》原著小说用词差异四层因果归因图谱（28 节点、44 条有向边；核心因果 34 条）",
        "注：核心因果连边为基于阶段一、二实测数据的归纳归因（非算法因果发现），受众层为文本隐含受众预设；水平虚线仅作量化锚定、不计入核心度数。",
        height=730,
    )
    write_standalone_graph_html(
        "图6-2_游戏用词差异因果归因图谱.html",
        "图6-2 《巫师3：狂猎》游戏用词差异因果归因图谱",
        opt_g2,
        "图6-2  《巫师3：狂猎》游戏用词差异四层因果归因图谱（30 节点、45 条有向边；核心因果 34 条）",
        "注：核心因果连边为基于阶段一、二实测数据的归纳归因（非算法因果发现），受众层为文本隐含受众预设，GC4/GA4 为游戏文本分层专项节点；水平虚线仅作量化锚定、不计入核心度数。",
        height=770,
    )
    write_standalone_hub_html(
        "图6-3_双媒介核心枢纽度对比.html",
        "图6-3 双媒介核心枢纽节点出度与入度对比",
        opt_h_left,
        opt_h_right,
        "图6-3  双媒介核心枢纽节点出度（媒介成因）与入度（受众画像）排行对比",
        "注：核心连边为基于阶段一、二实测特征的归纳汇总（非算法因果发现），受众节点为文本隐含受众预设，GC4/GA4 为专项细分节点；上方为《猎魔人》小说（10项特征），下方为《巫师3》游戏（11项特征）。",
    )
    write_overview_html(
        novel_model, game_model, opt_g1, opt_g2, opt_h_left, opt_h_right, t62_rows,
    )

    print("阶段三可视化生成完成：")
    for p in [
        OUT_HTML_DIR / "图6-1_小说用词差异因果归因图谱.html",
        OUT_HTML_DIR / "图6-2_游戏用词差异因果归因图谱.html",
        OUT_HTML_DIR / "图6-3_双媒介核心枢纽度对比.html",
        OUT_HTML_DIR / "00_全部交互图表总览.html",
        png_61,
        png_62,
        png_63,
    ]:
        print(f"  [OK] {p} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
