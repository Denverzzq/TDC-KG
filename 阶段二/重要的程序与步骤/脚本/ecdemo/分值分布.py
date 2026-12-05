import csv
import json

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\统计数据表\表5-1e_SnowNLP分值分布与句长分层对比.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

novel_rows = [r for r in rows if r["维度类型"] == "分值区间分布" and "小说" in r["语料名称"]]
game_rows = [r for r in rows if r["维度类型"] == "分值区间分布" and ("巫师3" in r["语料名称"] or "游戏" in r["语料名称"])]

bins = [r["分组区间"] for r in novel_rows]
novel = [float(r["句数占比(%)"]) for r in novel_rows]
game = [float(r["句数占比(%)"]) for r in game_rows]

option = {
    "title": {"text": "分值分布", "left": "center"},
    "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
    "legend": {"data": ["小说", "游戏"], "top": 32},
    "grid": {"left": "8%", "right": "5%", "bottom": "14%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "category", "data": bins, "axisLabel": {"interval": 0, "rotate": 25}},
    "yAxis": {"type": "value", "name": "占比(%)", "max": 30},
    "series": [
        {
            "name": "小说",
            "type": "bar",
            "itemStyle": {"color": "#8C2D19"},
            "data": novel
        },
        {
            "name": "游戏",
            "type": "bar",
            "itemStyle": {"color": "#1D4E89"},
            "data": game
        }
    ]
}

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>分值分布</title>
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

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\脚本\ecdemo\分值分布.html", "w", encoding="utf-8") as f:
    f.write(html)
