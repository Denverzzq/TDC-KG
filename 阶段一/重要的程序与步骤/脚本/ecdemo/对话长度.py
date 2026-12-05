import csv
import json

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\统计数据表\表3-1b_句长区间分布.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

bins = [r["bin"] for r in rows]
novel = [float(r["novel_pct"]) for r in rows]
game = [float(r["game_pct"]) for r in rows]

option = {
    "title": {"text": "对话长度", "left": "center"},
    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
    "legend": {"data": ["小说", "游戏"], "top": 32},
    "grid": {"left": "8%", "right": "5%", "bottom": "10%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "category", "data": bins, "name": "句长"},
    "yAxis": {"type": "value", "name": "占比(%)"},
    "series": [
        {
            "name": "小说",
            "type": "bar",
            "itemStyle": {"color": "#8C2D19"},
            "label": {"show": True, "position": "top", "formatter": "{c}%"},
            "data": novel
        },
        {
            "name": "游戏",
            "type": "bar",
            "itemStyle": {"color": "#1D4E89"},
            "label": {"show": True, "position": "top", "formatter": "{c}%"},
            "data": game
        }
    ]
}

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>对话长度</title>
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

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\脚本\ecdemo\对话长度.html", "w", encoding="utf-8") as f:
    f.write(html)
