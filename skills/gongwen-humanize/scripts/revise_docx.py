# -*- coding: utf-8 -*-
"""改稿后输出带原生修订痕迹的 Word 文件（revise_docx.py）。

源文件位于仓库 shared/scripts/，各 skill 中的副本由 tools/sync_shared.py 生成，请在源文件处修改。

用法：
    python scripts/revise_docx.py <原稿.docx> <改后正文.txt|.md> [-o 输出.docx] [--author 名] [--date ISO时间|none]
                                  [--granularity char|sentence|para] [--no-fact-check] [--strict] [--json]
                                  [--report 报告.md]

做法：把原稿 .docx 的正文与改后正文逐行对齐，把差异写成 Word 原生修订（w:ins、w:del），
在 Word、WPS 的“审阅”里可以逐条接受或拒绝。默认输出到原稿同目录的“<原名>-修订.docx”
（同名文件已存在时加 -v2、-v3），原稿文件不会被修改。

行的口径与 fact_diff.py 读取 docx 的口径一致：正文一个段落一行，表格一行为一行、单元格之间用制表符分隔。
改后正文遇到【起草说明】行即停止读取；空行、行首行尾的空白不产生修订。

对齐方法：
    段落：先用 difflib 取完全相同的段落作锚点，锚点之间按相似度（不低于 0.5）一对一配对，
          配不上的记为整段删除或整段新增（段落拆分、合并按“一删一增”处理）；
    段内：按字比对，数字串（含小数点、百分号、千分位逗号）和拉丁字母词整体成块，不会把“2025”切成只改一个“5”；
          两处改动之间只隔两个字以内或只隔标点的并成一处；改动太碎或相似度低于 0.4 时改为按句（。！？；）替换，
          相似度低于 0.25 时整段先删后增。--granularity 可指定一律按句（sentence）或按段（para）替换。

写入范围：
    只改正文（word/document.xml）中的段落和表格单元格，压缩包内其他部件逐字节照抄；
    页眉页脚、文本框、脚注、批注不动，批注范围标记留在原位；不写 rsid，不打开“修订”开关；
    下列情形不写修订、保持原稿文字，并列入报告的“未写入”清单，请对照改稿手工处理：
        有改动的段落含域代码、图片或嵌入对象、超链接、内容控件等嵌套结构；
        表格的行数、列数有变化，或有改动的单元格含多个段落；
        含手动换行的段落行数有变化；整段删除的段落带分节符。
    修订人默认写“改稿助手”，不读取系统用户名；修订时间默认取当前 UTC 时间，--date none 时不写时间。

事实守卫：默认对每处改动用 fact_diff.py 比较改动前后的数字、日期、书名号和引号内容、发文字号、【待补】标记，
有丢失或新增的列为“疑似改动事实”（“可能是序数或概数”的不计）；--no-fact-check 跳过。
按每处改动单独比较，段落拆分、合并、搬动造成的“一删一增”也会列出，请人工判断。

回放自检：写出文件前，对生成的正文做两次回放，“全部接受”应等于改后正文，“全部拒绝”应等于原稿正文；
任何一次不相等都不输出文件。

退出码：0 成功；1 使用 --strict 且存在疑似改动事实（文件照常输出）；2 输入错误（文件不存在、不是 docx、改稿为空等）；
        3 文档不支持（原稿已含修订痕迹、正文结构异常）；4 回放自检失败（不留输出文件）。
只依赖标准库；与 fact_diff.py 放在同一目录。
"""
from __future__ import annotations

import argparse
import copy
import difflib
import json
import os
import re
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import unescape

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import fact_diff as fd  # noqa: E402

VERSION = "1.0.0"
DEFAULT_AUTHOR = "改稿助手"
OUTPUT_SUFFIX = "-修订"
DOCUMENT_PART = "word/document.xml"
CONTENT_TYPES_PART = "[Content_Types].xml"

# 对齐阈值
PARA_PAIR_MIN = 0.5            # 锚点之间两段配成“修改”的最低相似度
SENTENCE_FALLBACK_RATIO = 0.4  # 段相似度低于此值时，段内改为按句对齐
SENTENCE_REPLACE_RATIO = 0.4   # 按句对齐时，句相似度低于此值整句替换
PARA_REPLACE_RATIO = 0.25      # 段相似度低于此值时整段先删后增
MERGE_GAP_CHARS = 2            # 两处改动之间的相同片段不超过这么多字时并成一处
FRAGMENT_FLOOR = 8             # 碎片数上限的下限
FRAGMENT_PER_CHARS = 6         # 碎片数上限：每这么多字允许一处改动
MAX_DP_CELLS = 10000           # 段落配对用动态规划的规模上限，超过时改用顺序贪心
GREEDY_WINDOW = 8              # 顺序贪心时向后查找的段数
SENTENCE_END = "。！？；"
EXCERPT_LIMIT = 30             # 报告中定位片段的最大字数
GRANULARITIES = ("char", "sentence", "para")

# 标签名
W = fd.W_NS
W_P, W_T, W_TBL, W_TR, W_TC, W_SECTPR = fd.W_P, fd.W_T, fd.W_TBL, fd.W_TR, fd.W_TC, fd.W_SECTPR
W_TAB, W_BR, W_CR, W_INS, W_DEL = fd.W_TAB, fd.W_BR, fd.W_CR, fd.W_INS, fd.W_DEL
W_MOVE_FROM, W_MOVE_TO = fd.W_MOVE_FROM, fd.W_MOVE_TO
W_DOCUMENT, W_BODY, W_R, W_RPR, W_PPR, W_DELTEXT, W_PPR_CHANGE = (
    W + t for t in ("document", "body", "r", "rPr", "pPr", "delText", "pPrChange"))
W_ID, W_AUTHOR, W_DATE = (W + t for t in ("id", "author", "date"))
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
MC_NS = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
REVISION_TAGS = frozenset((W_INS, W_DEL, W_MOVE_FROM, W_MOVE_TO))
# 段落含下列内容且有改动时不写修订（按先后顺序取第一个命中的原因）
LOCK_RULES = (
    ("含域代码", frozenset(W + t for t in ("fldChar", "instrText", "fldSimple"))),
    ("含图片或嵌入对象", frozenset((W + "drawing", W + "pict", W + "object", MC_NS + "AlternateContent"))),
    ("含超链接", frozenset((W + "hyperlink",))),
)
LOCK_NESTED = "含内容控件等嵌套结构"
REASON_ROWS = "表格行数有变化，该表未写修订"
REASON_COLS = "表格列数有变化，该表未写修订"
REASON_CELL = "有改动的单元格含多个段落或手动换行，该表未写修订"
REASON_BREAKS = "含手动换行的段落行数有变化"
REASON_SECTION = "段落带分节符，整段删除未写入"

# 数字串（含小数点、千分位逗号、百分号）与拉丁字母词：比对时整体成块
TOKEN_RE = re.compile(r"[0-9０-９]+(?:[.,．][0-9０-９]+)*[%％‰]?|[A-Za-z]+")
_END = re.escape(SENTENCE_END)
SENTENCE_RE = re.compile("[^%s]*[%s]+|[^%s]+" % (_END, _END, _END))
# XML 1.0 不允许出现的字符，改稿中有的话先去掉
INVALID_XML_RE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?$")
START_TAG_RE = re.compile(r"<[A-Za-z_][^<>]*>")
ATTR_RE = re.compile(r"""\s+([^\s=/>]+)\s*=\s*("[^"]*"|'[^']*')""")
TAG_NAME_RE = re.compile(r"<([^\s/>]+)")

Edit = Tuple[int, int, str]  # （原文起点，原文终点，替换成的文字）


class InputError(Exception):
    """输入错误，对应退出码 2。"""


class UnsupportedError(Exception):
    """文档不支持，对应退出码 3。"""


class SelfCheckError(Exception):
    """回放自检失败，对应退出码 4。"""


# ---------------------------------------------------------------------------
# 文字比对
# ---------------------------------------------------------------------------

def norm_line(text: str) -> str:
    """比对用的行：去掉行首行尾和各格首尾的空白。"""
    return "\t".join(part.strip() for part in text.split("\t")).strip()


def ratio(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def _pair_ratio(a: str, b: str, min_sim: float) -> float:
    """配对用的相似度：先用便宜的上界筛掉明显不像的，达不到门槛的记 0。"""
    if a == b:
        return 1.0
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if matcher.real_quick_ratio() < min_sim or matcher.quick_ratio() < min_sim:
        return 0.0
    value = matcher.ratio()
    return value if value >= min_sim else 0.0


def tokenize(text: str) -> Tuple[List[str], List[int]]:
    """切成比对单元：数字串、拉丁字母词各为一块，其余一字一块。返回（单元，各单元起点加末尾哨兵）。"""
    tokens: List[str] = []
    starts: List[int] = []
    pos = 0
    for match in TOKEN_RE.finditer(text):
        for i in range(pos, match.start()):
            tokens.append(text[i])
            starts.append(i)
        tokens.append(match.group(0))
        starts.append(match.start())
        pos = match.end()
    for i in range(pos, len(text)):
        tokens.append(text[i])
        starts.append(i)
    starts.append(len(text))
    return tokens, starts


def _is_punct(text: str) -> bool:
    return bool(text) and all(unicodedata.category(ch).startswith("P") for ch in text)


def coalesce(a: str, edits: Sequence[Edit]) -> List[Edit]:
    """整理改动：去掉空改动，首尾相接的并成一处（同一处先删后增）。"""
    out: List[Edit] = []
    for a1, a2, new in sorted(edits, key=lambda e: (e[0], e[1])):
        if a[a1:a2] == new:
            continue
        if out and a1 <= out[-1][1]:
            p1, p2, pnew = out[-1]
            out[-1] = (p1, max(p2, a2), pnew + new)
        else:
            out.append((a1, a2, new))
    return out


def char_edits(a: str, b: str) -> List[Edit]:
    """按字比对（数字串、字母词整体成块），相隔很近的改动并成一处。"""
    ta, sa = tokenize(a)
    tb, sb = tokenize(b)
    matcher = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    merged: List[List[int]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        cur = [sa[i1], sa[i2], sb[j1], sb[j2]]
        if merged:
            gap = a[merged[-1][1]:cur[0]]
            if len(gap) <= MERGE_GAP_CHARS or _is_punct(gap):
                merged[-1][1], merged[-1][3] = cur[1], cur[3]
                continue
        merged.append(cur)
    return coalesce(a, [(a1, a2, b[b1:b2]) for a1, a2, b1, b2 in merged])


def split_sentences(text: str) -> Tuple[List[str], List[int]]:
    """按句末标点切句，标点留在句尾。返回（句子，各句起点加末尾哨兵）。"""
    pieces = [(m.group(0), m.start()) for m in SENTENCE_RE.finditer(text) if m.group(0)]
    return [p for p, _ in pieces], [s for _, s in pieces] + [len(text)]


def sentence_edits(a: str, b: str, inner: bool) -> List[Edit]:
    """按句对齐。inner 为真时，一对一且相似的句子在句内按字比对，否则整句替换。"""
    xa, sa = split_sentences(a)
    xb, sb = split_sentences(b)
    out: List[Edit] = []
    matcher = difflib.SequenceMatcher(None, xa, xb, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if inner and tag == "replace" and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                old, new, base = xa[i1 + k], xb[j1 + k], sa[i1 + k]
                if ratio(old, new) >= SENTENCE_REPLACE_RATIO:
                    out.extend((base + p, base + q, text) for p, q, text in char_edits(old, new))
                else:
                    out.append((base, base + len(old), new))
        else:
            out.append((sa[i1], sa[i2], b[sb[j1]:sb[j2]]))
    return coalesce(a, out)


def diff_text(a: str, b: str, granularity: str = "char") -> List[Edit]:
    """一段文字改成另一段文字的改动清单，位置按 a 计，已排序且互不相接。"""
    if a == b:
        return []
    if granularity == "para":
        return [(0, len(a), b)]
    if granularity == "sentence":
        return sentence_edits(a, b, inner=False)
    similarity = ratio(a, b)
    if similarity < PARA_REPLACE_RATIO:
        return [(0, len(a), b)]
    edits = char_edits(a, b)
    if similarity < SENTENCE_FALLBACK_RATIO or len(edits) > max(FRAGMENT_FLOOR, len(a) / FRAGMENT_PER_CHARS):
        return sentence_edits(a, b, inner=True)
    return edits


def pair_block(a: Sequence[str], b: Sequence[str], min_sim: float) -> List[Tuple[Optional[int], Optional[int]]]:
    """锚点之间的块内一对一配对（保持先后顺序）。返回 [(a 下标, b 下标)]，缺一边的是整段删除或新增。"""
    n, m = len(a), len(b)
    pairs: List[Tuple[int, int]] = []
    if n and m and n * m <= MAX_DP_CELLS:
        sim = [[_pair_ratio(x, y, min_sim) for y in b] for x in a]
        score = [[0.0] * (m + 1) for _ in range(n + 1)]
        for i in range(1, n + 1):
            for j in range(1, m + 1):
                best = max(score[i - 1][j], score[i][j - 1])
                if sim[i - 1][j - 1] > 0:
                    best = max(best, score[i - 1][j - 1] + sim[i - 1][j - 1])
                score[i][j] = best
        i, j = n, m
        while i > 0 and j > 0:
            if sim[i - 1][j - 1] > 0 and score[i][j] == score[i - 1][j - 1] + sim[i - 1][j - 1]:
                pairs.append((i - 1, j - 1))
                i, j = i - 1, j - 1
            elif score[i][j] == score[i - 1][j]:
                i -= 1
            else:
                j -= 1
        pairs.reverse()
    elif n and m:  # 块太大：按顺序为每段在后面几段里找最像的
        j = 0
        for i in range(n):
            best, best_j = 0.0, -1
            for k in range(j, min(m, j + GREEDY_WINDOW)):
                value = _pair_ratio(a[i], b[k], min_sim)
                if value > best:
                    best, best_j = value, k
            if best_j >= 0:
                pairs.append((i, best_j))
                j = best_j + 1
    out: List[Tuple[Optional[int], Optional[int]]] = []
    i = j = 0
    for pi, pj in pairs + [(n, m)]:
        out.extend((x, None) for x in range(i, pi))
        out.extend((None, y) for y in range(j, pj))
        if pi < n:
            out.append((pi, pj))
        i, j = pi + 1, pj + 1
    return out


class Op:
    """一步对齐结果。kind：equal 相同、modify 修改、delete 整段删除、insert 整段新增。"""

    __slots__ = ("kind", "a", "b", "drop")

    def __init__(self, kind: str, a: Optional[int], b: Optional[int]) -> None:
        self.kind = kind
        self.a = a
        self.b = b
        self.drop = None  # 新增行落在未写入的表格、段落内时，记所属对象


def align(a: Sequence[str], b: Sequence[str]) -> List[Op]:
    ops: List[Op] = []
    matcher = difflib.SequenceMatcher(None, list(a), list(b), autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            ops.extend(Op("equal", i1 + k, j1 + k) for k in range(i2 - i1))
            continue
        for x, y in pair_block(a[i1:i2], b[j1:j2], PARA_PAIR_MIN):
            if x is None:
                ops.append(Op("insert", None, j1 + y))
            elif y is None:
                ops.append(Op("delete", i1 + x, None))
            else:
                ops.append(Op("modify", i1 + x, j1 + y))
    return ops


# ---------------------------------------------------------------------------
# 段落、表格的文字（回放与行模型共用）
# ---------------------------------------------------------------------------

TEXT_TAGS = frozenset((W_T, W_DELTEXT, W_TAB, W_BR, W_CR))
NEWLINE_TAGS = frozenset((W_BR, W_CR))
RUN_PLAIN = frozenset((W_RPR, W + "lastRenderedPageBreak"))
W_RPR_CHANGE = W + "rPrChange"
LOCK_SPECIAL = "含脚注引用、符号等特殊内容"
REASON_INSERT_BREAK = "插入位置在含手动换行的段落中间，未写入"


def para_text(paragraph: ET.Element, view: str = "accept") -> str:
    """段落文字。view 为 accept（接受全部修订）或 reject（拒绝全部修订）；不含文本框等嵌套段落和段落属性。"""
    hide = (W_DEL, W_MOVE_FROM) if view == "accept" else (W_INS, W_MOVE_TO)
    parts: List[str] = []

    def walk(element: ET.Element) -> None:
        for child in element:
            tag = child.tag
            if tag in hide or tag == W_P or tag == W_PPR:
                continue
            if tag == W_T or (tag == W_DELTEXT and view == "reject"):
                parts.append(child.text or "")
            elif tag == W_TAB:
                parts.append("\t")
            elif tag in NEWLINE_TAGS:
                parts.append("\n")
            else:
                walk(child)

    walk(paragraph)
    return "".join(parts)


def para_mark(paragraph: ET.Element, tag: str) -> bool:
    """段落符上是否带插入（w:ins）或删除（w:del）标记。"""
    ppr = paragraph.find(W_PPR)
    if ppr is None:
        return False
    rpr = ppr.find(W_RPR)
    return rpr is not None and rpr.find(tag) is not None


def cell_text(cell: ET.Element, view: str = "reject") -> str:
    """单元格文字：各段文字（手动换行换成空格、去掉首尾空白）用空格连接，嵌套表格并入。"""
    texts: List[str] = []

    def walk(element: ET.Element) -> None:
        for child in element:
            if child.tag == W_P:
                if view == "reject" and para_mark(child, W_INS):
                    continue
                texts.append(para_text(child, view).replace("\n", " ").strip())
            else:
                walk(child)

    walk(cell)
    return " ".join(t for t in texts if t)


def replay_lines(root: ET.Element, view: str) -> List[str]:
    """回放：返回“全部接受”（accept）或“全部拒绝”（reject）后的正文行，已去掉空行和首尾空白。

    接受时，段落符带删除标记的段与下一段合并；拒绝时，段落符带插入标记的段整体去掉。
    """
    body = root.find(W_BODY)
    lines: List[str] = []
    carry = [""]

    def flush() -> None:
        if carry[0]:
            lines.extend(carry[0].split("\n"))
            carry[0] = ""

    def walk(element: ET.Element) -> None:
        for child in element:
            tag = child.tag
            if tag == W_P:
                if view == "reject" and para_mark(child, W_INS):
                    continue
                text = para_text(child, view)
                if view == "accept" and para_mark(child, W_DEL):
                    carry[0] += text
                    continue
                lines.extend((carry[0] + text).split("\n"))
                carry[0] = ""
            elif tag == W_TBL:
                flush()
                for row in child:
                    if row.tag == W_TR:
                        lines.append("\t".join(cell_text(tc, view) for tc in row if tc.tag == W_TC))
            elif tag != W_SECTPR:
                walk(child)

    walk(root if body is None else body)
    flush()
    return [n for n in (norm_line(x) for x in lines) if n]


def norm_map(raw: str) -> Tuple[str, List[int]]:
    """返回（norm_line(raw)，比对用的每个字在 raw 中的位置）。"""
    chars: List[str] = []
    pos: List[int] = []
    offset = 0
    for k, part in enumerate(raw.split("\t")):
        if k:
            chars.append("\t")
            pos.append(offset - 1)
        lead = len(part) - len(part.lstrip())
        for j, ch in enumerate(part.strip()):
            chars.append(ch)
            pos.append(offset + lead + j)
        offset += len(part) + 1
    text = "".join(chars)
    left = len(text) - len(text.lstrip())
    right = len(text.rstrip())
    return text[left:right], pos[left:right]


def to_raw(edit: Edit, norm: str, pos: Sequence[int], offset: int = 0) -> Edit:
    """把比对用文字上的改动换算到原文位置。

    改动两端紧挨的、比对时被去掉的空白一并划进改动，保证接受修订后与改稿逐字一致。
    """
    a1, a2, new = edit
    start = pos[a1 - 1] + 1 if a1 > 0 else pos[0]
    end = pos[a2] if a2 < len(norm) else pos[-1] + 1
    return (start + offset, end + offset, new)


# ---------------------------------------------------------------------------
# 原稿行模型
# ---------------------------------------------------------------------------

class Para:
    """正文中的一个段落：直接子 run 的字符序列，以及能否写修订的判断。"""

    def __init__(self, elem: ET.Element, parent: ET.Element) -> None:
        self.elem = elem
        self.parent = parent
        self.text = para_text(elem, "reject")
        self.runs: List[Tuple[ET.Element, int, int, list]] = []  # （run，起点，终点，字符单元）
        self.special = False
        self.nested = False
        self.line_count = 0
        flat: list = []
        for child in elem:
            if child.tag == W_R:
                atoms: list = []
                other = False
                for sub in child:
                    if sub.tag == W_T:
                        atoms.extend((ch, None) for ch in (sub.text or ""))
                    elif sub.tag == W_TAB:
                        atoms.append(("\t", sub))
                    elif sub.tag in NEWLINE_TAGS:
                        atoms.append(("\n", sub))
                    elif sub.tag not in RUN_PLAIN:
                        other = True
                if atoms:  # 只有批注引用、脚注引用等、没有文字的 run 当零宽锚点，原样保留
                    self.special = self.special or other
                    start = len(flat)
                    flat.extend(atoms)
                    self.runs.append((child, start, len(flat), atoms))
            elif child.tag != W_PPR and any(d.tag in TEXT_TAGS for d in child.iter()):
                self.nested = True
        if "".join(a[0] for a in flat) != self.text:
            self.nested = True

    def lock_reason(self) -> str:
        tags = {el.tag for el in self.elem.iter()}
        for reason, lock in LOCK_RULES:
            if tags & lock:
                return reason
        if self.nested:
            return LOCK_NESTED
        if self.special:
            return LOCK_SPECIAL
        return ""

    def run_at(self, pos: int) -> Optional[ET.Element]:
        for run, start, end, _ in self.runs:
            if start <= pos < end:
                return run
        return None


class Table:
    def __init__(self, elem: ET.Element, parent: ET.Element, number: int) -> None:
        self.elem = elem
        self.parent = parent
        self.number = number
        self.rows = [r for r in elem if r.tag == W_TR]
        self.cells = [[c for c in r if c.tag == W_TC] for r in self.rows]
        self.texts = [[cell_text(c) for c in cells] for cells in self.cells]
        self.dropped = ""


class Line:
    __slots__ = ("norm", "label", "para", "start", "pos", "table", "row")

    def __init__(self, norm: str, label: str, para: Optional[Para] = None, start: int = 0,
                 pos: Optional[List[int]] = None, table: Optional[Table] = None, row: int = -1) -> None:
        self.norm = norm
        self.label = label
        self.para = para
        self.start = start
        self.pos = pos or []
        self.table = table
        self.row = row


def build_model(body: ET.Element) -> List[Line]:
    """原稿正文逐行：段落按手动换行分行，表格一行为一行；空行不计。"""
    lines: List[Line] = []
    count = {"p": 0, "t": 0}

    def walk(element: ET.Element) -> None:
        for child in element:
            if child.tag == W_P:
                para = Para(child, element)
                offset = 0
                for raw in para.text.split("\n"):
                    norm, pos = norm_map(raw)
                    if norm:
                        count["p"] += 1
                        para.line_count += 1
                        lines.append(Line(norm, "原稿第%d段" % count["p"], para=para, start=offset, pos=pos))
                    offset += len(raw) + 1
            elif child.tag == W_TBL:
                count["t"] += 1
                table = Table(child, element, count["t"])
                for r, texts in enumerate(table.texts):
                    norm = norm_line("\t".join(texts))
                    if norm:
                        lines.append(Line(norm, "原稿第%d个表格第%d行" % (table.number, r + 1), table=table, row=r))
            elif child.tag != W_SECTPR:
                walk(child)

    walk(body)
    return lines


# ---------------------------------------------------------------------------
# 写修订
# ---------------------------------------------------------------------------

class Context:
    """修订编号、修订人、时间与计数。"""

    def __init__(self, root: ET.Element, author: str, date: Optional[str]) -> None:
        top = 0
        for el in root.iter():
            value = el.get(W_ID)
            if value and value.lstrip("-").isdigit():
                top = max(top, int(value))
        self.next_id = top + 1
        self.author = author
        self.date = date
        self.insertions = 0
        self.deletions = 0

    def attrs(self) -> Dict[str, str]:
        attrs = {W_ID: str(self.next_id), W_AUTHOR: self.author}
        if self.date:
            attrs[W_DATE] = self.date
        self.next_id += 1
        return attrs


def clean_rpr(rpr: Optional[ET.Element]) -> Optional[ET.Element]:
    """深拷贝字符属性，去掉其中的修订标记。"""
    if rpr is None:
        return None
    rpr = copy.deepcopy(rpr)
    for child in list(rpr):
        if child.tag in REVISION_TAGS or child.tag == W_RPR_CHANGE:
            rpr.remove(child)
    return rpr


def make_run(rpr: Optional[ET.Element], text: str) -> ET.Element:
    """新建 run：制表符写成 w:tab，其余写成 w:t。"""
    run = ET.Element(W_R)
    if rpr is not None:
        run.append(rpr)
    for k, piece in enumerate(text.split("\t")):
        if k:
            ET.SubElement(run, W_TAB)
        if piece:
            t = ET.SubElement(run, W_T)
            t.set(XML_SPACE, "preserve")
            t.text = piece
    return run


def build_run(rpr: Optional[ET.Element], atoms: Sequence[tuple], deleted: bool) -> ET.Element:
    """按字符单元重建 run；deleted 为真时文字写成 w:delText。"""
    run = ET.Element(W_R)
    if rpr is not None:
        run.append(clean_rpr(rpr))
    buf: List[str] = []

    def flush() -> None:
        if buf:
            t = ET.SubElement(run, W_DELTEXT if deleted else W_T)
            t.set(XML_SPACE, "preserve")
            t.text = "".join(buf)
            del buf[:]

    for ch, elem in atoms:
        if elem is None:
            buf.append(ch)
        else:
            flush()
            run.append(copy.deepcopy(elem))
    flush()
    return run


def mark_paragraph(paragraph: ET.Element, tag: str, ctx: Context) -> None:
    """在 w:pPr/w:rPr 下加空的 w:ins 或 w:del，标记段落符的插入或删除。"""
    ppr = paragraph.find(W_PPR)
    if ppr is None:
        ppr = ET.Element(W_PPR)
        paragraph.insert(0, ppr)
    rpr = ppr.find(W_RPR)
    if rpr is None:
        rpr = ET.Element(W_RPR)
        index = len(ppr)
        for k, child in enumerate(ppr):
            if child.tag in (W_SECTPR, W_PPR_CHANGE):
                index = k
                break
        ppr.insert(index, rpr)
    rpr.insert(0, ET.Element(tag, ctx.attrs()))


def apply_edits(para: Para, edits: Sequence[Edit], ctx: Context) -> None:
    """按字符区间拆 run，把段内改动写成 w:del、w:ins（同一处先删后插）。"""
    bounds = sorted({p for a1, a2, _ in edits for p in (a1, a2)})
    dels = [(a1, a2, k) for k, (a1, a2, _) in enumerate(edits) if a2 > a1]
    pending: List[tuple] = []
    for k, (a1, a2, new) in enumerate(edits):
        if not new:
            continue
        if a2 > a1:
            src, anchor = para.run_at(a1), a2  # 替换：字符属性取被替换的首个 run
        else:
            src = para.run_at(a1 - 1) if a1 > 0 else None  # 纯插入：取前一个 run，段首插入取后一个
            if src is None:
                src = para.run_at(a1)
            anchor = a1
        pending.append((anchor, k, new, src))
    pending.sort(key=lambda item: (item[0], item[1]))
    ctx.deletions += len(dels)
    ctx.insertions += len(pending)
    out: List[ET.Element] = []
    last_del: list = [None, None]  # （改动序号，w:del 元素），同一处跨 run 的删除并进一个 w:del

    def flush(upto: float) -> None:
        while pending and pending[0][0] <= upto:
            _, _, new, src = pending.pop(0)
            ins = ET.Element(W_INS, ctx.attrs())
            ins.append(make_run(clean_rpr(src.find(W_RPR)) if src is not None else None, new))
            out.append(ins)
            last_del[0] = None

    def del_index(pos: int) -> Optional[int]:
        for a1, a2, k in dels:
            if a1 <= pos < a2:
                return k
        return None

    runs = {id(run): (start, end, atoms) for run, start, end, atoms in para.runs}
    for child in list(para.elem):
        info = runs.get(id(child))
        if info is None:  # 段落属性、批注范围标记、书签等零宽锚点留在原位
            out.append(child)
            last_del[0] = None
            continue
        start, end, atoms = info
        cuts = [start] + [b for b in bounds if start < b < end] + [end]
        if len(cuts) == 2 and del_index(start) is None:
            flush(start)
            out.append(child)
            last_del[0] = None
            continue
        rpr = child.find(W_RPR)
        for s, e in zip(cuts, cuts[1:]):
            flush(s)
            k = del_index(s)
            piece = atoms[s - start:e - start]
            if k is None:
                out.append(build_run(rpr, piece, False))
                last_del[0] = None
                continue
            run = build_run(rpr, piece, True)
            if last_del[0] == k:
                last_del[1].append(run)
            else:
                wrapper = ET.Element(W_DEL, ctx.attrs())
                wrapper.append(run)
                out.append(wrapper)
                last_del[0], last_del[1] = k, wrapper
            flush(e)
    flush(float("inf"))
    para.elem[:] = out


def delete_paragraph(para: Para, ctx: Context) -> None:
    """整段删除：全部有文字的 run 包进 w:del，段落符加删除标记。"""
    texts = {id(run) for run, _, _, _ in para.runs}
    out: List[ET.Element] = []
    current: Optional[ET.Element] = None
    for child in list(para.elem):
        if id(child) not in texts:
            out.append(child)
            current = None
            continue
        if current is None:
            current = ET.Element(W_DEL, ctx.attrs())
            out.append(current)
        run = copy.deepcopy(child)
        for sub in run:
            if sub.tag == W_T:
                sub.tag = W_DELTEXT
                sub.set(XML_SPACE, "preserve")
        current.append(run)
    para.elem[:] = out
    mark_paragraph(para.elem, W_DEL, ctx)
    ctx.deletions += 1


def first_run_rpr(paragraph: ET.Element) -> Optional[ET.Element]:
    candidates: List[ET.Element] = []
    for child in paragraph:
        if child.tag == W_R:
            candidates.append(child)
        elif child.tag in (W_INS, W_DEL):
            candidates.extend(r for r in child if r.tag == W_R)
    for run in candidates:
        if any(sub.tag in (W_T, W_DELTEXT) for sub in run):
            return clean_rpr(run.find(W_RPR))
    return None


def new_paragraph(text: str, template: Optional[ET.Element], ctx: Context) -> ET.Element:
    """整段新增：段落属性深拷贝邻段（去掉分节符和修订标记），run 包进 w:ins，段落符加插入标记。"""
    paragraph = ET.Element(W_P)
    rpr = None
    if template is not None:
        ppr = template.find(W_PPR)
        if ppr is not None:
            ppr = copy.deepcopy(ppr)
            for child in list(ppr):
                if child.tag in (W_SECTPR, W_PPR_CHANGE):
                    ppr.remove(child)
            mark = ppr.find(W_RPR)
            if mark is not None:
                for child in list(mark):
                    if child.tag in REVISION_TAGS or child.tag == W_RPR_CHANGE:
                        mark.remove(child)
            paragraph.append(ppr)
        rpr = first_run_rpr(template)
    mark_paragraph(paragraph, W_INS, ctx)
    ins = ET.SubElement(paragraph, W_INS, ctx.attrs())
    ins.append(make_run(rpr, text))
    ctx.insertions += 1
    return paragraph


def index_of(parent: ET.Element, ref: ET.Element) -> int:
    for k, child in enumerate(parent):
        if child is ref:
            return k
    raise UnsupportedError("正文结构异常：找不到插入位置")


def has_sectpr(paragraph: ET.Element) -> bool:
    ppr = paragraph.find(W_PPR)
    return ppr is not None and ppr.find(W_SECTPR) is not None


def plan_row(line: Line, new_line: str, granularity: str):
    """表格行的修改计划。返回 ("ok", [(段落, 改动)]) / ("row", 原因) / ("table", 原因)。"""
    table = line.table
    texts = table.texts[line.row]
    lead = 0
    while lead < len(texts) and not texts[lead]:
        lead += 1
    trail = len(texts)
    while trail > lead and not texts[trail - 1]:
        trail -= 1
    old, new = texts[lead:trail], new_line.split("\t")
    if len(old) != len(new):
        return "table", REASON_COLS
    plans = []
    for k, (o, n) in enumerate(zip(old, new)):
        if o == n:
            continue
        cell = table.cells[line.row][lead + k]
        paragraphs = list(cell.iter(W_P))
        if len(paragraphs) != 1:
            return "table", REASON_CELL
        para = Para(paragraphs[0], cell)
        if "\n" in para.text or "\t" in para.text:
            return "table", REASON_CELL
        reason = para.lock_reason()
        if reason:
            return "row", reason
        norm, pos = norm_map(para.text)
        if not norm:  # 原来是空单元格：插在段落末尾
            plans.append((para, [(len(para.text), len(para.text), n)]))
            continue
        plans.append((para, [to_raw(e, norm, pos) for e in diff_text(norm, n, granularity)]))
    return "ok", plans


def short(text: str) -> str:
    """报告中用的定位片段，不超过 EXCERPT_LIMIT 个字。"""
    text = text.replace("\t", " ")
    return text if len(text) <= EXCERPT_LIMIT else text[:EXCERPT_LIMIT - 2] + "……"


def fact_item(olds: List[str], news: List[str], label: str) -> Optional[dict]:
    """用 fact_diff 比较一处改动前后的事实；“可能是序数或概数”的不计。"""
    missing, added = fd.compare(fd.extract_facts(olds), fd.extract_facts(news))
    missing = fd.split_uncertain(missing, "missing")[0]
    added = fd.split_uncertain(added, "added")[0]
    if not missing and not added:
        return None
    a, b = "".join(olds), "".join(news)
    same = 0
    while same < min(len(a), len(b)) and a[same] == b[same]:
        same += 1
    start = max(0, same - 8)
    return {
        "location": label,
        "original_excerpt": short(a[start:]) if a else "",
        "revised_excerpt": short(b[start:]) if b else "",
        "missing": [e["value"] for e in missing],
        "added": [e["value"] for e in added],
    }


def revise_tree(root: ET.Element, b_lines: List[str], author: str, date: Optional[str],
                granularity: str = "char", fact_check: bool = True) -> dict:
    """在 document.xml 的元素树上写修订（原地修改），返回统计、未写入清单、事实守卫结果和回放预期。"""
    body = root.find(W_BODY)
    if body is None:
        raise UnsupportedError("word/document.xml 中没有正文（w:body），结构异常")
    a_lines = build_model(body)
    ops = align([line.norm for line in a_lines], b_lines)
    ctx = Context(root, author, date)
    for op in ops:
        op.drop = None
    reasons: Dict[int, str] = {}
    n = len(ops)
    prev_a: List[Optional[int]] = [None] * n
    next_a: List[Optional[int]] = [None] * n
    last: Optional[int] = None
    for i, op in enumerate(ops):
        prev_a[i] = last
        if op.a is not None:
            last = op.a
    last = None
    for i in range(n - 1, -1, -1):
        next_a[i] = last
        if ops[i].a is not None:
            last = ops[i].a

    def drop_table(table: Table, reason: str) -> None:
        if not table.dropped:
            table.dropped = reason

    # 一、表格：行数、列数、多段单元格的检查
    row_plans: Dict[int, list] = {}
    for i, op in enumerate(ops):
        line = a_lines[op.a] if op.a is not None else None
        if op.kind == "delete" and line.table is not None:
            drop_table(line.table, REASON_ROWS)
        elif op.kind == "insert":
            prev = a_lines[prev_a[i]] if prev_a[i] is not None else None
            nxt = a_lines[next_a[i]] if next_a[i] is not None else None
            pt = prev.table if prev is not None else None
            nt = nxt.table if nxt is not None else None
            if pt is not None and pt is nt:
                op.drop = pt
            elif "\t" in b_lines[op.b] and (pt is not None or nt is not None):
                op.drop = pt if pt is not None else nt
            if op.drop is not None:
                drop_table(op.drop, REASON_ROWS)
            elif prev is not None and nxt is not None and prev.para is not None and prev.para is nxt.para:
                reasons[i] = REASON_INSERT_BREAK
        elif op.kind == "modify" and line.table is not None:
            status, value = plan_row(line, b_lines[op.b], granularity)
            if status == "table":
                drop_table(line.table, value)
            elif status == "row":
                reasons[i] = value
            else:
                row_plans[i] = value
    for i, op in enumerate(ops):
        table = op.drop if op.kind == "insert" else (a_lines[op.a].table if op.a is not None else None)
        if op.kind != "equal" and table is not None and table.dropped:
            reasons[i] = table.dropped
            op.drop = table

    # 二、段落：锁定内容、分节符、整段删除还是段内修改
    para_ops: Dict[int, Tuple[Para, List[int]]] = {}
    for i, op in enumerate(ops):
        if op.kind in ("modify", "delete") and a_lines[op.a].para is not None:
            para = a_lines[op.a].para
            para_ops.setdefault(id(para), (para, []))[1].append(i)
    para_plan: Dict[int, object] = {}
    for key, (para, idxs) in para_ops.items():
        reason = para.lock_reason()
        whole = len(idxs) == para.line_count and all(ops[i].kind == "delete" for i in idxs)
        if not reason and whole and has_sectpr(para.elem):
            reason = REASON_SECTION
        if reason:
            for i in idxs:
                reasons[i] = reason
            continue
        if whole:
            para_plan[key] = "delete"
            continue
        edits: List[Edit] = []
        for i in idxs:
            line = a_lines[ops[i].a]
            if ops[i].kind == "delete":
                changes = [(0, len(line.norm), "")]
            else:
                changes = diff_text(line.norm, b_lines[ops[i].b], granularity)
            edits.extend(to_raw(e, line.norm, line.pos, line.start) for e in changes)
        para_plan[key] = sorted(edits)

    # 三、按先后写入
    stats = {"paragraphs_modified": 0, "paragraphs_inserted": 0, "paragraphs_deleted": 0}
    applied = set()
    cursor: Optional[Tuple[ET.Element, ET.Element]] = None
    for i, op in enumerate(ops):
        written = i not in reasons
        if op.a is not None:
            line = a_lines[op.a]
            if line.para is not None:
                key = id(line.para)
                if key in para_plan and key not in applied:
                    applied.add(key)
                    plan = para_plan[key]
                    if plan == "delete":
                        delete_paragraph(line.para, ctx)
                    elif plan:
                        apply_edits(line.para, plan, ctx)  # type: ignore[arg-type]
                cursor = (line.para.parent, line.para.elem)
            else:
                if written and i in row_plans:
                    for para, edits in row_plans[i]:
                        if edits:
                            apply_edits(para, edits, ctx)
                cursor = (line.table.parent, line.table.elem)
            if written and op.kind == "modify" and line.norm != b_lines[op.b]:
                stats["paragraphs_modified"] += 1
            elif written and op.kind == "delete":
                stats["paragraphs_deleted"] += 1
            continue
        if not written:
            continue
        nxt = a_lines[next_a[i]] if next_a[i] is not None else None
        template = None
        if cursor is not None and cursor[1].tag == W_P:
            template = cursor[1]
        elif nxt is not None and nxt.para is not None:
            template = nxt.para.elem
        paragraph = new_paragraph(b_lines[op.b], template, ctx)
        if cursor is not None:
            parent = cursor[0]
            parent.insert(index_of(parent, cursor[1]) + 1, paragraph)
        elif nxt is not None:
            parent, ref = (nxt.para.parent, nxt.para.elem) if nxt.para is not None else (nxt.table.parent, nxt.table.elem)
            parent.insert(index_of(parent, ref), paragraph)
        else:
            parent = body
            index = len(body)
            if index and body[index - 1].tag == W_SECTPR:
                index -= 1
            body.insert(index, paragraph)
        cursor = (parent, paragraph)
        stats["paragraphs_inserted"] += 1

    # 四、未写入清单与回放预期
    not_written: List[dict] = []
    reported_tables = set()
    for i, op in enumerate(ops):
        if i not in reasons:
            continue
        if op.drop is not None:
            table = op.drop
            if id(table) not in reported_tables:
                reported_tables.add(id(table))
                not_written.append({"location": "原稿第%d个表格" % table.number, "reason": table.dropped,
                                    "excerpt": short(a_lines[op.a].norm if op.a is not None else b_lines[op.b])})
            continue
        if op.a is not None:
            not_written.append({"location": a_lines[op.a].label, "reason": reasons[i],
                                "excerpt": short(a_lines[op.a].norm)})
        else:
            not_written.append({"location": "改稿第%d段" % (op.b + 1), "reason": reasons[i],
                                "excerpt": short(b_lines[op.b])})
    expected_accept: List[str] = []
    for i, op in enumerate(ops):
        written = i not in reasons
        if op.kind == "equal":
            expected_accept.append(b_lines[op.b])
        elif op.kind == "modify":
            expected_accept.append(b_lines[op.b] if written else a_lines[op.a].norm)
        elif op.kind == "delete":
            if not written:
                expected_accept.append(a_lines[op.a].norm)
        elif written:
            expected_accept.append(b_lines[op.b])

    # 五、事实守卫：按连续的改动块比较
    fact_changes: List[dict] = []
    if fact_check:
        i = 0
        while i < n:
            if ops[i].kind == "equal":
                i += 1
                continue
            j = i
            while j < n and ops[j].kind != "equal":
                j += 1
            block = ops[i:j]
            first = block[0]
            label = a_lines[first.a].label if first.a is not None else "改稿第%d段" % (first.b + 1)
            item = fact_item([a_lines[o.a].norm for o in block if o.a is not None],
                             [b_lines[o.b] for o in block if o.b is not None], label)
            if item:
                fact_changes.append(item)
            i = j

    stats.update({"insertions": ctx.insertions, "deletions": ctx.deletions})
    return {
        "stats": stats,
        "not_written": not_written,
        "fact_changes": fact_changes,
        "expected_accept": expected_accept,
        "expected_reject": [line.norm for line in a_lines],
    }
# ---------------------------------------------------------------------------
# XML 解析与序列化（命名空间保真）
# ---------------------------------------------------------------------------

DECL_RE = re.compile(r"^\ufeff?\s*(<\?xml[^>]*\?>)(\s*)")
ENCODING_RE = re.compile(r"""encoding\s*=\s*(["'])([^"']*)\1""")
DEFAULT_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


def decode_xml(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    return data.decode("utf-8-sig")


def parse_xml(data: bytes) -> ET.Element:
    """解析 XML，保留注释和处理指令。"""
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    parser.feed(data)
    return parser.close()


def _is_ns(name: str) -> bool:
    return name == "xmlns" or name.startswith("xmlns:")


def collect_namespaces(text: str) -> List[Tuple[str, str]]:
    """按出现顺序登记原 XML 中的全部命名空间声明（根标签在前），返回 [(xmlns:前缀, 带引号的原值)]。

    同时向 ElementTree 登记前缀，序列化时沿用原前缀。
    """
    decls: List[Tuple[str, str]] = []
    seen = set()
    for match in START_TAG_RE.finditer(text):
        tag = match.group(0)
        if "xmlns" not in tag:
            continue
        for attr in ATTR_RE.finditer(tag):
            name = attr.group(1)
            if _is_ns(name) and name not in seen:
                seen.add(name)
                decls.append((name, attr.group(2)))
    for name, value in decls:
        prefix = name[6:]
        if prefix and prefix != "xml":
            try:
                ET.register_namespace(prefix, unescape(value[1:-1], {"&quot;": '"', "&apos;": "'"}))
            except ValueError:  # ns0 之类的保留写法，交给 ElementTree 自行命名
                pass
    return decls


def serialize(root: ET.Element, original_text: str, decls: Sequence[Tuple[str, str]]) -> bytes:
    """序列化 document.xml：根标签的命名空间声明为“原声明 ∪ ElementTree 输出的声明”，补回原 XML 声明行。"""
    body = ET.tostring(root, encoding="unicode")
    match = START_TAG_RE.search(body)
    if match is None:
        raise UnsupportedError("正文序列化失败")
    tag = match.group(0)
    name = TAG_NAME_RE.match(tag).group(1)
    close = "/>" if tag.endswith("/>") else ">"
    et_attrs = [(a.group(1), a.group(2)) for a in ATTR_RE.finditer(tag[len(name) + 1:])]
    et_ns = {k: v for k, v in et_attrs if _is_ns(k)}
    merged = [(k, et_ns.get(k, v)) for k, v in decls]  # 同一前缀以 ElementTree 实际使用的为准
    names = {k for k, _ in merged}
    merged += [(k, v) for k, v in et_attrs if _is_ns(k) and k not in names]
    merged += [(k, v) for k, v in et_attrs if not _is_ns(k)]
    new_tag = "<" + name + "".join(" %s=%s" % (k, v) for k, v in merged) + close
    body = body[:match.start()] + new_tag + body[match.end():]
    found = DECL_RE.match(original_text)
    if found:
        decl, sep = found.group(1), found.group(2)
        enc = ENCODING_RE.search(decl)
        if enc and enc.group(2).lower() != "utf-8":
            decl = decl[:enc.start()] + "encoding=%sUTF-8%s" % (enc.group(1), enc.group(1)) + decl[enc.end():]
    else:
        decl, sep = DEFAULT_DECL, "\r\n"
    return (decl + sep + body).encode("utf-8")


# ---------------------------------------------------------------------------
# 读取输入、写出文件
# ---------------------------------------------------------------------------

def read_revised(path: Path) -> List[str]:
    """改后正文：.txt 或 .md，截掉【起草说明】及其后内容，去掉空行和首尾空白。"""
    if not path.exists():
        raise InputError("文件不存在：%s" % path)
    if not path.is_file():
        raise InputError("不是文件：%s" % path)
    if path.suffix.lower() not in (".txt", ".md"):
        raise InputError("改后正文只支持 .txt、.md：%s" % path.name)
    try:
        text = fd.read_document(path)[0]
    except fd.InputError as exc:
        raise InputError(str(exc))
    lines = [norm_line(INVALID_XML_RE.sub("", line)) for line in fd.body_lines(text)]
    lines = [line for line in lines if line]
    if not lines:
        raise InputError("改后正文为空（【起草说明】之前没有文字）：%s" % path.name)
    return lines


def read_original(path: Path) -> Tuple[List[zipfile.ZipInfo], Dict[str, bytes]]:
    """读取原稿压缩包的全部部件（原样字节）。"""
    if not path.exists():
        raise InputError("文件不存在：%s" % path)
    if not path.is_file():
        raise InputError("不是文件：%s" % path)
    if path.suffix.lower() != ".docx":
        raise InputError("原稿只支持 .docx：%s" % path.name)
    try:
        with zipfile.ZipFile(str(path)) as archive:
            infos = archive.infolist()
            names = [i.filename for i in infos]
            if DOCUMENT_PART not in names:
                raise InputError("不是有效的 Word 文档（缺少 word/document.xml）：%s" % path.name)
            if len(set(names)) != len(names):
                raise UnsupportedError("压缩包中有重名部件，文档结构异常：%s" % path.name)
            parts: Dict[str, bytes] = {}
            for info in infos:
                if info.flag_bits & 0x1:
                    raise InputError("文档已加密，无法处理：%s" % path.name)
                if info.filename == DOCUMENT_PART and info.file_size > fd.MAX_XML_BYTES:
                    raise InputError("word/document.xml 过大，已停止处理：%s" % path.name)
                parts[info.filename] = archive.read(info)
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        raise InputError("无法打开 docx 文件：%s（%s）" % (path.name, exc))
    return infos, parts


def write_package(out: Path, infos: Sequence[zipfile.ZipInfo], parts: Dict[str, bytes], document: bytes) -> None:
    """写出压缩包：[Content_Types].xml 放第一个，除 word/document.xml 外的部件逐字节照抄。"""
    order = sorted(range(len(infos)), key=lambda k: (infos[k].filename != CONTENT_TYPES_PART, k))
    tmp = out.with_name(out.name + ".tmp")
    try:
        with zipfile.ZipFile(str(tmp), "w") as archive:
            for k in order:
                info = infos[k]
                item = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                item.external_attr = info.external_attr
                item.create_system = info.create_system
                if info.filename == DOCUMENT_PART:
                    item.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(item, document)
                else:
                    item.compress_type = info.compress_type
                    archive.writestr(item, parts[info.filename])
        with zipfile.ZipFile(str(tmp)) as check:  # 写完重读一遍，确认压缩包完好
            if check.testzip() is not None or check.read(DOCUMENT_PART) != document:
                raise SelfCheckError("输出文件写入后校验失败")
        os.replace(str(tmp), str(out))
    except OSError as exc:
        raise InputError("输出文件写入失败（可能已在 Word、WPS 中打开或没有写权限）：%s（%s）" % (out, exc))
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def default_output(original: Path) -> Path:
    candidate = original.with_name(original.stem + OUTPUT_SUFFIX + ".docx")
    k = 2
    while candidate.exists():
        candidate = original.with_name("%s%s-v%d.docx" % (original.stem, OUTPUT_SUFFIX, k))
        k += 1
    return candidate


def resolve_date(value: Optional[str]) -> Optional[str]:
    """修订时间：不传时取当前 UTC 时间；none 表示不写时间；也可传固定值（便于结果可重复）。"""
    if value is None:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if value.strip().lower() == "none":
        return None
    if not DATE_RE.match(value.strip()):
        raise InputError("--date 格式应为 YYYY-MM-DDTHH:MM:SSZ 或 none：%s" % value)
    return value.strip()


def first_difference(expected: Sequence[str], actual: Sequence[str]) -> str:
    for k in range(max(len(expected), len(actual))):
        exp = expected[k] if k < len(expected) else "（无）"
        act = actual[k] if k < len(actual) else "（无）"
        if exp != act:
            return "第%d段：预期“%s”，实际“%s”" % (k + 1, short(exp), short(act))
    return "无差异"


def self_check(document: bytes, expected_accept: Sequence[str], expected_reject: Sequence[str]) -> None:
    """回放自检：全部接受应等于改稿，全部拒绝应等于原稿（未写入的段落两侧都按原稿计）。"""
    try:
        root = parse_xml(document)
    except ET.ParseError as exc:
        raise SelfCheckError("生成的正文不是良构 XML（%s）" % exc)
    for view, expected, label in (("accept", expected_accept, "全部接受"), ("reject", expected_reject, "全部拒绝")):
        actual = replay_lines(root, view)
        if list(actual) != list(expected):
            raise SelfCheckError("回放自检失败（%s）：%s" % (label, first_difference(expected, actual)))


def revise(original: Path, revised: Path, output: Optional[Path] = None, author: str = DEFAULT_AUTHOR,
           date: Optional[str] = None, granularity: str = "char", fact_check: bool = True) -> dict:
    """生成修订稿并返回报告。date 为 None 时取当前 UTC 时间，为 "none" 时不写时间。"""
    if granularity not in GRANULARITIES:
        raise InputError("--granularity 只能是 char、sentence、para")
    author = INVALID_XML_RE.sub("", author or "").strip()
    if not author:
        raise InputError("修订人不能为空")
    stamp = resolve_date(date)
    infos, parts = read_original(original)
    b_lines = read_revised(revised)
    out = output if output is not None else default_output(original)
    if out.suffix.lower() != ".docx":
        raise InputError("输出文件应为 .docx：%s" % out)
    try:
        same = out.exists() and out.resolve() == original.resolve()
    except OSError:
        same = False
    if same:
        raise InputError("输出文件不能与原稿相同（原稿不得修改）：%s" % out)
    data = parts[DOCUMENT_PART]
    try:
        text = decode_xml(data)
    except UnicodeDecodeError:
        raise UnsupportedError("word/document.xml 编码无法识别，结构异常")
    decls = collect_namespaces(text)
    try:
        root = parse_xml(data)
    except ET.ParseError as exc:
        raise UnsupportedError("word/document.xml 结构异常（%s）" % exc)
    if root.tag != W_DOCUMENT:
        raise UnsupportedError("word/document.xml 的根元素不是 w:document，结构异常")
    if any(el.tag in REVISION_TAGS for el in root.iter()):
        raise UnsupportedError("原稿已含修订痕迹（w:ins、w:del 等），请先在 Word 中接受或拒绝全部修订后再运行")
    result = revise_tree(root, b_lines, author, stamp, granularity, fact_check)
    document = serialize(root, text, decls)
    self_check(document, result["expected_accept"], result["expected_reject"])
    write_package(out, infos, parts, document)
    stats = result["stats"]
    return {
        "original_file": original.name,
        "revised_file": revised.name,
        "output_file": str(out),
        "author": author,
        "date": stamp,
        "granularity": granularity,
        "summary": {
            "revisions": stats["insertions"] + stats["deletions"],
            "insertions": stats["insertions"],
            "deletions": stats["deletions"],
            "paragraphs_modified": stats["paragraphs_modified"],
            "paragraphs_inserted": stats["paragraphs_inserted"],
            "paragraphs_deleted": stats["paragraphs_deleted"],
            "not_written": len(result["not_written"]),
            "suspected_fact_changes": len(result["fact_changes"]),
        },
        "not_written": result["not_written"],
        "fact_check": fact_check,
        "fact_changes": result["fact_changes"],
        "self_check": "通过",
        "version": VERSION,
    }


# ---------------------------------------------------------------------------
# 报告
# ---------------------------------------------------------------------------

def render_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# 修订稿生成报告",
        "",
        "- 原稿：%s" % report["original_file"],
        "- 改稿：%s" % report["revised_file"],
        "- 输出：%s" % report["output_file"],
        "- 修订人：%s；修订时间：%s" % (report["author"], report["date"] or "未写入时间"),
        "",
        "## 统计",
        "",
        "- 修订 %d 处：插入 %d 处，删除 %d 处" % (s["revisions"], s["insertions"], s["deletions"]),
        "- 段落：修改 %d 段，整段新增 %d 段，整段删除 %d 段" % (
            s["paragraphs_modified"], s["paragraphs_inserted"], s["paragraphs_deleted"]),
        "",
        "## 未写入（保持原稿文字，请对照改稿手工处理）",
        "",
    ]
    if report["not_written"]:
        for k, item in enumerate(report["not_written"], 1):
            lines.append("%d. %s：%s（“%s”）" % (k, item["location"], item["reason"], item["excerpt"]))
    else:
        lines.append("无。")
    lines += ["", "## 疑似改动事实", ""]
    if not report["fact_check"]:
        lines.append("已跳过（--no-fact-check）。")
    elif report["fact_changes"]:
        for k, item in enumerate(report["fact_changes"], 1):
            parts = []
            if item["missing"]:
                parts.append("丢失 " + "、".join(item["missing"]))
            if item["added"]:
                parts.append("新增 " + "、".join(item["added"]))
            lines.append("%d. %s：%s（原文“%s”，改后“%s”）" % (
                k, item["location"], "；".join(parts), item["original_excerpt"], item["revised_excerpt"]))
    else:
        lines.append("未发现。")
    lines += ["", "## 回放自检", "", "通过：全部接受等于改后正文，全部拒绝等于原稿正文。"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def _setup_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


class _ChineseHelpFormatter(argparse.RawDescriptionHelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        return super().add_usage(usage, actions, groups, "用法：" if prefix is None else prefix)


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="revise_docx.py",
        description="把改后正文与原稿 .docx 对比，输出带 Word 原生修订痕迹的“<原名>-修订.docx”，"
                    "可在 Word、WPS 的审阅中逐条接受或拒绝。原稿文件不会被修改。",
        epilog="退出码：0 成功；1 使用 --strict 且存在疑似改动事实；2 输入错误；3 文档不支持；4 回放自检失败。",
        formatter_class=_ChineseHelpFormatter,
        add_help=False,
    )
    parser._optionals.title = "选项"
    parser._positionals.title = "参数"
    parser.add_argument("-h", "--help", action="help", help="显示本帮助信息并退出")
    parser.add_argument("original", help="原稿文件（.docx）")
    parser.add_argument("revised", help="改后正文（.txt、.md），【起草说明】之后的内容不参与比对")
    parser.add_argument("-o", "--output", metavar="输出.docx", help="输出文件，默认为原稿同目录的“<原名>-修订.docx”")
    parser.add_argument("--author", default=DEFAULT_AUTHOR, metavar="名", help="修订人，默认“%s”" % DEFAULT_AUTHOR)
    parser.add_argument("--date", metavar="ISO时间|none",
                        help="修订时间，如 2026-12-01T09:00:00Z；默认当前 UTC 时间；none 表示不写时间")
    parser.add_argument("--granularity", choices=GRANULARITIES, default="char",
                        help="修订粒度：char 按字（默认，改动太碎时自动按句），sentence 按句，para 按段")
    parser.add_argument("--no-fact-check", action="store_true", help="不做事实守卫")
    parser.add_argument("--strict", action="store_true", help="存在疑似改动事实时返回 1（文件照常输出）")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出报告")
    parser.add_argument("--report", metavar="报告.md", help="另存 Markdown 报告")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    _setup_console()
    parser = make_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        report = revise(Path(args.original), Path(args.revised),
                        Path(args.output) if args.output else None, args.author, args.date,
                        args.granularity, not args.no_fact_check)
    except InputError as exc:
        print("错误：%s" % exc, file=sys.stderr)
        return 2
    except UnsupportedError as exc:
        print("文档不支持：%s" % exc, file=sys.stderr)
        return 3
    except SelfCheckError as exc:
        print("自检失败，未输出文件：%s" % exc, file=sys.stderr)
        return 4
    text = render_markdown(report)
    if args.report:
        try:
            Path(args.report).write_text(text, encoding="utf-8")
        except OSError as exc:
            print("错误：报告写入失败：%s（%s）" % (args.report, exc), file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(text, end="")
    if args.strict and report["fact_changes"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())