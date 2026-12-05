import json
import re
from collections import Counter
import numpy as np
import jieba

pat = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9·]+$")

tok = jieba.Tokenizer()
tok.load_userdict(r"E:\TDC&KG\阶段一\源文本及解包程序\词典与规则\witcher_dict.txt")

with open(r"E:\TDC&KG\阶段一\源文本及解包程序\清洗后语料\小说_去版权目录纯正文.txt", encoding="utf-8") as f:
    novel_words = [w for w in tok.cut(f.read()) if pat.match(w)]

game_words = []
with open(r"E:\TDC&KG\阶段一\源文本及解包程序\清洗后语料\游戏_主干对白清洗版.jsonl", encoding="utf-8") as f:
    for line in f:
        if line.strip():
            t = json.loads(line).get("text", "").strip()
            if t:
                game_words.extend(w for w in tok.cut(t) if pat.match(w))

def get_pts(words):
    items = Counter(words).most_common()
    idxs = sorted(set(list(range(min(30, len(items)))) + [
        int(x) for x in np.unique(np.round(np.geomspace(1, len(items), 220)).astype(int) - 1)
    ]))
    pts = []
    for i in idxs:
        w, c = items[i]
        r = i + 1
        pts.append([round(float(np.log10(r)), 4), round(float(np.log10(c)), 4), w, r, int(c)])
    return pts

n_pts = get_pts(novel_words)
g_pts = get_pts(game_words)

option = {
    "title": {"text": "齐普夫词频排名", "left": "center"},
    "tooltip": {"trigger": "item", "formatter": "__FMT__"},
    "legend": {"data": ["小说", "游戏"], "top": 32},
    "grid": {"left": "8%", "right": "5%", "bottom": "12%", "top": "18%", "containLabel": True},
    "xAxis": {"type": "value", "name": "log10(排名)"},
    "yAxis": {"type": "value", "name": "log10(词频)"},
    "series": [
        {
            "name": "小说",
            "type": "line",
            "showSymbol": False,
            "lineStyle": {"width": 2.5, "color": "#8C2D19"},
            "itemStyle": {"color": "#8C2D19"},
            "data": n_pts
        },
        {
            "name": "游戏",
            "type": "line",
            "showSymbol": False,
            "lineStyle": {"width": 2.5, "type": "dashed", "color": "#1D4E89"},
            "itemStyle": {"color": "#1D4E89"},
            "data": g_pts
        }
    ]
}

opt_str = json.dumps(option, ensure_ascii=False).replace(
    '"__FMT__"',
    "function(p){ return p.seriesName + '<br/>词: ' + p.data[2] + '<br/>排名=' + p.data[3] + ' 频次=' + p.data[4]; }"
)

html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>齐普夫词频排名</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"></script>
</head>
<body>
<div id="main" style="width:900px;height:500px;margin:30px auto;"></div>
<script>
var myChart = echarts.init(document.getElementById('main'));
myChart.setOption({opt_str});
</script>
</body>
</html>
"""

with open(r"E:\TDC&KG\阶段一\重要的程序与步骤\脚本\ecdemo\齐普夫词频排名.html", "w", encoding="utf-8") as f:
    f.write(html)
