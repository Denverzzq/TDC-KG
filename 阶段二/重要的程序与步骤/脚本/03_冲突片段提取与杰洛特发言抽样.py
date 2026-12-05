# -*- coding: utf-8 -*-
"""
阶段二 - 脚本 03：冲突片段句子提取与杰洛特发言抽样
读取：
  - E:\\TDC&KG\\阶段一\\源文本及解包程序\\清洗后语料\\小说_去版权目录纯正文.txt
  - E:\\TDC&KG\\阶段一\\源文本及解包程序\\清洗后语料\\游戏_主干对白清洗版.jsonl
  - (可选) E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\小说_杰洛特对话核验清单.json
  - (可选) E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\游戏_杰洛特对话核验清单.json
输出：
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\冲突片段句子\\小说_布拉维坎集市冲突句子.json
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\冲突片段句子\\游戏_血腥男爵与呢喃山丘冲突句子.json
  - E:\\TDC&KG\\阶段二\\语料样本与标注结果\\杰洛特发言抽样\\小说_杰洛特对话抽样.jsonl
  - E:\\TDC&KG\\阶段二\\重要的程序与步骤\\_cache\\游戏_杰洛特对话候选池.jsonl
  - (存在核验清单时) E:\\TDC&KG\\阶段二\\语料样本与标注结果\\杰洛特发言抽样\\游戏_杰洛特对话与选项抽样.jsonl
修正说明：
  1. 小说冲突片段切句保留句内省略号停顿与插话承接（不再将“我……好冷”“杰洛特……抱住我”
     “这……”切碎为单字碎片），精确提取 68 句连续文本；
  2. 游戏冲突片段显式剔除 8 条 UI 对话选项重复条目、3 条杀死树灵互斥分支与 3 条变形术闲聊分支，
     精确还原单一“释放树灵”纯净主线 50 句；
  3. 游戏杰洛特抽样规则显式排除古代狼学派猎魔人雷纳德等非杰洛特自称条目，并在存在核验清单时
     直接从全量候选池精确抽取已人工剔除 25 条非杰洛特后的 95 轮有效样本。
"""

import json
import re
from pathlib import Path

STAGE1_CORPUS_DIR = Path(r"E:\TDC&KG\阶段一\源文本及解包程序\清洗后语料")
BASE_DIR = Path(__file__).resolve().parents[2]
SAMPLE_DIR = BASE_DIR / "语料样本与标注结果"
CONFLICT_DIR = SAMPLE_DIR / "冲突片段句子"
GERALT_DIR = SAMPLE_DIR / "杰洛特发言抽样"
CACHE_DIR = BASE_DIR / "重要的程序与步骤" / "_cache"

SENT_SPLIT_RE = re.compile(r"(?:[。！？!?]+|……+|…+|\n+)")
CONFLICT_BASE_SPLIT_RE = re.compile(r"(?:[。！？!?]+|\n+)")
CONFLICT_ELLIPSIS_END_QUOTE_RE = re.compile(r"……+”(?=(?:(?!“).)*$)")
QUOTE_STRIP_CHARS = " \t\r\n“”\"'‘’「」『』（）()"
CONFLICT_NOVEL_STRIP_CHARS = " \t\r\n“”\"'「」『』（）()…"
VALID_CHAR_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")

# 游戏冲突片段（ID 382500-382684）须剔除的 UI 对话选项与互斥分支（单一“释放树灵”纯净路线）
GAME_CONFLICT_UI_OPTION_IDS = {
    "382502", "382504", "382551", "382553",
    "382599", "382603", "382605", "382654",
}
GAME_CONFLICT_KILL_SPIRIT_BRANCH_IDS = {"382516", "382518", "382585"}
GAME_CONFLICT_POLYMORPH_BRANCH_IDS = {"382607", "382609", "382611"}
GAME_CONFLICT_EXCLUDE_IDS = (
    GAME_CONFLICT_UI_OPTION_IDS
    | GAME_CONFLICT_KILL_SPIRIT_BRANCH_IDS
    | GAME_CONFLICT_POLYMORPH_BRANCH_IDS
)

# 小说中明确将说话人归属给杰洛特的引语模式
NOVEL_GERALT_AFTER_RE = re.compile(
    r"“([^”]{6,180})”\s*(?:利维亚的)?(?:杰洛特|白狼|猎魔人)"
    r"[^“。\n]{0,16}(?:说|道|问|答|低语|冷笑|笑|叹|重复|补充|打断|叫|喊|插嘴|回答|解释|嘟囔|开口)"
)
NOVEL_GERALT_BEFORE_RE = re.compile(
    r"(?:利维亚的)?(?:杰洛特|白狼|猎魔人)[^“\n]{0,16}"
    r"(?:说|道|问|答|低语|冷笑|回答|解释|嘟囔)[：:]\s*“([^”]{6,180})”"
)
OTHER_WITCHER_RE = re.compile(r"维瑟米尔|兰伯特|艾斯卡尔|雷欧|柯恩")

# 游戏无说话人标签下，采用身份独立、不偏向特定情绪/风格的上下文规则筛选候选池
QUEST_OBJ_RE = re.compile(
    r"^(?:使用猎魔感官|调查|前往|寻找|跟随|查看|阅读|打开|击败|杀死|摧毁|收集|回到|向.+汇报|和.+交谈|与.+讲话|把.+交给)"
)
VOCATIVE_RE = re.compile(r"(?:^|[，,、：:！？!?\s])(?:杰洛特|白狼|猎魔人)(?:[，,。！？!?…\s]|$)")
SELF_ID_RE = re.compile(r"(?:我叫杰洛特|我是杰洛特|我是个?猎魔人|我的徽章|猎魔人守则|猎魔人的本分)")
NON_GERALT_WITCHER_SELF_RE = re.compile(r"(?:我的徽章是学派宗师发的|和凯尔莫罕所有的猎魔人一样)")


def split_sentences(text: str) -> list[str]:
    raw_parts = SENT_SPLIT_RE.split(text)
    sents = []
    for p in raw_parts:
        s = p.strip(QUOTE_STRIP_CHARS)
        if not s or not VALID_CHAR_RE.search(s):
            continue
        sents.append(s)
    return sents


def split_novel_conflict_sentences(text: str) -> list[str]:
    """
    小说冲突片段切句：保留句内省略号停顿与插话承接（如“我……好冷”“杰洛特……抱住我”
    及“这……”他说着……“就是你说的‘小恶’”），仅在句末终结标点或无后续引语承接的
    引语结尾省略号处切分。
    """
    sents = []
    for base_part in CONFLICT_BASE_SPLIT_RE.split(text):
        for sub_part in CONFLICT_ELLIPSIS_END_QUOTE_RE.split(base_part):
            s = sub_part.strip(CONFLICT_NOVEL_STRIP_CHARS)
            if not s or not VALID_CHAR_RE.search(s):
                continue
            sents.append(s)
    return sents


def extract_conflict_slices(novel_lines: list[str], game_dlgs: list[dict]) -> None:
    """
    提取两段完整连续冲突对白：
      1. 小说《勿以恶小》第1234-1268行（伦芙芮落败至凯尔迪米恩逐客，合并省略号碎片后 68 句）
      2. 游戏威伦《呢喃山丘与林中夫人》ID 382500-382684（剔除 8 条 UI 选项与 6 条互斥分支，
         保留单一“释放树灵”纯净路线 50 句）
    """
    novel_slice = []
    seq = 0
    for line_offset, ln in enumerate(novel_lines[1233:1268], start=1234):
        for s in split_novel_conflict_sentences(ln):
            seq += 1
            novel_slice.append({
                "seq": seq,
                "corpus": "《猎魔人》小说",
                "chapter": "《勿以恶小》布拉维坎集市",
                "source_id": f"L{line_offset}",
                "text": s,
            })

    game_slice = []
    seq = 0
    for d in game_dlgs:
        if 382500 <= d["id"] <= 382684:
            if str(d["id"]) in GAME_CONFLICT_EXCLUDE_IDS:
                continue
            for s in split_sentences(d["text"]):
                seq += 1
                game_slice.append({
                    "seq": seq,
                    "corpus": "《巫师3》游戏",
                    "chapter": "威伦《呢喃山丘与林中夫人》冲突",
                    "source_id": str(d["id"]),
                    "text": s,
                })

    (CONFLICT_DIR / "小说_布拉维坎集市冲突句子.json").write_text(
        json.dumps(novel_slice, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (CONFLICT_DIR / "游戏_血腥男爵与呢喃山丘冲突句子.json").write_text(
        json.dumps(game_slice, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"冲突片段提取完成：小说 {len(novel_slice)} 句，游戏 {len(game_slice)} 句（已剔除 {len(GAME_CONFLICT_EXCLUDE_IDS)} 条 UI/互斥分支）。")


def extract_novel_geralt_samples(novel_lines: list[str], target_n: int = 120) -> list[dict]:
    """从小说引号直接引语中提取归属明确的杰洛特单轮发言，并在全书范围等距抽样 120 轮。"""
    pool = []
    for idx, ln in enumerate(novel_lines, 1):
        m_after = NOVEL_GERALT_AFTER_RE.search(ln)
        m_before = NOVEL_GERALT_BEFORE_RE.search(ln)
        if m_before and not m_after and re.search(r"(?:向|对|朝|直视|看着|问|冲)(?:利维亚的)?(?:杰洛特|白狼|猎魔人)", ln):
            m_before = None
        m = m_after or m_before
        if not m:
            continue
        # 若归属词是泛称“猎魔人”且同段提及维瑟米尔等其他猎魔人，则跳过以防歧义
        if "杰洛特" not in ln and "白狼" not in ln and OTHER_WITCHER_RE.search(ln):
            continue
        # 若同段后面紧跟同一说话人的后续引号，合并为完整一轮发言
        utterance = m.group(1).strip()
        if m_after:
            tail = ln[m_after.end():]
            cont = re.match(r"^[^“。\n]{0,10}[，,]?\s*“([^”]{4,180})”", tail)
            if cont:
                if utterance.endswith(("。", "？", "！", "…")):
                    utterance = utterance + cont.group(1).strip()
                else:
                    utterance = utterance.rstrip("，,") + "，" + cont.group(1).strip()
        if 12 <= len(utterance) <= 200:
            pool.append({
                "sample_id": f"N_{idx}",
                "corpus": "《猎魔人》小说",
                "source_id": f"L{idx}",
                "text": utterance,
                "context": ln[:180],
            })

    verified_novel_path = CACHE_DIR / "小说_杰洛特对话核验清单.json"
    if verified_novel_path.exists():
        wanted = set(json.loads(verified_novel_path.read_text(encoding="utf-8")))
        selected = [item for item in pool if item["source_id"] in wanted]
    elif len(pool) <= target_n:
        selected = pool
    else:
        step_indices = [int(round(i * (len(pool) - 1) / (target_n - 1))) for i in range(target_n)]
        selected = [pool[i] for i in step_indices]

    for i, item in enumerate(selected, 1):
        item["seq"] = i

    with (GERALT_DIR / "小说_杰洛特对话抽样.jsonl").open("w", encoding="utf-8") as f:
        for item in selected:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"小说杰洛特候选池 {len(pool)} 轮，等距抽样输出 {len(selected)} 轮。")
    return selected


def build_game_geralt_pool(game_dlgs: list[dict], pool_target: int = 240) -> list[dict]:
    """
    构建游戏杰洛特对白候选池（保留前后句上下文以便核验说话人归属）。
    采用自称身份匹配与邻接NPC呼告匹配两种中性规则，避免按情绪/风格关键词筛样，
    并排除其他猎魔人自称（如古代狼学派雷纳德）。
    """
    raw_pool = []
    n = len(game_dlgs)
    for i, d in enumerate(game_dlgs):
        t = d["text"].strip()
        if not (10 <= len(t) <= 120):
            continue
        if QUEST_OBJ_RE.search(t):
            continue
        if VOCATIVE_RE.search(t):
            continue
        if NON_GERALT_WITCHER_SELF_RE.search(t):
            continue

        prev_t = game_dlgs[i - 1]["text"].strip() if i > 0 and (d["id"] - game_dlgs[i - 1]["id"] <= 15) else ""
        next_t = game_dlgs[i + 1]["text"].strip() if i + 1 < n and (game_dlgs[i + 1]["id"] - d["id"] <= 15) else ""

        rule = ""
        if SELF_ID_RE.search(t):
            rule = "自称身份"
        elif (prev_t and VOCATIVE_RE.search(prev_t)) or (next_t and VOCATIVE_RE.search(next_t)):
            if "我" in t or t.endswith("？") or t.endswith("。"):
                rule = "邻接呼告"

        if rule:
            raw_pool.append({
                "sample_id": f"G_{d['id']}",
                "corpus": "《巫师3》游戏",
                "source_id": str(d["id"]),
                "rule": rule,
                "text": t,
                "prev_text": prev_t,
                "next_text": next_t,
            })

    if len(raw_pool) > pool_target:
        step_indices = [int(round(i * (len(raw_pool) - 1) / (pool_target - 1))) for i in range(pool_target)]
        pool = [raw_pool[i] for i in step_indices]
    else:
        pool = raw_pool

    with (CACHE_DIR / "游戏_杰洛特对话候选池.jsonl").open("w", encoding="utf-8") as f:
        for item in pool:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    verified_list_path = CACHE_DIR / "游戏_杰洛特对话核验清单.json"
    if verified_list_path.exists():
        verified_ids = [str(x) for x in json.loads(verified_list_path.read_text(encoding="utf-8"))]
        raw_by_id = {item["source_id"]: item for item in raw_pool}
        final_samples = []
        for sid in verified_ids:
            if sid in raw_by_id:
                final_samples.append(dict(raw_by_id[sid]))
        for i, item in enumerate(final_samples, 1):
            item["seq"] = i
        with (GERALT_DIR / "游戏_杰洛特对话与选项抽样.jsonl").open("w", encoding="utf-8") as f:
            for item in final_samples:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        print(f"游戏杰洛特候选池 {len(raw_pool)} 轮，抽样池 {len(pool)} 轮，依据人工核验清单输出 {len(final_samples)} 轮有效杰洛特样本。")
    else:
        print(f"游戏杰洛特候选池 {len(raw_pool)} 轮，已保存 {len(pool)} 轮至 _cache/游戏_杰洛特对话候选池.jsonl 待核验。")
    return pool


def main() -> None:
    CONFLICT_DIR.mkdir(parents=True, exist_ok=True)
    GERALT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    novel_lines = (STAGE1_CORPUS_DIR / "小说_去版权目录纯正文.txt").read_text(encoding="utf-8").splitlines()
    game_dlgs = [
        json.loads(ln)
        for ln in (STAGE1_CORPUS_DIR / "游戏_主干对白清洗版.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    extract_conflict_slices(novel_lines, game_dlgs)
    extract_novel_geralt_samples(novel_lines, target_n=120)
    build_game_geralt_pool(game_dlgs, pool_target=240)


if __name__ == "__main__":
    main()
