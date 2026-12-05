import csv
import json

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\统计数据表\表4-1a_六类粗话去噪对比.csv", encoding="utf-8-sig") as f:
    rows = [r for r in csv.DictReader(f) if "汇总" not in r["category"]]

cats = [r["category"] for r in rows]
novel = [float(r["novel_clean_per_10k"]) for r in rows]
game = [float(r["game_clean_per_10k"]) for r in rows]

option = {
    "title": {"text": "粗话俗语", "left": "center"},
    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
    "legend": {"data": ["小说", "游戏"], "top": 32},
    "grid": {"left": "8%", "right": "5%", "bottom": "10%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "category", "data": cats},
    "yAxis": {"type": "value", "name": "次/万字"},
    "series": [
        {
            "name": "小说",
            "type": "bar",
            "itemStyle": {"color": "#8C2D19"},
            "label": {"show": True, "position": "top"},
            "data": novel
        },
        {
            "name": "游戏",
            "type": "bar",
            "itemStyle": {"color": "#1D4E89"},
            "label": {"show": True, "position": "top"},
            "data": game
        }
    ]
}

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>粗话俗语</title>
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

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\脚本\ecdemo\粗话俗语.html", "w", encoding="utf-8") as f:
    f.write(html)
