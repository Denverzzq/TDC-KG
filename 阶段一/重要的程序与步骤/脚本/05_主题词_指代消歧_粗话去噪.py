# -*- coding: utf-8 -*-
"""
读取：
  - 源文本及解包程序/清洗后语料/小说_去版权目录纯正文.txt & 游戏_主干对白清洗版.jsonl
  - 源文本及解包程序/词典与规则/alias_and_noise_rules.json（及 witcher_dict.txt、stop_words.txt 用于无命中分词）
  - 重要的程序与步骤/统计数据表/表2-1_语料库规模统计.csv
  - 重要的程序与步骤/_cache/novel_tokens_by_sent.jsonl & game_tokens_by_turn.jsonl
输出（重要的程序与步骤/统计数据表/）：
  - 表_先验指定主题词频.csv
  - 表_角色指代消歧统计.csv
  - 表4-1a_六类粗话去噪对比.csv & 表4-1b_粗话噪声剔除抽样例句.csv
  - 表3-5_四大核心词窗口共现Top10.csv
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path
import jieba

BASE_DIR = Path(r"E:\TDC&KG\阶段一")
CORPUS_DIR = BASE_DIR / "源文本及解包程序" / "清洗后语料"
DICTS_DIR = BASE_DIR / "源文本及解包程序" / "词典与规则"
DICT_PATH = DICTS_DIR / "witcher_dict.txt"
STOP_PATH = DICTS_DIR / "stop_words.txt"
RULES_PATH = DICTS_DIR / "alias_and_noise_rules.json"
STEPS_DIR = BASE_DIR / "重要的程序与步骤"
TABLES_DIR = STEPS_DIR / "统计数据表"
CACHE_DIR = STEPS_DIR / "_cache"

HANZI_RE = re.compile(r"[\u4e00-\u9fff]")
VALID_WORD_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9·]+$")
SENT_SPLIT_RE = re.compile(r"(?:[。！？!?]+|……+|…+|\n+)")
QUOTE_STRIP_CHARS = " \t\r\n“”\"'‘’「」『』（）()"


def load_jsonl(path: Path) -> list[dict]:
    items = []
    with path.open("r", encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                items.append(json.loads(ln))
    return items


def load_corpus_char_totals() -> tuple[int, int]:
    """从 表2-1_语料库规模统计.csv 读取小说正文与游戏主干对白的清洗后总字符数（含标点）。"""
    with (TABLES_DIR / "表2-1_语料库规模统计.csv").open("r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    n_chars = next(int(r["clean_chars_with_punct"]) for r in rows if "小说纯正文" in r["corpus"])
    g_chars = next(int(r["clean_chars_with_punct"]) for r in rows if "游戏主干对白" in r["corpus"])
    return n_chars, g_chars


def split_sentences(text: str) -> list[str]:
    out = []
    for p in SENT_SPLIT_RE.split(text):
        s = p.strip(QUOTE_STRIP_CHARS)
        if s and re.search(r"[\u4e00-\u9fffA-Za-z0-9]", s):
            out.append(s)
    return out


def load_or_build_tokens() -> tuple[list[str], list[str], list[list[str]], list[list[str]]]:
    """优先复用脚本 04 的分词缓存；若缓存不存在，则直接基于清洗后语料实时分词。"""
    n_cache = CACHE_DIR / "novel_tokens_by_sent.jsonl"
    g_cache = CACHE_DIR / "game_tokens_by_turn.jsonl"
    if n_cache.exists() and g_cache.exists():
        novel_sent_objs = load_jsonl(n_cache)
        game_turn_objs = load_jsonl(g_cache)
        novel_all = [w for o in novel_sent_objs for w in o["all"]]
        game_all = [w for o in game_turn_objs for w in o["all"]]
        novel_content_sents = [o["content"] for o in novel_sent_objs if o["content"]]
        game_content_sents = [sc for o in game_turn_objs for sc in o["sent_contents"] if sc]
        return novel_all, game_all, novel_content_sents, game_content_sents

    stopwords = {
        ln.strip()
        for ln in STOP_PATH.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    }
    tok = jieba.Tokenizer()
    tok.load_userdict(str(DICT_PATH))

    novel_text = (CORPUS_DIR / "小说_去版权目录纯正文.txt").read_text(encoding="utf-8")
    novel_all = []
    novel_content_sents = []
    for s in split_sentences(novel_text):
        all_t = [w for w in tok.cut(s) if VALID_WORD_RE.match(w)]
        cnt_t = [w for w in all_t if w not in stopwords and HANZI_RE.search(w) and len(w) >= 2]
        novel_all.extend(all_t)
        if cnt_t:
            novel_content_sents.append(cnt_t)

    game_all = []
    game_content_sents = []
    for rec in load_jsonl(CORPUS_DIR / "游戏_主干对白清洗版.jsonl"):
        txt = rec.get("text", "").strip()
        if not txt:
            continue
        game_all.extend(w for w in tok.cut(txt) if VALID_WORD_RE.match(w))
        for s in split_sentences(txt):
            sc = [w for w in tok.cut(s) if VALID_WORD_RE.match(w) and w not in stopwords and HANZI_RE.search(w) and len(w) >= 2]
            if sc:
                game_content_sents.append(sc)
    return novel_all, game_all, novel_content_sents, game_content_sents


def analyze_themes(novel_all: list[str], game_all: list[str], n_chars: int, g_chars: int, rules: dict) -> list[dict]:
    n_cnt = Counter(novel_all)
    g_cnt = Counter(game_all)
    rows = []
    for cat, words in rules["theme_word_lists"].items():
        for w in words:
            nc = n_cnt[w]
            gc = g_cnt[w]
            nr = nc / n_chars * 100000
            gr = gc / g_chars * 100000
            rows.append({
                "category": cat,
                "word": w,
                "novel_count": nc,
                "game_count": gc,
                "novel_per_100k_chars": round(nr, 2),
                "game_per_100k_chars": round(gr, 2),
                "ratio_game_vs_novel": round(gr / nr, 3) if nr > 0 else ("inf" if gr > 0 else 0.0),
            })
    return rows


def analyze_aliases(novel_all: list[str], game_all: list[str], n_chars: int, g_chars: int, rules: dict) -> list[dict]:
    n_cnt = Counter(novel_all)
    g_cnt = Counter(game_all)
    rows = []
    for key, grp in rules["alias_groups"].items():
        label = grp["label"]
        aliases = grp["aliases"]
        n_sum = sum(n_cnt[a] for a in aliases)
        g_sum = sum(g_cnt[a] for a in aliases)
        for a in aliases:
            nc = n_cnt[a]
            gc = g_cnt[a]
            rows.append({
                "group": label,
                "term": a,
                "is_group_total": False,
                "novel_count": nc,
                "game_count": gc,
                "novel_per_100k": round(nc / n_chars * 100000, 2),
                "game_per_100k": round(gc / g_chars * 100000, 2),
            })
        if key == "geralt":
            strict_aliases = ["杰洛特", "利维亚的杰洛特", "白狼"]
            ns = sum(n_cnt[a] for a in strict_aliases)
            gs = sum(g_cnt[a] for a in strict_aliases)
            rows.append({
                "group": label,
                "term": "【核心专指合并】杰洛特+白狼+利维亚的杰洛特",
                "is_group_total": True,
                "novel_count": ns,
                "game_count": gs,
                "novel_per_100k": round(ns / n_chars * 100000, 2),
                "game_per_100k": round(gs / g_chars * 100000, 2),
            })
        rows.append({
            "group": label,
            "term": f"【全别名合并】{' + '.join(aliases)}",
            "is_group_total": True,
            "novel_count": n_sum,
            "game_count": g_sum,
            "novel_per_100k": round(n_sum / n_chars * 100000, 2),
            "game_per_100k": round(g_sum / g_chars * 100000, 2),
        })
    return rows


def check_noise_context(text: str, start: int, end: int, term: str, exclude_patterns: list[str]) -> tuple[bool, str]:
    """判断匹配词在上下文中是否为非粗口字面噪声。返回 (is_noise, reason)。"""
    left = text[max(0, start - 15) : start]
    right = text[end : min(len(text), end + 15)]
    win = text[max(0, start - 10) : min(len(text), end + 10)]

    # 1. 显式排除短语检查
    for pat in exclude_patterns:
        if pat in win:
            return True, f"命中排除短语:{pat}"

    # 2. 针对单字“屁”做严格语法上下文限制：若紧邻前/后构成“屁+股/眼/颠/孩”或“马+屁”则必为噪声
    if term == "屁":
        if right.startswith(("股", "眼", "颠", "孩", "沟")):
            return True, f"字面名词构词:屁{right[0]}"
        if left.endswith(("马", "拍", "放个", "小")):
            return True, f"字面/马屁构词:{left[-2:]}屁"
        if "放个屁" in win or "屁股" in win or "马屁" in win:
            return True, "字面生理/马屁用法"

    # 3. 针对“老子”做亲属/父亲义上下文增强规则
    if term == "老子":
        if re.search(r"(?:他|她|你|我|其|这|那|咱)?老子(?:和|与|跟|的)?儿子", win):
            return True, "亲属称谓:老子与儿子"
        if re.search(r"(?:他|她|你|咱)老子", left + term):
            return True, "亲属称谓:X老子(指父亲)"
        if re.search(r"老子(?:姓|名叫|今年|当年|死时|去世|留下的)", term + right):
            return True, "亲属/人物叙事用法"

    # 4. 针对“奶奶的”做真实祖母“的+名词”所有格排除（保留“他奶奶的/你奶奶的”粗口）
    if term == "奶奶的":
        if re.match(r"^(?:话|手|脸|眼|声|屋|房|床|墓|坟|名|信|故事|遗产|命令|意思|时候|模样|拐杖|头发|鹰钩鼻|胡子|厨艺|力气)", right):
            return True, f"亲属所有格:奶奶的+{right[:2]}"
        if re.search(r"(?:老|我|她|外)奶奶的", left + term):
            return True, "亲属称谓:X奶奶的"
    if term == "妈的":
        if left.endswith(("姑", "姨", "老", "妈", "我", "亲")):
            return True, f"亲属/称谓误切:{left[-1:]}妈的"

    return False, ""


def analyze_profanity(novel_lines: list[str], game_lines: list[str], n_chars: int, g_chars: int, rules: dict) -> tuple[list[dict], list[dict]]:
    prof_cfg = rules["profanity_categories"]
    comp_rows = []
    sample_rows = []

    def scan_corpus(lines: list[str], corpus_name: str, terms: list[str], exclude_pats: list[str]):
        # 长词优先，避免“他妈的”和“妈的”重复计数
        sorted_terms = sorted(terms, key=len, reverse=True)
        pat = re.compile("|".join(re.escape(t) for t in sorted_terms))
        raw_hits = 0
        noise_hits = 0
        clean_hits = 0
        noise_examples = []
        clean_examples = []

        for ln in lines:
            for m in pat.finditer(ln):
                raw_hits += 1
                term = m.group(0)
                is_noise, reason = check_noise_context(ln, m.start(), m.end(), term, exclude_pats)
                ctx = ln[max(0, m.start() - 22) : min(len(ln), m.end() + 22)].replace("\n", " ")
                if is_noise:
                    noise_hits += 1
                    if len(noise_examples) < 15:
                        noise_examples.append((corpus_name, term, reason, ctx))
                else:
                    clean_hits += 1
                    if len(clean_examples) < 10:
                        clean_examples.append((corpus_name, term, "保留粗口", ctx))
        return raw_hits, noise_hits, clean_hits, noise_examples, clean_examples

    for cat, cfg in prof_cfg.items():
        terms = cfg["terms"]
        excl = cfg["noise_exclude_patterns"]
        n_raw, n_noise, n_clean, n_n_ex, n_c_ex = scan_corpus(novel_lines, "小说", terms, excl)
        g_raw, g_noise, g_clean, g_n_ex, g_c_ex = scan_corpus(game_lines, "游戏", terms, excl)

        n_rate = n_clean / n_chars * 10000
        g_rate = g_clean / g_chars * 10000
        comp_rows.append({
            "category": cat,
            "novel_raw": n_raw,
            "novel_noise_removed": n_noise,
            "novel_clean": n_clean,
            "novel_clean_per_10k": round(n_rate, 3),
            "game_raw": g_raw,
            "game_noise_removed": g_noise,
            "game_clean": g_clean,
            "game_clean_per_10k": round(g_rate, 3),
            "ratio_game_vs_novel": round(g_rate / n_rate, 2) if n_rate > 0 else ("inf" if g_rate > 0 else 0.0),
        })
        for corp, tm, rsn, ctx in (n_n_ex + g_n_ex + n_c_ex[:3] + g_c_ex[:3]):
            sample_rows.append({
                "category": cat,
                "corpus": corp,
                "matched_term": tm,
                "status": "噪声剔除" if rsn != "保留粗口" else "保留粗口",
                "reason": rsn,
                "context": ctx,
            })

    # 添加六类汇总行
    n_tot_raw = sum(r["novel_raw"] for r in comp_rows)
    n_tot_noise = sum(r["novel_noise_removed"] for r in comp_rows)
    n_tot_clean = sum(r["novel_clean"] for r in comp_rows)
    g_tot_raw = sum(r["game_raw"] for r in comp_rows)
    g_tot_noise = sum(r["game_noise_removed"] for r in comp_rows)
    g_tot_clean = sum(r["game_clean"] for r in comp_rows)
    n_tot_rate = n_tot_clean / n_chars * 10000
    g_tot_rate = g_tot_clean / g_chars * 10000
    comp_rows.append({
        "category": "【六类汇总】",
        "novel_raw": n_tot_raw,
        "novel_noise_removed": n_tot_noise,
        "novel_clean": n_tot_clean,
        "novel_clean_per_10k": round(n_tot_rate, 3),
        "game_raw": g_tot_raw,
        "game_noise_removed": g_tot_noise,
        "game_clean": g_tot_clean,
        "game_clean_per_10k": round(g_tot_rate, 3),
        "ratio_game_vs_novel": round(g_tot_rate / n_tot_rate, 2) if n_tot_rate > 0 else 0.0,
    })
    return comp_rows, sample_rows


def analyze_window_cooccurrence(
    novel_sents: list[list[str]],
    game_sents: list[list[str]],
    concepts: list[str],
    window: int = 5,
    top_k: int = 10,
) -> list[dict]:
    """严格在句子边界内统计核心词左右 ±5 词窗口纯共现词频（禁止 PPMI/SVD）。"""
    def count_for_corpus(sents: list[list[str]]) -> dict[str, tuple[int, Counter]]:
        target_counts = {c: 0 for c in concepts}
        co_counters = {c: Counter() for c in concepts}
        for sent in sents:
            L = len(sent)
            for idx, tok in enumerate(sent):
                if tok in co_counters:
                    target_counts[tok] += 1
                    lo = max(0, idx - window)
                    hi = min(L, idx + window + 1)
                    for j in range(lo, hi):
                        if j == idx:
                            continue
                        nb = sent[j]
                        if nb == tok:
                            continue
                        co_counters[tok][nb] += 1
        return {c: (target_counts[c], co_counters[c]) for c in concepts}

    n_res = count_for_corpus(novel_sents)
    g_res = count_for_corpus(game_sents)

    rows = []
    for c in concepts:
        n_tot, n_co = n_res[c]
        g_tot, g_co = g_res[c]
        n_top = n_co.most_common(top_k)
        g_top = g_co.most_common(top_k)
        for r in range(top_k):
            nw, nc = n_top[r] if r < len(n_top) else ("", 0)
            gw, gc = g_top[r] if r < len(g_top) else ("", 0)
            rows.append({
                "concept": c,
                "rank": r + 1,
                "novel_concept_freq_in_sents": n_tot,
                "novel_neighbor": nw,
                "novel_cooccur_count": nc,
                "game_concept_freq_in_sents": g_tot,
                "game_neighbor": gw,
                "game_cooccur_count": gc,
            })
    return rows


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    n_chars, g_chars = load_corpus_char_totals()
    novel_all, game_all, novel_content_sents, game_content_sents = load_or_build_tokens()

    print("[1/4] 统计先验指定主题词频（每十万字率）...")
    theme_rows = analyze_themes(novel_all, game_all, n_chars, g_chars, rules)
    write_csv(TABLES_DIR / "表_先验指定主题词频.csv", theme_rows)

    print("[2/4] 统计角色指代消歧（别名合并）...")
    alias_rows = analyze_aliases(novel_all, game_all, n_chars, g_chars, rules)
    write_csv(TABLES_DIR / "表_角色指代消歧统计.csv", alias_rows)

    print("[3/4] 统计六类粗话俗语并执行上下文一词多义去噪...")
    novel_lines = (CORPUS_DIR / "小说_去版权目录纯正文.txt").read_text(encoding="utf-8").splitlines()
    game_lines = [x["text"] for x in load_jsonl(CORPUS_DIR / "游戏_主干对白清洗版.jsonl") if x["text"]]
    prof_rows, sample_rows = analyze_profanity(novel_lines, game_lines, n_chars, g_chars, rules)
    write_csv(TABLES_DIR / "表4-1a_六类粗话去噪对比.csv", prof_rows)
    write_csv(TABLES_DIR / "表4-1b_粗话噪声剔除抽样例句.csv", sample_rows)

    print("[4/4] 统计核心概念 ±5 词窗口共现 Top-10（纯词频）...")
    cooccur_rows = analyze_window_cooccurrence(
        novel_content_sents,
        game_content_sents,
        rules["core_concepts_cooccurrence"],
        window=5,
        top_k=10,
    )
    write_csv(TABLES_DIR / "表3-5_四大核心词窗口共现Top10.csv", cooccur_rows)
    print("[+] 脚本 05 完成！结果已写入", TABLES_DIR)


if __name__ == "__main__":
    main()
