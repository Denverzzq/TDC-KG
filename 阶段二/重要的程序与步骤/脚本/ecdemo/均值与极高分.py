import csv
import json

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\统计数据表\表5-1e_SnowNLP分值分布与句长分层对比.csv", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

novel_rows = [r for r in rows if r["维度类型"] == "句长分层统计" and "小说" in r["语料名称"]]
game_rows = [r for r in rows if r["维度类型"] == "句长分层统计" and ("巫师3" in r["语料名称"] or "游戏" in r["语料名称"])]

bins = [r["分组区间"] for r in novel_rows]
n_mean = [float(r["情感均值"]) for r in novel_rows]
g_mean = [float(r["情感均值"]) for r in game_rows]
n_hi = [float(r["极高分占比(>=0.9,%)"]) for r in novel_rows]
g_hi = [float(r["极高分占比(>=0.9,%)"]) for r in game_rows]

option = {
    "title": {"text": "均值与极高分", "left": "center"},
    "tooltip": {"trigger": "axis"},
    "legend": {"data": ["小说均值", "游戏均值", "小说极高分", "游戏极高分"], "top": 32},
    "grid": {"left": "8%", "right": "8%", "bottom": "12%", "top": "20%", "containLabel": True},
    "xAxis": {"type": "category", "data": bins},
    "yAxis": [
        {"type": "value", "name": "均值", "min": 0.4, "max": 0.95},
        {"type": "value", "name": "极高分(%)", "min": 0, "max": 90, "splitLine": {"show": False}}
    ],
    "series": [
        {
            "name": "小说极高分",
            "type": "bar",
            "yAxisIndex": 1,
            "data": n_hi,
            "itemStyle": {"color": "rgba(217, 140, 115, 0.45)", "borderColor": "#D98C73", "borderWidth": 1},
            "barMaxWidth": 22
        },
        {
            "name": "游戏极高分",
            "type": "bar",
            "yAxisIndex": 1,
            "data": g_hi,
            "itemStyle": {"color": "rgba(108, 160, 220, 0.45)", "borderColor": "#6CA0DC", "borderWidth": 1},
            "barMaxWidth": 22
        },
        {
            "name": "小说均值",
            "type": "line",
            "yAxisIndex": 0,
            "data": n_mean,
            "symbol": "circle",
            "symbolSize": 7,
            "lineStyle": {"width": 2.5, "color": "#8C2D19"},
            "itemStyle": {"color": "#8C2D19"}
        },
        {
            "name": "游戏均值",
            "type": "line",
            "yAxisIndex": 0,
            "data": g_mean,
            "symbol": "rect",
            "symbolSize": 7,
            "lineStyle": {"width": 2.5, "color": "#1D4E89"},
            "itemStyle": {"color": "#1D4E89"}
        }
    ]
}

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>均值与极高分</title>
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

with open(r"E:\TDC&KG\阶段二\重要的程序与步骤\脚本\ecdemo\均值与极高分.html", "w", encoding="utf-8") as f:
    f.write(html)
