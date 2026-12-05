"""Deterministic local engine for the MVP.

Pipeline: PDF/DOCX/TXT -> pages/paragraphs -> sections -> evidence -> gaps -> topic cards -> export.
No external LLM/API. All evidence keeps document/page/paragraph for traceability.
"""
from __future__ import annotations

import html
import re
from collections import Counter
from pathlib import Path

import docx
import fitz

SUPPORTED_EXT = {".pdf", ".docx", ".txt", ".md"}

TYPE_LABEL = {
    "A": "作者明确指出的局限/未来研究",
    "B": "方法/数据/样本/情境空白",
    "C": "结论矛盾/证据不一致",
}

A_CUES = [
    "limitation", "limitations", "future research", "future work", "further research",
    "not addressed", "remains unclear", "further study", "we do not", "we did not",
    "局限", "不足", "未来研究", "后续研究", "尚未", "有待", "进一步研究",
]
B_CUES = [
    "sample", "samples", "data", "dataset", "method", "methods", "context", "case",
    "cases", "sample size", "single case", "样本", "数据", "方法", "情境", "案例", "单一",
]
C_CUES = [
    "inconsistent", "conflicting", "contradict", "contradictory", "controversial",
    "矛盾", "不一致", "相反", "争议", "冲突",
]
GAP_CUES = [
    "lack", "lacks", "lacking", "insufficient", "limited", "few", "little", "small",
    "not enough", "understudied", "缺少", "缺乏", "不足", "有限", "单一", "尚未", "有待",
]

STOP_EN = set("""
a an the and or of to in on for with by from as at is are was were be been being
this that these those it its their our we you they he she them his her not no
can could may might will would should do does did have has had also more most
研究 文献 方法 结果 数据 问题 影响 分析 本文 我们 以及 可以 可能 需要 进行 相关
不同 主要 发现 提出 表明 具有 由于 因此 但是 然而 如果 为了 其中 这些 那些
这个 那个 一个 一种 通过 基于 对于 关于 认为 指出 存在 缺乏 不足 有限 未来
后续 局限 样本 情境 案例 单一 尚未 有待 进一步 以及 并且 或者 因为 所以
""".split())

GENERIC_KEYWORDS = set("""
研究 文献 方法 结果 数据 问题 影响 分析 本文 我们 可以 可能 需要 进行 相关
不同 主要 发现 提出 表明 具有 由于 因此 但是 然而 如果 为了 其中 这些 那些
这个 那个 一个 一种 通过 基于 对于 关于 认为 指出 存在 缺乏 不足 有限 未来
后续 局限 样本 情境 案例 单一 尚未 有待 进一步 study studies paper papers
research literature method methods result results data sample samples
""".split())

# Domain lexicon: used to produce readable gap keywords without a Chinese tokenizer.
DOMAIN_TERMS = sorted([
    "生成式人工智能", "生成式ai", "知识型岗位", "知识工作", "任务层面", "任务结构",
    "任务分类", "平台就业", "服务业", "制造业", "中小企业", "企业绩效", "就业结构",
    "就业质量", "技能溢价", "算法管理", "劳动者福利", "区域差异", "性别就业",
    "数字化转型", "外部效度", "样本代表性", "样本量", "异质性", "边界条件",
    "调节因素", "因果识别", "纵向证据", "测量工具", "本土化", "制度情境",
    "管理能力", "数字化基础", "公开数据", "追踪调查", "案例研究", "访谈", "问卷",
    "元分析", "meta分析", "文献综述", "智能化转型", "劳动力市场", "培养模式",
    "技术变迁", "生产率", "人工智能", "劳动力", "就业", "技能", "教育", "学历",
    "人才", "企业", "行业", "岗位", "职业", "工资", "收入", "需求", "供给",
    "组织", "管理", "政策", "技术", "结构", "匹配", "能力", "创新",
    "样本", "任务", "测量",
    "generative ai", "knowledge work", "task-level", "task structure", "occupation",
    "occupational", "sample size", "sample", "task", "taxonomy", "longitudinal",
    "causal identification", "firm performance", "sme", "small and medium", "context",
    "measurement", "heterogeneity", "platform", "service", "manufacturing",
    "employment", "skill", "gender", "region", "institution", "digitalization",
    "case study", "interview", "survey", "meta-analysis", "literature review",
    "research gap", "future research",
], key=len, reverse=True)

GENERIC_DOMAIN = {
    "样本", "任务", "测量", "context", "measurement", "sample", "task", "evidence",
    "method", "data", "employment", "skill", "gender", "region", "institution",
}

# Broad terms are readable but weak as a topic label; rank specific terms first.
BROAD_DOMAIN = {
    "人工智能", "就业", "技能", "劳动力", "教育", "人才", "企业", "行业",
    "技术", "数据", "样本", "方法", "任务", "证据", "管理", "政策",
    "供给", "需求", "职业", "岗位", "组织",
    "data", "sample", "method", "task", "evidence", "employment", "skill",
}

KEYWORD_ZH = {
    "sample": "样本", "sample size": "样本量", "task": "任务", "task-level": "任务层面",
    "task structure": "任务结构", "occupation": "职业", "occupational": "职业",
    "taxonomy": "任务分类", "longitudinal": "纵向数据", "causal identification": "因果识别",
    "firm performance": "企业绩效", "sme": "中小企业", "small and medium": "中小企业",
    "context": "情境", "measurement": "测量", "heterogeneity": "异质性",
    "platform": "平台", "service": "服务业", "manufacturing": "制造业",
    "employment": "就业", "skill": "技能", "gender": "性别", "region": "区域",
    "institution": "制度", "digitalization": "数字化", "generative ai": "生成式人工智能",
    "knowledge work": "知识工作", "literature review": "文献综述",
    "future research": "未来研究", "research gap": "研究缺口",
    "case study": "案例研究", "interview": "访谈", "survey": "问卷",
    "meta-analysis": "元分析",
}

HEADING_ALIASES = {
    "abstract": ["abstract", "摘要"],
    "introduction": ["introduction", "引言", "绪论", "前言"],
    "related": ["related work", "literature review", "文献综述", "相关研究"],
    "method": ["method", "methods", "methodology", "materials and methods",
               "research method", "研究方法", "研究设计", "数据与方法"],
    "results": ["result", "results", "findings", "研究结果", "结果"],
    "discussion": ["discussion", "讨论"],
    "conclusion": ["conclusion", "conclusions", "结论", "总结"],
    "limitations": ["limitation", "limitations", "局限", "研究局限", "不足"],
    "future": ["future work", "future research", "未来研究", "后续研究", "研究展望", "展望"],
    "references": ["references", "bibliography", "参考文献"],
}

SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?])\s*|(?<=\.)\s+")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _split_sentences(text: str):
    text = _norm(text)
    parts = SENTENCE_SPLIT.split(text)
    out = []
    for part in parts:
        part = part.strip()
        if len(part) >= 15:
            out.append(part)
    return out


HEADING_MAX = 48
HEADING_TAIL_OK = ("与", "和", "及", "、", "/", "&", " and ", " or ", " of ", "：", ":")
SENTENCE_PUNCT = re.compile(r"[。！？!?；;，,]$")


def _detect_heading(text: str):
    """Only treat a short, punctuation-free line as a heading.

    A sentence such as "研究结果表明……" or "本研究存在样本量不足的局限。" must stay
    in the body; the old substring match dropped such sentences entirely.
    """
    t = _norm(text)
    if not t or len(t) > HEADING_MAX:
        return None
    if SENTENCE_PUNCT.search(t):
        return None
    t2 = re.sub(r"^\d+(?:\.\d+)*[\.\s、]*", "", t).strip(" :：")
    if not t2:
        return None
    key = t2.lower()
    compact = re.sub(r"\s+", "", key)
    for candidate in (key, compact):
        for section, names in HEADING_ALIASES.items():
            for name in names:
                if candidate == name:
                    return section
                if candidate.startswith(name):
                    rest = candidate[len(name):]
                    if rest.startswith(HEADING_TAIL_OK):
                        return section
    return None


def _paragraphs_from_text(text: str):
    """Split on blank lines, but peel headings off into their own paragraphs."""
    chunks = re.split(r"\n\s*\n", text or "")
    paras = []
    for chunk in chunks:
        lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
        if not lines:
            continue
        buf = []
        for line in lines:
            if _detect_heading(line):
                if buf:
                    paras.append(" ".join(buf))
                    buf = []
                paras.append(line)
            else:
                buf.append(line)
        if buf:
            paras.append(" ".join(buf))
    return paras


def extract_pages(path: Path):
    """Return (pages, format). Each page: {page:int, paragraphs:[str]}."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        doc = fitz.open(str(path))
        pages = []
        try:
            for i, page in enumerate(doc):
                text = (page.get_text("text") or "").replace("\x00", " ")
                paras = _paragraphs_from_text(text)
                pages.append({"page": i + 1, "paragraphs": paras})
        finally:
            doc.close()
        return pages, "pdf"
    if suffix == ".docx":
        d = docx.Document(str(path))
        paras = [p.text.strip() for p in d.paragraphs if p.text.strip()]
        return [{"page": 1, "paragraphs": paras}], "docx"
    if suffix == ".doc":
        raise ValueError("旧版 .doc 暂不支持，请另存为 .docx 或 PDF")
    if suffix in (".txt", ".md"):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = path.read_text(encoding="gbk", errors="replace")
        paras = _paragraphs_from_text(text)
        return [{"page": 1, "paragraphs": paras}], "txt"
    raise ValueError("不支持的文件格式：仅 PDF / DOCX / TXT")


def build_blocks(pages):
    """Attach section labels to paragraphs; skip headings/references."""
    blocks = []
    section = "body"
    for page in pages:
        for idx, para in enumerate(page["paragraphs"], start=1):
            heading = _detect_heading(para)
            if heading:
                section = heading
                continue
            if section == "references":
                continue
            blocks.append({
                "page": page["page"],
                "paragraph": idx,
                "text": para,
                "section": section,
            })
    return blocks


def _classify(sentence: str, section: str):
    low = sentence.lower()
    a = any(c in low for c in A_CUES)
    b = any(c in low for c in B_CUES) and any(g in low for g in GAP_CUES)
    c = any(c in low for c in C_CUES)
    if not (a or b or c):
        return None
    if a:
        gtype = "A"
    elif c:
        gtype = "C"
    else:
        gtype = "B"
    score = {"A": 3.0, "B": 2.0, "C": 1.0}[gtype]
    if section in ("limitations", "future", "conclusion"):
        score += 1.0
    score += 0.5 * min(2, sum(1 for g in GAP_CUES if g in low))
    return gtype, score


def extract_evidence(doc_id: str, blocks, start_index: int = 1):
    evidence = []
    seen = set()
    for block in blocks:
        for sent in _split_sentences(block["text"]):
            key = (doc_id, re.sub(r"\s+", "", sent.lower()))
            if key in seen:
                continue
            seen.add(key)
            cls = _classify(sent, block["section"])
            if not cls:
                continue
            gtype, score = cls
            evidence.append({
                "id": "e%d" % (start_index + len(evidence)),
                "doc_id": doc_id,
                "quote": sent,
                "page": block["page"],
                "paragraph": block["paragraph"],
                "section": block["section"],
                "type_hint": gtype,
                "score": round(score, 2),
            })
            if len(evidence) >= 30:
                return evidence
    return evidence


def tokenize(text: str):
    text = (text or "").lower()
    out = []
    for w in re.findall(r"[a-z][a-z\-]{2,}", text):
        if w not in STOP_EN and len(w) >= 3:
            out.append(w)
    for run in re.findall(r"[一-鿿]+", text):
        for n in (2, 3):
            for i in range(len(run) - n + 1):
                t = run[i:i + n]
                if t not in STOP_EN:
                    out.append(t)
    return out


def top_keywords(tokens, limit=5):
    counts = Counter()
    for t in tokens:
        if t in GENERIC_KEYWORDS or t in STOP_EN:
            continue
        if len(t) < 2:
            continue
        counts[t] += 1
    # Prefer 2-4 char Chinese terms / English words; rank by count then length.
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], -min(len(kv[0]), 6), kv[0]))
    return [k for k, _ in ranked[:limit]]


def best_keywords(texts, limit=8):
    """Return readable, de-duplicated domain keywords (English mapped to Chinese).

    Only lexicon terms are returned. Arbitrary n-grams are deliberately not used as
    a fallback: they produced fragments such as "一学科" / "估计系" as gap titles.
    Callers fall back to a document title instead.
    """
    joined = " ".join(texts).lower()
    counts = {}
    for term in DOMAIN_TERMS:
        low = term.lower()
        if low in joined:
            counts[term] = joined.count(low)

    def weight(item):
        term, count = item
        score = count * (1.0 + min(len(term), 8) * 0.15)
        if term in GENERIC_DOMAIN:
            score *= 0.5
        elif term in BROAD_DOMAIN:
            score *= 0.65
        return -score

    out = []
    for term, _ in sorted(counts.items(), key=weight):
        disp = KEYWORD_ZH.get(term, term)
        if disp not in out:
            out.append(disp)
        if len(out) >= limit:
            break
    return out


def best_keyword(texts, exclude=None):
    exclude = exclude or set()
    for kw in best_keywords(texts, 8):
        if kw not in exclude:
            return kw
    return ""


def clean_doc_title(title: str) -> str:
    """Turn a stored filename into a short readable fallback keyword."""
    t = _norm(title)
    t = re.sub(r"\.(pdf|docx?|txt|md)$", "", t, flags=re.I)
    t = re.sub(r"^f[0-9a-f]{8,}_", "", t, flags=re.I)
    t = re.sub(r"^(?:sample[_\-\s]*\d+[_\-\s]*|[A-Za-z]?\d+[_\-\s]+)", "", t, flags=re.I)
    t = re.sub(r"^[一-鿿][^_]{0,11}_", "", t)
    t = re.sub(r"[_\s]*(?:19|20)\d{2}$", "", t)
    t = t.replace("_", " ").strip(" -_")
    if len(t) > 18:
        cut = max(t.rfind("、", 0, 18), t.rfind("与", 0, 18), t.rfind("的", 0, 18), t.rfind("，", 0, 18))
        if cut < 6:
            cut = t.rfind(" ", 0, 18)
        t = t[:cut] if cut >= 6 else t[:18]
    return t


def _doc_keyword(items, doc_titles):
    if not doc_titles:
        return "本批文献"
    counts = Counter(e["doc_id"] for e in items)
    doc_id = counts.most_common(1)[0][0]
    return clean_doc_title(doc_titles.get(doc_id, "")) or "本批文献"


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def _cluster_evidence(evs):
    clusters = []
    for ev in sorted(evs, key=lambda e: (-e["score"], e["doc_id"], e["page"])):
        toks = set(tokenize(ev["quote"]))
        best = None
        best_score = 0.0
        for cluster in clusters:
            score = _jaccard(toks, cluster["tokens"])
            if score > best_score:
                best_score = score
                best = cluster
        if best is not None and best_score >= 0.08:
            best["items"].append(ev)
            best["tokens"] |= toks
        else:
            clusters.append({"items": [ev], "tokens": toks})
    clusters.sort(
        key=lambda c: (-sum(e["score"] for e in c["items"]) / float(len(c["items"])), -len(c["items"]))
    )
    return clusters


def _make_gap(items, gtype, idx, used_keywords=None, doc_titles=None):
    keyword = best_keyword([e["quote"] for e in items], used_keywords)
    if not keyword:
        keyword = _doc_keyword(items, doc_titles)
    if used_keywords is not None and keyword:
        used_keywords.add(keyword)
    quotes = []
    for e in items:
        q = _norm(e["quote"])
        if q not in quotes:
            quotes.append(q)
    avg = sum(e["score"] for e in items) / float(len(items))
    score = avg + min(2.0, 0.5 * len(items))
    confidence = "高" if score >= 4.5 else ("中" if score >= 2.5 else "低")
    doc_ids = sorted(set(e["doc_id"] for e in items))
    sections = sorted(set(e["section"] for e in items))
    return {
        "id": "g%d" % idx,
        "type": gtype,
        "title": "%s：%s" % (keyword, TYPE_LABEL[gtype]),
        "desc": "；".join(quotes[:3]),
        "evidence_ids": [e["id"] for e in items],
        "confidence": confidence,
        "reason": "基于 %d 条证据（%d 篇文献）；类型 %s；章节 %s" % (
            len(items), len(doc_ids), gtype, "、".join(sections)
        ),
        "keyword": keyword,
        "score": round(score, 2),
        "status": "候选",
        "order": idx,
    }


def find_gaps(evidence, docs=None):
    """Cluster evidence per A/B/C type, then interleave to keep type diversity."""
    if not evidence:
        return []
    doc_titles = {
        d.get("id"): d.get("title") or d.get("filename", "")
        for d in (docs or [])
    }
    pools = {"A": [], "B": [], "C": []}
    for gtype in "ABC":
        pools[gtype] = _cluster_evidence(
            [e for e in evidence if e["type_hint"] == gtype]
        )
    ordered = []
    while len(ordered) < 8 and any(pools[t] for t in "ABC"):
        for gtype in "ABC":
            if pools[gtype]:
                ordered.append((gtype, pools[gtype].pop(0)))
                if len(ordered) >= 8:
                    break
    used_keywords = set()
    gaps = [_make_gap(c["items"], gtype, i + 1, used_keywords, doc_titles)
            for i, (gtype, c) in enumerate(ordered)]

    # Merge same type + same keyword gaps (avoids duplicate cards). Never merge
    # generic fallback labels, or unrelated gaps would collapse into one.
    merged = []
    for g in gaps:
        same = None
        if g["keyword"] not in ("", "本批文献"):
            same = next((m for m in merged if m["type"] == g["type"] and m["keyword"] == g["keyword"]), None)
        if same:
            same["evidence_ids"] = list(dict.fromkeys(same["evidence_ids"] + g["evidence_ids"]))
            same["desc"] = (same["desc"] + "；" + g["desc"])[:600]
            same["reason"] = "基于 %d 条证据；类型 %s（同关键词合并）" % (
                len(same["evidence_ids"]), g["type"]
            )
            if "高" in (same["confidence"], g["confidence"]):
                same["confidence"] = "高"
            same["score"] = max(same["score"], g["score"])
        else:
            merged.append(dict(g))
    gaps = merged
    for i, g in enumerate(gaps, 1):
        g["id"] = "g%d" % i
        g["order"] = i

    # Fallback: ensure at least 5 gaps when clustering is too coarse.
    if len(gaps) < 5:
        used = set()
        for g in gaps:
            used.update(g["evidence_ids"])
        for ev in sorted(evidence, key=lambda e: -e["score"]):
            if ev["id"] in used:
                continue
            gaps.append(_make_gap([ev], ev["type_hint"], len(gaps) + 1, used_keywords, doc_titles))
            used.add(ev["id"])
            if len(gaps) >= 5:
                break
    return gaps[:8]


def _snippet(blocks, names, limit=180):
    chunks = []
    for b in blocks:
        if b["section"] in names:
            chunks.append(_norm(b["text"]))
    text = " ".join(chunks)
    return text[:limit]


def build_matrix(docs, evidence):
    out = []
    for doc in docs:
        blocks = doc.get("blocks", [])
        ev = [e for e in evidence if e["doc_id"] == doc["id"]]
        lim = next((e["quote"] for e in ev if e["type_hint"] == "A"), "")
        if not lim:
            lim = _snippet(blocks, ("limitations", "future"), 160)
        rq = _snippet(blocks, ("abstract", "introduction"), 160) or (blocks[0]["text"][:160] if blocks else "")
        method = _snippet(blocks, ("method",), 160)
        conclusion = _snippet(blocks, ("conclusion", "discussion"), 160)
        if not conclusion and blocks:
            conclusion = blocks[-1]["text"][:160]
        out.append({
            "doc_id": doc["id"],
            "title": doc.get("title") or doc["filename"],
            "year": doc.get("year", ""),
            "research_question": rq,
            "method": method,
            "conclusion": conclusion,
            "limitations": lim,
            "empty": not bool(lim),
        })
    return out


def build_cards(gaps, evidence):
    if not gaps:
        return []
    count = min(5, max(3, len(gaps)))
    cards = []
    for i, gap in enumerate(gaps[:count]):
        keyword = gap.get("keyword") or "该主题"
        ev_count = len(gap.get("evidence_ids", []))
        kws = []
        for k in [keyword, "研究缺口", "证据", "边界条件"]:
            if k and k not in kws:
                kws.append(k)
        cards.append({
            "id": "c%d" % (i + 1),
            "gap_ids": [gap["id"]],
            "title": "%s：可检验的研究问题 / 面向%s的研究设计" % (keyword, keyword),
            "question": "在本批文献中，%s 具体在哪些样本、情境或任务上成立？如何用可获取的数据检验？" % (
                _norm(gap.get("desc", ""))[:90]
            ),
            "gap_source": "%s（%s，%d 条证据）" % (gap["title"], gap["type"], ev_count),
            "innovation": "相对本批文献，聚焦%s，补充%s类证据，并明确边界条件。" % (
                keyword, gap["type"]
            ),
            "design": "混合方法：先对 5–10 篇核心文献做证据编码，再用小样本访谈/案例/公开数据验证；对照%s的不同情境。" % keyword,
            "feasibility": "中等：核心文献已在手；补充数据可通过公开数据或同门访谈获取；预计 2–4 周。",
            "risks": "样本偏差、证据不足、因果识别；先做预研，必要时缩小范围。",
            "keywords": "；".join(kws),
            "status": "草稿",
        })
    return cards


def parse_files(file_records):
    """file_records: [{id, filename, path, size, format}]. Returns docs, evidence, coverage, errors."""
    docs = []
    evidence = []
    coverage = {"success": 0, "failed": 0, "duplicate": 0, "skipped": 0, "details": []}
    seen_names = set()
    for rec in file_records:
        filename = rec["filename"]
        path = Path(rec["path"])
        if filename in seen_names:
            coverage["duplicate"] += 1
            coverage["details"].append({"file": filename, "status": "duplicate", "reason": "同名文件"})
            continue
        seen_names.add(filename)
        if path.suffix.lower() not in SUPPORTED_EXT:
            coverage["failed"] += 1
            coverage["details"].append({"file": filename, "status": "failed", "reason": "不支持的格式"})
            continue
        try:
            pages, fmt = extract_pages(path)
            blocks = build_blocks(pages)
            if not blocks:
                raise ValueError("无可分析正文（可能是扫描版/空文件）")
            doc_id = rec["id"]
            title = Path(filename).stem
            doc = {
                "id": doc_id,
                "filename": filename,
                "format": fmt,
                "size": rec.get("size", 0),
                "path": str(path),
                "title": title,
                "status": "parsed",
                "pages": len(pages),
                "blocks": blocks,
            }
            docs.append(doc)
            evidence.extend(extract_evidence(doc_id, blocks, start_index=len(evidence) + 1))
            coverage["success"] += 1
            coverage["details"].append({"file": filename, "status": "success", "reason": "解析成功"})
        except Exception as exc:  # noqa: BLE001 - surface per-file parse error
            coverage["failed"] += 1
            coverage["details"].append({"file": filename, "status": "failed", "reason": str(exc)})
            docs.append({
                "id": rec["id"],
                "filename": filename,
                "format": path.suffix.lower().lstrip("."),
                "size": rec.get("size", 0),
                "path": str(path),
                "title": Path(filename).stem,
                "status": "failed",
                "error": str(exc),
                "pages": 0,
                "blocks": [],
            })
    return docs, evidence, coverage


def build_markdown(project, sections=None):
    sections = sections or {}
    want = lambda key: sections.get(key, True)
    docs = project.get("docs", [])
    gaps = project.get("gaps", [])
    cards = project.get("cards", [])
    evidence = project.get("evidence", [])
    coverage = project.get("coverage", {})
    ev_by_id = {e["id"]: e for e in evidence}
    lines = []
    lines.append("# %s：研究缺口与选题建议" % (project.get("direction") or "文献分析"))
    lines.append("")
    lines.append("- 生成时间：%s" % project.get("exported_at", ""))
    lines.append("- 版本：MVP v0.4（本地确定性引擎）")
    lines.append("- 分析范围：仅基于本批 %d 篇文献；不构成全局查新。" % len([d for d in docs if d.get("status") == "parsed"]))
    lines.append("- 覆盖：成功 %s / 失败 %s / 重复 %s" % (
        coverage.get("success", 0), coverage.get("failed", 0), coverage.get("duplicate", 0)
    ))
    lines.append("")
    if want("gaps"):
        lines.append("## 一、研究缺口清单")
        lines.append("")
        if not gaps:
            lines.append("（未生成缺口）")
        for i, g in enumerate(gaps, 1):
            lines.append("### %d. [%s] %s" % (i, g.get("type", ""), g.get("title", "")))
            lines.append("- 描述：%s" % g.get("desc", ""))
            lines.append("- 置信度：%s（%s）" % (g.get("confidence", ""), g.get("reason", "")))
            evs = [ev_by_id.get(eid) for eid in g.get("evidence_ids", [])]
            evs = [e for e in evs if e]
            for e in evs[:3]:
                doc = next((d for d in docs if d["id"] == e["doc_id"]), None)
                lines.append("- 证据：%s（第 %s 页，第 %s 段）：“%s”" % (
                    doc["filename"] if doc else e["doc_id"], e["page"], e["paragraph"], e["quote"]
                ))
            lines.append("")
    if want("cards"):
        lines.append("## 二、候选选题卡")
        lines.append("")
        for i, c in enumerate(cards, 1):
            lines.append("### 选题卡 %d：%s" % (i, c.get("title", "")))
            lines.append("- 研究问题：%s" % c.get("question", ""))
            lines.append("- 缺口来源：%s" % c.get("gap_source", ""))
            lines.append("- 创新点：%s" % c.get("innovation", ""))
            lines.append("- 研究设计：%s" % c.get("design", ""))
            lines.append("- 可行性：%s" % c.get("feasibility", ""))
            lines.append("- 风险：%s" % c.get("risks", ""))
            lines.append("- 待验证关键词：%s" % c.get("keywords", ""))
            lines.append("")
    if want("docs"):
        lines.append("## 三、文献列表")
        lines.append("")
        for i, d in enumerate(docs, 1):
            lines.append("%d. %s（%s）" % (i, d.get("filename", ""), d.get("status", "")))
        lines.append("")
    if want("evidence"):
        lines.append("## 四、证据附录")
        lines.append("")
        for i, e in enumerate(evidence, 1):
            doc = next((d for d in docs if d["id"] == e["doc_id"]), None)
            lines.append("%d. %s，第 %s 页，第 %s 段：“%s”" % (
                i, doc["filename"] if doc else e["doc_id"], e["page"], e["paragraph"], e["quote"]
            ))
        lines.append("")
    if want("coverage"):
        lines.append("## 五、覆盖说明")
        lines.append("")
        lines.append("成功 %s 篇；失败 %s 篇；重复 %s 篇。" % (
            coverage.get("success", 0), coverage.get("failed", 0), coverage.get("duplicate", 0)
        ))
        lines.append("失败/重复不参与缺口分析；本报告仅基于成功解析的文献。")
    return "\n".join(lines)


def build_word_html(project, sections=None):
    body = html.escape(build_markdown(project, sections)).replace("\n", "<br>")
    title = html.escape(project.get("direction") or "文献分析")
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><title>%s</title>'
        '<style>body{font-family:"Microsoft YaHei",Arial,sans-serif;line-height:1.7;color:#222;padding:28px}'
        'h1{font-size:22px}h2{font-size:17px;margin-top:22px}h3{font-size:14px;margin-top:16px}</style>'
        '</head><body>%s</body></html>' % (title, body)
    )
