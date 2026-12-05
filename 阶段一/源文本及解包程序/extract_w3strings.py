# -*- coding: utf-8 -*-
"""
《巫师3》.w3strings 字符串解密与剧情文本提取工具
支持版本：
  - 版本 162 / 163（经典版《巫师3》，UTF-16LE 编码）
  - 版本 164（次世代版《巫师3》，UTF-8 编码）

主要功能：
  1. 全量字符串解包并导出为 CSV（包含 ID、KeyHash、文本内容）
  2. 剧情对话与字幕提取（按字符串 ID 排序，保持对话树自然流向）
  3. 任务日志与长篇剧情记述提取
  4. 游戏内书籍文献、书信手稿与怪物图鉴提取
  5. 文本格式清洗（先剥除 <<GUI_...>> 再转换 <br> 与去除 HTML 样式标签，避免尾部 > 残留）
"""

import os
import sys
import struct
import re
import argparse

# CD Projekt Red 混淆解密映射表
LANGUAGES = {
    0x00000000: ("none/cn", 0x00000000),
    0x24987354: ("cz", 0x21793217),
    0x75886138: ("de", 0x42791159),
    0x43975139: ("en", 0x79321793),
    0x18796651: ("es", 0x42387566),
    0x23863176: ("fr", 0x75921975),
    0x42378932: ("hu", 0x67823218),
    0x45931894: ("it", 0x12375973),
    0x54834893: ("jp", 0x59825646),
    0x83496237: ("pl", 0x73946816),
    0x63481486: ("ru", 0x42386347),
    0x18632176: ("zh", 0x16875467),
}

# 保护极少数含系统词汇但确属角色口头台词的句段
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
OBJ_END_PUNCT_RE = re.compile(
    r"^(?:与|和|跟).{1,30}(?:谈话|交谈|对话|聊聊|商议|汇合|会面|会合|决斗|战斗|比试|赛马|切磋|玩昆特牌|打昆特牌|说话)。$|"
    r"^(?:打败|杀死|前往|寻找|调查|解救|搜刮|询问|返回|摧毁|探索|跟随|保护|点燃|交谈|护送|逃离)(?:(?!我|你|他|她|它|咱们|这|那|吧|呢|吗|啊|呀|哈|口音).){2,45}。$"
)
JRN_LONG_KEEP_RE = re.compile(
    r"杰洛特|希里|叶奈法|特莉丝|凯尔莫罕|欧吉尔德|镜子大师|哈尔玛·奎特|德拉蒙家族的首领|"
    r"席安娜|安娜·亨利叶塔|阿玛迪斯·奇安凡尼|雷纳德的故事|布兰王，史凯利格"
)


def read_section_count(f):
    """从二进制流中读取 bit6 编码的区块计数。"""
    first = f.read(1)
    if not first:
        raise EOFError("Stream ends where a section count is expected")
    b = first[0]
    if (b & 0x40) == 0:
        return b & 0x3F
    val = b & 0x3F
    for length in range(2, 6):
        nxt = f.read(1)
        if not nxt:
            raise EOFError("Stream ends inside section count")
        nb = nxt[0]
        val |= (nb & 0x7F) << (6 + 7 * (length - 2))
        if (nb & 0x80) == 0:
            return val
    raise ValueError("Count exceeds maximum 5-byte bit6 encoding")


def deobfuscate(stored_bytes, length, magic, unit):
    """
    对 w3strings 容器中存储的字符字节进行解混淆解密。
    unit = 1 表示 UTF-8 编码（次世代版 v164），unit = 2 表示 UTF-16LE 编码（经典版 v162/163）。
    """
    if magic == 0:
        if unit == 2:
            return stored_bytes.decode('utf-16le', errors='replace')
        return stored_bytes.decode('utf-8', errors='replace')

    key = (magic >> 8) & 0xFFFF
    res = bytearray(stored_bytes)
    for i in range(length):
        char_key = ((length + 1) * key) & 0xFFFFFFFF
        if unit == 2:
            res[i * 2] ^= (char_key & 0xFF)
            res[i * 2 + 1] ^= ((char_key >> 8) & 0xFF)
        else:
            res[i] ^= (char_key & 0xFF)
        key = ((key << 1) | (key >> 15)) & 0xFFFF

    if unit == 2:
        return res.decode('utf-16le', errors='replace')
    return res.decode('utf-8', errors='replace')


def clean_html_formatting(text):
    """先剥除 <<GUI_...>> 占位标签，再将 HTML 换行标签转换为换行并清洗样式标签。"""
    t = re.sub(r'<<[^>]+>>', '', text)
    t = re.sub(r'<br\s*/?>', '\n', t, flags=re.IGNORECASE)
    t = re.sub(r'</?(?:i|b|font|color|s)[^>]*>', '', t, flags=re.IGNORECASE)
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()


def classify_text(act_id, khash, text):
    """
    将文本字符串分类为：
    - 'dialogue': NPC台词、剧情字幕、玩家对话选项
    - 'journal': 任务日志、长篇任务记述、任务目标简述
    - 'book_letter': 游戏内书籍、信件、便签、怪物图鉴描述
    - 'ui_system': 系统菜单、图像设置、演职员表、物品/图纸/技能属性说明等系统文本
    """
    t = text.strip()
    if not t:
        return 'ui_system', t

    is_protected_dlg = any(p in t for p in PROTECTED_DIALOGUE_PHRASES)

    # 1. 演职员表与制作人员名单
    if any(k in t for k in [
        'CD PROJEKT', '工程師', '工程师', '總監', '总监', '程式設計師', '程序员', '經理', '经理',
        '專員', '专员', '助理', '服務臺', '服务台', '品保', '质保', '遙測', '遥测',
        '遊戲分析', '游戏分析', '資深', '资深', '首席', '副總裁', '副总裁'
    ]) and len(t) < 40 and not any(p in t for p in ['。', '！', '？', '…', '!', '?']):
        return 'ui_system', t

    # 2. 硬件/主机平台/画质图形设置/系统弹窗、按键、mod.io、图纸、技能属性与教程
    if not is_protected_dlg:
        if PLACEHOLDER_RE.search(t):
            return 'ui_system', t
        if t in UI_EXACT_SET or ITEM_SKILL_PREFIX_RE.search(t):
            return 'ui_system', t
        if QUEST_TITLE_PREFIX_RE.search(t) and len(t) <= 50 and '。' not in t:
            return 'ui_system', t
        if any(k in t for k in [
            'XBOX', 'PlayStation', 'DualShock', 'DirectX', 'NVIDIA', 'AMD', 'Joy-Con', 'mod.io',
            '儲存', '存储', '保存', '存檔', '存档', '登入', '登录', '主選單', '主菜单', '游戏菜单',
            '选项菜单', '选项选单', '快捷菜单', '辅助选项菜单', '商店面板', '工艺面板', '炼金术 面板', '信息面板',
            '光碟', '光盘', '硬碟', '硬盘', '伺服器', '服务器', '設定檔', '配置文件',
            '遊戲主機', '游戏主机', '手稿：', '配方：', '图纸：', '尋寶任務：', '寻宝任务：',
            '反鋸齒', '反锯齿', '垂直同步', '解析度', '分辨率', '全螢幕', '全屏', '顯示模式', '显示模式',
            '按鍵綁定', '按键绑定', '快捷键', '触摸板', '陀螺仪模式', '鼠标传感器',
            '數字鍵盤', '数字键盘', '小鍵盤', '小键盘', '滑鼠靈敏度', '鼠标灵敏度', 'Gamma',
            '未安裝模組', '未安装模组', '游戏模组', '使用条款', '隐私政策', '许可协议',
            '《巫师》字体', 'Krcka Notarska', '字体大小', '字幕字体',
            '替换外观', '所选外观', '点击任务', '单击对话选项', '点击消耗物品标签', '点击图标旁的箭头',
            '勾选框', '物品栏', '消耗物品槽', '突变插槽', '突变诱发物标签', '技能树',
            '单位牌', '游戏板', '昆特牌组面板', '游戏菜单里的“昆特牌组”', '集换式纸牌游戏',
            '教学指南', '小地图', '双击并按住', '在食物上双击', '在所需配方上点击',
            '从配方里头选择', '工艺图纸或炼金配方', '开启昆特牌局', '打开商店面板',
            '标示的选项', '预览选项', '控制选项', '音频选项', '图像选项', '视频选项',
            '游戏玩法选项', '游戏性选项', '游戏设定选项', 'UI 选项', '施放控制选项',
            '开放更多对话选项', '游戏接口组成', '动作响应风格', '更改难度', '新周目游戏',
            '跨平台', '云存档', '拍照模式', '数字特典', '按 <<', '按下 <<', '<<GUI_', '[BUTTON',
            '載入中', '加载中', '读取中', '受損', '受损', '覆寫', '覆盖', '刪除', '删除',
            '未儲存', '未存储', '未保存', '連結失敗', '连接失败',
            '猎魔感官能力──', '猎魔感官能力不仅能强化视觉',
            '护甲匠的工作台能提高装备的护甲值', '将图纸带给拥有正确技能的工匠',
            '找到工艺图纸后，你可以带着它去找', '只要你有正确的原料和图纸，工匠就能替你打造',
        ]):
            return 'ui_system', t
        if STAT_DESC_RE.search(t):
            return 'ui_system', t

    # 3. 带 KeyHash 的装备物品名称与数值属性
    if khash is not None and not is_protected_dlg:
        if not any(p in t for p in ['。', '！', '？', '…', '：', '”', '“', '!', '?']) and len(t) < 25:
            return 'ui_system', t
        if re.match(r'^[+-]?\d+[%点點數秒]?\s*[\u4e00-\u9fa5]+', t) or any(
            k in t for k in ['傷害削減', '伤害削减', '護甲增加', '护甲增加', '毒性等級', '毒性等级']
        ):
            return 'ui_system', t

    # 4. 书籍/书信/文献档案 vs 长篇任务日志边界（与 01_语料清洗与体量核算.py 保持一致）
    clean_preview = clean_html_formatting(t)
    is_long_quest_journal = (
        len(clean_preview) > 150
        and not clean_preview.startswith(('要命的金属坨子', '“', '「', '『', '…', '杰洛特，', '[无法阅读]'))
        and not re.search(r'亲爱的杰洛特|敬启|此致|告示|活动报告|下述签名人|通缉|悬赏', clean_preview[:80])
        and (
            bool(re.match(r'^杰洛特(?![，,：:！!？?])', clean_preview))
            or ('杰洛特' in clean_preview[:45])
            or (bool(JRN_LONG_KEEP_RE.search(clean_preview)) and not any(
                w in clean_preview for w in ['傳說', '传说', '筆記', '笔记', '敬啓', '敬启', '此致', '告示', '親愛的', '亲爱的']
            ))
        )
    )
    if is_long_quest_journal:
        return 'journal', t

    has_html = '<br>' in t.lower() or '<i>' in t.lower()
    if has_html and len(t) > 60:
        return 'book_letter', t
    if len(clean_preview) > 150:
        return 'book_letter', t

    # 5. 短任务目标指引与任务日志（排除以句末对话标点结尾的口头对话）
    if not is_protected_dlg:
        if '猎魔感官能力' in clean_preview or clean_preview.startswith(('使用猎魔感官', '利用狩魔獵人的感官能力', '利用猎魔人的感官能力')):
            return 'journal', t
        if re.match(r'^[（(]可选[）)]', clean_preview):
            return 'journal', t
        if re.match(r'^(?:使用|煎制并使用)', clean_preview) and len(clean_preview) <= 80 and not re.search(r'[。！？…!?]$', clean_preview):
            return 'journal', t
        if any(clean_preview.startswith(prefix) for prefix in [
            '打敗', '打败', '殺死', '杀死', '前往', '尋找', '寻找', '調查', '调查',
            '解救', '搜刮', '與', '与', '跟', '和', '詢問', '询问', '返回', '摧毀', '摧毁',
            '探索', '跟隨', '跟随', '保護', '保护', '點燃', '点燃', '交談', '交谈', '護送', '护送', '逃離', '逃离'
        ]) and len(clean_preview) < 80 and not any(p in clean_preview for p in ['？', '！', '?', '!']):
            if not re.search(r'[。！？…!?]$', clean_preview) or OBJ_END_PUNCT_RE.search(clean_preview):
                return 'journal', t

    # 6. 人物对话与口头台词
    has_sent_punct = any(p in t for p in ['。', '！', '？', '…', '，', '、', '：', '!', '?', ','])
    if has_sent_punct or len(t) >= 4:
        return 'dialogue', t

    return 'ui_system', t


def decode_w3strings(filepath, output_dir=None):
    if not os.path.isfile(filepath):
        print(f"Error: File not found: {filepath}")
        return False

    if output_dir is None:
        base_name = os.path.splitext(os.path.basename(filepath))[0]
        output_dir = os.path.join(os.path.dirname(filepath), f"{base_name}_extracted")

    os.makedirs(output_dir, exist_ok=True)

    print(f"[*] Reading file: {filepath}")
    with open(filepath, "rb") as f:
        f.seek(0, 2)
        file_len = f.tell()
        key2_offset = file_len - 2

        f.seek(0)
        magic_bytes = f.read(4)
        if magic_bytes != b"RTSW":
            print(f"Error: Invalid magic bytes: {magic_bytes}. Expected b'RTSW'.")
            return False

        version, key_head = struct.unpack("<IH", f.read(6))
        count1 = read_section_count(f)
        entries = [struct.unpack("<III", f.read(12)) for _ in range(count1)]

        count2 = read_section_count(f)
        keys = [struct.unpack("<II", f.read(8)) for _ in range(count2)]

        units = read_section_count(f)
        buffer_start = f.tell()

        f.seek(key2_offset)
        key_tail = struct.unpack("<H", f.read(2))[0]
        full_key = (key_head << 16) | key_tail

        lang_info = LANGUAGES.get(full_key, ("unknown", 0x00000000))
        lang_code, magic = lang_info

        unit = 1 if version >= 164 else 2

        print(f"    - Version: {version} ({'UTF-8 Next-Gen' if version >= 164 else 'UTF-16LE Classic'})")
        print(f"    - Language: {lang_code} (Key: 0x{full_key:08X}, Magic: 0x{magic:08X})")
        print(f"    - Total Strings: {len(entries)}")
        print(f"    - Total Key Mappings: {len(keys)}")

        id_to_hash = {kid ^ magic: khash for khash, kid in keys}

        all_records = []
        categories = {
            'dialogue': [],
            'journal': [],
            'book_letter': [],
            'ui_system': []
        }

        print("[*] Decoding and classifying strings...")
        for sid, off, length in entries:
            act_id = sid ^ magic
            khash = id_to_hash.get(act_id)
            f.seek(buffer_start + off * unit)
            raw = f.read(length * unit)
            text = deobfuscate(raw, length, magic, unit)
            cat, clean_t = classify_text(act_id, khash, text)

            all_records.append((act_id, khash, text))
            categories[cat].append((act_id, khash, clean_t))

    all_records.sort(key=lambda r: r[0])
    for cat in categories:
        categories[cat].sort(key=lambda r: r[0])

    print("\nClassification Results:")
    print(f"    - 剧情对话与台词 (Dialogue): {len(categories['dialogue'])} 条")
    print(f"    - 任务日志与纪实 (Journal):  {len(categories['journal'])} 条")
    print(f"    - 书籍书信与图鉴 (Books):    {len(categories['book_letter'])} 条")
    print(f"    - 界面与系统条目 (UI/System):{len(categories['ui_system'])} 条")

    # 1. 导出全量 CSV 汇总
    csv_path = os.path.join(output_dir, "00_all_strings.csv")
    print(f"\n[*] Writing full CSV: {csv_path}")
    with open(csv_path, "w", encoding="utf-8-sig") as out:
        out.write("ID,KeyHashHex,Text\n")
        for aid, kh, txt in all_records:
            kh_str = f"0x{kh:08X}" if kh is not None else ""
            escaped = txt.replace('"', '""')
            out.write(f'{aid},{kh_str},"{escaped}"\n')

    # 2. 导出剧情对话与台词文本
    dlg_path = os.path.join(output_dir, "01_dialogues.txt")
    print(f"[*] Writing dialogues: {dlg_path}")
    with open(dlg_path, "w", encoding="utf-8") as out:
        out.write(f"# 《巫师3：狂猎》 剧情对话与台词总表 (共 {len(categories['dialogue'])} 条)\n")
        out.write("# 格式: [ID] 对白文本\n# (已按ID排序，同场景/对话树自然相连)\n\n")
        for aid, _, txt in categories['dialogue']:
            out.write(f"[{aid}] {txt}\n")

    # 3. 导出任务日志与剧情记述
    jrn_path = os.path.join(output_dir, "02_quest_journal.txt")
    print(f"[*] Writing journal: {jrn_path}")
    with open(jrn_path, "w", encoding="utf-8") as out:
        out.write(f"# 《巫师3：狂猎》 任务日志、剧情记述与目标总表 (共 {len(categories['journal'])} 条)\n\n")
        for aid, _, txt in categories['journal']:
            cleaned = clean_html_formatting(txt)
            out.write(f"【任务记录 ID: {aid}】\n{cleaned}\n\n{'-'*60}\n\n")

    # 4. 导出书籍文献、书信与图鉴
    book_path = os.path.join(output_dir, "03_books_and_letters.txt")
    print(f"[*] Writing books & lore: {book_path}")
    with open(book_path, "w", encoding="utf-8") as out:
        out.write(f"# 《巫师3：狂猎》 书籍文献、书信手稿与怪物图鉴总表 (共 {len(categories['book_letter'])} 条)\n\n")
        for aid, _, txt in categories['book_letter']:
            cleaned = clean_html_formatting(txt)
            out.write(f"【文献/信件 ID: {aid}】\n{cleaned}\n\n{'='*60}\n\n")

    # 5. 导出合并版纯剧情文本（阅读专用版）
    story_all_path = os.path.join(output_dir, "04_story_compilation.txt")
    print(f"[*] Writing combined story compilation: {story_all_path}")
    with open(story_all_path, "w", encoding="utf-8") as out:
        out.write("====================================================================\n")
        out.write("                  《巫师3：狂猎》 剧情文本全集 (阅读版)               \n")
        out.write("====================================================================\n\n")

        out.write("--------------------------------------------------------------------\n")
        out.write("第一部分：世界文献、往来书信与图鉴手稿 (Books & Letters)\n")
        out.write("--------------------------------------------------------------------\n\n")
        for aid, _, txt in categories['book_letter']:
            cleaned = clean_html_formatting(txt)
            out.write(f"【ID: {aid}】\n{cleaned}\n\n")

        out.write("\n--------------------------------------------------------------------\n")
        out.write("第二部分：任务日志、剧情纪实与任务目标 (Quest Journals)\n")
        out.write("--------------------------------------------------------------------\n\n")
        for aid, _, txt in categories['journal']:
            cleaned = clean_html_formatting(txt)
            out.write(f"【ID: {aid}】\n{cleaned}\n\n")

        out.write("\n--------------------------------------------------------------------\n")
        out.write("第三部分：人物对话、过场台词与剧情选项 (Dialogues & Subtitles)\n")
        out.write("--------------------------------------------------------------------\n\n")
        for aid, _, txt in categories['dialogue']:
            out.write(f"[{aid}] {txt}\n")

    print(f"\n[+] Extraction successfully completed! All files saved in:\n    {output_dir}\n")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从 .w3strings 文件中解密提取《巫师3》剧情文本。")
    parser.add_argument("input_file", nargs="?", default="cn.w3strings", help=".w3strings 文件路径")
    parser.add_argument("-o", "--output", default="extracted_texts", help="文本输出目录路径（默认: extracted_texts）")
    args = parser.parse_args()

    decode_w3strings(args.input_file, args.output)
