# -*- coding: utf-8 -*-
"""
阶段二 - 脚本 05：ECharts 交互式图表与 300 DPI 高清静态图生成
读取：
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-1a_SnowNLP全篇情感汇总.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-1b_SnowNLP百阶段情感趋势.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-1e_SnowNLP分值分布与句长分层对比.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2a_冲突片段逐句情绪得分.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2b_杰洛特说话风格构成对比.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2c_杰洛特对不同对象的态度统计.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-2d_冲突片段情绪波动对比汇总.csv
输出：
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\高清图\\图5-1_SnowNLP全篇情感趋势对比.png
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\高清图\\图5-2a_冲突片段情绪波动对比.png
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\高清图\\图5-2b_杰洛特说话风格构成对比.png
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\高清图\\附图_杰洛特对不同对象的态度分布.png
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\图5-1_SnowNLP全篇情感趋势对比.html
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\图5-2a_冲突片段情绪波动对比.html
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\图5-2b_杰洛特说话风格构成对比.html
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\附图_杰洛特对不同对象的态度分布.html
  - E:\\TDC&KG\\阶段二\\情感图表与Echarts_html\\00_全部交互图表总览.html
"""

import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parents[2]
TABLES_DIR = BASE_DIR / "重要的程序与步骤" / "统计数据表"
FIG_DIR = BASE_DIR / "情感图表与Echarts_html"
HD_DIR = FIG_DIR / "高清图"

NOVEL_COLOR = "#8C2D19"
NOVEL_LIGHT = "#D98C73"
GAME_COLOR = "#1D4E89"
GAME_LIGHT = "#6CA0DC"
NEU_COLOR = "#6C757D"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def read_csv(name: str) -> list[dict]:
    with (TABLES_DIR / name).open("r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_single_html(
    filename: str,
    page_title: str,
    charts_cfg: list[dict],
    caption: str,
    note: str = "",
) -> None:
    """生成单个离线交互式 HTML，支持单面板或双面板联动展示。"""
    boxes_html = []
    init_js = []
    for cfg in charts_cfg:
        cid = cfg["id"]
        h = cfg.get("height", 470)
        sub_title = cfg.get("subtitle", "")
        opt_json = json.dumps(cfg["option"], ensure_ascii=False)
        title_block = f'<div class="sub-title">{sub_title}</div>' if sub_title else ""
        boxes_html.append(f"""
    <div class="panel">
      {title_block}
      <div id="{cid}" class="chart-box" style="height:{h}px;"></div>
    </div>""")
        extra_js = ""
        if cid == "c52a":
            extra_js = """
      opt.tooltip.formatter = function(p) {
        const d = p.data || {};
        const val = Array.isArray(d.value) ? d.value[1] : p.value;
        return `<b>${p.seriesName}</b><br/>第 ${d.seq} 句（${d.src}）<br/>情感词：${d.word}（${d.label}）｜分值：<b>${val}</b><br/>原句：${d.text}`;
      };"""
        init_js.append(f"""
    (() => {{
      const ch = echarts.init(document.getElementById('{cid}'));
      const opt = {opt_json};{extra_js}
      ch.setOption(opt);
      charts.push(ch);
    }})();""")

    layout_cls = "grid-2" if len(charts_cfg) == 2 and charts_cfg[0].get("side_by_side") else "stack"
    note_html = f'<div class="fig-note">{note}</div>' if note else ""

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{page_title}</title>
  <script src="echarts.min.js"></script>
  <style>
    body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; background: #ffffff; color: #222; margin: 24px auto; max-width: 1220px; padding: 0 16px; }}
    .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
    .stack {{ display: flex; flex-direction: column; gap: 18px; }}
    .panel {{ border: 1px solid #ececec; border-radius: 8px; padding: 12px 12px 8px; background: #fff; }}
    .sub-title {{ text-align: center; font-size: 14px; font-weight: 600; color: #333; margin-bottom: 6px; }}
    .chart-box {{ width: 100%; }}
    .fig-caption {{ text-align: center; font-size: 14.5px; font-weight: 600; color: #1b263b; margin-top: 12px; line-height: 1.5; }}
    .fig-note {{ text-align: center; font-size: 12.5px; color: #5c6773; margin-top: 6px; line-height: 1.55; }}
    @media (max-width: 900px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <div class="{layout_cls}">
    {''.join(boxes_html)}
  </div>
  <div class="fig-caption">{caption}</div>
  {note_html}
  <script>
    const charts = [];
    {''.join(init_js)}
    window.addEventListener('resize', () => charts.forEach(c => c.resize()));
  </script>
</body>
</html>
"""
    (FIG_DIR / filename).write_text(html, encoding="utf-8")


def write_overview_html(cards: list[dict]) -> None:
    blocks = []
    init_js = []
    for c in cards:
        note_html = f'<div class="fig-note">{c["note"]}</div>' if c.get("note") else ""
        if "panels" in c:
            panel_divs = []
            for p in c["panels"]:
                sub_t = f'<div class="sub-title">{p["subtitle"]}</div>' if p.get("subtitle") else ""
                panel_divs.append(
                    f'<div class="sub-panel">{sub_t}<div id="{p["id"]}" class="chart-box" style="height:{p.get("height", 430)}px;"></div></div>'
                )
                opt_json = json.dumps(p["option"], ensure_ascii=False)
                init_js.append(f"""
      (() => {{
        const ch = echarts.init(document.getElementById('{p["id"]}'));
        ch.setOption({opt_json});
        charts.push(ch);
      }})();""")
            blocks.append(f"""
    <section class="card">
      <div class="grid-2">{''.join(panel_divs)}</div>
      <div class="fig-caption">{c['caption']}</div>
      {note_html}
    </section>""")
        else:
            blocks.append(f"""
    <section class="card">
      <div id="{c['id']}" class="chart-box" style="height:{c.get('height', 460)}px;"></div>
      <div class="fig-caption">{c['caption']}</div>
      {note_html}
    </section>""")
            opt_json = json.dumps(c["option"], ensure_ascii=False)
            extra_js = ""
            if c["id"] == "c52a":
                extra_js = """
        opt.tooltip.formatter = function(p) {
          const d = p.data || {};
          const val = Array.isArray(d.value) ? d.value[1] : p.value;
          return `<b>${p.seriesName}</b><br/>第 ${d.seq} 句（${d.src}）<br/>情感词：${d.word}（${d.label}）｜分值：<b>${val}</b><br/>原句：${d.text}`;
        };"""
            init_js.append(f"""
      (() => {{
        const ch = echarts.init(document.getElementById('{c['id']}'));
        const opt = {opt_json};{extra_js}
        ch.setOption(opt);
        charts.push(ch);
      }})();""")

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>阶段二：情感分布、冲突波动与主角说话风格交互图表总览</title>
  <script src="echarts.min.js"></script>
  <style>
    body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; background: #f7f8fa; color: #222; margin: 0; padding: 24px 16px 48px; }}
    .wrap {{ max-width: 1220px; margin: 0 auto; }}
    header {{ text-align: center; margin-bottom: 24px; }}
    header h1 {{ font-size: 22px; margin: 0 0 8px; color: #1b263b; }}
    header p {{ font-size: 13px; color: #555; margin: 0; }}
    .card {{ background: #fff; border: 1px solid #e6e8ec; border-radius: 8px; padding: 18px 18px 14px; margin-bottom: 22px; box-shadow: 0 1px 4px rgba(0,0,0,0.03); }}
    .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
    .sub-panel {{ border: 1px solid #f0f2f5; border-radius: 6px; padding: 8px 8px 4px; }}
    .sub-title {{ text-align: center; font-size: 13.5px; font-weight: 600; color: #333; margin-bottom: 4px; }}
    .chart-box {{ width: 100%; }}
    .fig-caption {{ text-align: center; font-size: 14px; font-weight: 600; color: #222; margin-top: 10px; line-height: 1.5; }}
    .fig-note {{ text-align: center; font-size: 12px; color: #5c6773; margin-top: 5px; line-height: 1.5; }}
    @media (max-width: 920px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>《猎魔人》原著与《巫师3：狂猎》情感分布、冲突波动与主角说话风格交互图表总览</h1>
      <p>本地离线版本（全部统计数据已内嵌于页面，已按阶段一清洗版语料与 6 类说话风格口径全面刷新）</p>
    </header>
    {''.join(blocks)}
  </div>
  <script>
    const charts = [];
    {''.join(init_js)}
    window.addEventListener('resize', () => charts.forEach(c => c.resize()));
  </script>
</body>
</html>
"""
    (FIG_DIR / "00_全部交互图表总览.html").write_text(html, encoding="utf-8")


def build_fig_5_1() -> list[dict]:
    """
    A1 核心重构：
      - 主图（图5-1）取消游戏百阶段伪时间轴，改为左右双视图：
        左视图：SnowNLP 全篇分值 10 区间分布形态对比（揭示右端 >=0.9 极化差异）；
        右视图：6 档句长分层 SnowNLP 均值与极高分(>=0.9)占比对比（揭示长句连乘正偏机制）。
      - 总览页另附“小说单侧百阶段线性叙事曲线”，并醒目说明游戏 String ID 序非叙事时间线。
    """
    summary = read_csv("表5-1a_SnowNLP全篇情感汇总.csv")
    dist_len = read_csv("表5-1e_SnowNLP分值分布与句长分层对比.csv")
    novel_st = read_csv("表5-1b_SnowNLP百阶段情感趋势.csv")

    novel_sum = next(r for r in summary if "小说" in r["语料名称"])
    game_sum = next(r for r in summary if "巫师3" in r["语料名称"] or "游戏" in r["语料名称"])

    novel_dist = [r for r in dist_len if r["维度类型"] == "分值区间分布" and "小说" in r["语料名称"]]
    game_dist = [r for r in dist_len if r["维度类型"] == "分值区间分布" and ("巫师3" in r["语料名称"] or "游戏" in r["语料名称"])]
    score_bins = [r["分组区间"] for r in novel_dist]
    novel_dist_pct = [float(r["句数占比(%)"]) for r in novel_dist]
    game_dist_pct = [float(r["句数占比(%)"]) for r in game_dist]

    novel_len = [r for r in dist_len if r["维度类型"] == "句长分层统计" and "小说" in r["语料名称"]]
    game_len = [r for r in dist_len if r["维度类型"] == "句长分层统计" and ("巫师3" in r["语料名称"] or "游戏" in r["语料名称"])]
    len_bins_raw = [r["分组区间"] for r in novel_len]
    len_bins_disp = [b + "*" if b == "81+字" else b for b in len_bins_raw]
    novel_len_mean = [float(r["情感均值"]) for r in novel_len]
    game_len_mean = [float(r["情感均值"]) for r in game_len]
    novel_len_hi = [float(r["极高分占比(>=0.9,%)"]) for r in novel_len]
    game_len_hi = [float(r["极高分占比(>=0.9,%)"]) for r in game_len]
    novel_len_share = [float(r["句数占比(%)"]) for r in novel_len]
    game_len_share = [float(r["句数占比(%)"]) for r in game_len]

    # ECharts 左视图：10 区间分值分布对比
    opt_left = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {
            "data": [
                f"小说纯正文（均值 {float(novel_sum['情感均值']):.4f}）",
                f"游戏主干对白（均值 {float(game_sum['情感均值']):.4f}）",
            ],
            "top": 6,
            "textStyle": {"fontSize": 11.5},
        },
        "grid": {"left": "7%", "right": "4%", "bottom": "15%", "top": "16%", "containLabel": True},
        "xAxis": {"type": "category", "data": score_bins, "axisLabel": {"interval": 0, "rotate": 28, "fontSize": 10.5}},
        "yAxis": {"type": "value", "name": "句数占比 (%)", "max": 30},
        "series": [
            {
                "name": f"小说纯正文（均值 {float(novel_sum['情感均值']):.4f}）",
                "type": "bar",
                "data": novel_dist_pct,
                "itemStyle": {"color": NOVEL_COLOR, "borderRadius": [2, 2, 0, 0]},
                "barGap": "12%",
            },
            {
                "name": f"游戏主干对白（均值 {float(game_sum['情感均值']):.4f}）",
                "type": "bar",
                "data": game_dist_pct,
                "itemStyle": {"color": GAME_COLOR, "borderRadius": [2, 2, 0, 0]},
            },
        ],
    }

    # ECharts 右视图：6 档句长分层均值与极高分占比对比
    opt_right = {
        "tooltip": {"trigger": "axis"},
        "legend": {
            "data": ["小说均值", "游戏均值", "小说极高分占比(≥0.9)", "游戏极高分占比(≥0.9)"],
            "top": 4,
            "textStyle": {"fontSize": 11},
        },
        "grid": {"left": "8%", "right": "9%", "bottom": "14%", "top": "18%", "containLabel": True},
        "xAxis": {"type": "category", "data": len_bins_disp, "axisLabel": {"interval": 0, "fontSize": 11}},
        "yAxis": [
            {"type": "value", "name": "SnowNLP 均值", "min": 0.40, "max": 0.95},
            {"type": "value", "name": "极高分占比 (%)", "min": 0, "max": 90, "splitLine": {"show": False}},
        ],
        "series": [
            {
                "name": "小说极高分占比(≥0.9)",
                "type": "bar",
                "yAxisIndex": 1,
                "data": novel_len_hi,
                "itemStyle": {"color": "rgba(217, 140, 115, 0.45)", "borderColor": NOVEL_LIGHT, "borderWidth": 1},
                "barMaxWidth": 22,
            },
            {
                "name": "游戏极高分占比(≥0.9)",
                "type": "bar",
                "yAxisIndex": 1,
                "data": game_len_hi,
                "itemStyle": {"color": "rgba(108, 160, 220, 0.45)", "borderColor": GAME_LIGHT, "borderWidth": 1},
                "barMaxWidth": 22,
            },
            {
                "name": "小说均值",
                "type": "line",
                "yAxisIndex": 0,
                "data": novel_len_mean,
                "symbol": "circle",
                "symbolSize": 7,
                "lineStyle": {"width": 2.6, "color": NOVEL_COLOR},
                "itemStyle": {"color": NOVEL_COLOR},
            },
            {
                "name": "游戏均值",
                "type": "line",
                "yAxisIndex": 0,
                "data": game_len_mean,
                "symbol": "rect",
                "symbolSize": 7,
                "lineStyle": {"width": 2.6, "color": GAME_COLOR},
                "itemStyle": {"color": GAME_COLOR},
            },
        ],
    }

    caption = "图 5-1  《猎魔人》小说纯正文与《巫师3》主干对白 SnowNLP 全篇分值分布（左）与句长分层极化对比（右）"
    note = (
        f"注：21字以上长句占比小说为 {float(novel_sum['21字以上长句占比(%)']):.2f}%、游戏仅 {float(game_sum['21字以上长句占比(%)']):.2f}%；"
        "在 1-80 字主流区间内两部作品随句长上升呈现一致的贝叶斯正偏极化（*81+字区间游戏仅 16 句/0.01%，受小样本波动影响）。"
        "因游戏解包 String ID 序为开发/DLC/补丁追加序而非剧情时间线，本图取消游戏百阶段时间轴对齐。"
    )

    write_single_html(
        "图5-1_SnowNLP全篇情感趋势对比.html",
        "图 5-1 SnowNLP 全篇分值分布与句长分层极化对比",
        [
            {"id": "c51_left", "subtitle": "(a) 全篇 SnowNLP 分值 10 区间分布对比", "option": opt_left, "height": 430, "side_by_side": True},
            {"id": "c51_right", "subtitle": "(b) 6 档句长分层均值（折线）与极高分≥0.9占比（柱状）", "option": opt_right, "height": 430, "side_by_side": True},
        ],
        caption,
        note,
    )

    # 300 DPI 双视图高清静态 PNG
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.5), dpi=300)

    # 左面板：10 区间分值分布对比
    x1 = np.arange(len(score_bins))
    w1 = 0.38
    b_n1 = ax1.bar(x1 - w1 / 2, novel_dist_pct, width=w1, color=NOVEL_COLOR, label=f"《猎魔人》小说（均值 {float(novel_sum['情感均值']):.4f}）")
    b_g1 = ax1.bar(x1 + w1 / 2, game_dist_pct, width=w1, color=GAME_COLOR, label=f"《巫师3》对白（均值 {float(game_sum['情感均值']):.4f}）")
    # 标注关键峰值：[0.5,0.6) 与 [0.9,1.0]，避免与相邻高柱重叠
    ax1.text(x1[5] - w1 / 2 - 0.08, novel_dist_pct[5] + 0.5, f"{novel_dist_pct[5]:.1f}%", ha="right", va="bottom", fontsize=7.6, color=NOVEL_COLOR, fontweight="bold")
    ax1.text(x1[5] + w1 / 2, game_dist_pct[5] + 0.5, f"{game_dist_pct[5]:.1f}%", ha="center", va="bottom", fontsize=7.8, color=GAME_COLOR, fontweight="bold")
    ax1.text(x1[9] - w1 / 2, novel_dist_pct[9] + 0.5, f"{novel_dist_pct[9]:.1f}%", ha="center", va="bottom", fontsize=7.8, color=NOVEL_COLOR, fontweight="bold")
    ax1.text(x1[9] + w1 / 2 + 0.06, game_dist_pct[9] + 0.5, f"{game_dist_pct[9]:.1f}%", ha="left", va="bottom", fontsize=7.6, color=GAME_COLOR, fontweight="bold")
    ax1.set_title("(a) 全篇 SnowNLP 分值 10 区间分布对比", fontsize=11, fontweight="bold", pad=8)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(score_bins, fontsize=8.5, rotation=28, ha="right")
    ax1.set_ylabel("句数占比（%）", fontsize=9.5)
    ax1.set_xlim(-0.6, len(score_bins) - 0.15)
    ax1.set_ylim(0, 31)
    ax1.grid(True, axis="y", linestyle="--", alpha=0.3)
    ax1.legend(loc="upper left", fontsize=8.5, frameon=True)

    # 右面板：句长分层均值（左轴折线）+ 极高分 >=0.9 占比（右轴柱状）
    x2 = np.arange(len(len_bins_disp))
    w2 = 0.34
    ax2_r = ax2.twinx()
    ax2_r.bar(x2 - w2 / 2, novel_len_hi, width=w2, color=NOVEL_LIGHT, alpha=0.42, edgecolor=NOVEL_COLOR, linewidth=0.6, label="小说极高分占比(≥0.9)")
    ax2_r.bar(x2 + w2 / 2, game_len_hi, width=w2, color=GAME_LIGHT, alpha=0.42, edgecolor=GAME_COLOR, linewidth=0.6, label="游戏极高分占比(≥0.9)")
    l1, = ax2.plot(x2, novel_len_mean, color=NOVEL_COLOR, linewidth=2.3, marker="o", markersize=5.5, label="小说分层均值", zorder=5)
    l2, = ax2.plot(x2, game_len_mean, color=GAME_COLOR, linewidth=2.3, marker="s", markersize=5.5, label="游戏分层均值", zorder=5)
    for i in range(len(x2)):
        ax2.text(x2[i], novel_len_mean[i] + 0.018, f"{novel_len_mean[i]:.2f}", ha="center", va="bottom", fontsize=7.5, color=NOVEL_COLOR, fontweight="bold")
        offset = -0.032 if i < 5 else -0.035
        ax2.text(x2[i], game_len_mean[i] + offset, f"{game_len_mean[i]:.2f}", ha="center", va="top", fontsize=7.5, color=GAME_COLOR, fontweight="bold")

    ax2.set_title("(b) 句长分层均值（折线）与极高分≥0.9占比（柱状）", fontsize=11, fontweight="bold", pad=8)
    ax2.set_xticks(x2)
    def _fmt_share(v: float) -> str:
        return f"{v:.0f}%" if v >= 1.0 else f"{v:.2f}%"

    ax2.set_xticklabels(
        [f"{b}\n(小{_fmt_share(ns)}/游{_fmt_share(gs)})" for b, ns, gs in zip(len_bins_disp, novel_len_share, game_len_share)],
        fontsize=7.6,
    )
    ax2.set_ylabel("SnowNLP 均值", fontsize=9.5)
    ax2_r.set_ylabel("极高分(≥0.9)占比（%）", fontsize=9.5)
    ax2.set_ylim(0.40, 0.96)
    ax2_r.set_ylim(0, 95)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.3)
    ax2.set_zorder(ax2_r.get_zorder() + 1)
    ax2.patch.set_visible(False)

    h1, lb1 = ax2.get_legend_handles_labels()
    h2, lb2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, lb1 + lb2, loc="upper left", fontsize=7.8, ncol=2, frameon=True)

    fig.text(0.5, 0.048, caption, ha="center", fontsize=10.5, fontweight="bold")
    fig.text(
        0.5,
        0.012,
        "注：21字以上长句占比小说 30.84% vs 游戏 9.43%；*81+字区间游戏仅 16 句(0.01%)。游戏 String ID 序非剧情时间线，故不作百阶段横轴对齐。",
        ha="center",
        fontsize=8.3,
        color="#555555",
    )
    plt.tight_layout(rect=[0, 0.08, 1, 1])
    plt.savefig(HD_DIR / "图5-1_SnowNLP全篇情感趋势对比.png", dpi=300)
    plt.close(fig)

    # 总览页附加卡片：小说单侧百阶段线性叙事曲线
    x_st = [f"{r['阶段序号']}%" for r in novel_st]
    n_means = [float(r["情感均值"]) for r in novel_st]
    n_meds = [float(r["情感中位数"]) for r in novel_st]
    n_overall = float(novel_sum["情感均值"])
    opt_novel_timeline = {
        "tooltip": {"trigger": "axis"},
        "legend": {"data": ["小说阶段均值", "小说阶段中位数"], "top": 8},
        "grid": {"left": "6%", "right": "4%", "bottom": "12%", "top": "15%", "containLabel": True},
        "xAxis": {"type": "category", "data": x_st, "name": "小说线性叙事进度", "axisLabel": {"interval": 9}},
        "yAxis": {"type": "value", "name": "SnowNLP 正向概率 [0, 1]", "min": 0.40, "max": 0.85},
        "series": [
            {
                "name": "小说阶段均值",
                "type": "line",
                "data": n_means,
                "smooth": True,
                "symbol": "none",
                "lineStyle": {"width": 2.4, "color": NOVEL_COLOR},
                "itemStyle": {"color": NOVEL_COLOR},
                "markLine": {"silent": True, "data": [{"yAxis": n_overall, "name": "全篇均值"}]},
            },
            {
                "name": "小说阶段中位数",
                "type": "line",
                "data": n_meds,
                "smooth": True,
                "symbol": "none",
                "lineStyle": {"width": 1.4, "type": "dashed", "color": NOVEL_LIGHT},
                "itemStyle": {"color": NOVEL_LIGHT},
            },
        ],
    }

    return [
        {
            "panels": [
                {"id": "c51_left", "subtitle": "(a) 全篇 SnowNLP 分值 10 区间分布对比", "option": opt_left, "height": 420},
                {"id": "c51_right", "subtitle": "(b) 6 档句长分层均值与极高分≥0.9占比对比", "option": opt_right, "height": 420},
            ],
            "caption": caption,
            "note": note,
        },
        {
            "id": "c51_novel_tl",
            "caption": "图 5-1附  《猎魔人》小说单侧百阶段线性叙事 SnowNLP 情感曲线（1%-100%）",
            "note": "说明：仅《猎魔人》小说具备连续线性章节顺序，阶段间均值方差仅 0.000864（远低于阶段内平均方差 0.0875）；《巫师3》解包 String ID 序为开发录入与 DLC/补丁追加顺序，非剧情时间线，故不作百阶段对齐。",
            "option": opt_novel_timeline,
            "height": 380,
        },
    ]


def build_fig_5_2a() -> dict:
    rows = read_csv("表5-2a_冲突片段逐句情绪得分.csv")
    sum_rows = read_csv("表5-2d_冲突片段情绪波动对比汇总.csv")
    novel_rows = [r for r in rows if "小说" in r["语料名称"]]
    game_rows = [r for r in rows if "游戏" in r["语料名称"]]
    n_sum = next(r for r in sum_rows if "小说" in r["语料名称"])
    g_sum = next(r for r in sum_rows if "游戏" in r["语料名称"])

    novel_pts = []
    for i, r in enumerate(novel_rows):
        prog = round(i * 100.0 / max(1, len(novel_rows) - 1), 2)
        novel_pts.append({
            "value": [prog, float(r["情绪分值"])],
            "seq": r["句序"],
            "word": r["核心情感词"],
            "label": r["情绪标签"],
            "text": r["原始句子"],
            "src": r["来源编号"],
        })

    game_pts = []
    for i, r in enumerate(game_rows):
        prog = round(i * 100.0 / max(1, len(game_rows) - 1), 2)
        game_pts.append({
            "value": [prog, float(r["情绪分值"])],
            "seq": r["句序"],
            "word": r["核心情感词"],
            "label": r["情绪标签"],
            "text": r["原始句子"],
            "src": r["来源编号"],
        })

    n_legend = f"小说《布拉维坎集市》（{len(novel_rows)}句，均值{float(n_sum['情绪均值']):.2f}，反转率{float(n_sum['归一化反转率(占相邻句对,%)']):.1f}%）"
    g_legend = f"游戏《呢喃山丘与林中夫人》释放树灵线（{len(game_rows)}句，均值{float(g_sum['情绪均值']):.2f}，反转率{float(g_sum['归一化反转率(占相邻句对,%)']):.1f}%）"

    option = {
        "tooltip": {"trigger": "item", "confine": True},
        "legend": {"data": [n_legend, g_legend], "top": 8, "textStyle": {"fontSize": 11.5}},
        "grid": {"left": "6%", "right": "4%", "bottom": "12%", "top": "16%", "containLabel": True},
        "xAxis": {"type": "value", "name": "冲突片段相对进度 (%)", "min": 0, "max": 100},
        "yAxis": {"type": "value", "name": "逐句情绪极性分值 [-1.0, +1.0]", "min": -1.0, "max": 1.0},
        "series": [
            {
                "name": n_legend,
                "type": "line",
                "data": novel_pts,
                "smooth": 0.2,
                "symbolSize": 6,
                "lineStyle": {"width": 2.3, "color": NOVEL_COLOR},
                "itemStyle": {"color": NOVEL_COLOR},
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "data": [{"yAxis": 0, "name": "0.00中性基线", "lineStyle": {"color": "#666", "type": "dashed", "width": 1.4}}],
                },
            },
            {
                "name": g_legend,
                "type": "line",
                "data": game_pts,
                "smooth": 0.18,
                "symbolSize": 6,
                "lineStyle": {"width": 2.3, "color": GAME_COLOR},
                "itemStyle": {"color": GAME_COLOR},
            },
        ],
    }

    caption = "图 5-2a  典型冲突个案（n=1）逐句情绪波动对比：小说《布拉维坎集市》（68句）vs 游戏《呢喃山丘》释放树灵纯净线（50句）"
    note = (
        f"注：采用统一语境计分与 0.00 客观中性带（零值句占比小说 {float(n_sum['零值中性句占比(%)']):.2f}%、游戏 {float(g_sum['零值中性句占比(%)']):.2f}%）；"
        f"正负极性反转：小说 {n_sum['正负极性反转次数']} 次（占相邻句对 {float(n_sum['归一化反转率(占相邻句对,%)']):.2f}% / 非零句对 {float(n_sum['归一化反转率(占非零句对,%)']):.2f}%），"
        f"游戏 {g_sum['正负极性反转次数']} 次（占相邻句对 {float(g_sum['归一化反转率(占相邻句对,%)']):.2f}% / 非零句对 {float(g_sum['归一化反转率(占非零句对,%)']):.2f}%）。本图为典型场景个案观察（n=1）。"
    )
    write_single_html(
        "图5-2a_冲突片段情绪波动对比.html",
        "图 5-2a 冲突片段逐句情绪波动对比（典型个案）",
        [{"id": "c52a", "option": option, "height": 470}],
        caption,
        note,
    )

    fig, ax = plt.subplots(figsize=(11.2, 5.2), dpi=300)
    nx = [p["value"][0] for p in novel_pts]
    ny = [p["value"][1] for p in novel_pts]
    gx = [p["value"][0] for p in game_pts]
    gy = [p["value"][1] for p in game_pts]
    ax.axhline(0.0, color="#555555", linestyle="--", linewidth=1.2, alpha=0.85, label="0.00 客观中性基线")
    ax.plot(nx, ny, color=NOVEL_COLOR, linewidth=2.0, marker="o", markersize=3.4, label=n_legend)
    ax.plot(gx, gy, color=GAME_COLOR, linewidth=2.0, marker="s", markersize=3.4, label=g_legend)
    ax.set_xlabel("冲突片段相对进度（%）", fontsize=10)
    ax.set_ylabel("逐句情绪极性分值（-1.0 至 +1.0）", fontsize=10)
    ax.set_xlim(0, 100)
    ax.set_ylim(-1.05, 1.05)
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend(loc="upper center", fontsize=8.4, ncol=1, frameon=True)
    fig.text(0.5, 0.048, caption, ha="center", fontsize=10, fontweight="bold")
    fig.text(
        0.5,
        0.012,
        f"注：统一语境计分+0.00中性带（零值句小说10.29%/游戏10.00%）；游戏已剔除8条UI选项及6条互斥分支，保留单一“释放树灵”纯净路线（典型个案观察，n=1）。",
        ha="center",
        fontsize=8.2,
        color="#555555",
    )
    plt.tight_layout(rect=[0, 0.08, 1, 1])
    plt.savefig(HD_DIR / "图5-2a_冲突片段情绪波动对比.png", dpi=300)
    plt.close(fig)

    return {"id": "c52a", "caption": caption, "note": note, "option": option, "height": 460}


def build_fig_5_2b() -> dict:
    rows = read_csv("表5-2b_杰洛特说话风格构成对比.csv")
    styles = [r["说话风格"] for r in rows]
    novel_pct = [float(r["小说占比(%)"]) for r in rows]
    game_pct = [float(r["游戏占比(%)"]) for r in rows]
    n_novel = sum(int(r["小说频次"]) for r in rows)
    n_game = sum(int(r["游戏频次"]) for r in rows)

    n_lbl = f"《猎魔人》小说（{n_novel}轮）"
    g_lbl = f"《巫师3》游戏（{n_game}轮有效样本）"

    option = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"data": [n_lbl, g_lbl], "top": 10},
        "grid": {"left": "6%", "right": "4%", "bottom": "12%", "top": "15%", "containLabel": True},
        "xAxis": {"type": "category", "data": styles, "name": "6类说话风格"},
        "yAxis": {"type": "value", "name": "占比 (%)", "max": 60},
        "series": [
            {
                "name": n_lbl,
                "type": "bar",
                "data": novel_pct,
                "itemStyle": {"color": NOVEL_COLOR, "borderRadius": [3, 3, 0, 0]},
                "label": {"show": True, "position": "top", "formatter": "{c}%"},
            },
            {
                "name": g_lbl,
                "type": "bar",
                "data": game_pct,
                "itemStyle": {"color": GAME_COLOR, "borderRadius": [3, 3, 0, 0]},
                "label": {"show": True, "position": "top", "formatter": "{c}%"},
            },
        ],
    }
    caption = f"图 5-2b  《猎魔人》小说（n={n_novel}）与《巫师3》游戏（n={n_game}）杰洛特六类说话风格构成对比图（单位：%）"
    note = (
        "注：游戏端已逐条回查并剔除 25 条非杰洛特角色发言，按 95 轮有效样本统计；"
        "增设“常规对话/其他”类目后可见，游戏端 50.53% 属常规问答/客套/信息核对，真“行动指令”仅 10.53%（低于小说 15.00%）。"
        "20% 分层人工独立盲审风格一致率 90.91%（Cohen's κ = 0.8804）。"
    )
    write_single_html(
        "图5-2b_杰洛特说话风格构成对比.html",
        "图 5-2b 杰洛特六类说话风格构成对比",
        [{"id": "c52b", "option": option, "height": 460}],
        caption,
        note,
    )

    fig, ax = plt.subplots(figsize=(10.4, 5.1), dpi=300)
    x = np.arange(len(styles))
    w = 0.36
    b1 = ax.bar(x - w / 2, novel_pct, width=w, color=NOVEL_COLOR, label=n_lbl)
    b2 = ax.bar(x + w / 2, game_pct, width=w, color=GAME_COLOR, label=g_lbl)
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 0.8, f"{h:.2f}%", ha="center", va="bottom", fontsize=8.2)
    ax.set_xticks(x)
    ax.set_xticklabels(styles, fontsize=9.8)
    ax.set_ylabel("占比（%）", fontsize=10)
    ax.set_ylim(0, max(novel_pct + game_pct) + 10)
    ax.grid(True, axis="y", linestyle="--", alpha=0.3)
    ax.legend(loc="upper left", fontsize=9, frameon=True)
    fig.text(0.5, 0.048, caption, ha="center", fontsize=10, fontweight="bold")
    fig.text(
        0.5,
        0.012,
        "注：增设“常规对话/其他”后拆解了原5类口径下的“行动指令”兜底幻觉；20%人工盲审风格一致率 90.91%（κ=0.8804）。",
        ha="center",
        fontsize=8.3,
        color="#555555",
    )
    plt.tight_layout(rect=[0, 0.08, 1, 1])
    plt.savefig(HD_DIR / "图5-2b_杰洛特说话风格构成对比.png", dpi=300)
    plt.close(fig)

    return {"id": "c52b", "caption": caption, "note": note, "option": option, "height": 450}


def build_fig_target_polarity() -> dict:
    rows = read_csv("表5-2c_杰洛特对不同对象的态度统计.csv")
    groups = []
    for r in rows:
        if r["交互对象类别"] not in groups:
            groups.append(r["交互对象类别"])

    novel_map = {r["交互对象类别"]: r for r in rows if "小说" in r["语料名称"]}
    game_map = {r["交互对象类别"]: r for r in rows if "游戏" in r["语料名称"]}
    n_novel = sum(int(r["发言轮次"]) for r in novel_map.values())
    n_game = sum(int(r["发言轮次"]) for r in game_map.values())

    novel_neg_pct = [float(novel_map[g]["负面占比(%)"]) for g in groups]
    game_neg_pct = [float(game_map[g]["负面占比(%)"]) for g in groups]
    novel_counts = [int(novel_map[g]["发言轮次"]) for g in groups]
    game_counts = [int(game_map[g]["发言轮次"]) for g in groups]

    n_lbl = f"小说负面态度占比（n={n_novel}）"
    g_lbl = f"游戏负面态度占比（n={n_game}有效样本）"

    option = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"data": [n_lbl, g_lbl], "top": 10},
        "grid": {"left": "6%", "right": "4%", "bottom": "15%", "top": "15%", "containLabel": True},
        "xAxis": {"type": "category", "data": groups, "axisLabel": {"interval": 0, "rotate": 12}},
        "yAxis": {"type": "value", "name": "负面态度占比 (%)", "max": 100},
        "series": [
            {
                "name": n_lbl,
                "type": "bar",
                "data": novel_neg_pct,
                "itemStyle": {"color": NOVEL_COLOR, "borderRadius": [3, 3, 0, 0]},
                "label": {"show": True, "position": "top", "formatter": "{c}%"},
            },
            {
                "name": g_lbl,
                "type": "bar",
                "data": game_neg_pct,
                "itemStyle": {"color": GAME_COLOR, "borderRadius": [3, 3, 0, 0]},
                "label": {"show": True, "position": "top", "formatter": "{c}%"},
            },
        ],
    }
    caption = f"附图  杰洛特面对六类交互对象的负面态度占比跨媒介对比图（小说 n={n_novel} vs 游戏 n={n_game}，单位：%）"
    note = (
        "注：括号内标注各对象类别有效轮次（小说/游戏）；面对“怪物与敌对者”两者负面态度均居高位（小说 61.90%，游戏 75.00%），"
        "而面对“委托人与平民”“权贵与政治势力”时游戏端负面占比明显低于小说。20% 人工盲审极性一致率 93.18%（κ = 0.8976）。"
    )
    write_single_html(
        "附图_杰洛特对不同对象的态度分布.html",
        "附图 杰洛特对不同对象的态度分布",
        [{"id": "c53", "option": option, "height": 460}],
        caption,
        note,
    )

    fig, ax = plt.subplots(figsize=(10.6, 5.2), dpi=300)
    x = np.arange(len(groups))
    w = 0.36
    b1 = ax.bar(x - w / 2, novel_neg_pct, width=w, color=NOVEL_COLOR, label=n_lbl)
    b2 = ax.bar(x + w / 2, game_neg_pct, width=w, color=GAME_COLOR, label=g_lbl)
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.2)
    ax.set_xticks(x)
    ax.set_xticklabels(
        [f"{g}\n(小{nc}/游{gc})" for g, nc, gc in zip(groups, novel_counts, game_counts)],
        fontsize=8.8,
        rotation=8,
    )
    ax.set_ylabel("负面态度占比（%）", fontsize=10)
    ax.set_ylim(0, 105)
    ax.grid(True, axis="y", linestyle="--", alpha=0.3)
    ax.legend(loc="upper right", fontsize=8.8, frameon=True)
    fig.text(0.5, 0.048, caption, ha="center", fontsize=10, fontweight="bold")
    fig.text(
        0.5,
        0.012,
        "注：横轴括号内为各交互对象有效轮次（小说/游戏）；20%人工盲审极性一致率 93.18%（Cohen's κ = 0.8976）。",
        ha="center",
        fontsize=8.3,
        color="#555555",
    )
    plt.tight_layout(rect=[0, 0.08, 1, 1])
    plt.savefig(HD_DIR / "附图_杰洛特对不同对象的态度分布.png", dpi=300)
    plt.close(fig)

    return {"id": "c53", "caption": caption, "note": note, "option": option, "height": 450}


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    HD_DIR.mkdir(parents=True, exist_ok=True)

    cards = (
        build_fig_5_1()
        + [
            build_fig_5_2a(),
            build_fig_5_2b(),
            build_fig_target_polarity(),
        ]
    )
    write_overview_html(cards)
    print("全部交互式 HTML 与 300 DPI 高清静态图生成完成。")


if __name__ == "__main__":
    main()
