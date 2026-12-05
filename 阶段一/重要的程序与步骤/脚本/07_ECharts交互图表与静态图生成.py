# -*- coding: utf-8 -*-
"""
读取（重要的程序与步骤/统计数据表/ 与 _cache/）：
  - 表3-1b_句长区间分布.csv
  - 表3-3_标点每万字率.csv
  - 表_齐普夫定律拟合指标.csv
  - 表3-5_四大核心词窗口共现Top10.csv
  - 表4-1a_六类粗话去噪对比.csv
  - _cache/zipf_curve_points.csv（无缓存时从清洗后语料实时计算采样点）
输出：
  - 词云图片与Echarts_html/高清图/图3-2_齐普夫定律双对数拟合对比图.png
  - 词云图片与Echarts_html/图3-1_句长区间分布对比.html
  - 词云图片与Echarts_html/图3-2_齐普夫双对数曲线对比.html
  - 词云图片与Echarts_html/图3-3_标点每万字使用率与倍比.html
  - 词云图片与Echarts_html/图3-4_核心概念窗口共现星状图.html
  - 词云图片与Echarts_html/图4-2_去噪后六类粗话万字率对比.html
  - 词云图片与Echarts_html/00_全部交互图表总览.html
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path
import numpy as np
import jieba
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = Path(r"E:\TDC&KG\阶段一")
CORPUS_DIR = BASE_DIR / "源文本及解包程序" / "清洗后语料"
DICT_PATH = BASE_DIR / "源文本及解包程序" / "词典与规则" / "witcher_dict.txt"
STEPS_DIR = BASE_DIR / "重要的程序与步骤"
TABLES_DIR = STEPS_DIR / "统计数据表"
CACHE_DIR = STEPS_DIR / "_cache"
FIG_DIR = BASE_DIR / "词云图片与Echarts_html"
HD_FIG_DIR = FIG_DIR / "高清图"

VALID_WORD_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9·]+$")

# 设置 Matplotlib 中文字体
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def read_csv(name: str, base_dir: Path = TABLES_DIR) -> list[dict]:
    with (base_dir / name).open("r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_or_compute_zipf_curve_points() -> list[dict]:
    """优先读取脚本 04 生成的齐普夫曲线采样点缓存；若无缓存则实时分词采样。"""
    cache_csv = CACHE_DIR / "zipf_curve_points.csv"
    if cache_csv.exists():
        return read_csv("zipf_curve_points.csv", CACHE_DIR)

    def sample_points(counter: Counter, corpus_tag: str) -> list[dict]:
        sorted_items = counter.most_common()
        sample_idx = sorted(set(list(range(min(30, len(sorted_items)))) + [
            int(x) for x in np.unique(np.round(np.geomspace(1, len(sorted_items), 220)).astype(int) - 1)
        ]))
        pts = []
        for idx in sample_idx:
            w, c = sorted_items[idx]
            r = idx + 1
            pts.append({
                "corpus": corpus_tag,
                "rank": r,
                "freq": int(c),
                "log10_rank": round(float(np.log10(r)), 4),
                "log10_freq": round(float(np.log10(c)), 4),
                "word": w,
            })
        return pts

    tok = jieba.Tokenizer()
    tok.load_userdict(str(DICT_PATH))

    novel_text = (CORPUS_DIR / "小说_去版权目录纯正文.txt").read_text(encoding="utf-8")
    novel_words = [w for w in tok.cut(novel_text) if VALID_WORD_RE.match(w)]

    game_words = []
    with (CORPUS_DIR / "游戏_主干对白清洗版.jsonl").open("r", encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                t = json.loads(ln).get("text", "").strip()
                if t:
                    game_words.extend(w for w in tok.cut(t) if VALID_WORD_RE.match(w))

    return sample_points(Counter(novel_words), "novel") + sample_points(Counter(game_words), "game")


def plot_zipf_static(zipf_metrics: list[dict], curve_pts: list[dict]):
    n_pts = [p for p in curve_pts if p["corpus"] == "novel"]
    g_pts = [p for p in curve_pts if p["corpus"] == "game"]

    n_m = [m for m in zipf_metrics if "小说" in m["corpus"]][0]
    g_m = [m for m in zipf_metrics if "游戏" in m["corpus"] or "巫师" in m["corpus"]][0]

    fig, ax = plt.subplots(figsize=(9.2, 5.8), dpi=300)
    nr = np.array([float(p["log10_rank"]) for p in n_pts])
    nf = np.array([float(p["log10_freq"]) for p in n_pts])
    gr = np.array([float(p["log10_rank"]) for p in g_pts])
    gf = np.array([float(p["log10_freq"]) for p in g_pts])

    ax.plot(nr, nf, color="#8C2D19", lw=2.2, alpha=0.9,
            label=f"《猎魔人》小说纯正文 (α={n_m['zipf_alpha_body_10_5000']}, R²={n_m['zipf_r2_body_10_5000']}, Top10占比={n_m['top10_token_share_pct']}%)")
    ax.plot(gr, gf, color="#1D4E89", lw=2.2, alpha=0.9, linestyle="--",
            label=f"《巫师3》主干对白 (α={g_m['zipf_alpha_body_10_5000']}, R²={g_m['zipf_r2_body_10_5000']}, Top10占比={g_m['top10_token_share_pct']}%)")

    # 参考斜率 -1 虚线（对齐 rank=10 处）
    ref_x = np.linspace(0.5, 4.6, 100)
    anchor_y = float(nf[9]) if len(nf) > 9 else float(nf[0]) - 1.0
    ref_y = anchor_y - 1.0 * (ref_x - 1.0)
    ax.plot(ref_x, ref_y, color="#666666", lw=1.2, linestyle=":", label="理想齐普夫斜率参照线 (α=1.0)")

    # 标注头部第 1 词（避免文字与曲线重叠）
    ax.annotate(f"小说Top1: {n_pts[0]['word']} ({int(n_pts[0]['freq']):,})",
                xy=(nr[0], nf[0]), xytext=(nr[0] + 0.45, nf[0] + 0.06),
                fontsize=8.8, color="#8C2D19", arrowprops=dict(arrowstyle="->", color="#8C2D19", lw=0.9))
    ax.annotate(f"游戏Top1: {g_pts[0]['word']} ({int(g_pts[0]['freq']):,})",
                xy=(gr[0], gf[0]), xytext=(gr[0] + 0.15, gf[0] - 0.85),
                fontsize=8.8, color="#1D4E89", arrowprops=dict(arrowstyle="->", color="#1D4E89", lw=0.9))

    ax.set_xlabel(r"词频排名的对数  $\log_{10}(\mathrm{Rank}\ r)$", fontsize=10.5)
    ax.set_ylabel(r"词频的对数  $\log_{10}(\mathrm{Frequency}\ f)$", fontsize=10.5)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor="#FAFAFA", edgecolor="#DDDDDD", fontsize=8.8, loc="upper right")

    # 学术规范：图名在图下
    fig.text(0.5, 0.015,
             "图 3-2  《猎魔人》小说与《巫师3》对白全词表齐普夫定律（Zipf's Law）双对数分布拟合对比图（主体区间 r=10～5000）",
             ha="center", va="bottom", fontsize=10.2, fontweight="bold", color="#222222")
    plt.tight_layout(rect=[0, 0.05, 1, 1])
    out_png = HD_FIG_DIR / "图3-2_齐普夫定律双对数拟合对比图.png"
    fig.savefig(out_png, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    print(f"[+] 静态高清图已保存: {out_png}")


def echarts_script_tag() -> str:
    local_js = FIG_DIR / "echarts.min.js"
    if local_js.exists() and local_js.stat().st_size > 100_000:
        return '<script src="echarts.min.js"></script>'
    return '<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"></script>'


def wrap_single_html(page_title: str, chart_id: str, height_px: int, caption: str, option_js: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{page_title}</title>
  {echarts_script_tag()}
  <style>
    body {{ font-family: "Microsoft YaHei", "PingFang SC", sans-serif; background: #ffffff; color: #222; margin: 24px auto; max-width: 1120px; padding: 0 16px; }}
    .chart-box {{ width: 100%; height: {height_px}px; border: 1px solid #ececec; border-radius: 6px; background: #fff; }}
    .fig-caption {{ text-align: center; font-size: 14px; font-weight: 600; color: #222; margin-top: 10px; line-height: 1.5; }}
  </style>
</head>
<body>
  <div id="{chart_id}" class="chart-box"></div>
  <div class="fig-caption">{caption}</div>
  <script>
    const chart = echarts.init(document.getElementById('{chart_id}'));
    const option = {option_js};
    chart.setOption(option);
    window.addEventListener('resize', () => chart.resize());
  </script>
</body>
</html>
"""


def build_cooccur_graph_option(co_rows: list[dict], corpus_key: str, title_text: str) -> dict:
    """构建星状核心概念共现关系图配置（仅基于纯窗口共现词频）。"""
    concepts = ["命运", "选择", "怪物", "报酬"]
    concept_colors = {
        "命运": "#8C2D19",
        "选择": "#1D4E89",
        "怪物": "#2E6F40",
        "报酬": "#B36A00",
    }
    nodes = []
    links = []

    # 固定 4 个核心词在四象限中心，形成清晰的星状对比布局
    anchors = {
        "命运": (-260, -160),
        "选择": (260, -160),
        "怪物": (-260, 160),
        "报酬": (260, 160),
    }

    for c in concepts:
        sub = [r for r in co_rows if r["concept"] == c]
        cx, cy = anchors[c]
        freq_col = "novel_concept_freq_in_sents" if corpus_key == "novel" else "game_concept_freq_in_sents"
        cfreq = int(sub[0][freq_col]) if sub else 0
        nodes.append({
            "id": f"core_{c}",
            "name": f"{c}\n({cfreq:,})",
            "x": cx,
            "y": cy,
            "symbolSize": 52,
            "itemStyle": {"color": concept_colors[c], "borderColor": "#fff", "borderWidth": 2},
            "label": {"show": True, "fontSize": 13, "fontWeight": "bold", "color": "#fff"},
            "category": c,
            "value": cfreq,
        })

        nb_col = "novel_neighbor" if corpus_key == "novel" else "game_neighbor"
        cnt_col = "novel_cooccur_count" if corpus_key == "novel" else "game_cooccur_count"
        max_co = max([int(r[cnt_col]) for r in sub] or [1])

        for idx, r in enumerate(sub):
            nb = r[nb_col]
            cnt = int(r[cnt_col])
            if not nb or cnt == 0:
                continue
            angle = 2 * np.pi * idx / max(len(sub), 1)
            rad = 145
            nid = f"nb_{c}_{nb}"
            nodes.append({
                "id": nid,
                "name": nb,
                "x": round(cx + rad * np.cos(angle), 1),
                "y": round(cy + rad * np.sin(angle), 1),
                "symbolSize": round(18 + 20 * (cnt / max_co), 1),
                "itemStyle": {"color": concept_colors[c], "opacity": 0.72},
                "label": {"show": True, "fontSize": 11, "color": "#222"},
                "category": c,
                "value": cnt,
            })
            links.append({
                "source": f"core_{c}",
                "target": nid,
                "value": cnt,
                "lineStyle": {"width": round(1.2 + 4.0 * (cnt / max_co), 2), "color": concept_colors[c], "opacity": 0.55},
                "label": {"show": True, "formatter": str(cnt), "fontSize": 10, "color": "#555"},
            })

    return {
        "tooltip": {"trigger": "item"},
        "legend": {"data": concepts, "top": 8},
        "series": [{
            "name": title_text,
            "type": "graph",
            "layout": "none",
            "roam": True,
            "categories": [{"name": c} for c in concepts],
            "data": nodes,
            "links": links,
            "emphasis": {"focus": "adjacency"},
        }],
    }


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    HD_FIG_DIR.mkdir(parents=True, exist_ok=True)

    sl_bins = read_csv("表3-1b_句长区间分布.csv")
    puncts = read_csv("表3-3_标点每万字率.csv")
    zipf_metrics = read_csv("表_齐普夫定律拟合指标.csv")
    curve_pts = load_or_compute_zipf_curve_points()
    co_rows = read_csv("表3-5_四大核心词窗口共现Top10.csv")
    prof_rows = [r for r in read_csv("表4-1a_六类粗话去噪对比.csv") if "汇总" not in r["category"]]

    # 1. 静态高清齐普夫图
    plot_zipf_static(zipf_metrics, curve_pts)

    # 2. 图 3-1：句长区间分布 ECharts
    opt_3_1 = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"data": ["《猎魔人》小说纯正文", "《巫师3》主干对白"], "top": 10},
        "grid": {"left": "6%", "right": "4%", "bottom": "10%", "top": "14%", "containLabel": True},
        "xAxis": {"type": "category", "data": [r["bin"] for r in sl_bins], "name": "句子长度区间"},
        "yAxis": {"type": "value", "name": "占比 (%)"},
        "series": [
            {
                "name": "《猎魔人》小说纯正文",
                "type": "bar",
                "itemStyle": {"color": "#8C2D19"},
                "label": {"show": True, "position": "top", "formatter": "{c}%"},
                "data": [float(r["novel_pct"]) for r in sl_bins],
            },
            {
                "name": "《巫师3》主干对白",
                "type": "bar",
                "itemStyle": {"color": "#1D4E89"},
                "label": {"show": True, "position": "top", "formatter": "{c}%"},
                "data": [float(r["game_pct"]) for r in sl_bins],
            },
        ],
    }
    (FIG_DIR / "图3-1_句长区间分布对比.html").write_text(
        wrap_single_html("图 3-1 句长区间分布对比", "c31", 460,
                         "图 3-1  《猎魔人》小说纯正文与《巫师3》主干对白句长区间分布对比图（单位：%）",
                         json.dumps(opt_3_1, ensure_ascii=False)),
        encoding="utf-8",
    )

    # 3. 图 3-2：齐普夫双对数曲线 ECharts
    n_pts = [[float(p["log10_rank"]), float(p["log10_freq"]), p["word"], int(p["rank"]), int(p["freq"])] for p in curve_pts if p["corpus"] == "novel"]
    g_pts = [[float(p["log10_rank"]), float(p["log10_freq"]), p["word"], int(p["rank"]), int(p["freq"])] for p in curve_pts if p["corpus"] == "game"]
    opt_3_2 = {
        "tooltip": {
            "trigger": "item",
            "formatter": "__FMT_ZIPF__",
        },
        "legend": {"data": ["《猎魔人》小说纯正文", "《巫师3》主干对白"], "top": 10},
        "grid": {"left": "7%", "right": "5%", "bottom": "12%", "top": "14%", "containLabel": True},
        "xAxis": {"type": "value", "name": "log10(Rank r)"},
        "yAxis": {"type": "value", "name": "log10(Frequency f)"},
        "series": [
            {"name": "《猎魔人》小说纯正文", "type": "line", "showSymbol": False, "lineStyle": {"width": 2.5, "color": "#8C2D19"}, "itemStyle": {"color": "#8C2D19"}, "data": n_pts},
            {"name": "《巫师3》主干对白", "type": "line", "showSymbol": False, "lineStyle": {"width": 2.5, "type": "dashed", "color": "#1D4E89"}, "itemStyle": {"color": "#1D4E89"}, "data": g_pts},
        ],
    }
    opt_3_2_str = json.dumps(opt_3_2, ensure_ascii=False).replace(
        '"__FMT_ZIPF__"',
        "function(p){ return p.seriesName + '<br/>词: ' + p.data[2] + '<br/>排名 r=' + p.data[3] + ' | 频次 f=' + p.data[4]; }"
    )
    (FIG_DIR / "图3-2_齐普夫双对数曲线对比.html").write_text(
        wrap_single_html("图 3-2 齐普夫双对数曲线对比", "c32", 460,
                         "图 3-2  全词表齐普夫定律（Zipf's Law）双对数词频-排名对比图（横轴：log10(r)，纵轴：log10(f)）",
                         opt_3_2_str),
        encoding="utf-8",
    )

    # 4. 图 3-3：标点每万字率与倍比对比 ECharts
    opt_3_3 = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"data": ["小说每万字率", "游戏每万字率", "游戏/小说倍比"], "top": 10},
        "grid": {"left": "6%", "right": "6%", "bottom": "10%", "top": "14%", "containLabel": True},
        "xAxis": {"type": "category", "data": [r["punctuation"] for r in puncts]},
        "yAxis": [
            {"type": "value", "name": "密度 (次/万字)"},
            {"type": "value", "name": "相对倍比 (倍)"},
        ],
        "series": [
            {"name": "小说每万字率", "type": "bar", "itemStyle": {"color": "#8C2D19"}, "data": [float(r["novel_per_10k_chars"]) for r in puncts]},
            {"name": "游戏每万字率", "type": "bar", "itemStyle": {"color": "#1D4E89"}, "data": [float(r["game_per_10k_chars"]) for r in puncts]},
            {"name": "游戏/小说倍比", "type": "line", "yAxisIndex": 1, "symbolSize": 8, "itemStyle": {"color": "#D97706"}, "label": {"show": True, "formatter": "{c}x"}, "data": [float(r["ratio_game_vs_novel_chars"]) for r in puncts]},
        ],
    }
    (FIG_DIR / "图3-3_标点每万字使用率与倍比.html").write_text(
        wrap_single_html("图 3-3 标点符号每万字率对比", "c33", 460,
                         "图 3-3  六类核心标点符号每万字使用密度与跨媒介相对倍比对比图（单位：次/万字，倍比：游戏/小说）",
                         json.dumps(opt_3_3, ensure_ascii=False)),
        encoding="utf-8",
    )

    # 5. 图 3-4：核心概念 ±5 窗口共现星状关系图（小说 vs 游戏双面板）
    opt_co_novel = build_cooccur_graph_option(co_rows, "novel", "小说核心概念共现")
    opt_co_game = build_cooccur_graph_option(co_rows, "game", "游戏核心概念共现")
    co_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <title>图 3-4 核心概念窗口共现星状对比图</title>
  {echarts_script_tag()}
  <style>
    body {{ font-family: "Microsoft YaHei", sans-serif; background: #fff; color: #222; margin: 20px auto; max-width: 1320px; padding: 0 16px; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
    .panel {{ border: 1px solid #ececec; border-radius: 6px; padding: 8px; }}
    .subcap {{ text-align: center; font-size: 13px; color: #555; margin-top: 6px; }}
    .fig-caption {{ text-align: center; font-size: 14px; font-weight: 600; margin-top: 12px; }}
    .box {{ width: 100%; height: 540px; }}
  </style>
</head>
<body>
  <div class="grid">
    <div class="panel">
      <div id="g_novel" class="box"></div>
      <div class="subcap">(a) 《猎魔人》小说纯正文（±5 词窗口共现频次）</div>
    </div>
    <div class="panel">
      <div id="g_game" class="box"></div>
      <div class="subcap">(b) 《巫师3》主干对白（±5 词窗口共现频次）</div>
    </div>
  </div>
  <div class="fig-caption">图 3-4  “命运、选择、怪物、报酬”四大核心概念句内 ±5 词窗口高频共现语义星状对比图（纯共现词频，单位：次）</div>
  <script>
    const c1 = echarts.init(document.getElementById('g_novel'));
    c1.setOption({json.dumps(opt_co_novel, ensure_ascii=False)});
    const c2 = echarts.init(document.getElementById('g_game'));
    c2.setOption({json.dumps(opt_co_game, ensure_ascii=False)});
    window.addEventListener('resize', () => {{ c1.resize(); c2.resize(); }});
  </script>
</body>
</html>
"""
    (FIG_DIR / "图3-4_核心概念窗口共现星状图.html").write_text(co_html, encoding="utf-8")

    # 6. 图 4-2：六类粗话与俗语去噪后万字率对比
    opt_4_2 = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"data": ["《猎魔人》小说（去噪后）", "《巫师3》对白（去噪后）"], "top": 10},
        "grid": {"left": "6%", "right": "4%", "bottom": "10%", "top": "14%", "containLabel": True},
        "xAxis": {"type": "category", "data": [r["category"] for r in prof_rows]},
        "yAxis": {"type": "value", "name": "每万字出现频次 (次/万字)"},
        "series": [
            {"name": "《猎魔人》小说（去噪后）", "type": "bar", "itemStyle": {"color": "#8C2D19"}, "label": {"show": True, "position": "top"}, "data": [float(r["novel_clean_per_10k"]) for r in prof_rows]},
            {"name": "《巫师3》对白（去噪后）", "type": "bar", "itemStyle": {"color": "#1D4E89"}, "label": {"show": True, "position": "top"}, "data": [float(r["game_clean_per_10k"]) for r in prof_rows]},
        ],
    }
    (FIG_DIR / "图4-2_去噪后六类粗话万字率对比.html").write_text(
        wrap_single_html("图 4-2 六类粗话与俗语万字率对比", "c42", 460,
                         "图 4-2  剔除字面与亲属称谓噪声后六类粗话与俗语每万字使用率对比图（单位：次/万字）",
                         json.dumps(opt_4_2, ensure_ascii=False)),
        encoding="utf-8",
    )

    # 7. 综合总览 Dashboard HTML
    dash_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <title>《猎魔人》与《巫师3》跨媒介文本分析交互式可视化总览</title>
  {echarts_script_tag()}
  <style>
    body {{ font-family: "Microsoft YaHei", sans-serif; background: #f8f9fa; color: #222; margin: 0; padding: 24px; }}
    .wrap {{ max-width: 1300px; margin: 0 auto; }}
    .card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 8px; padding: 18px 20px 22px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,0.04); }}
    .box {{ width: 100%; height: 430px; }}
    .box-lg {{ width: 100%; height: 520px; }}
    .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
    .fig-caption {{ text-align: center; font-size: 14px; font-weight: 600; color: #222; margin-top: 10px; }}
    .subcap {{ text-align: center; font-size: 13px; color: #555; margin-top: 4px; }}
  </style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div id="d31" class="box"></div>
    <div class="fig-caption">图 3-1  《猎魔人》小说纯正文与《巫师3》主干对白句长区间分布对比图（单位：%）</div>
  </div>
  <div class="card">
    <div id="d32" class="box"></div>
    <div class="fig-caption">图 3-2  全词表齐普夫定律（Zipf's Law）双对数词频-排名对比图（横轴：log10(r)，纵轴：log10(f)）</div>
  </div>
  <div class="card">
    <div id="d33" class="box"></div>
    <div class="fig-caption">图 3-3  六类核心标点符号每万字使用密度与跨媒介相对倍比对比图（单位：次/万字，倍比：游戏/小说）</div>
  </div>
  <div class="card">
    <div class="grid2">
      <div><div id="d34a" class="box-lg"></div><div class="subcap">(a) 《猎魔人》小说语境</div></div>
      <div><div id="d34b" class="box-lg"></div><div class="subcap">(b) 《巫师3》游戏语境</div></div>
    </div>
    <div class="fig-caption">图 3-4  “命运、选择、怪物、报酬”四大核心概念句内 ±5 词窗口高频共现语义星状对比图（纯共现词频，单位：次）</div>
  </div>
  <div class="card">
    <div id="d42" class="box"></div>
    <div class="fig-caption">图 4-2  剔除字面与亲属称谓噪声后六类粗话与俗语每万字使用率对比图（单位：次/万字）</div>
  </div>
</div>
<script>
  const charts = [];
  function mount(id, opt) {{ const c = echarts.init(document.getElementById(id)); c.setOption(opt); charts.push(c); }}
  mount('d31', {json.dumps(opt_3_1, ensure_ascii=False)});
  mount('d32', {opt_3_2_str});
  mount('d33', {json.dumps(opt_3_3, ensure_ascii=False)});
  mount('d34a', {json.dumps(opt_co_novel, ensure_ascii=False)});
  mount('d34b', {json.dumps(opt_co_game, ensure_ascii=False)});
  mount('d42', {json.dumps(opt_4_2, ensure_ascii=False)});
  window.addEventListener('resize', () => charts.forEach(c => c.resize()));
</script>
</body>
</html>
"""
    (FIG_DIR / "00_全部交互图表总览.html").write_text(dash_html, encoding="utf-8")
    print("[+] ECharts HTML 与高清静态图全部生成完成！输出目录:", FIG_DIR)


if __name__ == "__main__":
    main()
