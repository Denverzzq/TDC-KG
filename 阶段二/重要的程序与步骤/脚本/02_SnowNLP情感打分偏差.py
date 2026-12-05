# -*- coding: utf-8 -*-
"""
阶段二 - 脚本 02：SnowNLP 极端分值正则粗筛、分层随机人工核验与典型真实误判对照
读取：
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\小说_句子情感得分.jsonl
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\游戏_句子情感得分.jsonl
输出：
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-1c_SnowNLP情感打分偏差对照.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\统计数据表\\表5-1d_SnowNLP极端分值偏差汇总.csv
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\SnowNLP极端分值人工抽检核验.json
说明：
  1. 彻底废除模板化自动填充“实际语境倾向”的做法，严格区分“正则粗筛命中数”与“人工核验真实误判率”；
  2. 以固定随机种子 20260402 对三类池（极高分暴力词正则命中池 30+30、全量极高分随机池 25+25、
     全量极低分随机池 25+25，共 160 句）进行逐条人工审读，固化逐条核验标签与真实误判率/假阳性率；
  3. 精选 20 条经人工逐条核验确认的真实 SnowNLP 误判例句（小说 10 条 + 游戏 10 条，0 条假反例），
     逐句撰写贴合原句语境的人工核验说明与误差成因分析。
"""

import csv
import json
import random
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
STEPS_DIR = BASE_DIR / "重要的程序与步骤"
CACHE_DIR = STEPS_DIR / "_cache"
TABLES_DIR = STEPS_DIR / "统计数据表"

AUDIT_SEED = 20260402
VIOLENCE_KW_RE = re.compile(r"杀|死|血|剑|砍|刺|斩|尸|怪物|暴戾|毁灭|屠杀|疼痛|伤口|毒")

# ---------------------------------------------------------------------------
# 160 条固定种子(20260402)分层随机抽样人工逐条审读结果
# 取值说明：
#   对极高分池(>=0.98)：
#     "neg_err" = 严重反向误判（实际语境为负面/冲突/恐惧/惨烈/反讽，却给>=0.98）
#     "neu_err" = 中性极化误判（实际语境为客观陈述/说明/描写，却被推至>=0.98）
#     "ok"      = 方向基本合理（实际语境偏正面褒扬/宽慰/欣喜；在暴力词池中即“正则假阳性”）
#   对极低分池(<=0.02)：
#     "pos_err" = 严重反向误判（实际语境偏正面/安民/友善/幽默，却给<=0.02）
#     "neu_err" = 中性极化误判（实际语境为客观描写/操作说明/事实陈述，却被压至<=0.02）
#     "ok"      = 方向基本合理（实际语境确为负面/冲突/痛苦/辱骂）
# ---------------------------------------------------------------------------
MANUAL_AUDIT_LABELS: dict[str, dict[str, dict[str, str]]] = {
    "novel": {
        "high_viol_30": {
            "novel_54955": "neu_err",
            "novel_66008": "neg_err",
            "novel_42614": "neg_err",
            "novel_46738": "neu_err",
            "novel_45131": "ok",
            "novel_75634": "neg_err",
            "novel_3661": "neg_err",
            "novel_62722": "neg_err",
            "novel_51145": "neu_err",
            "novel_35505": "neg_err",
            "novel_71878": "neg_err",
            "novel_82278": "neu_err",
            "novel_69741": "neu_err",
            "novel_49484": "ok",
            "novel_78782": "ok",
            "novel_69397": "neu_err",
            "novel_69717": "neu_err",
            "novel_4018": "neg_err",
            "novel_63694": "neg_err",
            "novel_45571": "neg_err",
            "novel_69837": "ok",
            "novel_50149": "neg_err",
            "novel_82275": "neg_err",
            "novel_13483": "neg_err",
            "novel_1942": "neg_err",
            "novel_64334": "neg_err",
            "novel_76060": "neg_err",
            "novel_44475": "neg_err",
            "novel_49038": "neu_err",
            "novel_32244": "ok",
        },
        "high_random_25": {
            "novel_53796": "neu_err",
            "novel_28511": "neu_err",
            "novel_72892": "neg_err",
            "novel_57719": "neg_err",
            "novel_4376": "neg_err",
            "novel_62837": "neg_err",
            "novel_57720": "neg_err",
            "novel_38005": "neu_err",
            "novel_59852": "ok",
            "novel_68537": "ok",
            "novel_63398": "neg_err",
            "novel_52619": "neg_err",
            "novel_5423": "neu_err",
            "novel_46688": "ok",
            "novel_72155": "neg_err",
            "novel_61726": "neu_err",
            "novel_45254": "neg_err",
            "novel_49167": "neu_err",
            "novel_17944": "neg_err",
            "novel_53556": "neu_err",
            "novel_65990": "neu_err",
            "novel_19538": "neg_err",
            "novel_35069": "ok",
            "novel_8276": "neu_err",
            "novel_50370": "neu_err",
        },
        "low_random_25": {
            "novel_14269": "neu_err",
            "novel_77900": "ok",
            "novel_46652": "neu_err",
            "novel_63204": "ok",
            "novel_47874": "neu_err",
            "novel_27": "neu_err",
            "novel_74023": "ok",
            "novel_47168": "ok",
            "novel_77248": "ok",
            "novel_4680": "neu_err",
            "novel_59101": "pos_err",
            "novel_11799": "ok",
            "novel_26425": "ok",
            "novel_77784": "ok",
            "novel_77602": "neu_err",
            "novel_30011": "ok",
            "novel_43986": "ok",
            "novel_34188": "neu_err",
            "novel_40104": "ok",
            "novel_76070": "ok",
            "novel_5425": "ok",
            "novel_56454": "ok",
            "novel_14010": "neu_err",
            "novel_74800": "neu_err",
            "novel_16115": "ok",
        },
    },
    "game": {
        "high_viol_30": {
            "413982": "neu_err",
            "1178760": "neu_err",
            "1019189": "ok",
            "1076116": "ok",
            "1130647": "neu_err",
            "309574": "neu_err",
            "1194328": "neg_err",
            "1194156": "neu_err",
            "1160346": "neu_err",
            "470772": "ok",
            "1084405": "neg_err",
            "596092": "ok",
            "372792": "neg_err",
            "1085716": "neu_err",
            "566271": "neg_err",
            "1168755": "neu_err",
            "1206108": "neg_err",
            "435749": "neg_err",
            "1152623": "neu_err",
            "1041576": "neu_err",
            "1065066": "neu_err",
            "1174708": "neu_err",
            "1098871": "ok",
            "1171988": "ok",
            "1060532": "neg_err",
            "469941": "neu_err",
            "1091436": "neu_err",
            "501196": "neg_err",
            "448499": "neg_err",
            "1175244": "neg_err",
        },
        "high_random_25": {
            "1187209": "neg_err",
            "1073445": "neu_err",
            "577050": "ok",
            "1162272": "neu_err",
            "470018": "neu_err",
            "1166424": "neu_err",
            "383733": "ok",
            "490401": "neg_err",
            "583706": "ok",
            "1174915": "ok",
            "503202": "neg_err",
            "550020": "neu_err",
            "1208960": "neg_err",
            "500072": "neu_err",
            "1200877": "ok",
            "1066016": "neg_err",
            "1126685": "neg_err",
            "1070321": "neg_err",
            "1167070": "ok",
            "573604": "neu_err",
            "1058797": "neu_err",
            "1126340": "ok",
            "549297": "neu_err",
            "182598": "ok",
            "1055364": "neu_err",
        },
        "low_random_25": {
            "1007951": "neu_err",
            "1188261": "ok",
            "1019266": "neu_err",
            "539290": "neu_err",
            "535175": "neu_err",
            "1195691": "pos_err",
            "540719": "neu_err",
            "1165514": "ok",
            "1116315": "ok",
            "1053057": "neu_err",
            "1086633": "neu_err",
            "417836": "ok",
            "443382": "ok",
            "1198939": "ok",
            "553489": "neu_err",
            "1003832": "ok",
            "533207": "ok",
            "1023152": "ok",
            "1114310": "neu_err",
            "1061160": "ok",
            "1165998": "neu_err",
            "497380": "ok",
            "1165570": "pos_err",
            "1170742": "pos_err",
            "525505": "ok",
        },
    },
}

# ---------------------------------------------------------------------------
# 精选 20 条人工逐条核验确认的真实 SnowNLP 误判例句（小说 10 + 游戏 10，0 条假反例）
# ---------------------------------------------------------------------------
CURATED_VERIFIED_CASES: list[dict] = [
    # --- 《猎魔人》小说纯正文（10 条） ---
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_4018",
        "bias_type": "高分反向误判：暴力/惨烈语境获极高分",
        "human_context": "强烈负面（残酷反战讽刺，刻画三千具尸体沦为乌鸦大餐的惨象）",
        "cause": "“大餐”“理由”及排比长句触发电商正面词先验并经朴素贝叶斯连乘极化至 0.9999，完全掩盖“战争”“尸体”的惨烈语义",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_82275",
        "bias_type": "高分反向误判：暴力/惨烈语境获极高分",
        "human_context": "强烈负面（近身搏杀砍出长伤口、痛呼与鲜血喷溅的血腥画面）",
        "cause": "“旋转”“身体”“长长的”等高共现日常词在长句中连乘压倒“伤口”“痛呼”“鲜血”等域外低频负面词",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_76060",
        "bias_type": "高分反向误判：暴力/惨烈语境获极高分",
        "human_context": "强烈负面（防线崩溃、敌军大肆屠杀的战局危急通报）",
        "cause": "“突破”“大肆”等词在电商语料中缺乏战争语境约束，反而被归向高正面概率端",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_19538",
        "bias_type": "高分反向误判：悲怆绝望语境获极高分",
        "human_context": "深沉负面（精灵族群哀叹没有春天、无法重生的彻底绝望）",
        "cause": "词袋模型无法处理“不会再有”“无法”的否定作用域，将“春天”“重生”“人生”直接按字面褒义叠加为 0.9920",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_52619",
        "expected_text": "米尔瓦也朝河面啐了一口，看着唾沫迅速漂远，“我们正好在河道当中，所以让两支军队都他妈见鬼去",
        "bias_type": "高分反向误判：嘲讽/敌意/粗口获极高分",
        "human_context": "强烈负面（米尔瓦朝河面吐唾沫并爆粗口诅咒交战双方的愤懑表态）",
        "cause": "45 字叙事长句中的“正好”“迅速”“所以”等虚词与描写词连乘正偏，彻底覆盖粗口“他妈见鬼去”的愤怒极性",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_35505",
        "bias_type": "高分反向误判：嘲讽/敌意/粗口获极高分",
        "human_context": "强烈负面（以“毒辣如眼镜蛇”刻画女术士极具敌意与杀机的目光）",
        "cause": "音译人名未登录词与“朋友”“红发”“看着”等中性/偏正向词叠加，使含明确贬义词“毒辣”的句子反获 0.9998",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_15272",
        "bias_type": "高分反向误判：嘲讽/敌意/粗口获极高分",
        "human_context": "负面反讽（公爵挂着讽刺冷笑，借旧日败绩敲打并施压杰洛特）",
        "cause": "“笑”“希望”“结果”“要好”被电商词典按字面高正向权重计分，完全忽略前文“露出讽刺的笑”的反讽反转",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_46652",
        "bias_type": "低分极化误判：客观中性描写获极低分",
        "human_context": "纯客观中性（谷仓内松木桌与陶土杯的静态陈设描写，无情感倾向）",
        "cause": "“谷仓”“松木桌”“陶土杯”等奇幻日常物象在电商语料中正向先验缺失，“沉重”一词又偏向差评语境，致分值跌至 0.0154",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_77602",
        "bias_type": "低分极化误判：客观中性描写获极低分",
        "human_context": "纯客观中性（交代人物进入圆形房间及室内大理石雕像的建筑描写）",
        "cause": "无显性评价词的文学空间描写在电商分类器中缺乏正面共现支撑，贝叶斯概率被压向 0.0011 极端低分端",
    },
    {
        "tag": "novel",
        "corpus": "《猎魔人》小说纯正文",
        "source_id": "novel_74800",
        "bias_type": "低分极化误判：客观中性描写获极低分",
        "human_context": "纯客观中性（陈述四月积雪消融、湖水上涨的自然水文常识）",
        "cause": "反问收尾与“消融”“上涨”等非消费类词汇在电商语料中偏向问题反馈语境，导致纯自然常识被误判为 0.0067",
    },
    # --- 《巫师3》主干对白（10 条） ---
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "1084405",
        "bias_type": "高分反向误判：暴力/惨烈语境获极高分",
        "human_context": "强烈负面（交代男爵与侍从全员神秘死亡、高塔沦为废墟的惨剧）",
        "cause": "“神秘”“全部”“从此”等书面叙述词在电商评论中多伴随好评出现，连乘将死亡废墟叙事推至 0.9999",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "1175244",
        "bias_type": "高分反向误判：暴力/惨烈语境获极高分",
        "human_context": "强烈负面（回顾索登山之战断掉右手、肺部被长矛刺穿的重伤惨况）",
        "cause": "37 字长句中“参与”“保住了”等字面中性/正面片语经朴素贝叶斯连乘主导全句，掩盖断手穿肺的惨烈事实",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "435749",
        "bias_type": "高分反向误判：暴力/惨烈语境获极高分",
        "human_context": "强烈负面（黑暗奇幻语境中唱响疯狂绝望之歌、召唤亡灵的恐怖场景）",
        "cause": "“圣歌”“唱起”“不死”等词在电商语料中缺乏黑暗奇幻义项，触发强烈正向先验（0.9955）",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "501196",
        "bias_type": "高分反向误判：暴力/惨烈语境获极高分",
        "human_context": "诡异负面（狂热教徒将人的疼痛与苦难吹捧为“最纯粹的牺牲”）",
        "cause": "“坚信”“最大”“奉献”“纯粹”均为高权重正面词，词袋模型无法识别其服务于宣扬苦痛的邪教语境",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "503202",
        "bias_type": "高分反向误判：嘲讽/谩骂/威胁获极高分",
        "human_context": "负面反讽（揭露诺维格瑞标榜“自由之城”实则排斥非人种族的虚伪）",
        "cause": "句中两次出现褒义词“自由”，SnowNLP 无法理解“只有人类才有”的讽刺限定，给出 0.9958 极高分",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "1017973",
        "bias_type": "高分反向误判：嘲讽/谩骂/威胁获极高分",
        "human_context": "强烈负面（直白痛斥对方“残忍又恶毒的老王八蛋”的愤怒谩骂）",
        "cause": "电商商品评论极少包含“残忍”“恶毒”“老王八蛋”等口语粗口，未登录/稀疏词叠加平滑先验导致误判为 0.9877",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "1073253",
        "bias_type": "高分反向误判：嘲讽/谩骂/威胁获极高分",
        "human_context": "强烈负面（战斗前爆粗口“老子”“王八蛋”挑衅对手的敌意叫阵）",
        "cause": "“见识”“能耐”在通用语料中偏正向称赞，压倒粗口词“老子”“王八蛋”，使挑衅语反获 0.9987",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "1019266",
        "expected_text": "午夜时分打开灯塔的灯，我们用火炬给你信号的时候就关掉灯火",
        "bias_type": "低分极化误判：客观中性描写获极低分",
        "human_context": "纯客观中性（约定午夜点亮和关闭灯塔火炬信号的任务协作指令）",
        "cause": "“打开”“关掉”“火炬”“灯火”在电商语料中常与开关故障差评共现，致纯战术联络指令被压至 0.0012",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "539290",
        "expected_text": "我鼻子不太灵光，可能找不到该找的箱子，所以你得拿粉笔做好记号",
        "bias_type": "低分极化误判：客观中性描写获极低分",
        "human_context": "纯客观中性（说明自己嗅觉不灵、请对方用粉笔标出箱子的日常分工）",
        "cause": "“不太灵光”“找不到”触发商品失灵/缺失类差评词先验，使平实分工对话得分低至 0.0045",
    },
    {
        "tag": "game",
        "corpus": "《巫师3》主干对白",
        "source_id": "1195691",
        "bias_type": "低分反向误判：正面安民承诺获极低分",
        "human_context": "正面肯定（强调采取举措是为了保障全鲍克兰市民安全的安民表态）",
        "cause": "冷僻奇幻地名“鲍克兰”与书面语“举措”“子民”在电商词典中缺乏正向共现，把正面表态压低至 0.0172",
    },
]


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def audit_corpus(tag: str, corpus_name: str, rows: list[dict], rng: random.Random) -> tuple[dict, dict]:
    """
    按固定随机种子复现分层抽样并与逐条人工审读标签核对，分别计算：
      1. 极高分暴力词正则粗筛命中池（8-45字）：粗筛命中数、人工核验总误判率、严重反向误判率、正则假阳性率；
      2. 全量极高分随机池（>=0.98，无关键词过滤）：人工核验总误判率、严重反向误判率、方向合理率；
      3. 全量极低分随机池（<=0.02，无关键词过滤）：人工核验总误判率、严重反向误判率、方向合理率。
    """
    high_all = [r for r in rows if r["score"] >= 0.98]
    low_all = [r for r in rows if r["score"] <= 0.02]
    high_8_45 = [r for r in high_all if 8 <= len(r["text"]) <= 45]
    high_viol = [r for r in high_8_45 if VIOLENCE_KW_RE.search(r["text"])]

    sample_viol = rng.sample(high_viol, 30)
    sample_high = rng.sample(high_all, 25)
    sample_low = rng.sample(low_all, 25)
    # 保持与初抽脚本一致的 RNG 消费（若存在额外池抽样则不再消费，这里按固定顺序校验 source_id）
    # 校验每个样本 ID 都在人工核验字典中
    labels_cfg = MANUAL_AUDIT_LABELS[tag]

    def eval_pool(samples: list[dict], pool_key: str, severe_code: str) -> tuple[dict, list[dict]]:
        lbl_map = labels_cfg[pool_key]
        details = []
        severe_c = 0
        neu_c = 0
        ok_c = 0
        for r in samples:
            sid = r["source_id"]
            assert sid in lbl_map, f"人工核验缺失样本 {tag}/{pool_key}/{sid}"
            verdict = lbl_map[sid]
            if verdict == severe_code:
                severe_c += 1
            elif verdict == "neu_err":
                neu_c += 1
            elif verdict == "ok":
                ok_c += 1
            else:
                raise ValueError(f"非法核验标签: {verdict}")
            details.append({
                "source_id": sid,
                "score": round(r["score"], 4),
                "text": r["text"],
                "human_verdict": verdict,
            })
        n = len(samples)
        err_total = severe_c + neu_c
        return {
            "n": n,
            "severe_inversion_count": severe_c,
            "severe_inversion_rate_pct": round(severe_c * 100.0 / n, 2),
            "neutral_polarization_count": neu_c,
            "neutral_polarization_rate_pct": round(neu_c * 100.0 / n, 2),
            "total_error_count": err_total,
            "total_error_rate_pct": round(err_total * 100.0 / n, 2),
            "reasonable_or_fp_count": ok_c,
            "reasonable_or_fp_rate_pct": round(ok_c * 100.0 / n, 2),
        }, details

    viol_stat, viol_details = eval_pool(sample_viol, "high_viol_30", "neg_err")
    high_stat, high_details = eval_pool(sample_high, "high_random_25", "neg_err")
    low_stat, low_details = eval_pool(sample_low, "low_random_25", "pos_err")

    summary_row = {
        "语料名称": corpus_name,
        "全篇总句数": len(rows),
        "极高分句数(>=0.98)": len(high_all),
        "极低分句数(<=0.02)": len(low_all),
        "极高分中含暴力词正则粗筛命中数(8-45字)": len(high_viol),
        "暴力词粗筛抽检样本数": viol_stat["n"],
        "暴力词粗筛人工核验总误判率(%)": viol_stat["total_error_rate_pct"],
        "暴力词粗筛严重反向误判率(%)": viol_stat["severe_inversion_rate_pct"],
        "暴力词粗筛正则假阳性率(%)": viol_stat["reasonable_or_fp_rate_pct"],
        "全量极高分随机抽检数": high_stat["n"],
        "全量极高分人工核验总误判率(%)": high_stat["total_error_rate_pct"],
        "全量极高分负面反向误判率(%)": high_stat["severe_inversion_rate_pct"],
        "全量极低分随机抽检数": low_stat["n"],
        "全量极低分人工核验总误判率(%)": low_stat["total_error_rate_pct"],
        "全量极低分正面反向误判率(%)": low_stat["severe_inversion_rate_pct"],
    }

    audit_bundle = {
        "corpus": corpus_name,
        "high_viol_regex_pool_size": len(high_viol),
        "high_viol_audit_summary": viol_stat,
        "high_random_audit_summary": high_stat,
        "low_random_audit_summary": low_stat,
        "high_viol_samples": viol_details,
        "high_random_samples": high_details,
        "low_random_samples": low_details,
    }
    return summary_row, audit_bundle


def build_curated_table(novel_rows: list[dict], game_rows: list[dict]) -> list[dict]:
    novel_by_id: dict[str, list[dict]] = {}
    for r in novel_rows:
        novel_by_id.setdefault(r["source_id"], []).append(r)
    game_by_id: dict[str, list[dict]] = {}
    for r in game_rows:
        game_by_id.setdefault(r["source_id"], []).append(r)

    table_rows = []
    for item in CURATED_VERIFIED_CASES:
        src_by_id = novel_by_id if item["tag"] == "novel" else game_by_id
        cands = src_by_id[item["source_id"]]
        if "expected_text" in item:
            matched = [c for c in cands if c["text"] == item["expected_text"]]
            assert len(matched) == 1, f"未精确匹配例句 {item['source_id']}: {item['expected_text']}"
            rec = matched[0]
        else:
            # 按极端分值方向匹配（同一对话ID拆多句时避免取到非极端句）
            if item["bias_type"].startswith("高分"):
                matched = [c for c in cands if c["score"] >= 0.98]
            else:
                matched = [c for c in cands if c["score"] <= 0.02]
            assert len(matched) >= 1, f"未找到符合极端分值条件的例句 {item['source_id']}"
            rec = matched[0]

        if item["bias_type"].startswith("高分"):
            assert rec["score"] >= 0.98, f"高分误判例句分值异常: {rec}"
        else:
            assert rec["score"] <= 0.02, f"低分误判例句分值异常: {rec}"

        table_rows.append({
            "语料名称": item["corpus"],
            "来源编号": item["source_id"],
            "句长(字)": len(rec["text"]),
            "SnowNLP得分": round(rec["score"], 4),
            "偏误类型": item["bias_type"],
            "人工核验实际语境": item["human_context"],
            "偏差成因分析": item["cause"],
            "原始例句": rec["text"],
        })
    return table_rows


def main() -> None:
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    novel_rows = load_jsonl(CACHE_DIR / "小说_句子情感得分.jsonl")
    game_rows = load_jsonl(CACHE_DIR / "游戏_句子情感得分.jsonl")

    # 按与抽检池完全一致的随机种子消费顺序抽取，保证 100% 可复现
    rng = random.Random(AUDIT_SEED)
    novel_summary, novel_audit = audit_corpus("novel", "《猎魔人》小说纯正文", novel_rows, rng)
    swear_re = re.compile(r"见鬼|该死|混蛋|杂碎|狗娘养|婊子|他妈|蠢货|王八蛋|滚蛋|滚开|威胁|可笑|滑稽|讽刺|笨蛋|骗子|蠢|去死|废话")
    novel_sw = [r for r in novel_rows if r["score"] >= 0.98 and 8 <= len(r["text"]) <= 45 and swear_re.search(r["text"])]
    _ = rng.sample(novel_sw, min(15, len(novel_sw)))

    game_summary, game_audit = audit_corpus("game", "《巫师3》主干对白", game_rows, rng)

    curated_rows = build_curated_table(novel_rows, game_rows)

    write_csv(TABLES_DIR / "表5-1c_SnowNLP情感打分偏差对照.csv", curated_rows)
    write_csv(TABLES_DIR / "表5-1d_SnowNLP极端分值偏差汇总.csv", [novel_summary, game_summary])

    audit_out = {
        "audit_seed": AUDIT_SEED,
        "audit_method": "固定种子分层随机抽样 + 逐条人工语义审读（明确区分正则粗筛命中数、真实总误判率、严重反向误判率与正则假阳性率）",
        "total_audited_sentences": 160,
        "novel": novel_audit,
        "game": game_audit,
    }
    (CACHE_DIR / "SnowNLP极端分值人工抽检核验.json").write_text(
        json.dumps(audit_out, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("SnowNLP 极端分值正则粗筛与人工抽检核验汇总（表5-1d）：")
    print(" ", novel_summary)
    print(" ", game_summary)
    print(f"已导出经逐条人工确认的真实误判对照例句 {len(curated_rows)} 条（表5-1c，0 条假反例）。")


if __name__ == "__main__":
    main()
