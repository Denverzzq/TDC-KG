# -*- coding: utf-8 -*-
"""
读取：
  - 源文本及解包程序/原始语料/猎魔人修订版全集_全七卷.txt
  - 源文本及解包程序/原始语料/《巫师3》解包文本/01_dialogues.txt、02_quest_journal.txt、03_books_and_letters.txt
输出：
  - 源文本及解包程序/清洗后语料/小说_去版权目录纯正文.txt
  - 源文本及解包程序/清洗后语料/游戏_主干对白清洗版.jsonl、游戏_任务日志清洗版.jsonl、游戏_书籍信件清洗版.jsonl
  - 重要的程序与步骤/统计数据表/表2-1_语料库规模统计.csv
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path

BASE_DIR = Path(r"E:\TDC&KG\阶段一")
RAW_DIR = BASE_DIR / "源文本及解包程序" / "原始语料"
NOVEL_PATH = RAW_DIR / "猎魔人修订版全集_全七卷.txt"
GAME_SPLIT_DIR = RAW_DIR / "《巫师3》解包文本"

CORPUS_DIR = BASE_DIR / "源文本及解包程序" / "清洗后语料"
TABLES_DIR = BASE_DIR / "重要的程序与步骤" / "统计数据表"

VOL_END_RE = re.compile(r"^卷([一二三四五六七])完$")
HANZI_RE = re.compile(r"[\u4e00-\u9fff]")
HTML_TAG_RE = re.compile(r"<(?:br\s*/?|/?(?:i|b|font|color|s)[^>]*)>", re.IGNORECASE)
GUI_TAG_RE = re.compile(r"<<[^>]+>>")

# 保护极少数含系统关键词但确属角色口头台词的句段（含 ID 1113444/1175568/1197397/1103146）
PROTECTED_DIALOGUE_IDS = {1113444, 1175568, 1197397, 1103146}
PROTECTED_DIALOGUE_PHRASES = (
    "持续时间不长，但绝对有效",
    "没有其它选项",
    "猎魔感官能力还特别敏锐",
    "就算字体再小，也照样有约束力",
)

PLACEHOLDER_RE = re.compile(r"\$[ISFD]\$")
ITEM_SKILL_PREFIX_RE = re.compile(
    r"^(?:图纸|蓝图|配方|手稿|撕掉的书页|替换法印模式|找到套装中所有图纸|小地图|环境美术|对话\s*-\s*)[：:]"
)
QUEST_TITLE_PREFIX_RE = re.compile(
    r"^(?:寻宝任务|寻宝|狩魔委托|委托|次要任务|主线任务|昆特牌|赛马|拳击|愤怒之拳|"
    r"史凯利格英雄传|美酒战争|酿酒师的委托|英雄追逐赛|赛船大会|战友集结|附魔|任务|能力|食谱|巫师\s*3)[：:]"
)
UI_EXACT_SET = {
    "对话 - 选项", "对话 - 限时选项", "对话选项", "物品图纸", "快捷菜单",
    "小地图与目标", "选择配方", "选择目标", "丹德里恩替换外观", "叶奈法替换外观",
    "特莉丝替换外观", "希里替换外观", "选择突变诱发物标签。", "选择一种进阶突变。",
    "选择你想阅读的物品。", "选择一样食物物品，然后点击。", "单位牌不足。",
    "保护性护盾。", "调查报告。", "与剑术秘密有关的书籍。",
    "护送皇家国库财宝的泰莫利亚军官所写的日志。", "和其它惊喜等数字特典。",
}
UI_KEYWORDS = (
    "mod.io", "Joy-Con", "CD PROJEKT", "XBOX", "PlayStation", "DualShock",
    "DirectX", "NVIDIA", "AMD",
    "游戏菜单", "主菜单", "选项菜单", "选项选单", "快捷菜单", "辅助选项菜单",
    "商店面板", "工艺面板", "炼金术 面板", "信息面板",
    "游戏模组", "使用条款", "隐私政策", "许可协议",
    "《巫师》字体", "Krcka Notarska", "字体大小", "字幕字体",
    "游戏手柄", "无线控制器", "控制设置", "控制选项", "音频选项", "图像选项",
    "视频选项", "游戏玩法选项", "游戏性选项", "游戏设定选项", "UI 选项",
    "按键绑定", "快捷键", "触摸板", "陀螺仪模式", "鼠标传感器",
    "掌上模式", "桌面模式", "新周目游戏", "标准版通关", "跨平台", "云存档",
    "拍照模式", "数字特典", "替换外观", "所选外观", "解锁部分成就",
    "点击任务", "单击对话选项", "点击消耗物品标签", "点击图标旁的箭头",
    "勾选框", "物品栏", "消耗物品槽", "突变插槽", "突变诱发物标签",
    "技能树", "单位牌", "游戏板", "昆特牌组面板", "游戏菜单里的“昆特牌组”", "集换式纸牌游戏",
    "教学指南", "小地图", "双击并按住", "在食物上双击", "在所需配方上点击",
    "从配方里头选择", "工艺图纸或炼金配方", "开启昆特牌局", "打开商店面板",
    "会结束对话", "标示的选项", "预览选项", "调整控制", "更改难度",
    "禁用或修改某些游戏机制", "错误报告和常规游戏统计数据",
    "查看当前无法装备的物品", "进行培养", "打开书籍和信件菜单", "显示在画面中央",
    "丢弃或重抽最多两张牌", "必须先进行研究。请先选择一种可用的突变",
    "选择“从头开始”", "选择“只玩血与酒”", "施放控制选项", "标准施放或者快速施放",
    "动作响应风格", "游戏接口组成", "开放更多对话选项", "护甲匠的工作台能提高装备的护甲值",
    "将图纸带给拥有正确技能的工匠", "找到工艺图纸后，你可以带着它去找",
    "只要你有正确的原料和图纸，工匠就能替你打造",
    "按住 ，", "按住 奔跑", "按住 骑马", "按住 下马", "按住 冲刺", "按住 提高感官",
    "猎魔感官能力──", "猎魔感官能力不仅能强化视觉",
    "使用 选择标有", "使用 选择方向", "使用 或 选择方向",
    "单击 即可打开", "探索全新玩法，体验焕然一新的技能树",
)
STAT_DESC_RE = re.compile(
    r"暴击率|暴击几率|暴击伤害|法印强度|活力再生|肾上腺素值|最大生命值|生命值上限|"
    r"最大毒性|护甲穿透|伤害抗性|剑攻击力|攻击力|速攻伤害|强击伤害|额外伤害|"
    r"造成的伤害提高|造成的伤害增加|伤害提高|伤害降低|燃烧几率|中毒几率|流血几率|"
    r"冰冻几率|击倒几率|护甲值|持续时间延长|持续时间缩短|持续时间降低|持续时间[：:]|"
    r"效果持续时间|缩短击倒|每秒生命值|每秒活力|可摧毁怪物巢穴|击中盲目敌人|"
    r"使爆炸范围内的敌人|攻击被冻结的敌人|可暂时阻止怪物变形|将毒性降至零|"
    r"处于危险中时，时间会短暂变慢|让人在完全的黑暗中也能保持视力|对毒素免疫，并中和血液中的毒性|"
    r"毒性大于\s*0|每装备一件|每穿戴一件|套装每一件|每杀死一名敌人|每施放一个法印|"
    r"在马上造成的伤害|保持最大生命值时|无视目标的部分|高于\s*[12]\s*级技能|"
    r"不适用于突变诱发物煎药|效果比其他突变诱发物煎药持久|可携带的重量|组合多种攻击|"
    r"提高猎魔人对战斗中|提高从敌人背后|提高对[\u4e00-\u9fff、]+造成的伤害|"
    r"每次击中敌人都可提高|每次敌人未挡下攻击|受到亚克席法印影响的敌人死后|"
    r"战斗开始时，每有一名敌人|当毒性高于|当活力为空时|闪躲时受到的攻击|"
    r"中毒目标造成的伤害|能让使用者看穿幻觉的强大神器|在战斗中恢复生命值|降低敌人的伤害抗性|"
    r"提高活力恢复|降低活力消耗|加快肾上腺素|恢复等同于目前毒性"
)

# 原 02_quest_journal 中以句号结尾但确属任务目标的短句
OBJ_END_PUNCT_RE = re.compile(
    r"^(?:与|和|跟).{1,30}(?:谈话|交谈|对话|聊聊|商议|汇合|会面|会合|决斗|战斗|比试|赛马|切磋|玩昆特牌|打昆特牌|说话)。$|"
    r"^(?:打败|杀死|前往|寻找|调查|解救|搜刮|询问|返回|摧毁|探索|跟随|保护|点燃|交谈|护送|逃离)(?:(?!我|你|他|她|它|咱们|这|那|吧|呢|吗|啊|呀|哈|口音).){2,45}。$"
)
# 原 02_quest_journal >150 字中确属任务日志/人物词条的条目特征
JRN_LONG_KEEP_RE = re.compile(
    r"杰洛特|希里|叶奈法|特莉丝|凯尔莫罕|欧吉尔德|镜子大师|哈尔玛·奎特|德拉蒙家族的首领|"
    r"席安娜|安娜·亨利叶塔|阿玛迪斯·奇安凡尼|雷纳德的故事|布兰王，史凯利格"
)


def count_metrics(text: str) -> dict:
    """统计含标点总字符（不含换行/首尾空白）、非空白字符数、纯汉字字符数。"""
    no_nl = text.replace("\r", "").replace("\n", "")
    non_ws = re.sub(r"\s+", "", text)
    hanzi = len(HANZI_RE.findall(text))
    return {
        "chars_with_punct": len(no_nl),
        "chars_non_whitespace": len(non_ws),
        "hanzi_chars": hanzi,
    }


def clean_game_text(raw: str) -> tuple[str, bool, bool, bool]:
    """
    先剥除 <<GUI_...>> 占位符，再清洗 <br>/<i>/<b>/<font> 等 HTML 标签（避免 <<GUI_x>> 残留尾部 '>'），
    并识别纯外文/DEBUG 条目。
    """
    has_gui = bool(GUI_TAG_RE.search(raw))
    t = GUI_TAG_RE.sub("", raw)
    has_html = bool(HTML_TAG_RE.search(t))
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.IGNORECASE)
    t = re.sub(r"</?(?:i|b|font|color|s)?[^>]*>", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^(?:\[(?:EN|PL|DEBUG)\]\s*)+", "", t.strip())
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    is_non_zh_or_debug = (not HANZI_RE.search(t)) or ("[DEBUG]" in raw)
    return t, has_html, has_gui, is_non_zh_or_debug


def is_protected_dialogue(rid: int, text: str) -> bool:
    return (rid in PROTECTED_DIALOGUE_IDS) or any(p in text for p in PROTECTED_DIALOGUE_PHRASES)


def is_ui_or_system(rid: int, text: str) -> bool:
    """识别 UI/设置/按键/外观/mod.io/版权/装备图纸标题/技能属性说明等非叙事系统文本。"""
    if is_protected_dialogue(rid, text):
        return False
    if PLACEHOLDER_RE.search(text):
        return True
    if text in UI_EXACT_SET or ITEM_SKILL_PREFIX_RE.search(text):
        return True
    if QUEST_TITLE_PREFIX_RE.search(text) and len(text) <= 50 and "。" not in text:
        return True
    if any(k in text for k in UI_KEYWORDS):
        return True
    if STAT_DESC_RE.search(text):
        return True
    return False


def is_dlg_quest_objective(rid: int, text: str) -> bool:
    """识别原 01_dialogues 中错入的任务目标短指令（如使用猎魔感官能力、（可选）目标等）。"""
    if is_protected_dialogue(rid, text):
        return False
    if "猎魔感官能力" in text or text.startswith("使用猎魔感官"):
        return True
    if re.match(r"^[（(]可选[）)]", text):
        return True
    if re.match(r"^(?:使用|煎制并使用)", text) and len(text) <= 80 and not re.search(r"[。！？…!?]$", text):
        return True
    if text == "你找到藏有下一张猎魔人装备图纸地点的线索，试着找到这处密室。":
        return True
    return False


def is_book_long_quest_journal(text: str) -> bool:
    """
    识别原 03_books_and_letters 中 >150 字且明显属于丹德里恩长篇任务日志总结的条目，
    归回任务日志层（遵循 A2：保留书籍层 ~2,500 条主体文献规模，仅修正无争议长篇日志错层）。
    """
    if len(text) <= 150:
        return False
    if re.match(r"^杰洛特(?![，,：:！!？?])", text):
        return True
    if (
        "杰洛特" in text[:45]
        and not re.search(r"亲爱的|敬启|此致|告示|活动报告|下述签名人|通缉|悬赏", text[:80])
        and not text.startswith(("“", "「", "『", "…", "杰洛特，", "[无法阅读]"))
    ):
        return True
    return False


def clean_novel() -> dict:
    """读取《猎魔人》全七卷 TXT，剔除版贸、CIP、目录及卷末标记，输出纯正文。"""
    if not NOVEL_PATH.exists():
        raise FileNotFoundError(f"未找到小说原始语料文件: {NOVEL_PATH}")
    raw_text = NOVEL_PATH.read_text(encoding="utf-8-sig")
    raw_lines = raw_text.splitlines()

    volumes = []
    in_body = False
    current_vol_lines = []
    vol_idx = 0

    for line in raw_lines:
        s = line.strip()
        if not in_body:
            if s == "返回总目录":
                in_body = True
                vol_idx += 1
                current_vol_lines = []
            continue
        if VOL_END_RE.match(s):
            volumes.append({"volume": vol_idx, "lines": current_vol_lines})
            in_body = False
            current_vol_lines = []
            continue
        current_vol_lines.append(line.rstrip())

    if in_body and current_vol_lines:
        volumes.append({"volume": vol_idx, "lines": current_vol_lines})

    clean_blocks = []
    vol_stats = []
    for v in volumes:
        non_empty = [ln.strip() for ln in v["lines"] if ln.strip()]
        vol_text = "\n".join(non_empty)
        m = count_metrics(vol_text)
        vol_stats.append({"volume": v["volume"], "paragraphs": len(non_empty), **m})
        clean_blocks.append(vol_text)

    clean_text = "\n".join(clean_blocks)
    (CORPUS_DIR / "小说_去版权目录纯正文.txt").write_text(clean_text, encoding="utf-8")

    raw_m = count_metrics(raw_text)
    clean_m = count_metrics(clean_text)
    return {
        "source_file": NOVEL_PATH.name,
        "volume_count": len(volumes),
        "raw_lines": len(raw_lines),
        "clean_paragraphs": sum(v["paragraphs"] for v in vol_stats),
        "raw_chars_with_punct": raw_m["chars_with_punct"],
        "raw_hanzi_chars": raw_m["hanzi_chars"],
        **clean_m,
        "stripped_non_body_chars": raw_m["chars_with_punct"] - clean_m["chars_with_punct"],
        "volumes": vol_stats,
    }


def load_raw_dialogues() -> tuple[list[dict], dict]:
    """读取并基础清洗 01_dialogues.txt。"""
    fp = GAME_SPLIT_DIR / "01_dialogues.txt"
    lines = fp.read_text(encoding="utf-8").splitlines()

    records = []
    continuation_lines = 0
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        m = re.match(r"^\[(\d+)\]\s*(.*)$", ln)
        if m:
            records.append({"id": int(m.group(1)), "raw_text": m.group(2).strip()})
        elif records:
            records[-1]["raw_text"] += "\n" + s
            continuation_lines += 1

    valid_records = []
    html_cnt = gui_cnt = non_zh_dropped = 0
    raw_concat = []

    for rec in records:
        raw_t = rec["raw_text"]
        clean_t, has_html, has_gui, is_non_zh = clean_game_text(raw_t)
        if has_html:
            html_cnt += 1
        if has_gui:
            gui_cnt += 1
        raw_concat.append(raw_t)
        if is_non_zh or not clean_t:
            non_zh_dropped += 1
            continue
        valid_records.append({
            "id": rec["id"],
            "text": clean_t,
            "had_html": has_html,
            "had_gui": has_gui,
        })

    raw_m = count_metrics("\n".join(raw_concat))
    return valid_records, {
        "raw_records": len(records),
        "non_zh_or_debug_dropped": non_zh_dropped,
        "continuation_lines_merged": continuation_lines,
        "raw_chars_with_punct": raw_m["chars_with_punct"],
        "raw_hanzi_chars": raw_m["hanzi_chars"],
        "html_items": html_cnt,
        "gui_items": gui_cnt,
    }


def load_raw_blocks(filename: str, header_prefix: str, sep_pattern: str) -> tuple[list[dict], dict]:
    """读取并基础清洗 02_quest_journal.txt 或 03_books_and_letters.txt。"""
    fp = GAME_SPLIT_DIR / filename
    txt = fp.read_text(encoding="utf-8")
    blocks = re.split(sep_pattern, txt)

    valid_records = []
    html_cnt = gui_cnt = non_zh_dropped = raw_count = 0
    raw_concat = []

    pat = re.compile(rf"【{re.escape(header_prefix)}\s*ID:\s*(\d+)】\s*\n(.*)$", re.S)
    for b in blocks:
        m = pat.search(b.strip())
        if not m:
            continue
        raw_count += 1
        rid = int(m.group(1))
        raw_t = m.group(2).strip()
        clean_t, has_html, has_gui, is_non_zh = clean_game_text(raw_t)
        if has_html:
            html_cnt += 1
        if has_gui:
            gui_cnt += 1
        raw_concat.append(raw_t)
        if is_non_zh or not clean_t:
            non_zh_dropped += 1
            continue
        valid_records.append({
            "id": rid,
            "text": clean_t,
            "had_html": has_html,
            "had_gui": has_gui,
        })

    raw_m = count_metrics("\n".join(raw_concat))
    return valid_records, {
        "raw_records": raw_count,
        "non_zh_or_debug_dropped": non_zh_dropped,
        "raw_chars_with_punct": raw_m["chars_with_punct"],
        "raw_hanzi_chars": raw_m["hanzi_chars"],
        "html_items": html_cnt,
        "gui_items": gui_cnt,
    }


def write_jsonl(path: Path, records: list[dict]):
    records_sorted = sorted(records, key=lambda x: x["id"])
    with path.open("w", encoding="utf-8") as f:
        for r in records_sorted:
            f.write(json.dumps({"id": r["id"], "text": r["text"]}, ensure_ascii=False) + "\n")


def main():
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/4] 清洗《猎魔人》小说全七卷...")
    novel_stats = clean_novel()
    print(f"      卷数={novel_stats['volume_count']}, 含标点正文={novel_stats['chars_with_punct']:,}, 纯汉字={novel_stats['hanzi_chars']:,}")

    print("[2/4] 读取并基础清洗《巫师3》三层解包源文本...")
    raw_dlgs, dlg_meta = load_raw_dialogues()
    raw_jrns, jrn_meta = load_raw_blocks("02_quest_journal.txt", "任务记录", r"\n-{60}\n")
    raw_books, book_meta = load_raw_blocks("03_books_and_letters.txt", "文献/信件", r"\n={60}\n")

    print("[3/4] 执行主干对白精准去污与明显错层条目归位（口径 A2）...")
    final_dlgs, final_jrns, final_books = [], [], []
    audit = Counter()

    # 3.1 处理原 01_dialogues
    for r in raw_dlgs:
        rid, t = r["id"], r["text"]
        if is_ui_or_system(rid, t):
            audit["dlg_drop_ui"] += 1
        elif is_dlg_quest_objective(rid, t):
            audit["dlg_to_jrn"] += 1
            final_jrns.append(r)
        else:
            audit["dlg_keep"] += 1
            final_dlgs.append(r)

    # 3.2 处理原 02_quest_journal
    for r in raw_jrns:
        rid, t = r["id"], r["text"]
        if is_ui_or_system(rid, t):
            audit["jrn_drop_ui"] += 1
        elif len(t) <= 150:
            if re.search(r"[。！？…!?]$", t) and not OBJ_END_PUNCT_RE.search(t) and rid != 1048665:
                audit["jrn_short_to_dlg"] += 1
                final_dlgs.append(r)
            else:
                audit["jrn_short_keep"] += 1
                final_jrns.append(r)
        else:
            if JRN_LONG_KEEP_RE.search(t) and not t.startswith("要命的金属坨子"):
                audit["jrn_long_keep"] += 1
                final_jrns.append(r)
            else:
                audit["jrn_long_to_book"] += 1
                final_books.append(r)

    # 3.3 处理原 03_books_and_letters
    for r in raw_books:
        rid, t = r["id"], r["text"]
        if is_ui_or_system(rid, t):
            audit["book_drop_ui"] += 1
        elif is_book_long_quest_journal(t):
            audit["book_long_to_jrn"] += 1
            final_jrns.append(r)
        else:
            audit["book_keep"] += 1
            final_books.append(r)

    final_dlgs.sort(key=lambda x: x["id"])
    final_jrns.sort(key=lambda x: x["id"])
    final_books.sort(key=lambda x: x["id"])

    write_jsonl(CORPUS_DIR / "游戏_主干对白清洗版.jsonl", final_dlgs)
    write_jsonl(CORPUS_DIR / "游戏_任务日志清洗版.jsonl", final_jrns)
    write_jsonl(CORPUS_DIR / "游戏_书籍信件清洗版.jsonl", final_books)

    print("      [去污与错层归位审计]")
    print(f"        - 原 01_dialogues ({len(raw_dlgs):,} 条): 剔除 UI/物品/技能说明 {audit['dlg_drop_ui']:,} 条，迁移任务目标至日志 {audit['dlg_to_jrn']:,} 条，保留 {audit['dlg_keep']:,} 条")
    print(f"        - 原 02_quest_journal ({len(raw_jrns):,} 条): 剔除 UI/技能 {audit['jrn_drop_ui']:,} 条，短句口语对话归回对白 {audit['jrn_short_to_dlg']:,} 条，长篇书信/风物归回书籍 {audit['jrn_long_to_book']:,} 条，保留短目标 {audit['jrn_short_keep']:,} 条 + 长日志 {audit['jrn_long_keep']:,} 条")
    print(f"        - 原 03_books_and_letters ({len(raw_books):,} 条): 剔除 UI/教程 {audit['book_drop_ui']:,} 条，长篇任务日志总结归回日志 {audit['book_long_to_jrn']:,} 条，保留 {audit['book_keep']:,} 条")

    dlg_m = count_metrics("\n".join(x["text"] for x in final_dlgs))
    jrn_m = count_metrics("\n".join(x["text"] for x in final_jrns))
    book_m = count_metrics("\n".join(x["text"] for x in final_books))

    dlg_gt150 = sum(1 for x in final_dlgs if len(x["text"]) > 150)
    jrn_short_cnt = sum(1 for x in final_jrns if len(x["text"]) <= 150)
    jrn_long_cnt = sum(1 for x in final_jrns if len(x["text"]) > 150)

    print("[4/4] 核算三层体量并输出 表2-1_语料库规模统计.csv...")
    print(f"      主干对白: {len(final_dlgs):,} 条, 含标点={dlg_m['chars_with_punct']:,}, 纯汉字={dlg_m['hanzi_chars']:,}")
    print(f"      任务日志: {len(final_jrns):,} 条 (短目标={jrn_short_cnt:,}, 长篇叙述={jrn_long_cnt:,}), 含标点={jrn_m['chars_with_punct']:,}, 纯汉字={jrn_m['hanzi_chars']:,}")
    print(f"      书籍信件: {len(final_books):,} 条, 含标点={book_m['chars_with_punct']:,}, 纯汉字={book_m['hanzi_chars']:,}")

    n_chars = novel_stats["chars_with_punct"]
    n_hanzi = novel_stats["hanzi_chars"]

    rows = [
        {
            "corpus": "小说纯正文（全七卷）",
            "records_or_paragraphs": novel_stats["clean_paragraphs"],
            "raw_chars_with_punct": novel_stats["raw_chars_with_punct"],
            "clean_chars_with_punct": novel_stats["chars_with_punct"],
            "clean_non_whitespace_chars": novel_stats["chars_non_whitespace"],
            "clean_hanzi_chars": novel_stats["hanzi_chars"],
            "html_items_cleaned": 0,
            "gui_items_cleaned": 0,
            "ratio_to_novel_chars": 1.000,
            "ratio_to_novel_hanzi": 1.000,
            "notes": f"剔除版贸/CIP/目录与卷末标记共 {novel_stats['stripped_non_body_chars']:,} 字符",
        },
        {
            "corpus": "游戏主干对白（01_dialogues）",
            "records_or_paragraphs": len(final_dlgs),
            "raw_chars_with_punct": dlg_meta["raw_chars_with_punct"],
            "clean_chars_with_punct": dlg_m["chars_with_punct"],
            "clean_non_whitespace_chars": dlg_m["chars_non_whitespace"],
            "clean_hanzi_chars": dlg_m["hanzi_chars"],
            "html_items_cleaned": sum(1 for x in final_dlgs if x["had_html"]),
            "gui_items_cleaned": sum(1 for x in final_dlgs if x["had_gui"]),
            "ratio_to_novel_chars": round(dlg_m["chars_with_punct"] / n_chars, 4),
            "ratio_to_novel_hanzi": round(dlg_m["hanzi_chars"] / n_hanzi, 4),
            "notes": (
                f"原始 {dlg_meta['raw_records']:,} 条，剔除纯外文/DEBUG {dlg_meta['non_zh_or_debug_dropped']:,} 条、"
                f"UI/物品/技能说明 {audit['dlg_drop_ui']:,} 条，迁出任务目标 {audit['dlg_to_jrn']:,} 条，"
                f"并从原日志迁回口语台词 {audit['jrn_short_to_dlg']:,} 条；合并跨行 {dlg_meta['continuation_lines_merged']} 行；超150字条目={dlg_gt150}"
            ),
        },
        {
            "corpus": "游戏任务日志（02_quest_journal）",
            "records_or_paragraphs": len(final_jrns),
            "raw_chars_with_punct": jrn_meta["raw_chars_with_punct"],
            "clean_chars_with_punct": jrn_m["chars_with_punct"],
            "clean_non_whitespace_chars": jrn_m["chars_non_whitespace"],
            "clean_hanzi_chars": jrn_m["hanzi_chars"],
            "html_items_cleaned": sum(1 for x in final_jrns if x["had_html"]),
            "gui_items_cleaned": sum(1 for x in final_jrns if x["had_gui"]),
            "ratio_to_novel_chars": round(jrn_m["chars_with_punct"] / n_chars, 4),
            "ratio_to_novel_hanzi": round(jrn_m["hanzi_chars"] / n_hanzi, 4),
            "notes": (
                f"原始 {jrn_meta['raw_records']:,} 条，剔除纯外文/DEBUG {jrn_meta['non_zh_or_debug_dropped']} 条及 UI {audit['jrn_drop_ui']} 条，"
                f"迁出口语台词 {audit['jrn_short_to_dlg']} 条、书信风物 {audit['jrn_long_to_book']} 条，"
                f"迁入任务目标 {audit['dlg_to_jrn']} 条及长篇任务日志 {audit['book_long_to_jrn']} 条（短目标 {jrn_short_cnt:,} + 长篇叙述 {jrn_long_cnt:,}）"
            ),
        },
        {
            "corpus": "游戏书籍信件（03_books_and_letters）",
            "records_or_paragraphs": len(final_books),
            "raw_chars_with_punct": book_meta["raw_chars_with_punct"],
            "clean_chars_with_punct": book_m["chars_with_punct"],
            "clean_non_whitespace_chars": book_m["chars_non_whitespace"],
            "clean_hanzi_chars": book_m["hanzi_chars"],
            "html_items_cleaned": sum(1 for x in final_books if x["had_html"]),
            "gui_items_cleaned": sum(1 for x in final_books if x["had_gui"]),
            "ratio_to_novel_chars": round(book_m["chars_with_punct"] / n_chars, 4),
            "ratio_to_novel_hanzi": round(book_m["hanzi_chars"] / n_hanzi, 4),
            "notes": (
                f"原始 {book_meta['raw_records']:,} 条，剔除纯外文/DEBUG {book_meta['non_zh_or_debug_dropped']} 条及 UI/教程 {audit['book_drop_ui']} 条，"
                f"迁出长篇任务日志 {audit['book_long_to_jrn']} 条，并从原日志迁回书信/风物 {audit['jrn_long_to_book']} 条；含世界观文献、书信与怪物图鉴"
            ),
        },
    ]

    csv_path = TABLES_DIR / "表2-1_语料库规模统计.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"[+] 完成！汇总输出至 {csv_path}")


if __name__ == "__main__":
    main()
