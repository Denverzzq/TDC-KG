import csv
import json

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\统计数据表\表5-2c_杰洛特对不同对象的态度统计.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

groups = []
for r in rows:
    if r["交互对象类别"] not in groups:
        groups.append(r["交互对象类别"])

n_map = {r["交互对象类别"]: r for r in rows if "小说" in r["语料名称"]}
g_map = {r["交互对象类别"]: r for r in rows if "游戏" in r["语料名称"]}

novel = [float(n_map[g]["负面占比(%)"]) for g in groups]
game = [float(g_map[g]["负面占比(%)"]) for g in groups]

option = {
    "title": {"text": "不同对象态度", "left": "center"},
    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
    "legend": {"data": ["小说", "游戏"], "top": 32},
    "grid": {"left": "8%", "right": "5%", "bottom": "15%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "category", "data": groups, "axisLabel": {"interval": 0, "rotate": 12}},
    "yAxis": {"type": "value", "name": "负面占比(%)", "max": 100},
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
<title>不同对象态度</title>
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

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\脚本\ecdemo\不同对象态度.html", "w", encoding="utf-8") as f:
    f.write(html)
