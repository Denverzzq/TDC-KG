# -*- coding: utf-8 -*-
"""
读取：
  - 源文本及解包程序/清洗后语料/小说_去版权目录纯正文.txt & 游戏_主干对白清洗版.jsonl
  - 源文本及解包程序/词典与规则/witcher_dict.txt、stop_words.txt、alias_and_noise_rules.json
输出：
  - 重要的程序与步骤/_cache/novel_tokens_by_sent.jsonl & game_tokens_by_turn.jsonl（供脚本 05/06 复用）
  - 重要的程序与步骤/_cache/zipf_curve_points.csv（供脚本 07 绘制齐普夫曲线复用）
  - 重要的程序与步骤/统计数据表/表_全文实词Top20.csv
  - 重要的程序与步骤/统计数据表/表_词汇多样性TTR与STTR.csv
  - 重要的程序与步骤/统计数据表/表3-4a_TFIDF_Top20_含专名.csv & 表3-4b_TFIDF_Top20_去人名.csv
  - 重要的程序与步骤/统计数据表/表_齐普夫定律拟合指标.csv
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path
import numpy as np
import jieba
from sklearn.feature_extraction.text import TfidfVectorizer
from scipy import stats

BASE_DIR = Path(r"E:\TDC&KG\阶段一")
CORPUS_DIR = BASE_DIR / "源文本及解包程序" / "清洗后语料"
DICTS_DIR = BASE_DIR / "源文本及解包程序" / "词典与规则"
DICT_PATH = DICTS_DIR / "witcher_dict.txt"
STOP_PATH = DICTS_DIR / "stop_words.txt"
RULES_PATH = DICTS_DIR / "alias_and_noise_rules.json"
STEPS_DIR = BASE_DIR / "重要的程序与步骤"
TABLES_DIR = STEPS_DIR / "统计数据表"
CACHE_DIR = STEPS_DIR / "_cache"

VALID_WORD_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9·]+$")
HAS_HANZI_RE = re.compile(r"[\u4e00-\u9fff]")
SENT_SPLIT_RE = re.compile(r"(?:[。！？!?]+|……+|…+|\n+)")
QUOTE_STRIP_CHARS = " \t\r\n“”\"'‘’「」『』（）()"


def load_stopwords() -> set[str]:
    return {
        ln.strip()
        for ln in STOP_PATH.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    }


def split_sentences(text: str) -> list[str]:
    parts = SENT_SPLIT_RE.split(text)
    out = []
    for p in parts:
        s = p.strip(QUOTE_STRIP_CHARS)
        if s and re.search(r"[\u4e00-\u9fffA-Za-z0-9]", s):
            out.append(s)
    return out


def compute_sttr(tokens: list[str], chunk_size: int = 1000) -> float:
    """计算标准化类符-形符比 STTR（每 1,000 词计算一次 TTR 取均值，消除文本长度微差）。"""
    if len(tokens) < chunk_size:
        return len(set(tokens)) / len(tokens) if tokens else 0.0
    ratios = []
    for i in range(0, len(tokens) - chunk_size + 1, chunk_size):
        seg = tokens[i : i + chunk_size]
        ratios.append(len(set(seg)) / chunk_size)
    return float(np.mean(ratios))


def build_chunks(sent_token_lists: list[list[str]], target_tokens: int = 5000) -> list[str]:
    """将按顺序排列的分词句列表切分为等规模文档块（约 5,000 实词/块）用于 TF-IDF。"""
    docs = []
    cur = []
    for toks in sent_token_lists:
        cur.extend(toks)
        if len(cur) >= target_tokens:
            docs.append(" ".join(cur))
            cur = []
    if cur:
        docs.append(" ".join(cur))
    return docs


def extract_tfidf_top20(novel_docs: list[str], game_docs: list[str], extra_exclude: set[str] | None = None) -> list[dict]:
    """计算小说文档组与游戏文档组 TF-IDF 均值及跨媒介区分度 Top-20。"""
    all_docs = novel_docs + game_docs
    n_cnt = len(novel_docs)

    vec = TfidfVectorizer(
        tokenizer=str.split,
        preprocessor=None,
        token_pattern=None,
        lowercase=False,
        min_df=3,
        max_df=0.95,
    )
    X = vec.fit_transform(all_docs)
    vocab = np.array(vec.get_feature_names_out())

    n_mean = np.asarray(X[:n_cnt].mean(axis=0)).ravel()
    g_mean = np.asarray(X[n_cnt:].mean(axis=0)).ravel()

    # 仅保留长度>=2、含汉字、非纯数字且不在额外排除集中的词
    mask = np.array([
        (len(w) >= 2)
        and bool(HAS_HANZI_RE.search(w))
        and not w.isdigit()
        and (extra_exclude is None or w not in extra_exclude)
        for w in vocab
    ])

    vocab_f = vocab[mask]
    n_f = n_mean[mask]
    g_f = g_mean[mask]

    # 按跨组净优势（n_mean - g_mean）各自排序取 Top-20
    n_diff = n_f - g_f
    g_diff = g_f - n_f

    n_top_idx = np.argsort(-n_diff)[:20]
    g_top_idx = np.argsort(-g_diff)[:20]

    rows = []
    for rank in range(20):
        ni = n_top_idx[rank]
        gi = g_top_idx[rank]
        rows.append({
            "rank": rank + 1,
            "novel_word": str(vocab_f[ni]),
            "novel_mean_tfidf": round(float(n_f[ni]), 5),
            "novel_advantage": round(float(n_diff[ni]), 5),
            "game_word": str(vocab_f[gi]),
            "game_mean_tfidf": round(float(g_f[gi]), 5),
            "game_advantage": round(float(g_diff[gi]), 5),
        })
    return rows


def fit_zipf(counter: Counter) -> tuple[dict, list[dict]]:
    """计算齐普夫定律全词表及主体区间（r=10..5000）双对数线性拟合与抽样点。"""
    sorted_items = counter.most_common()
    total_tokens = sum(counter.values())
    ranks = np.arange(1, len(sorted_items) + 1, dtype=np.float64)
    freqs = np.array([cnt for _, cnt in sorted_items], dtype=np.float64)

    log_r = np.log10(ranks)
    log_f = np.log10(freqs)

    # 全词表拟合
    res_all = stats.linregress(log_r, log_f)
    # 主体区间拟合（10 <= r <= min(5000, V)）避免头部少数超高频词与尾部 hapax 截断偏移
    hi = min(5000, len(sorted_items))
    res_body = stats.linregress(log_r[9:hi], log_f[9:hi])

    top10_share = sum(cnt for _, cnt in sorted_items[:10]) / total_tokens * 100
    top100_share = sum(cnt for _, cnt in sorted_items[:100]) / total_tokens * 100
    hapax_cnt = sum(1 for _, cnt in sorted_items if cnt == 1)

    metrics = {
        "total_tokens": int(total_tokens),
        "vocab_size": int(len(sorted_items)),
        "zipf_alpha_all": round(float(-res_all.slope), 4),
        "zipf_r2_all": round(float(res_all.rvalue ** 2), 4),
        "zipf_alpha_body_10_5000": round(float(-res_body.slope), 4),
        "zipf_r2_body_10_5000": round(float(res_body.rvalue ** 2), 4),
        "top10_token_share_pct": round(float(top10_share), 2),
        "top100_token_share_pct": round(float(top100_share), 2),
        "hapax_legomena_count": int(hapax_cnt),
        "hapax_vocab_pct": round(float(hapax_cnt / len(sorted_items) * 100), 2),
    }

    # 为 ECharts 采样约 250 个均匀对数点（保留头部前 30 排名 + 对数均匀抽样）
    sample_idx = sorted(set(list(range(min(30, len(sorted_items)))) + [
        int(x) for x in np.unique(np.round(np.geomspace(1, len(sorted_items), 220)).astype(int) - 1)
    ]))
    pts = []
    for idx in sample_idx:
        w, c = sorted_items[idx]
        r = idx + 1
        pts.append({
            "rank": r,
            "freq": int(c),
            "log10_rank": round(float(np.log10(r)), 4),
            "log10_freq": round(float(np.log10(c)), 4),
            "word": w,
        })
    return metrics, pts


def main():
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    stopwords = load_stopwords()
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    major_names = set(rules["major_character_names_filter"])

    tok = jieba.Tokenizer()
    tok.load_userdict(str(DICT_PATH))

    print("[1/4] 分词并缓存小说句子与游戏对话轮次...")
    novel_text = (CORPUS_DIR / "小说_去版权目录纯正文.txt").read_text(encoding="utf-8")
    novel_sents = split_sentences(novel_text)

    dlg_records = []
    with (CORPUS_DIR / "游戏_主干对白清洗版.jsonl").open("r", encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                obj = json.loads(ln)
                if obj["text"].strip():
                    dlg_records.append(obj)

    novel_all_words = []
    novel_content_sents = []
    with (CACHE_DIR / "novel_tokens_by_sent.jsonl").open("w", encoding="utf-8") as f_out:
        for s in novel_sents:
            all_toks = [w for w in tok.cut(s) if VALID_WORD_RE.match(w)]
            content_toks = [w for w in all_toks if w not in stopwords and HAS_HANZI_RE.search(w) and len(w) >= 2]
            novel_all_words.extend(all_toks)
            if content_toks:
                novel_content_sents.append(content_toks)
            f_out.write(json.dumps({"all": all_toks, "content": content_toks}, ensure_ascii=False) + "\n")

    game_all_words = []
    game_content_turns = []
    with (CACHE_DIR / "game_tokens_by_turn.jsonl").open("w", encoding="utf-8") as f_out:
        for rec in dlg_records:
            turn_all = [w for w in tok.cut(rec["text"]) if VALID_WORD_RE.match(w)]
            turn_content = [w for w in turn_all if w not in stopwords and HAS_HANZI_RE.search(w) and len(w) >= 2]
            game_all_words.extend(turn_all)
            if turn_content:
                game_content_turns.append(turn_content)
            # 按句切分后也缓存句级实词序列，供严格不跨句窗口共现使用
            sent_contents = []
            for s in split_sentences(rec["text"]):
                sc = [w for w in tok.cut(s) if VALID_WORD_RE.match(w) and w not in stopwords and HAS_HANZI_RE.search(w) and len(w) >= 2]
                if sc:
                    sent_contents.append(sc)
            f_out.write(json.dumps({"id": rec["id"], "all": turn_all, "content": turn_content, "sent_contents": sent_contents}, ensure_ascii=False) + "\n")

    print("[2/4] 计算全文实词 Top-20 与 TTR / STTR...")
    n_content_flat = [w for s in novel_content_sents for w in s]
    g_content_flat = [w for s in game_content_turns for w in s]
    n_top20 = Counter(n_content_flat).most_common(20)
    g_top20 = Counter(g_content_flat).most_common(20)

    top20_rows = []
    for i in range(20):
        nw, nc = n_top20[i]
        gw, gc = g_top20[i]
        top20_rows.append({
            "rank": i + 1,
            "novel_word": nw,
            "novel_count": nc,
            "novel_per_10k_tokens": round(nc / len(n_content_flat) * 10000, 2),
            "game_word": gw,
            "game_count": gc,
            "game_per_10k_tokens": round(gc / len(g_content_flat) * 10000, 2),
        })
    with (TABLES_DIR / "表_全文实词Top20.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(top20_rows[0].keys()))
        w.writeheader()
        w.writerows(top20_rows)

    ttr_summary = [
        {
            "corpus": "《猎魔人》小说纯正文",
            "all_tokens": len(novel_all_words),
            "all_types": len(set(novel_all_words)),
            "all_ttr": round(len(set(novel_all_words)) / len(novel_all_words), 4),
            "all_sttr_1000": round(compute_sttr(novel_all_words, 1000), 4),
            "content_tokens_len2": len(n_content_flat),
            "content_types_len2": len(set(n_content_flat)),
            "content_ttr_len2": round(len(set(n_content_flat)) / len(n_content_flat), 4),
            "content_sttr_1000": round(compute_sttr(n_content_flat, 1000), 4),
        },
        {
            "corpus": "《巫师3》主干对白",
            "all_tokens": len(game_all_words),
            "all_types": len(set(game_all_words)),
            "all_ttr": round(len(set(game_all_words)) / len(game_all_words), 4),
            "all_sttr_1000": round(compute_sttr(game_all_words, 1000), 4),
            "content_tokens_len2": len(g_content_flat),
            "content_types_len2": len(set(g_content_flat)),
            "content_ttr_len2": round(len(set(g_content_flat)) / len(g_content_flat), 4),
            "content_sttr_1000": round(compute_sttr(g_content_flat, 1000), 4),
        },
    ]
    with (TABLES_DIR / "表_词汇多样性TTR与STTR.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ttr_summary[0].keys()))
        w.writeheader()
        w.writerows(ttr_summary)

    print("[3/4] 计算 TF-IDF Top-20（含专名 & 过滤主要人名双口径）...")
    novel_docs = build_chunks(novel_content_sents, target_tokens=5000)
    game_docs = build_chunks(game_content_turns, target_tokens=5000)

    tfidf_with_names = extract_tfidf_top20(novel_docs, game_docs, extra_exclude=None)
    tfidf_no_names = extract_tfidf_top20(novel_docs, game_docs, extra_exclude=major_names)

    with (TABLES_DIR / "表3-4a_TFIDF_Top20_含专名.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(tfidf_with_names[0].keys()))
        w.writeheader()
        w.writerows(tfidf_with_names)
    with (TABLES_DIR / "表3-4b_TFIDF_Top20_去人名.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(tfidf_no_names[0].keys()))
        w.writeheader()
        w.writerows(tfidf_no_names)

    print("[4/4] 拟合齐普夫定律（Zipf's Law）...")
    n_zipf_m, n_zipf_pts = fit_zipf(Counter(novel_all_words))
    g_zipf_m, g_zipf_pts = fit_zipf(Counter(game_all_words))

    zipf_rows = [
        {"corpus": "《猎魔人》小说纯正文", **n_zipf_m},
        {"corpus": "《巫师3》主干对白", **g_zipf_m},
    ]
    with (TABLES_DIR / "表_齐普夫定律拟合指标.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(zipf_rows[0].keys()))
        w.writeheader()
        w.writerows(zipf_rows)

    curve_rows = []
    for p in n_zipf_pts:
        curve_rows.append({"corpus": "novel", **p})
    for p in g_zipf_pts:
        curve_rows.append({"corpus": "game", **p})
    with (CACHE_DIR / "zipf_curve_points.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(curve_rows[0].keys()))
        w.writeheader()
        w.writerows(curve_rows)

    print("[+] 脚本 04 完成！词频/TTR、双口径 TF-IDF Top-20 与齐普夫拟合已输出至", TABLES_DIR)


if __name__ == "__main__":
    main()
