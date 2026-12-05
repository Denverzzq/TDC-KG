import csv
import json

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\统计数据表\表5-2a_冲突片段逐句情绪得分.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

novel_rows = [r for r in rows if "小说" in r["语料名称"]]
game_rows = [r for r in rows if "游戏" in r["语料名称"]]

def make_pts(rs):
    pts = []
    for i, r in enumerate(rs):
        x = round(i * 100.0 / max(1, len(rs) - 1), 2)
        pts.append({
            "value": [x, float(r["情绪分值"])],
            "seq": r["句序"],
            "word": r["核心情感词"],
            "label": r["情绪标签"],
            "text": r["原始句子"]
        })
    return pts

n_pts = make_pts(novel_rows)
g_pts = make_pts(game_rows)

option = {
    "title": {"text": "情绪波动对比", "left": "center"},
    "tooltip": {"trigger": "item", "formatter": "__FMT__"},
    "legend": {"data": ["小说", "游戏"], "top": 32},
    "grid": {"left": "8%", "right": "5%", "bottom": "12%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "value", "name": "进度(%)", "min": 0, "max": 100},
    "yAxis": {"type": "value", "name": "情绪分值", "min": -1.0, "max": 1.0},
    "series": [
        {
            "name": "小说",
            "type": "line",
            "data": n_pts,
            "smooth": 0.2,
            "symbolSize": 6,
            "lineStyle": {"width": 2.3, "color": "#8C2D19"},
            "itemStyle": {"color": "#8C2D19"},
            "markLine": {
                "silent": True,
                "symbol": "none",
                "data": [{"yAxis": 0, "lineStyle": {"color": "#666", "type": "dashed"}}]
            }
        },
        {
            "name": "游戏",
            "type": "line",
            "data": g_pts,
            "smooth": 0.18,
            "symbolSize": 6,
            "lineStyle": {"width": 2.3, "color": "#1D4E89"},
            "itemStyle": {"color": "#1D4E89"}
        }
    ]
}

opt_str = json.dumps(option, ensure_ascii=False).replace(
    '"__FMT__"',
    "function(p){ var d = p.data; return p.seriesName + '<br/>第' + d.seq + '句 ' + d.word + '(' + d.label + ') 分值:' + d.value[1] + '<br/>' + d.text; }"
)

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>情绪波动对比</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"></script>
</head>
<body>
<div id="main" style="width:960px;height:500px;margin:30px auto;"></div>
<script>
var myChart = echarts.init(document.getElementById('main'));
myChart.setOption({opt_str});
</script>
</body>
</html>
"""

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\脚本\ecdemo\情绪波动对比.html", "w", encoding="utf-8") as f:
    f.write(html)
