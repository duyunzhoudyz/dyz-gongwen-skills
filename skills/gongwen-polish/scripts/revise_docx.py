# -*- coding: utf-8 -*-
"""改稿后输出带原生修订痕迹的 Word 文件（revise_docx.py）。

源文件位于仓库 shared/scripts/，各 skill 中的副本由 tools/sync_shared.py 生成，请在源文件处修改。

用法：
    python scripts/revise_docx.py <原稿.docx> <改后正文.txt|.md> [-o 输出.docx] [--author 名] [--date ISO时间|none]
                                  [--granularity char|sentence|para] [--no-fact-check] [--comment-facts]
                                  [--keep-existing] [--strict] [--json] [--report 报告.md]

做法：把原稿 .docx 的正文与改后正文逐行对齐，把差异写成 Word 原生修订（w:ins、w:del），
在 Word、WPS 的“审阅”里可以逐条接受或拒绝。默认输出到原稿同目录的“<原名>-修订.docx”
（同名文件已存在时加 -v2、-v3），原稿文件不会被修改。

原稿必须是 .docx。原稿是 .txt、.md 时不在本脚本里排版，退出码 2，并提示先用 gongwen-format 的 build_docx.py
（没有 python-docx 时用信创工具箱的 lite_docx.py）排成 docx 再运行。

行的口径与 fact_diff.py 读取 docx 的口径一致：正文一个段落一行，表格一行为一行、单元格之间用制表符分隔
（单元格段落里本身的制表符也按制表符计，比对表格行时按各单元格原有的制表符个数分格，不会误判为列数变化）。
改后正文遇到【起草说明】行即停止读取；空行、行首行尾的空白不产生修订。

改后正文是 .md 时先去掉 Markdown 标记（.txt 原样读取，不做处理）：
    行首块级标记：标题“# ”至“###### ”（# 后须有空格，“#3机组”这类不动）、引用“> ”（可多层）、
    无序列表“- ”“* ”“+ ”、有序列表“1. ”“1) ”（数字后是半角点或半角右括号且跟空格；
    原稿正文本身有以“数字.”开头的段落时，有序列表标记视为正文文字，整份不去）；
    行内强调：成对的“**”去掉，只留中间文字；
    表格：“| 甲 | 乙 |”按单元格改成制表符分隔，“|---|---|”分隔行和“---”“***”分隔线整行去掉。

对齐方法：
    段落：先用 difflib 取完全相同的段落作锚点，锚点之间按相似度（不低于 0.5；两行都按制表符分成同样多格时
          取各格相似度的平均值）一对一配对；
          原稿一段对改稿相邻两段、或原稿相邻两段对改稿一段，拼接后相似度不低于 0.8、且两部分各有一半以上的字对得上时，
          识别为段落拆分、合并（只认正文中单行、无锁定内容的段落；合并的两段之间只能隔空段落；
          锚点之间的块太大、改用顺序贪心时不识别）；仍配不上的记为整段删除或整段新增；
    段内：按字比对，数字串（含小数点、百分号、千分位逗号）和拉丁字母词整体成块，不会把“2025”切成只改一个“5”；
          两处改动之间只隔两个字以内或只隔标点的并成一处；改动太碎或相似度低于 0.4 时改为按句（。！？；）替换，
          相似度低于 0.25 时整段先删后增。--granularity 可指定一律按句（sentence）或按段（para）替换。

表格（1.2.0 起）：表格各行按上面的方法与改稿对齐（行文字为各单元格用制表符拼接）。
    保留的行：单元格差异照常按字写修订；
    新增的行：写成整行插入修订（w:trPr/w:ins），各单元格的文字也包在 w:ins 中，行、单元格、段落属性沿用相邻行；
    删除的行：写成整行删除修订（w:trPr/w:del），各单元格的文字改为 w:delText 包在 w:del 中；
    列数有变化（改稿行分不回原有各格）、表格含合并单元格（gridSpan、vMerge）且行数有变化的，整表不写修订。
    新增行归到哪个表格：插在同一表格两行之间的，或含制表符且紧跟在表格之后（之前）的。

段落拆分、合并的写法（与在 Word 中开着修订按回车、按删除键的结果一致）：
    拆分：原段在拆分处一分为二，前一段是新段落，其段落符（w:pPr/w:rPr/w:ins）记为插入，后一段沿用原段落符；
    合并：前一段（及两段之间的空段落）的段落符记为删除（w:pPr/w:rPr/w:del）；
    段内文字的差异照常按字写修订。全部接受得到改稿的两段（一段），全部拒绝还原原稿。

写入范围：
    只改正文（word/document.xml）中的段落和表格单元格，压缩包内其他部件逐字节照抄；
    页眉页脚、文本框、脚注、原有批注不动，批注范围标记留在原位；不写 rsid，不打开“修订”开关；
    下列情形不写修订、保持原稿文字，并列入报告的“未写入”清单，请对照改稿手工处理：
        有改动的段落含域代码、图片或嵌入对象、超链接、内容控件等嵌套结构；
        表格的列数有变化、含合并单元格的表格行数有变化，或有改动的单元格含多个段落或手动换行；
        要删除的表格行含上述锁定内容或嵌套表格；
        含手动换行的段落行数有变化；整段删除的段落带分节符；
        --keep-existing 时：已有他人修订的段落、表格行有改动，表格属性或列宽带他人格式修订的表格有改动（见下）。
    修订人默认写“改稿助手”，不读取系统用户名；修订时间默认取当前 UTC 时间，--date none 时不写时间。

事实守卫：默认对每处改动用 fact_diff.py 比较改动前后的数字、日期、书名号和引号内容、发文字号、【待补】标记，
有丢失或新增的列为“疑似改动事实”（“可能是序数或概数”的不计）；--no-fact-check 跳过。
按每处改动单独比较，段落搬动造成的“一删一增”也会列出，请人工判断。
汉字数量词（如“四个方面”改“五个方面”）、序数、概数不计入疑似改动事实，报告和 JSON 的 notes 固定给出这条提示。

事实批注（--comment-facts，默认关闭，不能与 --no-fact-check 同用）：对每条疑似改动事实，在对应修订处写一条
Word 批注（word/comments.xml），批注人同 --author，内容如“疑似改动事实：原“82所”→改“85所”，请核对”。
批注范围从该段第一个修订元素到最后一个修订元素，段内没有修订元素时（如未写入的段落）覆盖整段文字。
原稿已有 comments.xml 时在其后追加，批注编号不与原有批注、修订、书签冲突；没有时新建，
并在 [Content_Types].xml 补 Override、在 word/_rels/document.xml.rels 补关系（只追加，原有内容逐字不动）。

与已有修订共存（--keep-existing，1.2.0 起，默认关闭）：
    “已有修订”包括文字修订（w:ins、w:del、w:moveFrom、w:moveTo）和格式修订等其他修订元素（w:rPrChange、
    w:pPrChange、w:sectPrChange、w:tblPrChange、w:trPrChange、w:tcPrChange、w:tblGridChange、w:tblPrExChange、
    w:numberingChange、w:cellIns、w:cellDel、w:cellMerge、w:customXml*Range*）。
    默认情况下原稿正文含已有修订时退出码 3（只含格式修订的也一样）。加 --keep-existing 后：
    以“接受原有全部修订后的正文”作为比对基准；含原有修订的段落（moveFrom、moveTo 所在段一律算）、
    表格行不写新修订，原有修订原样保留，该段（行）在改稿中有变化的列入“未写入”，原因写“该段已有他人修订，未叠加”；
    段落符带原有删除标记、接受后与下一段连成一段的，几段合起来算一段；
    表格属性或列宽带格式修订（w:tblPrChange、w:tblGridChange）的表格，有改动时整表不写，原因写“该表格已有他人格式修订”；
    正文末尾分节属性上的格式修订（w:sectPrChange）不属于任何段落，本脚本不改动它，只原样保留、计数并自检；
    新增段落、表格行沿用邻近属性时去掉其中的全部修订标记，不复制他人的修订；
    不含原有修订的段落、表格行照常写新修订。新修订的编号（w:id）不与原有修订、批注、书签以及页眉页脚等部件中的编号冲突。

统计口径（报告“统计”一节与 JSON summary）：
    changes（改动处数）：按改动计，同一处先删后增算一处，整段新增、整段删除、一次拆分或合并的段落符、
        整行新增、整行删除各算一处；
    revision_elements（修订元素数）：本次写入的 w:ins、w:del 元素个数（含段落符、表格行上的，不含原有修订），
        Word、WPS 审阅窗格按此逐条列出；一处删除跨批注锚点、跨不同格式的 run 时会拆成多个元素，所以通常多于改动处数；
    revisions = insertions + deletions：沿用 1.0.0 的口径（同一处先删后增算两处），保留以兼容旧调用方；
    rows_inserted、rows_deleted：整行新增、整行删除的表格行数；
    existing_revisions_kept：原稿中原有的修订元素数（w:ins、w:del、w:moveFrom、w:moveTo，含段落符、表格行上的，
        以及上面列出的格式修订等元素，一个元素算一个），均原样保留；不加 --keep-existing 时为 0。JSON 顶层 keep_existing 记录是否用了该参数。

回放自检：写出文件前，对生成的正文做以下回放，任何一项不通过都不输出文件：
    “全部接受”应等于改后正文（未写入的部分按比对基准计）；
    “只拒绝本次写入的修订”（按本次分配的 w:id 判断，原有修订保持原状）应与原稿逐字一致，
        包括段落、表格行、单元格的划分以及原有修订的位置、编号和修订人；原有修订元素（含格式修订）逐个与原稿相同；
    “全部拒绝”应等于原稿全部拒绝后的正文。

退出码：0 成功；1 使用 --strict 且存在疑似改动事实（文件照常输出）；
        2 输入错误（文件不存在、原稿不是 docx 或是 .txt/.md、改稿为空、--comment-facts 与 --no-fact-check 同用等）；
        3 文档不支持（原稿已含修订痕迹且未加 --keep-existing、正文结构异常、
          document.xml.rels 或 [Content_Types].xml 结构异常无法补批注）；
        4 回放自检失败（含批注部件校验失败，不留输出文件）。
只依赖标准库；与 fact_diff.py 放在同一目录。
"""
from __future__ import annotations

import argparse
import copy
import difflib
import json
import os
import posixpath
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

VERSION = "1.2.0"
DEFAULT_AUTHOR = "改稿助手"
OUTPUT_SUFFIX = "-修订"
DOCUMENT_PART = "word/document.xml"
CONTENT_TYPES_PART = "[Content_Types].xml"
DOC_RELS_PART = "word/_rels/document.xml.rels"
DEFAULT_COMMENTS_PART = "word/comments.xml"
COMMENTS_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"
COMMENTS_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"
NOTE_UNCOUNTED = "汉字数量词（如“四个方面”改“五个方面”）、序数、概数不计入疑似改动事实，请人工核对。"

# 对齐阈值
PARA_PAIR_MIN = 0.5            # 锚点之间两段配成“修改”的最低相似度
SENTENCE_FALLBACK_RATIO = 0.4  # 段相似度低于此值时，段内改为按句对齐
SENTENCE_REPLACE_RATIO = 0.4   # 按句对齐时，句相似度低于此值整句替换
PARA_REPLACE_RATIO = 0.25      # 段相似度低于此值时整段先删后增
SPLIT_MERGE_MIN = 0.8          # 段落拆分、合并：拼接后相似度的下限
SPLIT_PART_MIN = 0.5           # 段落拆分、合并：被拼接的两段各自至少有这么大比例的字对得上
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
W_ID, W_AUTHOR, W_DATE, W_INITIALS = (W + t for t in ("id", "author", "date", "initials"))
W_TRPR, W_TCPR, W_TBLPREX, W_TRPR_CHANGE = (W + t for t in ("trPr", "tcPr", "tblPrEx", "trPrChange"))
# 复制单元格属性给新增行时去掉的子元素（单元格级修订、合并标记）
TCPR_DROP = frozenset(W + t for t in ("cellIns", "cellDel", "cellMerge", "tcPrChange", "vMerge", "hMerge"))
W_COMMENTS, W_COMMENT, W_ANNOTATION_REF = (W + t for t in ("comments", "comment", "annotationRef"))
W_CRS, W_CRE, W_CREF = (W + t for t in ("commentRangeStart", "commentRangeEnd", "commentReference"))
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
MC_NS = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
REVISION_TAGS = frozenset((W_INS, W_DEL, W_MOVE_FROM, W_MOVE_TO))
# 格式修订（属性变更）、单元格修订与自定义 XML 标记修订（ISO/IEC 29500-1 17.13.5，numberingChange 为过渡版元素）：
# 不改变文字，回放口径不受影响，但与 REVISION_TAGS 一起算作“已有修订”——
# 不加 --keep-existing 时退出码 3；加时所在段落、表格行锁定，自检逐个比较，计入 existing_revisions_kept
FORMAT_REVISION_TAGS = frozenset(W + t for t in (
    "rPrChange", "pPrChange", "sectPrChange", "tblPrChange", "trPrChange", "tcPrChange", "tblGridChange",
    "tblPrExChange", "numberingChange", "cellIns", "cellDel", "cellMerge",
    "customXmlInsRangeStart", "customXmlInsRangeEnd", "customXmlDelRangeStart", "customXmlDelRangeEnd",
    "customXmlMoveFromRangeStart", "customXmlMoveFromRangeEnd", "customXmlMoveToRangeStart",
    "customXmlMoveToRangeEnd"))
EXISTING_REVISION_TAGS = REVISION_TAGS | FORMAT_REVISION_TAGS
# 表格级格式修订（w:tblPr、w:tblGrid 下）：不属于任何一行，表格有改动时整表不写
TABLE_CHANGE_TAGS = frozenset((W + "tblPrChange", W + "tblGridChange"))
# 段落含下列内容且有改动时不写修订（按先后顺序取第一个命中的原因）
LOCK_RULES = (
    ("含域代码", frozenset(W + t for t in ("fldChar", "instrText", "fldSimple"))),
    ("含图片或嵌入对象", frozenset((W + "drawing", W + "pict", W + "object", MC_NS + "AlternateContent"))),
    ("含超链接", frozenset((W + "hyperlink",))),
)
LOCK_NESTED = "含内容控件等嵌套结构"
REASON_MERGED = "表格含合并单元格且行数有变化，该表未写修订"
REASON_COLS = "表格列数有变化，该表未写修订"
REASON_EXISTING = "该段已有他人修订，未叠加"
REASON_EXISTING_ROW = "该表格行已有他人修订，未叠加"
REASON_EXISTING_MARK = "插入位置紧挨他人删除的段落符，未写入"
REASON_EXISTING_TABLE = "该表格已有他人格式修订（表格属性或列宽），该表未写修订"
REASON_ROW_NESTED = "要删除的表格行含嵌套表格，未写入"
REASON_INTERLEAVE = "表格新增的行与新增段落交错，该表未写修订"
REASON_CELL = "有改动的单元格含多个段落或手动换行，该表未写修订"
REASON_NO_ANCHOR = "找不到可放批注的段落"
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
    """配对用的相似度：先用便宜的上界筛掉明显不像的，达不到门槛的记 0。

    两行都含制表符且分格数相同（表格行）时，取各格相似度的平均值：表格各行常有相同的单位、部门名称，
    整行比较容易把“删一行、增一行”误配成改一行（1.2.0 起）。
    """
    if a == b:
        return 1.0
    if "\t" in a and "\t" in b:
        cells_a, cells_b = a.split("\t"), b.split("\t")
        if len(cells_a) == len(cells_b):
            value = sum(ratio(x, y) for x, y in zip(cells_a, cells_b)) / len(cells_a)
            return value if value >= min_sim else 0.0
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


def join_ratio(single: str, first: str, second: str, min_sim: float) -> float:
    """拆分、合并用的相似度：single 与 first+second 拼接后比较。

    达不到 min_sim，或 first、second 各自对得上的字不到 SPLIT_PART_MIN 时记 0
    （避免把“改了一段、另外新写一段”误认作拆分）。
    """
    if not first or not second or "\t" in single + first + second:
        return 0.0
    joined = first + second
    matcher = difflib.SequenceMatcher(None, single, joined, autojunk=False)
    if matcher.real_quick_ratio() < min_sim or matcher.quick_ratio() < min_sim:
        return 0.0
    value = matcher.ratio()
    if value < min_sim:
        return 0.0
    cut = len(first)
    head = tail = 0
    for _, j, size in matcher.get_matching_blocks():
        head += max(0, min(j + size, cut) - j)
        tail += max(0, j + size - max(j, cut))
    if head < SPLIT_PART_MIN * len(first) or tail < SPLIT_PART_MIN * len(second):
        return 0.0
    return value


def pair_block(a: Sequence[str], b: Sequence[str], min_sim: float,
               split_ok: Optional[Sequence[bool]] = None,
               merge_ok: Optional[Sequence[bool]] = None) -> List[Tuple[str, Optional[int], Optional[int]]]:
    """锚点之间的块内配对（保持先后顺序）。

    返回 [(kind, a 下标, b 下标)]：pair 一对一；split 为 a 一段对 b、b+1 两段；merge 为 a、a+1 两段对 b 一段；
    delete 整段删除（b 下标为 None）；insert 整段新增（a 下标为 None）。
    split_ok[i] 为真时 a[i] 可以拆分，merge_ok[i] 为真时 a[i]、a[i+1] 可以合并；不传则不识别拆分、合并。
    """
    n, m = len(a), len(b)
    matches: List[Tuple[str, int, int]] = []
    if n and m and n * m <= MAX_DP_CELLS:
        sim = [[_pair_ratio(x, y, min_sim) for y in b] for x in a]
        cache: Dict[Tuple[str, int, int], float] = {}

        def split_sim(i: int, j: int) -> float:  # a[i] 拆成 b[j]、b[j+1]
            if not split_ok or not split_ok[i] or j + 1 >= m:
                return 0.0
            key = ("s", i, j)
            if key not in cache:
                cache[key] = join_ratio(a[i], b[j], b[j + 1], SPLIT_MERGE_MIN)
            return cache[key]

        def merge_sim(i: int, j: int) -> float:  # a[i]、a[i+1] 合成 b[j]
            if not merge_ok or not merge_ok[i] or i + 1 >= n:
                return 0.0
            key = ("m", i, j)
            if key not in cache:
                cache[key] = join_ratio(b[j], a[i], a[i + 1], SPLIT_MERGE_MIN)
            return cache[key]

        score = [[0.0] * (m + 1) for _ in range(n + 1)]
        for i in range(1, n + 1):
            for j in range(1, m + 1):
                best = max(score[i - 1][j], score[i][j - 1])
                if sim[i - 1][j - 1] > 0:
                    best = max(best, score[i - 1][j - 1] + sim[i - 1][j - 1])
                if j >= 2:
                    value = split_sim(i - 1, j - 2)
                    if value > 0:
                        best = max(best, score[i - 1][j - 2] + value)
                if i >= 2:
                    value = merge_sim(i - 2, j - 1)
                    if value > 0:
                        best = max(best, score[i - 2][j - 1] + value)
                score[i][j] = best
        i, j = n, m
        while i > 0 and j > 0:
            if sim[i - 1][j - 1] > 0 and score[i][j] == score[i - 1][j - 1] + sim[i - 1][j - 1]:
                matches.append(("pair", i - 1, j - 1))
                i, j = i - 1, j - 1
            elif j >= 2 and split_sim(i - 1, j - 2) > 0 and score[i][j] == score[i - 1][j - 2] + split_sim(i - 1, j - 2):
                matches.append(("split", i - 1, j - 2))
                i, j = i - 1, j - 2
            elif i >= 2 and merge_sim(i - 2, j - 1) > 0 and score[i][j] == score[i - 2][j - 1] + merge_sim(i - 2, j - 1):
                matches.append(("merge", i - 2, j - 1))
                i, j = i - 2, j - 1
            elif score[i][j] == score[i - 1][j]:
                i -= 1
            else:
                j -= 1
        matches.reverse()
    elif n and m:  # 块太大：按顺序为每段在后面几段里找最像的（不识别拆分、合并）
        j = 0
        for i in range(n):
            best, best_j = 0.0, -1
            for k in range(j, min(m, j + GREEDY_WINDOW)):
                value = _pair_ratio(a[i], b[k], min_sim)
                if value > best:
                    best, best_j = value, k
            if best_j >= 0:
                matches.append(("pair", i, best_j))
                j = best_j + 1
    out: List[Tuple[str, Optional[int], Optional[int]]] = []
    i = j = 0
    for kind, pi, pj in matches + [("end", n, m)]:
        out.extend(("delete", x, None) for x in range(i, pi))
        out.extend(("insert", None, y) for y in range(j, pj))
        if kind == "end":
            break
        out.append((kind, pi, pj))
        i = pi + (2 if kind == "merge" else 1)
        j = pj + (2 if kind == "split" else 1)
    return out


class Op:
    """一步对齐结果。kind：equal 相同、modify 修改、delete 整段删除、insert 整段新增、
    split 原稿 a 段拆成改稿 b、b2 两段、merge 原稿 a、a2 两段合成改稿 b 段。"""

    __slots__ = ("kind", "a", "b", "a2", "b2", "drop", "tbl")

    def __init__(self, kind: str, a: Optional[int], b: Optional[int],
                 a2: Optional[int] = None, b2: Optional[int] = None) -> None:
        self.kind = kind
        self.a = a
        self.b = b
        self.a2 = a2
        self.b2 = b2
        self.drop = None  # 落在未写入的表格内时，记该表格
        self.tbl = None   # 新增行归到的表格（整行插入）

    def a_indexes(self) -> List[int]:
        return [x for x in (self.a, self.a2) if x is not None]

    def b_indexes(self) -> List[int]:
        return [y for y in (self.b, self.b2) if y is not None]


def align(a: Sequence[str], b: Sequence[str], split_ok: Optional[Sequence[bool]] = None,
          merge_ok: Optional[Sequence[bool]] = None) -> List[Op]:
    ops: List[Op] = []
    matcher = difflib.SequenceMatcher(None, list(a), list(b), autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            ops.extend(Op("equal", i1 + k, j1 + k) for k in range(i2 - i1))
            continue
        block = pair_block(a[i1:i2], b[j1:j2], PARA_PAIR_MIN,
                           split_ok[i1:i2] if split_ok is not None else None,
                           merge_ok[i1:i2] if merge_ok is not None else None)
        for kind, x, y in block:
            if kind == "insert":
                ops.append(Op("insert", None, j1 + y))
            elif kind == "delete":
                ops.append(Op("delete", i1 + x, None))
            elif kind == "pair":
                ops.append(Op("modify", i1 + x, j1 + y))
            elif kind == "split":
                ops.append(Op("split", i1 + x, j1 + y, b2=j1 + y + 1))
            else:
                ops.append(Op("merge", i1 + x, j1 + y, a2=i1 + x + 1))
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


def row_mark(row: ET.Element, tag: str) -> bool:
    """表格行上是否带整行插入（w:trPr/w:ins）或整行删除（w:trPr/w:del）标记。"""
    trpr = row.find(W_TRPR)
    return trpr is not None and trpr.find(tag) is not None


def has_revision(element: ET.Element) -> bool:
    """元素（段落、表格行）内是否有已有修订元素：w:ins、w:del、w:moveFrom、w:moveTo（含段落符、表格行上的），
    以及 w:rPrChange、w:pPrChange、w:trPrChange、w:tcPrChange、w:cellIns 等格式修订（见 EXISTING_REVISION_TAGS）。"""
    return any(el.tag in EXISTING_REVISION_TAGS for el in element.iter())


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

    接受时，段落符带删除标记的段与下一段合并；拒绝时，段落符带插入标记的段与下一段合并
    （整段新增的段落拒绝后没有文字，合并即等于去掉；拆分出的前一段拒绝后与后一段接回原段）。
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
                text = para_text(child, view)
                if para_mark(child, W_DEL if view == "accept" else W_INS):
                    carry[0] += text
                    continue
                lines.extend((carry[0] + text).split("\n"))
                carry[0] = ""
            elif tag == W_TBL:
                flush()
                for row in child:
                    if row.tag == W_TR and not row_mark(row, W_DEL if view == "accept" else W_INS):
                        lines.append("\t".join(cell_text(tc, view) for tc in row if tc.tag == W_TC))
            elif tag != W_SECTPR:
                walk(child)

    walk(root if body is None else body)
    flush()
    return [n for n in (norm_line(x) for x in lines) if n]


def revision_signature(root: ET.Element, mine: frozenset) -> list:
    """“只拒绝本次写入的修订”后的正文签名：逐字记下文字及所在的原有修订，段落、表格、行、单元格的边界，
    以及段落符、表格行上的原有修订。本次写入的修订按 w:id（mine）识别：插入的去掉，删除的还原成普通文字。

    对原稿取签名时 mine 传空集合；两者相等即说明拒绝本次修订后与原稿一致、原有修订原状保留。
    """
    out: list = []

    def key(el: ET.Element) -> tuple:
        return (el.tag, el.get(W_ID), el.get(W_AUTHOR), el.get(W_DATE))

    def mark_of(holder: Optional[ET.Element]) -> Tuple[bool, tuple]:
        """返回（是否被本次的插入标记吞掉，原有标记）。"""
        if holder is None:
            return False, ()
        marks: list = []
        for el in holder:
            if el.tag in REVISION_TAGS:
                if el.get(W_ID) in mine:
                    if el.tag in (W_INS, W_MOVE_TO):
                        return True, ()
                else:
                    marks.append(key(el))
        return False, tuple(marks)

    def inline(element: ET.Element, wrap: tuple) -> None:
        for child in element:
            tag = child.tag
            if tag == W_PPR:
                continue
            if tag == W_P:
                paragraph(child)
            elif tag == W_TBL:
                table(child)
            elif tag in REVISION_TAGS:
                if child.get(W_ID) in mine:
                    if tag not in (W_INS, W_MOVE_TO):
                        inline(child, wrap)
                else:
                    inline(child, wrap + (key(child),))
            elif tag in (W_T, W_DELTEXT):
                out.extend((ch, wrap) for ch in (child.text or ""))
            elif tag == W_TAB:
                out.append(("\t", wrap))
            elif tag in NEWLINE_TAGS:
                out.append(("\n", wrap))
            else:
                inline(child, wrap)

    def paragraph(p: ET.Element) -> None:
        inline(p, ())
        ppr = p.find(W_PPR)
        swallowed, marks = mark_of(ppr.find(W_RPR) if ppr is not None else None)
        if not swallowed:
            out.append(("<p>", marks))

    def table(tbl: ET.Element) -> None:
        out.append(("<tbl>",))
        for row in tbl:
            if row.tag != W_TR:
                continue
            swallowed, marks = mark_of(row.find(W_TRPR))
            if swallowed:
                continue
            out.append(("<tr>", marks))
            for child in row:
                if child.tag == W_TC:
                    out.append(("<tc>",))
                    inline(child, ())
                elif child.tag not in (W_TRPR, W + "tblPrEx"):
                    inline(child, ())
        out.append(("</tbl>",))

    body = root.find(W_BODY)
    inline(root if body is None else body, ())
    return out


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
    """正文中的一个段落：直接子 run 的字符序列，以及能否写修订的判断。

    existing 为真表示段内有原有修订（--keep-existing 时才会出现），此时不写新修订；
    first、first_parent 是该段所在“接受后连成一段”的几段中的第一段及其父元素（在它之前插入新段落），
    没有连段时就是本段。
    """

    def __init__(self, elem: ET.Element, parent: ET.Element) -> None:
        self.elem = elem
        self.parent = parent
        self.first = elem
        self.first_parent = parent
        self.existing = has_revision(elem)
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
        if self.existing:
            return REASON_EXISTING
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
    """正文中的一个表格。texts 按比对基准（接受原有修订后）取各格文字；
    existing[r] 为真表示第 r 行有原有修订；changed 为真表示表格属性、列宽上有原有格式修订；
    merged 为真表示表格含合并单元格。"""

    def __init__(self, elem: ET.Element, parent: ET.Element, number: int) -> None:
        self.elem = elem
        self.parent = parent
        self.number = number
        self.rows = [r for r in elem if r.tag == W_TR]
        self.cells = [[c for c in r if c.tag == W_TC] for r in self.rows]
        self.texts = [[cell_text(c, "accept") for c in cells] for cells in self.cells]
        self.existing = [has_revision(r) for r in self.rows]
        # 表格级格式修订（w:tblPrChange、w:tblGridChange）：表格有改动时整表不写（见 revise_tree）
        self.changed = any(el.tag in TABLE_CHANGE_TAGS for child in elem if child.tag in (W + "tblPr", W + "tblGrid")
                           for el in child.iter())
        self.merged = any(el.tag in (W + "vMerge", W + "hMerge")
                          or (el.tag == W + "gridSpan" and el.get(W + "val") not in (None, "1"))
                          for el in elem.iter())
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
    """原稿正文逐行（比对基准，即接受原有全部修订后的正文；原稿没有修订时就是原稿正文）：
    段落按手动换行分行，表格一行为一行；空行不计。

    与 replay_lines 的“全部接受”口径一致：段落符带原有删除标记的段与下一段连成一段（遇到表格或正文结束为止），
    连成的几段合记在最后一段上，算作含原有修订；带原有整行删除标记的表格行不计。
    """
    lines: List[Line] = []
    count = {"p": 0, "t": 0}
    pending: List[Tuple[ET.Element, ET.Element]] = []  # 段落符带原有删除标记、等着与下一段连起来的段落

    def add(para: Para, text: str) -> None:
        offset = 0
        for raw in text.split("\n"):
            norm, pos = norm_map(raw)
            if norm:
                count["p"] += 1
                para.line_count += 1
                lines.append(Line(norm, "原稿第%d段" % count["p"], para=para, start=offset, pos=pos))
            offset += len(raw) + 1

    def group(last: ET.Element, parent: ET.Element) -> None:
        members = pending + [(last, parent)]
        del pending[:]
        para = Para(last, parent)
        if len(members) > 1:
            para.existing = True
            para.first, para.first_parent = members[0]
        add(para, "".join(para_text(el, "accept") for el, _ in members))

    def flush() -> None:
        if pending:
            last, parent = pending.pop()
            group(last, parent)

    def walk(element: ET.Element) -> None:
        for child in element:
            if child.tag == W_P:
                if para_mark(child, W_DEL):
                    pending.append((child, element))
                    continue
                group(child, element)
            elif child.tag == W_TBL:
                flush()
                count["t"] += 1
                table = Table(child, element, count["t"])
                for r, texts in enumerate(table.texts):
                    if row_mark(table.rows[r], W_DEL):
                        continue
                    norm = norm_line("\t".join(texts))
                    if norm:
                        lines.append(Line(norm, "原稿第%d个表格第%d行" % (table.number, r + 1), table=table, row=r))
            elif child.tag != W_SECTPR:
                walk(child)

    walk(body)
    flush()
    return lines


# ---------------------------------------------------------------------------
# 写修订
# ---------------------------------------------------------------------------

class Context:
    """修订编号、修订人、时间与计数。"""

    def __init__(self, root: ET.Element, author: str, date: Optional[str], floor: int = 0) -> None:
        top = floor
        for el in root.iter():
            value = el.get(W_ID)
            if value and value.lstrip("-").isdigit():
                top = max(top, int(value))
        self.next_id = top + 1
        self.author = author
        self.date = date
        self.insertions = 0
        self.deletions = 0
        self.changes = 0  # 改动处数：同一处先删后增算一处
        self.issued: set = set()  # 本次分配的修订编号，回放自检时据此区分本次写入的修订

    def attrs(self) -> Dict[str, str]:
        attrs = {W_ID: str(self.next_id), W_AUTHOR: self.author}
        if self.date:
            attrs[W_DATE] = self.date
        self.issued.add(attrs[W_ID])
        self.next_id += 1
        return attrs


def strip_revisions(element: Optional[ET.Element]) -> Optional[ET.Element]:
    """就地去掉元素内部（各层子元素）的全部修订标记（EXISTING_REVISION_TAGS，含格式修订），返回该元素。
    只用于新建内容时拷贝来的属性，避免把他人的修订复制一份。"""
    if element is not None:
        for parent in list(element.iter()):
            for child in list(parent):
                if child.tag in EXISTING_REVISION_TAGS:
                    parent.remove(child)
    return element


def clean_rpr(rpr: Optional[ET.Element]) -> Optional[ET.Element]:
    """深拷贝字符属性，去掉其中的修订标记（含 w:rPrChange）。"""
    if rpr is None:
        return None
    return strip_revisions(copy.deepcopy(rpr))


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


def apply_edits(para: Para, edits: Sequence[Edit], ctx: Context, fallback: Optional[ET.Element] = None) -> None:
    """按字符区间拆 run，把段内改动写成 w:del、w:ins（同一处先删后插）。

    fallback 为段内没有可取字符属性的 run 时（如拆分出的空段），插入文字沿用的字符属性。
    """
    edits = [e for e in edits if e[1] > e[0] or e[2]]
    if not edits:
        return
    ctx.changes += len(edits)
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
            if src is not None:
                rpr = clean_rpr(src.find(W_RPR))
            else:
                rpr = copy.deepcopy(fallback) if fallback is not None else None
            ins.append(make_run(rpr, new))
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
    wrap_deleted(para, ctx)
    mark_paragraph(para.elem, W_DEL, ctx)
    ctx.deletions += 1
    ctx.changes += 1


def wrap_deleted(para: Para, ctx: Context) -> None:
    """把段内全部有文字的 run 包进 w:del（w:t 改为 w:delText），零宽锚点留在原位。"""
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


def ensure_trpr(row: ET.Element) -> ET.Element:
    """取表格行的 w:trPr，没有时新建（放在 w:tblPrEx 之后、单元格之前）。"""
    trpr = row.find(W_TRPR)
    if trpr is None:
        trpr = ET.Element(W_TRPR)
        row.insert(1 if len(row) and row[0].tag == W_TBLPREX else 0, trpr)
    return trpr


def mark_row(row: ET.Element, tag: str, ctx: Context) -> None:
    """在 w:trPr 中加 w:ins 或 w:del（放在 w:trPrChange 之前），标记整行插入或删除。"""
    trpr = ensure_trpr(row)
    index = len(trpr)
    for k, child in enumerate(trpr):
        if child.tag == W_TRPR_CHANGE:
            index = k
            break
    trpr.insert(index, ET.Element(tag, ctx.attrs()))


def row_lock_reason(table: Table, r: int) -> str:
    """整行删除前的检查：行内有嵌套表格或锁定内容时返回原因。"""
    row = table.rows[r]
    if table.existing[r]:
        return REASON_EXISTING_ROW
    for cell in table.cells[r]:
        if cell.find(".//" + W_TBL) is not None:
            return REASON_ROW_NESTED
    for paragraph in row.iter(W_P):
        reason = Para(paragraph, row).lock_reason()
        if reason:
            return reason
    return ""


def delete_row(table: Table, r: int, ctx: Context) -> List[ET.Element]:
    """整行删除：各单元格段落的文字包进 w:del，w:trPr 加 w:del。返回写过修订的段落。"""
    row = table.rows[r]
    touched: List[ET.Element] = []
    for paragraph in list(row.iter(W_P)):
        para = Para(paragraph, row)
        if para.runs:
            wrap_deleted(para, ctx)
            touched.append(paragraph)
    mark_row(row, W_DEL, ctx)
    ctx.deletions += 1
    ctx.changes += 1
    return touched


class RowTemplate:
    """新增行沿用的属性：取自相邻行，在写修订之前拷贝，已去掉修订标记、合并标记。"""

    def __init__(self, row: ET.Element, cells: Sequence[ET.Element]) -> None:
        prex = row.find(W_TBLPREX)
        self.prex = strip_revisions(copy.deepcopy(prex)) if prex is not None else None
        trpr = row.find(W_TRPR)
        self.trpr = strip_revisions(copy.deepcopy(trpr)) if trpr is not None else None
        self.cells: List[tuple] = []
        for cell in cells:
            tcpr = cell.find(W_TCPR)
            if tcpr is not None:
                tcpr = copy.deepcopy(tcpr)
                for child in list(tcpr):
                    if child.tag in TCPR_DROP:
                        tcpr.remove(child)
                strip_revisions(tcpr)
            first = cell.find(W_P)
            ppr = copy_ppr(first) if first is not None else None
            rpr = first_run_rpr(first) if first is not None else None
            self.cells.append((tcpr, ppr, rpr))


def build_row(template: RowTemplate, texts: Sequence[str], ctx: Context) -> Tuple[ET.Element, List[ET.Element]]:
    """整行新增：按模板建行，w:trPr 加 w:ins，各单元格的文字包在 w:ins 中。返回（新行，有文字的段落）。"""
    row = ET.Element(W_TR)
    if template.prex is not None:
        row.append(copy.deepcopy(template.prex))
    trpr = copy.deepcopy(template.trpr) if template.trpr is not None else ET.Element(W_TRPR)
    row.append(trpr)
    trpr.append(ET.Element(W_INS, ctx.attrs()))
    written: List[ET.Element] = []
    for (tcpr, ppr, rpr), text in zip(template.cells, texts):
        cell = ET.SubElement(row, W_TC)
        if tcpr is not None:
            cell.append(copy.deepcopy(tcpr))
        paragraph = ET.SubElement(cell, W_P)
        if ppr is not None:
            paragraph.append(copy.deepcopy(ppr))
        if text:
            ins = ET.SubElement(paragraph, W_INS, ctx.attrs())
            ins.append(make_run(copy.deepcopy(rpr) if rpr is not None else None, text))
            written.append(paragraph)
    ctx.insertions += 1
    ctx.changes += 1
    return row, written


def split_row_text(texts: Sequence[str], new_line: str) -> Optional[List[str]]:
    """把改稿中新增的一行分到各单元格（texts 为模板行各格的原文字）。分不回去（列数不同）时返回 None。

    先按模板各格原有的制表符个数分（与 plan_row 一致），再按一格一段分，
    最后考虑模板行首尾的空单元格（比对用的行文字去掉了首尾空格）。
    """
    parts = new_line.split("\t")
    n = len(texts)
    widths = [len(norm_line(t).split("\t")) for t in texts]

    def group(ws: Sequence[int]) -> List[str]:
        out, offset = [], 0
        for w in ws:
            out.append("\t".join(parts[offset:offset + w]))
            offset += w
        return out

    if sum(widths) == len(parts):
        return group(widths)
    if len(parts) == n:
        return parts
    lead = 0
    while lead < n and not norm_line(texts[lead]):
        lead += 1
    trail = n
    while trail > lead and not norm_line(texts[trail - 1]):
        trail -= 1
    if lead or trail < n:
        middle = widths[lead:trail]
        if sum(middle) == len(parts):
            return [""] * lead + group(middle) + [""] * (n - trail)
    return None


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


def copy_ppr(template: ET.Element) -> Optional[ET.Element]:
    """深拷贝段落属性，去掉分节符和修订标记。"""
    ppr = template.find(W_PPR)
    if ppr is None:
        return None
    ppr = copy.deepcopy(ppr)
    for child in list(ppr):
        if child.tag == W_SECTPR:
            ppr.remove(child)
    return strip_revisions(ppr)  # pPrChange、段落符上的 ins/del/rPrChange、numberingChange 等


def new_paragraph(text: str, template: Optional[ET.Element], ctx: Context) -> ET.Element:
    """整段新增：段落属性深拷贝邻段（去掉分节符和修订标记），run 包进 w:ins，段落符加插入标记。"""
    paragraph = ET.Element(W_P)
    rpr = None
    if template is not None:
        ppr = copy_ppr(template)
        if ppr is not None:
            paragraph.append(ppr)
        rpr = first_run_rpr(template)
    mark_paragraph(paragraph, W_INS, ctx)
    ins = ET.SubElement(paragraph, W_INS, ctx.attrs())
    ins.append(make_run(rpr, text))
    ctx.insertions += 1
    ctx.changes += 1
    return paragraph


def split_point(edits: Sequence[Edit], length: int, boundary: int) -> Tuple[int, List[Edit], List[Edit]]:
    """拆分点：改动清单作用于长 length 的原文后得到改稿两段的拼接，boundary 是第一段的长度。

    返回（原文上的拆分位置，前段改动，后段改动）；后段改动的位置已换算成从拆分位置起算。
    拆分处落在某处改动的新文字中间时，把这处改动拆开：删除和前半新文字归前段，后半新文字插在后段开头。
    """
    t = s = 0
    for k, (a1, a2, new) in enumerate(edits):
        if boundary <= t + (a1 - s):  # 落在改动之前的相同文字里
            cut = s + (boundary - t)
            return cut, list(edits[:k]), [(x - cut, y - cut, z) for x, y, z in edits[k:]]
        t += a1 - s
        if boundary < t + len(new):  # 落在这处改动的新文字中间
            c = boundary - t
            head = list(edits[:k]) + [(a1, a2, new[:c])]
            tail = [(0, 0, new[c:])] + [(x - a2, y - a2, z) for x, y, z in edits[k + 1:]]
            return a2, head, tail
        t += len(new)
        s = a2
    cut = min(length, s + (boundary - t))
    return cut, list(edits), []


def cut_paragraph(para: Para, cut: int, ctx: Context) -> Tuple[Para, Para]:
    """在原文位置 cut 处把段落一分为二，返回（前段，后段）。

    前段是新建的段落（段落属性深拷贝原段，去掉分节符），段落符记为插入；后段沿用原段落元素和原段落符。
    跨拆分处的 run 拆成两个；批注范围、书签等零宽锚点按先后顺序归到所在一侧。
    """
    elem = para.elem
    first = ET.Element(W_P)
    ppr = copy_ppr(elem)
    if ppr is not None:
        first.append(ppr)
    runs = {id(run): (start, end, atoms) for run, start, end, atoms in para.runs}
    keep: List[ET.Element] = []
    head: List[ET.Element] = []
    tail: List[ET.Element] = []
    pos = 0
    for child in list(elem):
        if child.tag == W_PPR:
            keep.append(child)
            continue
        info = runs.get(id(child))
        if info is None:
            (head if pos < cut else tail).append(child)
            continue
        start, end, atoms = info
        if end <= cut:
            head.append(child)
        elif start >= cut:
            tail.append(child)
        else:
            rpr = child.find(W_RPR)
            head.append(build_run(rpr, atoms[:cut - start], False))
            tail.append(build_run(rpr, atoms[cut - start:], False))
        pos = end
    first.extend(head)
    elem[:] = keep + tail
    mark_paragraph(first, W_INS, ctx)
    para.parent.insert(index_of(para.parent, elem), first)
    ctx.insertions += 1
    ctx.changes += 1
    return Para(first, para.parent), Para(elem, para.parent)


def write_split(line: "Line", first: str, second: str, granularity: str, ctx: Context) -> Tuple[Para, Para]:
    """段落拆分：原稿一段（单行）对改稿两段。返回（前段，后段）。"""
    para = line.para
    norm, pos = line.norm, line.pos
    edits = diff_text(norm, first + second, granularity)
    cut_norm, head, tail = split_point(edits, len(norm), len(first))
    cut_raw = pos[cut_norm - 1] + 1 if cut_norm > 0 else 0
    fallback = first_run_rpr(para.elem)
    raw_head, raw_tail = [], []
    for e in head:
        a1, a2, new = to_raw(e, norm, pos)
        raw_head.append((min(a1, cut_raw), min(a2, cut_raw), new))
    for e in tail:
        a1, a2, new = to_raw((e[0] + cut_norm, e[1] + cut_norm, e[2]), norm, pos)
        raw_tail.append((max(a1, cut_raw) - cut_raw, max(a2, cut_raw) - cut_raw, new))
    p1, p2 = cut_paragraph(para, cut_raw, ctx)
    apply_edits(p1, coalesce(p1.text, raw_head), ctx, fallback)
    apply_edits(p2, coalesce(p2.text, raw_tail), ctx, fallback)
    return p1, p2


def merge_gap(p1: Para, p2: Para) -> Optional[List[ET.Element]]:
    """两段能否合并：同一父元素下，p1 在前，中间只隔没有文字、没有分节符和锁定内容的空段落。
    能合并时返回中间的空段落，否则返回 None。"""
    if p1.parent is not p2.parent or has_sectpr(p1.elem):
        return None
    siblings = list(p1.parent)
    try:
        k1 = next(k for k, el in enumerate(siblings) if el is p1.elem)
        k2 = next(k for k, el in enumerate(siblings) if el is p2.elem)
    except StopIteration:
        return None
    if k2 <= k1:
        return None
    gap = siblings[k1 + 1:k2]
    for el in gap:
        if el.tag != W_P or para_text(el, "reject") or has_sectpr(el) or Para(el, p1.parent).lock_reason():
            return None
    return gap


def write_merge(l1: "Line", l2: "Line", target: str, gap: Sequence[ET.Element], granularity: str,
                ctx: Context) -> None:
    """段落合并：原稿两段（单行）对改稿一段。前段及中间空段落的段落符记为删除，段内差异按字写修订。"""
    p1, p2 = l1.para, l2.para
    size = len(l1.norm)
    edits = diff_text(l1.norm + l2.norm, target, granularity)
    e1: List[Edit] = []
    e2: List[Edit] = []
    for a1, a2, new in edits:
        if a2 <= size:
            e1.append((a1, a2, new))
        elif a1 >= size:
            e2.append((a1 - size, a2 - size, new))
        else:
            e1.append((a1, size, new))
            e2.append((0, a2 - size, ""))
    raw1 = [to_raw(e, l1.norm, l1.pos) for e in e1]
    raw2 = [to_raw(e, l2.norm, l2.pos) for e in e2]
    # 合并后前段的行尾空白、后段的行首空白会落到行中间，一并删掉
    end1 = l1.pos[-1] + 1
    if end1 < len(p1.text):
        raw1.append((end1, len(p1.text), ""))
    if l2.pos[0] > 0:
        raw2.append((0, l2.pos[0], ""))
    apply_edits(p1, coalesce(p1.text, raw1), ctx)
    apply_edits(p2, coalesce(p2.text, raw2), ctx)
    for paragraph in [p1.elem] + list(gap):
        mark_paragraph(paragraph, W_DEL, ctx)
    ctx.deletions += 1
    ctx.changes += 1


def index_of(parent: ET.Element, ref: ET.Element) -> int:
    for k, child in enumerate(parent):
        if child is ref:
            return k
    raise UnsupportedError("正文结构异常：找不到插入位置")


def has_sectpr(paragraph: ET.Element) -> bool:
    ppr = paragraph.find(W_PPR)
    return ppr is not None and ppr.find(W_SECTPR) is not None


def plan_row(line: Line, new_line: str, granularity: str):
    """表格行的修改计划。返回 ("ok", [(段落, 改动)]) / ("row", 原因) / ("table", 原因)。

    单元格段落里本身有制表符（如版记“印发机关<制表符>印发日期”）时，该格占改稿行中“制表符个数 + 1”段，
    按各格原有的段数把改稿行分回各格，不会把格内制表符误判为列数变化。
    """
    table = line.table
    texts = table.texts[line.row]
    lead = 0
    while lead < len(texts) and not texts[lead]:
        lead += 1
    trail = len(texts)
    while trail > lead and not texts[trail - 1]:
        trail -= 1
    old = [norm_line(t) for t in texts[lead:trail]]
    parts = new_line.split("\t")
    widths = [len(o.split("\t")) for o in old]
    if sum(widths) != len(parts):
        return "table", REASON_COLS
    plans = []
    offset = 0
    for k, (o, width) in enumerate(zip(old, widths)):
        n = "\t".join(parts[offset:offset + width])
        offset += width
        if o == n:
            continue
        cell = table.cells[line.row][lead + k]
        paragraphs = list(cell.iter(W_P))
        if len(paragraphs) != 1:
            return "table", REASON_CELL
        para = Para(paragraphs[0], cell)
        if "\n" in para.text:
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


def single_line_para(line: Line) -> bool:
    """能参与拆分、合并的原稿行：正文段落，整段只有这一行、没有手动换行，且没有锁定内容。"""
    para = line.para
    return (para is not None and para.line_count == 1 and "\n" not in para.text
            and not para.lock_reason())


def comment_text(item: dict) -> str:
    """事实批注的内容。"""
    missing, added = "、".join(item["missing"]), "、".join(item["added"])
    if missing and added:
        return "疑似改动事实：原“%s”→改“%s”，请核对" % (missing, added)
    if missing:
        return "疑似改动事实：原“%s”在改稿中没有了，请核对" % missing
    return "疑似改动事实：改稿新增“%s”，请核对" % added


def anchor_comment(paragraph: ET.Element, cid: int) -> None:
    """在段落内放批注范围与引用：从第一个修订元素前到最后一个修订元素后，段内没有修订元素时覆盖整段内容；
    引用 run 紧跟范围结束标记，放在修订元素之外。"""
    children = list(paragraph)
    marks = [k for k, child in enumerate(children) if child.tag in (W_INS, W_DEL)]
    if not marks:
        marks = [k for k, child in enumerate(children) if child.tag != W_PPR]
    attrs = {W_ID: str(cid)}
    ref = ET.Element(W_R)
    ET.SubElement(ref, W_CREF, attrs)
    if not marks:
        index = 1 if children and children[0].tag == W_PPR else 0
        for k, el in enumerate((ET.Element(W_CRS, attrs), ET.Element(W_CRE, attrs), ref)):
            paragraph.insert(index + k, el)
        return
    first, last = marks[0], marks[-1]
    paragraph.insert(last + 1, ET.Element(W_CRE, attrs))
    paragraph.insert(last + 2, ref)
    paragraph.insert(first, ET.Element(W_CRS, attrs))


def revise_tree(root: ET.Element, b_lines: List[str], author: str, date: Optional[str],
                granularity: str = "char", fact_check: bool = True, comment_facts: bool = False,
                comment_floor: int = -1, id_floor: int = 0) -> dict:
    """在 document.xml 的元素树上写修订（原地修改），返回统计、未写入清单、事实守卫结果、批注、回放预期
    和本次分配的修订编号（issued）。

    comment_facts 为真时，在疑似改动事实的位置放批注范围标记，批注内容在返回值的 comments 中，
    由调用方写进 comments.xml；批注编号大于 comment_floor（原 comments.xml 中最大的编号）和正文中已用的编号。
    id_floor 为其他部件（页眉页脚、脚注、批注等）中已用的最大编号，新修订编号大于它。
    原稿含原有修订时（--keep-existing），含原有修订的段落、表格行不写新修订（见 Para.existing、Table.existing）。
    """
    body = root.find(W_BODY)
    if body is None:
        raise UnsupportedError("word/document.xml 中没有正文（w:body），结构异常")
    existing_kept = sum(1 for el in root.iter() if el.tag in EXISTING_REVISION_TAGS)
    a_lines = build_model(body)
    split_ok = [single_line_para(line) for line in a_lines]
    merge_ok = [False] * len(a_lines)
    gaps: Dict[int, List[ET.Element]] = {}
    for k in range(len(a_lines) - 1):
        if split_ok[k] and split_ok[k + 1]:
            gap = merge_gap(a_lines[k].para, a_lines[k + 1].para)
            if gap is not None:
                merge_ok[k] = True
                gaps[k] = gap
    ops = align([line.norm for line in a_lines], b_lines, split_ok, merge_ok)
    ctx = Context(root, author, date, id_floor)
    for op in ops:
        op.drop = None
        op.tbl = None
    reasons: Dict[int, str] = {}
    touched: Dict[int, List[ET.Element]] = {}  # 每步写过修订的段落，放批注用
    n = len(ops)
    prev_a: List[Optional[int]] = [None] * n
    next_a: List[Optional[int]] = [None] * n
    last: Optional[int] = None
    for i, op in enumerate(ops):
        prev_a[i] = last
        if op.a is not None:
            last = op.a2 if op.a2 is not None else op.a
    last = None
    for i in range(n - 1, -1, -1):
        next_a[i] = last
        if ops[i].a is not None:
            last = ops[i].a

    def drop_table(table: Table, reason: str) -> None:
        if not table.dropped:
            table.dropped = reason

    # 一、表格：列数、合并单元格、多段单元格、整行增删的检查
    row_plans: Dict[int, list] = {}
    new_rows: Dict[int, Tuple[RowTemplate, List[str]]] = {}  # 整行新增：（模板，各格文字）
    reshaped: Dict[int, Table] = {}  # 有整行增删的表格
    for i, op in enumerate(ops):
        line = a_lines[op.a] if op.a is not None else None
        if op.kind == "delete" and line.table is not None:
            op.tbl = line.table
            reshaped[id(line.table)] = line.table
            reason = row_lock_reason(line.table, line.row)
            if reason:
                reasons[i] = reason
        elif op.kind == "insert":
            prev = a_lines[prev_a[i]] if prev_a[i] is not None else None
            nxt = a_lines[next_a[i]] if next_a[i] is not None else None
            pt = prev.table if prev is not None else None
            nt = nxt.table if nxt is not None else None
            if pt is not None and pt is nt:
                op.tbl = pt
            elif "\t" in b_lines[op.b] and (pt is not None or nt is not None):
                op.tbl = pt if pt is not None else nt
            if op.tbl is not None:
                table = op.tbl
                reshaped[id(table)] = table
                r = prev.row if table is pt else nxt.row
                texts = split_row_text(table.texts[r], b_lines[op.b])
                if texts is None:
                    drop_table(table, REASON_COLS)
                else:
                    new_rows[i] = (RowTemplate(table.rows[r], table.cells[r]), texts)
            elif prev is not None and nxt is not None and prev.para is not None and prev.para is nxt.para:
                reasons[i] = REASON_INSERT_BREAK
            elif prev is not None and prev.para is not None and prev.para.existing and para_mark(prev.para.elem, W_DEL):
                reasons[i] = REASON_EXISTING_MARK
        elif op.kind == "modify" and line.table is not None:
            if line.table.existing[line.row]:
                reasons[i] = REASON_EXISTING_ROW
                continue
            status, value = plan_row(line, b_lines[op.b], granularity)
            if status == "table":
                drop_table(line.table, value)
            elif status == "row":
                reasons[i] = value
            else:
                row_plans[i] = value
    for i, op in enumerate(ops):  # 表格属性、列宽上有原有格式修订：有改动（含整行增删）时整表不写
        table = op.tbl if op.kind == "insert" else (a_lines[op.a].table if op.a is not None else None)
        if op.kind != "equal" and table is not None and table.changed:
            drop_table(table, REASON_EXISTING_TABLE)
    for table in reshaped.values():
        if table.merged:
            drop_table(table, REASON_MERGED)
    # 同一表格的各行（含新增行）在改稿中必须连在一起：中间夹着新增段落时（如两个表格表头相同、对齐串了表），整表不写
    spans: Dict[int, List[int]] = {}
    for i, op in enumerate(ops):
        table = op.tbl if op.kind == "insert" else (a_lines[op.a].table if op.a is not None else None)
        if table is not None:
            spans.setdefault(id(table), []).append(i)
    for key, idxs in spans.items():
        if any(ops[k].kind == "insert" and ops[k].tbl is None for k in range(min(idxs), max(idxs) + 1)):
            table = reshaped.get(key)
            if table is not None:
                drop_table(table, REASON_INTERLEAVE)
    for i, op in enumerate(ops):
        table = op.tbl if op.kind == "insert" else (a_lines[op.a].table if op.a is not None else None)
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
    stats = {"paragraphs_modified": 0, "paragraphs_inserted": 0, "paragraphs_deleted": 0,
             "paragraphs_split": 0, "paragraphs_merged": 0, "rows_inserted": 0, "rows_deleted": 0}
    applied = set()
    cursor: Optional[Tuple[ET.Element, ET.Element]] = None
    row_cursor: Dict[int, ET.Element] = {}  # 各表格中最近处理过的行，整行新增插在它后面
    for i, op in enumerate(ops):
        written = i not in reasons
        if op.kind == "split":
            line = a_lines[op.a]
            p1, p2 = write_split(line, b_lines[op.b], b_lines[op.b2], granularity, ctx)
            touched[i] = [p1.elem, p2.elem]
            cursor = (line.para.parent, line.para.elem)
            stats["paragraphs_split"] += 1
            continue
        if op.kind == "merge":
            l1, l2 = a_lines[op.a], a_lines[op.a2]
            write_merge(l1, l2, b_lines[op.b], gaps[op.a], granularity, ctx)
            touched[i] = [l1.para.elem, l2.para.elem]
            cursor = (l2.para.parent, l2.para.elem)
            stats["paragraphs_merged"] += 1
            continue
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
                if written and op.kind != "equal" and key in para_plan:
                    touched[i] = [line.para.elem]
                cursor = (line.para.parent, line.para.elem)
            else:
                if written and i in row_plans:
                    for para, edits in row_plans[i]:
                        if edits:
                            apply_edits(para, edits, ctx)
                    touched[i] = [para.elem for para, edits in row_plans[i] if edits]
                elif written and op.kind == "delete":
                    touched[i] = delete_row(line.table, line.row, ctx)
                    stats["rows_deleted"] += 1
                row_cursor[id(line.table)] = line.table.rows[line.row]
                cursor = (line.table.parent, line.table.elem)
            if written and op.kind == "modify" and line.norm != b_lines[op.b]:
                stats["paragraphs_modified"] += 1
            elif written and op.kind == "delete" and line.para is not None:
                stats["paragraphs_deleted"] += 1
            continue
        if not written:
            continue
        if op.tbl is not None:  # 整行新增
            table = op.tbl
            template, texts = new_rows[i]
            row, written_paras = build_row(template, texts, ctx)
            ref = row_cursor.get(id(table))
            if ref is not None:
                table.elem.insert(index_of(table.elem, ref) + 1, row)
            else:
                nxt = a_lines[next_a[i]] if next_a[i] is not None else None
                if nxt is not None and nxt.table is table:
                    table.elem.insert(index_of(table.elem, table.rows[nxt.row]), row)
                else:
                    table.elem.append(row)
            row_cursor[id(table)] = row
            cursor = (table.parent, table.elem)
            touched[i] = written_paras
            stats["rows_inserted"] += 1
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
            if nxt.para is not None:  # 插在“接受后连成一段”的第一段之前
                parent, ref = nxt.para.first_parent, nxt.para.first
            else:
                parent, ref = nxt.table.parent, nxt.table.elem
            parent.insert(index_of(parent, ref), paragraph)
        else:
            parent = body
            index = len(body)
            if index and body[index - 1].tag == W_SECTPR:
                index -= 1
            body.insert(index, paragraph)
        cursor = (parent, paragraph)
        touched[i] = [paragraph]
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
        elif op.kind in ("split", "merge"):
            expected_accept.extend(b_lines[y] for y in op.b_indexes())
        elif written:
            expected_accept.append(b_lines[op.b])

    def olds_of(block: Sequence[Op]) -> List[str]:
        return [a_lines[x].norm for o in block for x in o.a_indexes()]

    def news_of(block: Sequence[Op]) -> List[str]:
        return [b_lines[y] for o in block for y in o.b_indexes()]

    # 五、事实守卫：按连续的改动块比较
    fact_changes: List[dict] = []
    fact_blocks: List[Tuple[int, int]] = []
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
            item = fact_item(olds_of(block), news_of(block), label)
            if item:
                fact_changes.append(item)
                fact_blocks.append((i, j))
            i = j

    # 六、事实批注：放在块内第一个自身有事实改动的步骤所写的段落上；该步骤写了几段时（拆分、合并），
    # 先选文字里含这条事实（改前或改后）的段落，判断不了时选段落符不是“插入”的段落
    # （LibreOffice 读 docx 时，段落里有批注会丢掉该段“插入的段落符”修订）。
    comments: List[Tuple[int, str]] = []
    if comment_facts:
        cid = max(ctx.next_id, comment_floor + 1)
        for item, (i, j) in zip(fact_changes, fact_blocks):
            steps = [k for k in range(i, j) if fact_item(olds_of([ops[k]]), news_of([ops[k]]), "")] or [i]
            steps += [k for k in range(i, j) if k not in steps]
            written = [el for k in steps for el in touched.get(k, [])]
            values = [v for v in item["missing"] + item["added"] if v]

            def has_fact(el: ET.Element) -> bool:
                texts = para_text(el, "accept") + "\n" + para_text(el, "reject")
                return any(v in texts for v in values)

            target: Optional[ET.Element] = next(
                (el for el in written if has_fact(el)),
                next((el for el in written if not para_mark(el, W_INS)), written[0] if written else None))
            if target is None:
                for k in steps:
                    if ops[k].a is None:
                        continue
                    line = a_lines[ops[k].a]
                    if line.para is not None:
                        target = line.para.elem
                    else:
                        target = next(iter(line.table.rows[line.row].iter(W_P)), None)
                    if target is not None:
                        break
            if target is None:
                item["comment"] = REASON_NO_ANCHOR
                continue
            anchor_comment(target, cid)
            comments.append((cid, comment_text(item)))
            item["comment"] = "已写批注"
            cid += 1

    stats.update({"insertions": ctx.insertions, "deletions": ctx.deletions, "changes": ctx.changes,
                  "revision_elements": sum(1 for el in root.iter()
                                           if el.tag in (W_INS, W_DEL) and el.get(W_ID) in ctx.issued),
                  "existing_revisions_kept": existing_kept})
    return {
        "stats": stats,
        "not_written": not_written,
        "fact_changes": fact_changes,
        "comments": comments,
        "expected_accept": expected_accept,
        "expected_reject": [line.norm for line in a_lines],
        "issued": frozenset(ctx.issued),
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

# Markdown 改稿的清理规则（见文件开头说明）
MD_QUOTE_RE = re.compile(r"^(?:>[ \t]?)+")
MD_HEADING_RE = re.compile(r"^#{1,6}[ \t]+")
MD_BULLET_RE = re.compile(r"^[-*+][ \t]+")
MD_ORDERED_RE = re.compile(r"^\d{1,3}[.)][ \t]+")
MD_RULE_RE = re.compile(r"^(?:[-*_][ \t]*){3,}$")
MD_TABLE_ROW_RE = re.compile(r"^\|.*\|$")
MD_TABLE_SEP_RE = re.compile(r"^\|?[ \t]*:?-{3,}:?[ \t]*(?:\|[ \t]*:?-{3,}:?[ \t]*)*\|?$")
MD_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
NUMBERED_TEXT_RE = re.compile(r"^\d{1,3}[.．]")


def strip_markdown(line: str, keep_numbered: bool = False) -> str:
    """去掉一行 Markdown 的行首块级标记和行内“**”强调；keep_numbered 为真时不去有序列表标记。"""
    text = line.strip()
    if MD_TABLE_SEP_RE.match(text) or MD_RULE_RE.match(text):
        return ""
    if MD_TABLE_ROW_RE.match(text):
        return "\t".join(MD_BOLD_RE.sub(r"\1", cell.strip()) for cell in text[1:-1].split("|"))
    text = MD_QUOTE_RE.sub("", text)
    rules = (MD_HEADING_RE, MD_BULLET_RE) if keep_numbered else (MD_HEADING_RE, MD_BULLET_RE, MD_ORDERED_RE)
    for regex in rules:
        stripped = regex.sub("", text, count=1)
        if stripped != text:
            text = stripped
            break
    return MD_BOLD_RE.sub(r"\1", text)


def check_revised_path(path: Path) -> None:
    if not path.exists():
        raise InputError("文件不存在：%s" % path)
    if not path.is_file():
        raise InputError("不是文件：%s" % path)
    if path.suffix.lower() not in (".txt", ".md"):
        raise InputError("改后正文只支持 .txt、.md：%s" % path.name)


def read_revised(path: Path, keep_numbered: bool = False) -> Tuple[List[str], Optional[int]]:
    """改后正文：.txt 或 .md，截掉【起草说明】及其后内容，去掉空行和首尾空白。

    .md 先按 strip_markdown 去掉标记。返回（各行，.md 中被去掉标记的行数；.txt 为 None）。
    """
    check_revised_path(path)
    try:
        text = fd.read_document(path)[0]
    except fd.InputError as exc:
        raise InputError(str(exc))
    raw = fd.body_lines(text)
    cleaned: Optional[int] = None
    if path.suffix.lower() == ".md":
        stripped = [strip_markdown(line, keep_numbered) for line in raw]
        cleaned = sum(1 for old, new in zip(raw, stripped) if old.strip() and old.strip() != new)
        raw = stripped
    lines = [norm_line(INVALID_XML_RE.sub("", line)) for line in raw]
    lines = [line for line in lines if line]
    if not lines:
        raise InputError("改后正文为空（【起草说明】之前没有文字）：%s" % path.name)
    return lines, cleaned


def not_word_hint(path: Path) -> str:
    """原稿是 .txt、.md 时的提示：给出先排版再运行的具体命令。"""
    docx = path.with_suffix(".docx")
    return ("原稿不是 Word 文件：%s。本脚本只在 Word 原稿上写修订，不做排版。请先排成 docx 再运行：\n"
            "  python skills/gongwen-format/scripts/build_docx.py \"%s\" -o \"%s\"\n"
            "  （已安装为 skill 时换成 gongwen-format 技能目录下的 scripts/build_docx.py；"
            "没有 python-docx 时用信创工具箱：python xinchuang/lite_docx.py \"%s\" -o \"%s\"，"
            "或在本机工具箱点“⑦ 国标排版”下载 .docx）\n"
            "  然后：python scripts/revise_docx.py \"%s\" <改后正文.txt|.md>"
            % (path.name, path, docx, path, docx, docx))


def read_original(path: Path) -> Tuple[List[zipfile.ZipInfo], Dict[str, bytes]]:
    """读取原稿压缩包的全部部件（原样字节）。"""
    if not path.exists():
        raise InputError("文件不存在：%s" % path)
    if not path.is_file():
        raise InputError("不是文件：%s" % path)
    if path.suffix.lower() in (".txt", ".md"):
        raise InputError(not_word_hint(path))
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


# ---------------------------------------------------------------------------
# 批注部件（comments.xml、关系、内容类型）
# ---------------------------------------------------------------------------

def _parse_part(parts: Dict[str, bytes], name: str) -> ET.Element:
    try:
        return parse_xml(parts[name])
    except ET.ParseError as exc:
        raise UnsupportedError("%s 结构异常（%s），无法写入批注" % (name, exc))


def find_comments_part(parts: Dict[str, bytes]) -> Optional[str]:
    """按 document.xml.rels 中的批注关系找批注部件名；没有关系时返回 None。"""
    if DOC_RELS_PART not in parts:
        return None
    for rel in _parse_part(parts, DOC_RELS_PART):
        if (rel.tag.endswith("Relationship") and rel.get("Type") == COMMENTS_REL_TYPE
                and rel.get("TargetMode") != "External"):
            target = rel.get("Target") or ""
            if target.startswith("/"):
                return target.lstrip("/")
            return posixpath.normpath(posixpath.join("word", target))
    return None


def comments_floor(parts: Dict[str, bytes]) -> int:
    """原 comments.xml 中最大的批注编号；没有批注部件时为 -1。"""
    name = find_comments_part(parts)
    if name is None or name not in parts:
        return -1
    top = -1
    for el in _parse_part(parts, name).iter(W_COMMENT):
        value = el.get(W_ID) or ""
        if value.lstrip("-").isdigit():
            top = max(top, int(value))
    return top


def comment_element(cid: int, text: str, author: str, date: Optional[str]) -> ET.Element:
    attrs = {W_ID: str(cid), W_AUTHOR: author, W_INITIALS: author[:1]}
    if date:
        attrs[W_DATE] = date
    comment = ET.Element(W_COMMENT, attrs)
    paragraph = ET.SubElement(comment, W_P)
    ET.SubElement(ET.SubElement(paragraph, W_R), W_ANNOTATION_REF)
    paragraph.append(make_run(None, text))
    return comment


def append_child_xml(text: str, root_local: str, snippet: str, label: str) -> str:
    """在 XML 根元素的结束标签前插入一段子元素文字，其余内容逐字不动；根元素自闭合时展开。"""
    match = re.search(r"</((?:[\w.-]+:)?%s)\s*>\s*$" % root_local, text)
    if match:
        return text[:match.start()] + snippet + text[match.start():]
    match = re.search(r"<((?:[\w.-]+:)?%s)(\b[^<>]*?)\s*/>\s*$" % root_local, text)
    if match:
        return (text[:match.start()] + "<%s%s>%s</%s>" % (match.group(1), match.group(2), snippet, match.group(1))
                + text[match.end():])
    raise UnsupportedError("%s 结构异常，无法写入批注" % label)


def _xml_attr(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")


def comment_parts(parts: Dict[str, bytes], comments: Sequence[Tuple[int, str]], author: str,
                  date: Optional[str]) -> Dict[str, bytes]:
    """生成要写入或替换的批注相关部件：comments.xml、document.xml.rels、[Content_Types].xml。"""
    out: Dict[str, bytes] = {}
    elements = [comment_element(cid, text, author, date) for cid, text in comments]
    name = find_comments_part(parts)
    if name is None:
        name, k = DEFAULT_COMMENTS_PART, 2
        while name in parts:
            name = "word/comments%d.xml" % k
            k += 1
        target = posixpath.relpath(name, "word")
        if DOC_RELS_PART in parts:
            used = {rel.get("Id") for rel in _parse_part(parts, DOC_RELS_PART)}
            k = 1
            while "rId%d" % k in used:
                k += 1
            snippet = '<Relationship Id="rId%d" Type="%s" Target="%s"/>' % (k, COMMENTS_REL_TYPE, _xml_attr(target))
            out[DOC_RELS_PART] = append_child_xml(decode_xml(parts[DOC_RELS_PART]), "Relationships", snippet,
                                                  DOC_RELS_PART).encode("utf-8")
        else:
            out[DOC_RELS_PART] = (DEFAULT_DECL + "\r\n"
                                  '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                  '<Relationship Id="rId1" Type="%s" Target="%s"/></Relationships>'
                                  % (COMMENTS_REL_TYPE, _xml_attr(target))).encode("utf-8")
    if name in parts:
        text = decode_xml(parts[name])
        decls = collect_namespaces(text)
        root = _parse_part(parts, name)
        root.extend(elements)
        out[name] = serialize(root, text, decls)
    else:
        root = ET.Element(W_COMMENTS)
        root.extend(elements)
        out[name] = serialize(root, "", [("xmlns:w", '"%s"' % fd.W_NS[1:-1])])
    if CONTENT_TYPES_PART not in parts:
        raise UnsupportedError("压缩包中没有 [Content_Types].xml，无法写入批注")
    types = _parse_part(parts, CONTENT_TYPES_PART)
    overrides = {(el.get("PartName") or "").lower() for el in types if el.tag.endswith("Override")}
    defaults = {(el.get("Extension") or "").lower() for el in types if el.tag.endswith("Default")}
    snippet = ""
    if "rels" not in defaults and "/" + DOC_RELS_PART.lower() not in overrides:
        snippet += ('<Default Extension="rels" '
                    'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>')
    if "/" + name.lower() not in overrides:
        snippet += '<Override PartName="/%s" ContentType="%s"/>' % (_xml_attr(name), COMMENTS_CONTENT_TYPE)
    if snippet:
        out[CONTENT_TYPES_PART] = append_child_xml(decode_xml(parts[CONTENT_TYPES_PART]), "Types", snippet,
                                                   CONTENT_TYPES_PART).encode("utf-8")
    return out


def check_comments(document: bytes, replaced: Dict[str, bytes], comments: Sequence[Tuple[int, str]]) -> None:
    """批注自检：新批注在 comments.xml 中都有，正文中都有范围开始、结束和引用标记。"""
    name = next((n for n in replaced if n not in (DOCUMENT_PART, DOC_RELS_PART, CONTENT_TYPES_PART)), None)
    if name is None:
        raise SelfCheckError("批注部件缺失")
    try:
        for data in replaced.values():  # 改动过的部件都应是良构 XML
            parse_xml(data)
        doc = parse_xml(document)
        stored = parse_xml(replaced[name])
    except ET.ParseError as exc:
        raise SelfCheckError("批注部件不是良构 XML（%s）" % exc)
    have = {el.get(W_ID) for el in stored.iter(W_COMMENT)}
    for tag in (W_CRS, W_CRE, W_CREF):
        marks = {el.get(W_ID) for el in doc.iter(tag)}
        for cid, _ in comments:
            if str(cid) not in marks or str(cid) not in have:
                raise SelfCheckError("批注 %d 的标记或内容缺失" % cid)


def write_package(out: Path, infos: Sequence[zipfile.ZipInfo], parts: Dict[str, bytes],
                  replaced: Dict[str, bytes]) -> None:
    """写出压缩包：[Content_Types].xml 放第一个；replaced 中的部件（正文、批注等）用新内容并压缩，
    原包没有的部件追加在最后，其余部件逐字节照抄。"""
    order = sorted(range(len(infos)), key=lambda k: (infos[k].filename != CONTENT_TYPES_PART, k))
    names = {info.filename for info in infos}
    stamp = next((info.date_time for info in infos if info.filename == DOCUMENT_PART), (1980, 1, 1, 0, 0, 0))
    tmp = out.with_name(out.name + ".tmp")
    try:
        with zipfile.ZipFile(str(tmp), "w") as archive:
            for k in order:
                info = infos[k]
                item = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                item.external_attr = info.external_attr
                item.create_system = info.create_system
                if info.filename in replaced:
                    item.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(item, replaced[info.filename])
                else:
                    item.compress_type = info.compress_type
                    archive.writestr(item, parts[info.filename])
            for name in sorted(n for n in replaced if n not in names):
                item = zipfile.ZipInfo(name, date_time=stamp)
                item.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(item, replaced[name])
        with zipfile.ZipFile(str(tmp)) as check:  # 写完重读一遍，确认压缩包完好
            if check.testzip() is not None or any(check.read(n) != data for n, data in replaced.items()):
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


def existing_revisions(root: ET.Element, mine: frozenset) -> List[bytes]:
    """原有修订元素（不是本次写入的，含格式修订，见 EXISTING_REVISION_TAGS）逐个序列化，排好序，
    用于比较是否原样保留。"""
    return sorted(ET.tostring(el) for el in root.iter()
                  if el.tag in EXISTING_REVISION_TAGS and el.get(W_ID) not in mine)


def self_check(document: bytes, expected_accept: Sequence[str], expected_reject: Sequence[str],
               original: Optional[ET.Element] = None, mine: frozenset = frozenset()) -> None:
    """回放自检：全部接受应等于改稿；全部拒绝应等于原稿全部拒绝后的正文（未写入的段落两侧都按原稿计）。

    传入原稿正文 original 时再做两项：只拒绝本次写入的修订（mine 为本次分配的编号）后与原稿逐字一致
    （含段落、表格行、单元格划分和原有修订的位置、编号、修订人），原有修订元素逐个与原稿相同。
    """
    try:
        root = parse_xml(document)
    except ET.ParseError as exc:
        raise SelfCheckError("生成的正文不是良构 XML（%s）" % exc)
    for view, expected, label in (("accept", expected_accept, "全部接受"), ("reject", expected_reject, "全部拒绝")):
        actual = replay_lines(root, view)
        if list(actual) != list(expected):
            raise SelfCheckError("回放自检失败（%s）：%s" % (label, first_difference(expected, actual)))
    if original is None:
        return
    want, got = revision_signature(original, frozenset()), revision_signature(root, mine)
    if want != got:
        k = next((k for k, (x, y) in enumerate(zip(want, got)) if x != y), min(len(want), len(got)))
        context = "".join(t[0] if len(t[0]) == 1 else "|" for t in want[max(0, k - 10):k])
        raise SelfCheckError("回放自检失败（只拒绝本次修订）：与原稿在“%s”之后不一致" % short(context))
    if existing_revisions(original, frozenset()) != existing_revisions(root, mine):
        raise SelfCheckError("回放自检失败：原有修订没有原样保留")


ID_ATTR_RE = re.compile(rb"""\b[\w.-]+:id\s*=\s*["'](-?\d+)["']""")


def parts_id_floor(parts: Dict[str, bytes]) -> int:
    """正文以外的 word/ 下各 XML 部件（页眉页脚、脚注、批注等）中已用的最大数字编号，没有时为 0。"""
    top = 0
    for name, data in parts.items():
        if name == DOCUMENT_PART or not name.startswith("word/") or not name.endswith(".xml"):
            continue
        for match in ID_ATTR_RE.finditer(data):
            top = max(top, int(match.group(1)))
    return top


def revise(original: Path, revised: Path, output: Optional[Path] = None, author: str = DEFAULT_AUTHOR,
           date: Optional[str] = None, granularity: str = "char", fact_check: bool = True,
           comment_facts: bool = False, keep_existing: bool = False) -> dict:
    """生成修订稿并返回报告。date 为 None 时取当前 UTC 时间，为 "none" 时不写时间。
    keep_existing 为真时允许原稿含修订（见文件开头“与已有修订共存”）。"""
    if granularity not in GRANULARITIES:
        raise InputError("--granularity 只能是 char、sentence、para")
    if comment_facts and not fact_check:
        raise InputError("--comment-facts 要用事实守卫的结果，不能与 --no-fact-check 同用")
    author = INVALID_XML_RE.sub("", author or "").strip()
    if not author:
        raise InputError("修订人不能为空")
    stamp = resolve_date(date)
    infos, parts = read_original(original)
    check_revised_path(revised)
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
    if not keep_existing and any(el.tag in EXISTING_REVISION_TAGS for el in root.iter()):
        raise UnsupportedError("原稿已含修订痕迹（w:ins、w:del 或格式修订 w:rPrChange 等），请先在 Word 中接受或拒绝全部修订后再运行，"
                               "或加 --keep-existing 保留原有修订、只在没有修订的段落写新修订")
    original_root = parse_xml(data)
    expected_reject = replay_lines(original_root, "reject")
    keep_numbered = any(NUMBERED_TEXT_RE.match(line) for line in replay_lines(root, "accept"))
    b_lines, md_cleaned = read_revised(revised, keep_numbered)
    floor = comments_floor(parts) if comment_facts else -1
    result = revise_tree(root, b_lines, author, stamp, granularity, fact_check, comment_facts, floor,
                         parts_id_floor(parts))
    document = serialize(root, text, decls)
    self_check(document, result["expected_accept"], expected_reject, original_root, result["issued"])
    replaced = {DOCUMENT_PART: document}
    if result["comments"]:
        replaced.update(comment_parts(parts, result["comments"], author, stamp))
        check_comments(document, replaced, result["comments"])
    write_package(out, infos, parts, replaced)
    stats = result["stats"]
    return {
        "original_file": original.name,
        "revised_file": revised.name,
        "output_file": str(out),
        "author": author,
        "date": stamp,
        "granularity": granularity,
        "summary": {
            "changes": stats["changes"],
            "revision_elements": stats["revision_elements"],
            "revisions": stats["insertions"] + stats["deletions"],
            "insertions": stats["insertions"],
            "deletions": stats["deletions"],
            "paragraphs_modified": stats["paragraphs_modified"],
            "paragraphs_inserted": stats["paragraphs_inserted"],
            "paragraphs_deleted": stats["paragraphs_deleted"],
            "paragraphs_split": stats["paragraphs_split"],
            "paragraphs_merged": stats["paragraphs_merged"],
            "rows_inserted": stats["rows_inserted"],
            "rows_deleted": stats["rows_deleted"],
            "existing_revisions_kept": stats["existing_revisions_kept"],
            "not_written": len(result["not_written"]),
            "suspected_fact_changes": len(result["fact_changes"]),
            "fact_comments": len(result["comments"]),
        },
        "not_written": result["not_written"],
        "fact_check": fact_check,
        "comment_facts": comment_facts,
        "keep_existing": keep_existing,
        "fact_changes": result["fact_changes"],
        "markdown_lines_cleaned": md_cleaned,
        "notes": [NOTE_UNCOUNTED],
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
        "- 改动 %d 处（changes：同一处先删后增、整段新增或删除、一次拆分或合并的段落符、整行新增或删除各算一处）"
        % s["changes"],
        "- 修订元素 %d 个（revision_elements：本次写入的 w:ins、w:del 的个数，Word、WPS 审阅窗格按此逐条列出；"
        "一处删除跨批注锚点或跨不同格式时会拆成多个元素）" % s["revision_elements"],
        "- 插入 %d 处，删除 %d 处（revisions = %d，同一处先删后增算两处）" % (
            s["insertions"], s["deletions"], s["revisions"]),
        "- 段落：修改 %d 段，整段新增 %d 段，整段删除 %d 段，拆分 %d 处，合并 %d 处" % (
            s["paragraphs_modified"], s["paragraphs_inserted"], s["paragraphs_deleted"],
            s["paragraphs_split"], s["paragraphs_merged"]),
        "- 表格行：整行新增 %d 行，整行删除 %d 行" % (s.get("rows_inserted", 0), s.get("rows_deleted", 0)),
        "",
    ]
    if report.get("keep_existing"):
        lines[-1:-1] = ["- 原有修订 %d 个，已原样保留（--keep-existing；含原有修订的段落、表格行未叠加新修订）"
                        % s.get("existing_revisions_kept", 0)]
    if report.get("markdown_lines_cleaned"):
        lines[-1:-1] = ["- 改稿为 Markdown：%d 行去掉了 #、-、>、** 等标记" % report["markdown_lines_cleaned"]]
    lines += [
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
            lines.append("%d. %s：%s（原文“%s”，改后“%s”）%s" % (
                k, item["location"], "；".join(parts), item["original_excerpt"], item["revised_excerpt"],
                "［%s］" % item["comment"] if item.get("comment") else ""))
        if report.get("comment_facts"):
            lines.append("")
            lines.append("已在修订稿对应位置写入 %d 条批注（批注人：%s）。" % (s["fact_comments"], report["author"]))
    else:
        lines.append("未发现。")
    lines += ["", "## 提示", ""] + ["- " + note for note in report.get("notes", [])]
    lines += ["", "## 回放自检", "",
              "通过：全部接受等于改后正文，只拒绝本次修订等于原稿（原有修订原样保留），全部拒绝等于原稿全部拒绝后的正文。"]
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
        epilog="退出码：0 成功；1 使用 --strict 且存在疑似改动事实；2 输入错误；"
               "3 文档不支持（含原稿已有修订而未加 --keep-existing）；4 回放自检失败。",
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
    parser.add_argument("--comment-facts", action="store_true",
                        help="对每条疑似改动事实，在修订处写一条 Word 批注（批注人同 --author）")
    parser.add_argument("--keep-existing", action="store_true",
                        help="原稿已含修订时保留原有修订：以接受原有修订后的正文为基准，"
                             "含原有修订的段落不叠加新修订（列入未写入），其余段落照常写")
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
                        args.granularity, not args.no_fact_check, args.comment_facts, args.keep_existing)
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