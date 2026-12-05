import csv
import json

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\统计数据表\表5-1b_SnowNLP百阶段情感趋势.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

xs = [f"{r['阶段序号']}%" for r in rows]
means = [float(r["情感均值"]) for r in rows]
meds = [float(r["情感中位数"]) for r in rows]

option = {
    "title": {"text": "情感曲线", "left": "center"},
    "tooltip": {"trigger": "axis"},
    "legend": {"data": ["均值", "中位数"], "top": 32},
    "grid": {"left": "8%", "right": "5%", "bottom": "12%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "category", "data": xs, "name": "进度", "axisLabel": {"interval": 9}},
    "yAxis": {"type": "value", "name": "情感值", "min": 0.4, "max": 0.85},
    "series": [
        {
            "name": "均值",
            "type": "line",
            "data": means,
            "smooth": True,
            "symbol": "none",
            "lineStyle": {"width": 2.4, "color": "#8C2D19"},
            "itemStyle": {"color": "#8C2D19"}
        },
        {
            "name": "中位数",
            "type": "line",
            "data": meds,
            "smooth": True,
            "symbol": "none",
            "lineStyle": {"width": 1.5, "type": "dashed", "color": "#D98C73"},
            "itemStyle": {"color": "#D98C73"}
        }
    ]
}

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>情感曲线</title>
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

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\脚本\ecdemo\情感曲线.html", "w", encoding="utf-8") as f:
    f.write(html)
