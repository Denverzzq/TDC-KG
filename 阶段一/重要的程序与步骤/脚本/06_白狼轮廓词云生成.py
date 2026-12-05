# -*- coding: utf-8 -*-
"""
  - 纯白底色 #FFFFFF
  - jieba 清洗后实词词频
  - 指定 Windows 中文字体（simhei.ttf / msyh.ttc）
  - collocations=False、max_words=220、scale=2.5
  - ImageColorGenerator 基于轮廓内部纹理重着色
读取：
  - 源文本及解包程序/词典与规则/alias_and_noise_rules.json（及 witcher_dict.txt、stop_words.txt 用于无缓存回退分词）
  - 重要的程序与步骤/_cache/novel_tokens_by_sent.jsonl & game_tokens_by_turn.jsonl（无缓存时回退读取清洗后语料实时分词）
输出：
  - 词云图片与Echarts_html/高清图/词云掩膜底图/wolf_mask.png、wolf_color_ref_novel.png、wolf_color_ref_game.png
  - 词云图片与Echarts_html/高清图/图4-1a_小说之声_白狼轮廓词云.png & 图4-1b_游戏之声_白狼轮廓词云.png
  - 词云图片与Echarts_html/高清图/附图_小说之声_去人名纯主题词云.png & 附图_游戏之声_去人名纯主题词云.png
"""

import json
import re
from collections import Counter
from pathlib import Path
import numpy as np
import jieba
from PIL import Image, ImageDraw
from wordcloud import WordCloud, ImageColorGenerator

BASE_DIR = Path(r"E:\TDC&KG\阶段一")
CORPUS_DIR = BASE_DIR / "源文本及解包程序" / "清洗后语料"
DICTS_DIR = BASE_DIR / "源文本及解包程序" / "词典与规则"
DICT_PATH = DICTS_DIR / "witcher_dict.txt"
STOP_PATH = DICTS_DIR / "stop_words.txt"
RULES_PATH = DICTS_DIR / "alias_and_noise_rules.json"
CACHE_DIR = BASE_DIR / "重要的程序与步骤" / "_cache"
HD_FIG_DIR = BASE_DIR / "词云图片与Echarts_html" / "高清图"
MASK_DIR = HD_FIG_DIR / "词云掩膜底图"

VALID_WORD_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9·]+$")
HAS_HANZI_RE = re.compile(r"[\u4e00-\u9fff]")

# 优先使用黑体/微软雅黑以保证词云笔画锐利清晰
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
]


def pick_font() -> str:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return p
    raise FileNotFoundError("未找到可用的 Windows 中文字体")


def build_wolf_mask_and_color(size: int = 1200) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    绘制高对比度、纯白背景 (#FFFFFF) 的《猎魔人》狼学派对称徽章狼首轮廓 Mask，
    并生成配套重着色底图（冷铁银灰+深炭黑+绯红双瞳与耳尖过渡，用于 ImageColorGenerator）。
    """
    W = H = size
    cx = W // 2

    # 1. 创建纯白底图用于 Mask（黑色区域为词云填充区，纯白 255 为留白区）
    mask_img = Image.new("RGB", (W, H), (255, 255, 255))
    draw_m = ImageDraw.Draw(mask_img)

    # 狼首轮廓主多边形（左右对称，锐利几何风格，致敬狼学派徽章）
    right_outer = [
        (0, 120),      # 额顶中央凹陷
        (75, 160),     # 内眉骨
        (255, 55),     # 尖锐狼耳外顶
        (295, 250),    # 耳外缘
        (385, 295),    # 上鬃毛刺 1
        (330, 390),    # 鬃毛内凹 1
        (450, 470),    # 侧鬃毛大刺 2
        (365, 555),    # 鬃毛内凹 2
        (425, 650),    # 下颊鬃毛刺 3
        (295, 725),    # 下颌侧翼
        (235, 835),    # 下颚锐角
        (130, 965),    # 吻部下侧
        (48, 1085),    # 狼吻尖端侧翼
        (0, 1110),     # 下巴/鼻尖最底端
    ]
    left_outer = [(-x, y) for x, y in reversed(right_outer[1:-1])]
    full_poly = [(cx + x, y) for x, y in (right_outer + left_outer)]
    draw_m.polygon(full_poly, fill=(10, 10, 10))

    # 镂空细节：狼学派斜挑冷峻双瞳（纯白留白以突出狼首神韵，增强轮廓辨识度）
    right_eye = [
        (cx + 75, 470),
        (cx + 215, 415),
        (cx + 185, 490),
        (cx + 95, 515),
    ]
    left_eye = [(W - x, y) for x, y in right_eye]
    draw_m.polygon(right_eye, fill=(255, 255, 255))
    draw_m.polygon(left_eye, fill=(255, 255, 255))

    # 镂空鼻梁/鼻翼细刻线（极细纯白刻线勾勒面部立体感，不影响大词填入）
    nose_slit = [
        (cx - 18, 860),
        (cx + 18, 860),
        (cx + 10, 955),
        (cx - 10, 955),
    ]
    draw_m.polygon(nose_slit, fill=(255, 255, 255))

    mask_path = MASK_DIR / "wolf_mask.png"
    mask_img.save(mask_path)

    # 2. 创建双版本美学参考着色图（用于 ImageColorGenerator）：
    # 小说版：羊皮纸暗金/深铜/墨黑/绯红点缀；游戏版：寒钢蓝灰/狼眼赤红/玄铁黑
    def make_palette_img(palette_type: str) -> Image.Image:
        arr = np.full((H, W, 3), 255, dtype=np.uint8)
        yy, xx = np.mgrid[0:H, 0:W]
        dist = np.sqrt(((xx - cx) / (W * 0.45)) ** 2 + ((yy - H * 0.54) / (H * 0.48)) ** 2)
        dist = np.clip(dist, 0.0, 1.0)

        if palette_type == "novel":
            # 深墨棕 -> 古铜金 -> 暗绯红过渡
            r = (42 + 125 * (1 - dist) * 0.65 + 45 * np.sin(yy / 180.0)).clip(25, 185)
            g = (32 + 78 * (1 - dist) * 0.55).clip(20, 130)
            b = (28 + 38 * (1 - dist) * 0.45).clip(18, 90)
        else:
            # 游戏冷峻猎魔人：寒钢深蓝 -> 枪灰 -> 狼徽赤红点缀
            r = (32 + 145 * np.exp(-((dist - 0.32) ** 2) / 0.03) * 0.75).clip(22, 185)
            g = (44 + 62 * (1 - dist)).clip(25, 115)
            b = (68 + 82 * (1 - dist)).clip(35, 155)

        arr[:, :, 0] = r.astype(np.uint8)
        arr[:, :, 1] = g.astype(np.uint8)
        arr[:, :, 2] = b.astype(np.uint8)

        # 仅保留 mask 黑色区域为彩色，背景严格维持纯白 #FFFFFF
        mask_arr = np.array(mask_img)
        white_bg = mask_arr[:, :, 0] > 200
        arr[white_bg] = [255, 255, 255]
        return Image.fromarray(arr)

    novel_ref = make_palette_img("novel")
    game_ref = make_palette_img("game")
    novel_ref.save(MASK_DIR / "wolf_color_ref_novel.png")
    game_ref.save(MASK_DIR / "wolf_color_ref_game.png")

    return np.array(mask_img), np.array(novel_ref), np.array(game_ref)


def load_content_tokens(is_novel: bool) -> list[list[str]]:
    """优先读取脚本 04 的缓存分词；若无缓存，则直接读取清洗后语料实时分词。"""
    cache_path = CACHE_DIR / ("novel_tokens_by_sent.jsonl" if is_novel else "game_tokens_by_turn.jsonl")
    if cache_path.exists():
        rows = []
        with cache_path.open("r", encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    rows.append(json.loads(ln)["content"])
        return rows

    stopwords = {
        ln.strip()
        for ln in STOP_PATH.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    }
    tok = jieba.Tokenizer()
    tok.load_userdict(str(DICT_PATH))

    rows = []
    if is_novel:
        text = (CORPUS_DIR / "小说_去版权目录纯正文.txt").read_text(encoding="utf-8")
        for ln in text.splitlines():
            if ln.strip():
                rows.append([w for w in tok.cut(ln) if VALID_WORD_RE.match(w) and w not in stopwords and HAS_HANZI_RE.search(w) and len(w) >= 2])
    else:
        with (CORPUS_DIR / "游戏_主干对白清洗版.jsonl").open("r", encoding="utf-8") as f:
            for ln in f:
                if not ln.strip():
                    continue
                t = json.loads(ln).get("text", "").strip()
                if t:
                    rows.append([w for w in tok.cut(t) if VALID_WORD_RE.match(w) and w not in stopwords and HAS_HANZI_RE.search(w) and len(w) >= 2])
    return rows


def count_freqs(token_lists: list[list[str]], extra_filter: set[str] | None = None) -> dict[str, int]:
    cnt = Counter()
    for toks in token_lists:
        for w in toks:
            if extra_filter and w in extra_filter:
                continue
            cnt[w] += 1
    return dict(cnt)


def render_wordcloud(freqs: dict[str, int], mask_arr: np.ndarray, color_arr: np.ndarray, font_path: str, out_path: Path):
    wc = WordCloud(
        font_path=font_path,
        background_color="#FFFFFF",
        mask=mask_arr,
        max_words=220,
        min_font_size=10,
        max_font_size=135,
        scale=2.5,
        collocations=False,
        prefer_horizontal=0.78,
        margin=2,
        random_state=42,
    )
    wc.generate_from_frequencies(freqs)
    color_gen = ImageColorGenerator(color_arr)
    wc.recolor(color_func=color_gen, random_state=42)
    wc.to_file(str(out_path))


def main():
    HD_FIG_DIR.mkdir(parents=True, exist_ok=True)
    MASK_DIR.mkdir(parents=True, exist_ok=True)
    font_path = pick_font()
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    # 词云额外过滤纯叙述性动作词/无主题色彩高频副词，保留核心主题与人物/实体词汇
    wc_extra_stop = {"说道", "问道", "回答", "看着", "听到", "出来", "起来", "进去", "回去", "过去", "过来"}

    print("[1/3] 绘制纯白底色白狼徽章 Mask 与重着色底图...")
    mask_arr, novel_ref, game_ref = build_wolf_mask_and_color(1200)

    print("[2/3] 统计清洗后高频实词并渲染小说/游戏双版本词云...")
    novel_tokens = load_content_tokens(is_novel=True)
    game_tokens = load_content_tokens(is_novel=False)

    novel_freqs = count_freqs(novel_tokens, wc_extra_stop)
    game_freqs = count_freqs(game_tokens, wc_extra_stop)

    render_wordcloud(novel_freqs, mask_arr, novel_ref, font_path, HD_FIG_DIR / "图4-1a_小说之声_白狼轮廓词云.png")
    render_wordcloud(game_freqs, mask_arr, game_ref, font_path, HD_FIG_DIR / "图4-1b_游戏之声_白狼轮廓词云.png")

    # 额外输出“去核心人名纯主题版”词云以便对比
    no_names_stop = wc_extra_stop | set(rules["major_character_names_filter"])
    novel_freqs_theme = count_freqs(novel_tokens, no_names_stop)
    game_freqs_theme = count_freqs(game_tokens, no_names_stop)
    render_wordcloud(novel_freqs_theme, mask_arr, novel_ref, font_path, HD_FIG_DIR / "附图_小说之声_去人名纯主题词云.png")
    render_wordcloud(game_freqs_theme, mask_arr, game_ref, font_path, HD_FIG_DIR / "附图_游戏之声_去人名纯主题词云.png")

    print("[3/3] 词云渲染完成！输出目录:", HD_FIG_DIR)


if __name__ == "__main__":
    main()
