import csv
import json

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\统计数据表\表5-2b_杰洛特说话风格构成对比.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

styles = [r["说话风格"] for r in rows]
novel = [float(r["小说占比(%)"]) for r in rows]
game = [float(r["游戏占比(%)"]) for r in rows]

option = {
    "title": {"text": "说话风格", "left": "center"},
    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
    "legend": {"data": ["小说", "游戏"], "top": 32},
    "grid": {"left": "8%", "right": "5%", "bottom": "12%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "category", "data": styles},
    "yAxis": {"type": "value", "name": "占比(%)", "max": 60},
    "series": [
        {
            "name": "小说",
            "type": "bar",
            "data": novel,
            "itemStyle": {"color": "#8C2D19"},
            "label": {"show": True, "position": "top", "formatter": "{c}%"}
        },
        {
            "name": "游戏",
            "type": "bar",
            "data": game,
            "itemStyle": {"color": "#1D4E89"},
            "label": {"show": True, "position": "top", "formatter": "{c}%"}
        }
    ]
}

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>说话风格</title>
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

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\脚本\ecdemo\说话风格.html", "w", encoding="utf-8") as f:
    f.write(html)
