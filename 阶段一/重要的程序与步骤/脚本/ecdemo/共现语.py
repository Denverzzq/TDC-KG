import csv
import json
import math

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\统计数据表\表3-5_四大核心词窗口共现Top10.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

words = ["命运", "选择", "怪物", "报酬"]
colors = {"命运": "#8C2D19", "选择": "#1D4E89", "怪物": "#2E6F40", "报酬": "#B36A00"}
pos = {"命运": (-260, -160), "选择": (260, -160), "怪物": (-260, 160), "报酬": (260, 160)}

def make_opt(side, title):
    nodes = []
    links = []
    for w in words:
        sub = [r for r in rows if r["concept"] == w]
        cx, cy = pos[w]
        fcol = "novel_concept_freq_in_sents" if side == "novel" else "game_concept_freq_in_sents"
        cf = int(sub[0][fcol]) if sub else 0
        nodes.append({
            "id": f"c_{w}",
            "name": f"{w}\n({cf})",
            "x": cx,
            "y": cy,
            "symbolSize": 52,
            "itemStyle": {"color": colors[w], "borderColor": "#fff", "borderWidth": 2},
            "label": {"show": True, "fontSize": 13, "fontWeight": "bold", "color": "#fff"},
            "category": w,
            "value": cf
        })
        nb_col = "novel_neighbor" if side == "novel" else "game_neighbor"
        cnt_col = "novel_cooccur_count" if side == "novel" else "game_cooccur_count"
        mx = max([int(r[cnt_col]) for r in sub] or [1])
        for i, r in enumerate(sub):
            nb = r[nb_col]
            cnt = int(r[cnt_col])
            if not nb or cnt == 0:
                continue
            ang = 2 * math.pi * i / max(len(sub), 1)
            nid = f"n_{w}_{nb}"
            nodes.append({
                "id": nid,
                "name": nb,
                "x": round(cx + 145 * math.cos(ang), 1),
                "y": round(cy + 145 * math.sin(ang), 1),
                "symbolSize": round(18 + 20 * (cnt / mx), 1),
                "itemStyle": {"color": colors[w], "opacity": 0.72},
                "label": {"show": True, "fontSize": 11, "color": "#222"},
                "category": w,
                "value": cnt
            })
            links.append({
                "source": f"c_{w}",
                "target": nid,
                "value": cnt,
                "lineStyle": {"width": round(1.2 + 4.0 * (cnt / mx), 2), "color": colors[w], "opacity": 0.55},
                "label": {"show": True, "formatter": str(cnt), "fontSize": 10, "color": "#555"}
            })
    return {
        "title": {"text": title, "left": "center"},
        "tooltip": {"trigger": "item"},
        "legend": {"data": words, "top": 28},
        "series": [{
            "name": title,
            "type": "graph",
            "layout": "none",
            "roam": True,
            "categories": [{"name": w} for w in words],
            "data": nodes,
            "links": links,
            "emphasis": {"focus": "adjacency"}
        }]
    }

opt1 = make_opt("novel", "小说")
opt2 = make_opt("game", "游戏")

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>共现语</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"></script>
</head>
<body>
<div style="display:flex;gap:16px;width:1280px;margin:20px auto;">
<div id="c1" style="flex:1;height:560px;"></div>
<div id="c2" style="flex:1;height:560px;"></div>
</div>
<script>
var chart1 = echarts.init(document.getElementById('c1'));
chart1.setOption({json.dumps(opt1, ensure_ascii=False)});
var chart2 = echarts.init(document.getElementById('c2'));
chart2.setOption({json.dumps(opt2, ensure_ascii=False)});
</script>
</body>
</html>
"""

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\脚本\ecdemo\共现语.html", "w", encoding="utf-8") as f:
    f.write(html)
