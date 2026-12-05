import csv
import json

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\统计数据表\表3-3_标点每万字率.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

xs = [r["punctuation"] for r in rows]
novel = [float(r["novel_per_10k_chars"]) for r in rows]
game = [float(r["game_per_10k_chars"]) for r in rows]
ratio = [float(r["ratio_game_vs_novel_chars"]) for r in rows]

option = {
    "title": {"text": "标点密度对比", "left": "center"},
    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
    "legend": {"data": ["小说", "游戏", "倍比"], "top": 32},
    "grid": {"left": "8%", "right": "8%", "bottom": "10%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "category", "data": xs},
    "yAxis": [
        {"type": "value", "name": "次/万字"},
        {"type": "value", "name": "倍比"}
    ],
    "series": [
        {"name": "小说", "type": "bar", "itemStyle": {"color": "#8C2D19"}, "data": novel},
        {"name": "游戏", "type": "bar", "itemStyle": {"color": "#1D4E89"}, "data": game},
        {
            "name": "倍比",
            "type": "line",
            "yAxisIndex": 1,
            "symbolSize": 8,
            "itemStyle": {"color": "#D97706"},
            "label": {"show": True, "formatter": "{c}x"},
            "data": ratio
        }
    ]
}

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>标点密度对比</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"></script>
</head>
<body>
<div id="main" style="width:900px;height:500px;margin:30px auto;"></div>
<script>
var myChart = echarts.init(document.getElementById('main'));
myChart.setOption({json.dumps(option, ensure_ascii=False)});
</script>
</body>
</html>
"""

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\脚本\ecdemo\标点密度对比.html", "w", encoding="utf-8") as f:
    f.write(html)
