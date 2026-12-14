#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一线安全生产文书体检（gongwen-worksite）。

适用于生产安全事故信息快报、续报，事故隐患排查治理台账、整改销号报告，安全培训记录表、
班前会（班前安全讲话）记录表，班组、车间级安全检查情况通报。
共 6 条规则（WKS-001 至 WKS-006），只做提示，不替单位认定事故等级、原因和责任：
1. 快报缺《生产安全事故报告和调查处理条例》第十二条的必报要素（续报只写变化，不查）（单位、时间、地点、伤亡、直接经济损失、已采取的措施）；
2. 快报、续报写了具体的伤亡人数、直接经济损失、事故等级，或写了原因定性、责任认定，提示核对来源；
3. 续报没有写明与前次报告相比的变化，或正文提到前次报告、标题却没标“续报”“补报”；
4. 隐患台账、整改销号报告缺整改责任人、整改时限、验收三项之一；
5. 培训记录、班前会记录里出现“已签到”“全员合格”等已完成的留痕表述（本包只出空白表，不代写）；
6. 正文出现身份证号、手机号，或受伤、遇难人员的实名（P0；承办联系方式一行的手机号报 P1）。

原则：规则只增不减，除个人信息外一律 P1，宁可提示不沉默；每条都要人工判断，脚本没报不等于没有问题。

用法：
    python scripts/worksite_check.py <文件> [--kind 类型] [--json] [--strict]
    python scripts/worksite_check.py --list-rules [--json]
不填 --kind 时从标题推断。读到单独一行的【起草说明】为止。
退出码：0 正常；1 使用 --strict 且存在 P0；2 输入错误（含共享模块缺失或损坏）。
只用标准库；读取 .docx 时需要 python-docx。实名识别用同目录的共享模块 gw_names.py、gw_names.json
（唯一事实源在仓库 shared/scripts/，副本由 tools/sync_shared.py 同步，勿手改）。不联网，不写任何文件。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.1"
_HERE = Path(__file__).resolve().parent
KINDS = ("快报", "续报", "隐患台账", "销号报告", "培训记录", "班前会记录", "检查通报", "其他")
LEVELS = ("P0", "P1", "P2")
ALL = "全部"
REPORTS = ("快报", "续报")

BASIS_493_12 = "《生产安全事故报告和调查处理条例》第十二条（报告应当包括的六项内容）"
BASIS_FACT = ("《生产安全事故报告和调查处理条例》第十二条第（四）项（已经造成或者可能造成的伤亡人数和初步估计的直接经济损失）；"
              "references/redlines.md 第一条、第二条（伤亡、损失、等级只来自用户，原因和责任由调查组认定）")
BASIS_493_13 = "《生产安全事故报告和调查处理条例》第十三条（出现新情况的及时补报，30日内伤亡人数变化的及时补报）"
BASIS_41 = ("《中华人民共和国安全生产法》第四十一条第二款（隐患排查治理情况如实记录）；"
            "原国家安全生产监督管理总局令第16号第十五条（治理的机构和人员、时限和要求）")
BASIS_TRACE = ("《中华人民共和国安全生产法》第二十八条第四款（如实记录培训的时间、内容、参加人员以及考核结果）；"
               "references/redlines.md 第四条（不代写留痕材料）")
BASIS_PRIVACY = "references/redlines.md 第五条（受伤、遇难人员和家属的个人信息默认脱敏）"

# 规则表：(编号, 级别, 类别, 适用类型, 说明, 依据)
RULES: Tuple[Tuple[str, str, str, Tuple[str, ...], str, str], ...] = (
    ("WKS-001", "P1", "必报要素", ("快报",),
     "快报缺事故发生单位、时间、地点、伤亡、直接经济损失、已采取的措施中的一项或几项（含【待补】即算写了）", BASIS_493_12),
    ("WKS-002", "P1", "数字与定性", REPORTS,
     "写了具体的伤亡人数、直接经济损失或事故等级，或写了原因定性、责任认定，提示核对来源", BASIS_FACT),
    ("WKS-003", "P1", "续报", (ALL,),
     "续报没有写明与前次报告相比的变化；或正文提到首报、快报已报，标题却没标“续报”“补报”", BASIS_493_13),
    ("WKS-004", "P1", "隐患治理", ("隐患台账", "销号报告"),
     "隐患台账、整改销号报告缺整改责任人、整改时限、验收三项中的一项或几项", BASIS_41),
    ("WKS-005", "P1", "留痕", ("培训记录", "班前会记录"),
     "培训记录、班前会记录出现“已签到”“全员合格”“应到×人实到×人”等已完成留痕表述", BASIS_TRACE),
    ("WKS-006", "P0", "个人信息", (ALL,),
     "正文出现身份证号、手机号或受伤、遇难人员实名（联系方式一行的手机号、低置信的姓名降为 P1）", BASIS_PRIVACY),
)
RULE_INDEX = {rule[0]: rule for rule in RULES}

DRAFT_NOTE_RE = re.compile(r"^\s*【起草说明】\s*$")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？；!?;])")
PLACEHOLDER_RE = re.compile(r"【待补[：:][^】]*】")
MAX_PER_RULE = 3

# WKS-001：每项要素 (名称, 命中正则)；【待补：…】里带要素名的也算写了
ELEMENTS: Tuple[Tuple[str, "re.Pattern[str]"], ...] = (
    ("事故发生单位", re.compile(r"单位|公司|项目部|分厂|车间|厂|矿|站|队")),
    ("发生时间", re.compile(r"\d{1,2}\s*(?:时|点|:|：)\d{0,2}|时许|【待补[：:][^】]*时间[^】]*】")),
    ("发生地点", re.compile(r"地点|位于|现场|【待补[：:][^】]*地点[^】]*】")),
    ("伤亡情况", re.compile(r"伤亡|死亡|受伤|重伤|轻伤|下落不明|失踪|被困|伤者|伤员|[挤砸摔烧烫划压绞电坠撞]伤")),
    ("直接经济损失", re.compile(r"经济损失")),
    ("已采取的措施", re.compile(r"已(?:经)?采取|措施|救援|抢救|送医|撤离|警戒|停产|停止作业|处置")),
)
# WKS-002
NUM = r"(?:\d+|[一二两三四五六七八九十]{1,3})"
CASUALTY_NUM_RE = re.compile(
    rf"(?:死亡|遇难|受伤|重伤|轻伤|下落不明|失踪|被困)[^，。；\n【]{{0,6}}?{NUM}\s*(?:人|名)|"
    rf"{NUM}\s*(?:人|名)[^，。；\n【]{{0,4}}?(?:死亡|遇难|受伤|重伤|轻伤|下落不明|失踪|被困)"
)
LOSS_NUM_RE = re.compile(r"经济损失[^，。；\n【]{0,12}?\d+(?:\.\d+)?\s*(?:万元|亿元|元)|\d+(?:\.\d+)?\s*(?:万元|亿元)[^，。；\n]{0,6}?经济损失")
GRADE_RE = re.compile(r"(?:属于|定为|认定为|构成|系|为|是)(?:一起)?(?:一般|较大|重大|特别重大)(?:生产安全)?事故|(?:一般|较大|重大|特别重大)等级")
CAUSE_RE = re.compile(
    r"(?:事故|直接|主要|根本)原因(?:是|系|为|在于)|系[^。；\n]{0,12}?(?:违章|违规|操作不当|失误)(?:所致|导致|造成|引起)|"
    r"(?:负|承担)(?:主要|次要|全部|直接|领导|管理)?责任|责任(?:人|单位)(?:是|为|系)|(?:违章|违规)(?:作业|指挥|操作)(?:导致|造成|引发|所致)"
)
# WKS-003
FOLLOW_TITLE_RE = re.compile(r"续报|补报|第[二三四五六七八九十\d]+次报告")
PREV_REF_RE = re.compile(r"首报|首次报告|快报已|已于[^。；\n]{0,20}?(?:报告|上报|报送)|前次(?:报告|上报)|上次(?:报告|上报)")
CHANGE_RE = re.compile(
    r"变化|变为|更新为|调整为|增加|增至|减少|新增|核减|补充|较(?:前次|首报|快报|上次)|与(?:前次|首报|快报|上次)[^。；\n]{0,8}?(?:相比|一致|相同)|"
    r"无变化|没有变化|情况不变"
)
# WKS-004
DUTY_RE = re.compile(r"(?:整改)?责任人|负责人|治理(?:责任)?人员|负责治理的(?:机构和)?人员")
DEADLINE_RE = re.compile(r"时限|期限|完成时间|整改日期|计划完成|限期|【待补[：:][^】]*(?:时限|期限|日期)[^】]*】")
ACCEPT_RE = re.compile(r"验收|复查|复核")
# WKS-005
TRACE_RE = re.compile(
    r"已(?:经)?(?:全部|全员)?(?:签到|签字|签名|培训|参训|考核|学习)|(?:全员|全部|均|都)(?:已)?(?:签到|签字|签名|到岗|参加|参训|合格|通过|掌握)|"
    r"考核(?:全部|均)?(?:合格|通过)|合格率\s*(?:为|达)?\s*\d+|应到\s*\d+\s*人[^。；\n]{0,4}?实到\s*\d+\s*人|"
    r"实到\s*\d+\s*人|参(?:加|训)(?:人员)?\s*\d+\s*人|效果(?:良好|显著|明显)|无一缺席|已完成(?:本次)?(?:培训|班前会|讲话|交底)"
)
# WKS-006
MOBILE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
IDCARD_RE = re.compile(r"(?<![0-9A-Za-z])[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?![0-9A-Za-z])")
CONTACT_LINE_RE = re.compile(r"联系人|联系电话|联系方式|值班电话|报告人|填报人|电话[:：]")
NAME_ANCHORS = {
    "prefix": [
        {"re": r"(?:受伤|遇难|死亡|失踪|被困|伤亡)(?:人员|职工|工人|员工|者)[：:，,\s]{0,2}", "strength": 3, "label": "受伤人员"},
        {"re": r"(?:伤者|伤员|死者|被困者)[：:，,\s]{0,2}", "strength": 3, "label": "伤者"},
        {"re": r"(?:伤者|伤员|受伤人员|遇难人员|死者)?姓名(?:(?:为|是)[：:]?|[：:])\s*", "strength": 3, "label": "姓名字段"},
        # 快报最常见的“工种或身份 + 姓名”写法（v1.5.0 评审 P1）
        {"re": r"(?:作业人员|施工人员|一线工人|工人|职工|员工|班长|组长|司机|学徒|劳务人员|"
               r"(?:装配|操作|维修|焊|电|钳|车|铣|木|瓦|钢筋|架子|起重|叉车|堆垛|普|杂|小)工)[：:\s]{0,1}",
         "strength": 2, "label": "工种或身份"},
    ],
    "postfix": [
        {"re": r"(?=[（(]\s*(?:男|女|工号|身份证))|(?=[，,]\s*(?:男|女)(?:性)?\s*(?:[，,、。（(]|\d))",
         "strength": 3, "label": "姓名（性别）"},
        {"re": r"(?=(?:在[^，。；\n]{0,8})?(?:被[^，。；\n]{0,6})?(?:受伤|[挤砸摔烧烫划压绞电撞]伤|死亡|遇难|坠落|触电|身亡))",
         "strength": 2, "label": "姓名+受伤"},
    ],
}


class InputError(Exception):
    """输入文件错误（退出码 2）。"""


# ---------------------------------------------------------------------------
# 共享模块（实名识别）：缺文件或数据损坏时报错，不做静默降级
# ---------------------------------------------------------------------------

def _load_shared(stem: str):
    """按文件路径加载同目录的共享模块；模块名带 skill 目录名，同进程加载多个引擎时不串用缓存。"""
    path = _HERE / f"{stem}.py"
    if not path.is_file():
        raise InputError(f"缺少 scripts/{stem}.py（共享模块），请重新安装本包或运行 tools/sync_shared.py")
    name = f"_gw_{_HERE.parent.name}_{stem}"
    mod = sys.modules.get(name)
    if mod is None:
        try:
            spec = importlib.util.spec_from_file_location(name, str(path))
            if spec is None or spec.loader is None:
                raise InputError(f"无法加载共享模块 scripts/{stem}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[name] = mod
            spec.loader.exec_module(mod)
        except InputError:
            sys.modules.pop(name, None)
            raise
        except Exception as exc:  # 语法错误、导入错误等：安装不完整
            sys.modules.pop(name, None)
            raise InputError(f"共享模块 scripts/{stem}.py 无法加载：{exc}") from exc
    return mod


_NAMES: Optional[Tuple[Any, Any, Any]] = None


def names_kit() -> Tuple[Any, Any, Any]:
    """返回 (gw_names 模块, 姓名数据, 锚点)。数据缺失或损坏抛 InputError。"""
    global _NAMES
    if _NAMES is None:
        mod = _load_shared("gw_names")
        try:
            lexicon = mod.load_lexicon()
            anchors = mod.compile_anchors(NAME_ANCHORS, lexicon)
        except Exception as exc:  # LexiconError
            raise InputError(str(exc)) from exc
        _NAMES = (mod, lexicon, anchors)
    return _NAMES


# ---------------------------------------------------------------------------
# 读取
# ---------------------------------------------------------------------------

def read_lines(path: Path) -> Tuple[List[Tuple[int, str]], List[str]]:
    """读取文件，返回 [(行号, 文本)] 和提示信息。"""
    notes: List[str] = []
    if not path.is_file():
        raise InputError(f"未找到文件：{path}")
    suffix = path.suffix.lower()
    if suffix in (".txt", ".md", ".markdown", ".text"):
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = raw.decode("gb18030")
                notes.append("文件不是 UTF-8 编码，已按 GB18030 读取。")
            except UnicodeDecodeError as exc:
                raise InputError("无法识别文件编码，请另存为 UTF-8 后重试。") from exc
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        return [(i, line) for i, line in enumerate(text.split("\n"), start=1)], notes
    if suffix == ".docx":
        try:
            import docx  # type: ignore
        except ImportError as exc:
            raise InputError("读取 .docx 需要 python-docx，请先运行：pip install python-docx") from exc
        try:
            document = docx.Document(str(path))
        except Exception as exc:  # 损坏或加密的 docx
            raise InputError(f"无法打开 docx 文件：{exc}") from exc
        rows: List[str] = [p.text for p in document.paragraphs]
        for table in document.tables:  # 台账、记录表多在表格里
            for row in table.rows:
                rows.append("| " + " | ".join(cell.text.strip() for cell in row.cells) + " |")
        return [(i, t) for i, t in enumerate(rows, start=1)], notes
    raise InputError(f"不支持的文件类型：{path.suffix or '无扩展名'}。只支持 .txt、.md、.docx。")


def body_lines(lines: Sequence[Tuple[int, str]]) -> Tuple[List[Tuple[int, str]], Optional[int]]:
    """取【起草说明】之前的非空行，返回 (行列表, 起草说明所在行号)。"""
    kept: List[Tuple[int, str]] = []
    for number, text in lines:
        if DRAFT_NOTE_RE.match(text):
            return kept, number
        stripped = text.strip()
        if stripped:
            kept.append((number, stripped))
    return kept, None


def nonspace_len(text: str) -> int:
    return len(re.sub(r"\s", "", text))


# ---------------------------------------------------------------------------
# 判断类型
# ---------------------------------------------------------------------------

def detect_kind(title: str, explicit: Optional[str]) -> Tuple[str, str]:
    if explicit:
        return explicit, "参数"
    if re.search(r"事故", title) and FOLLOW_TITLE_RE.search(title):
        return "续报", "标题推断"
    if re.search(r"事故[^。\n]{0,10}(?:快报|报告|信息)|快报|首报", title):
        return "快报", "标题推断"
    if re.search(r"销号|整改(?:完成|情况)?报告|验收报告", title):
        return "销号报告", "标题推断"
    if re.search(r"隐患", title):
        return "隐患台账", "标题推断"
    if re.search(r"班前", title):
        return "班前会记录", "标题推断"
    if re.search(r"培训|教育", title):
        return "培训记录", "标题推断"
    if re.search(r"检查[^。\n]{0,8}通报|通报", title):
        return "检查通报", "标题推断"
    return "其他", "默认"


# ---------------------------------------------------------------------------
# 检查
# ---------------------------------------------------------------------------

class Checker:
    def __init__(self, body: List[Tuple[int, str]], kind: str) -> None:
        self.body = body
        self.kind = kind
        self.issues: List[Dict[str, Any]] = []
        self.title = body[0][1] if body else ""
        self.full_text = "\n".join(text for _n, text in body)
        self.sentences: List[Tuple[int, str]] = []
        for number, text in body:
            for sentence in SENTENCE_SPLIT_RE.split(text):
                if sentence.strip():
                    self.sentences.append((number, sentence.strip()))

    def applies(self, rule_id: str) -> bool:
        kinds = RULE_INDEX[rule_id][3]
        return ALL in kinds or self.kind in kinds

    def add(self, rule_id: str, line: Optional[int], excerpt: str, message: str, suggestion: str,
            level: Optional[str] = None) -> None:
        rule = RULE_INDEX[rule_id]
        self.issues.append({
            "id": rule_id,
            "level": level or rule[1],
            "category": rule[2],
            "line": line,
            "excerpt": excerpt[:60],
            "message": message,
            "suggestion": suggestion,
            "basis": rule[5],
        })

    # WKS-001 ---------------------------------------------------------------
    def check_elements(self) -> None:
        text = self.full_text[len(self.title):] if len(self.body) > 1 else self.full_text
        missing = [name for name, regex in ELEMENTS if not regex.search(text)]
        if missing:
            self.add("WKS-001", None, self.title,
                     "没有找到这些必报要素：" + "、".join(missing),
                     "按第十二条六项逐项写；材料没有的照写要素名并标【待补：××】，不省略、不推算")

    # WKS-002 ---------------------------------------------------------------
    def check_fact_numbers(self) -> None:
        counts: Dict[str, int] = {}  # 按类别计数，每类最多报 MAX_PER_RULE 处，一类报满不挤掉其他类
        for number, sentence in self.sentences:
            plain = PLACEHOLDER_RE.sub("", sentence)
            found: List[Tuple[str, str]] = []
            for regex, what in ((CASUALTY_NUM_RE, "伤亡人数"), (LOSS_NUM_RE, "直接经济损失"),
                                (GRADE_RE, "事故等级"), (CAUSE_RE, "原因定性或责任认定")):
                match = regex.search(plain)
                if match:
                    found.append((what, match.group(0)))
            for what, hit in found:
                if counts.get(what, 0) >= MAX_PER_RULE:
                    continue
                counts[what] = counts.get(what, 0) + 1
                if what == "原因定性或责任认定":
                    suggestion = "快报、续报只写简要经过和现场情况；原因和责任由事故调查组认定，删去或改为“事故原因正在调查”"
                else:
                    suggestion = f"请核对{what}出自哪份材料、谁核实；材料没有的改为【待补：{what}】，不估算、不按经验推断"
                self.add("WKS-002", number, sentence, f"写了{what}“{hit}”", suggestion)

    # WKS-003 ---------------------------------------------------------------
    def check_follow_up(self) -> None:
        if self.kind == "续报":
            if not CHANGE_RE.search(self.full_text):
                self.add("WKS-003", None, self.title,
                         "续报没有写明与前次报告相比有哪些变化",
                         "开头写清“首报时间”和本次变化（伤亡人数、损失、处置进展），没有变化的写“与前次报告相比无变化”")
            return
        if self.kind in REPORTS or self.kind == "其他":
            match = PREV_REF_RE.search(self.full_text)
            if match and not FOLLOW_TITLE_RE.search(self.title):
                line = next((n for n, t in self.body if match.group(0) in t), None)
                self.add("WKS-003", line, match.group(0),
                         "正文提到前次报告，标题却没有标明“续报”“补报”",
                         "标题写“××事故信息续报（第×次）”，正文先写首报时间和本次变化")

    # WKS-004 ---------------------------------------------------------------
    def check_ledger(self) -> None:
        missing = [label for label, regex in (("整改责任人", DUTY_RE), ("整改时限", DEADLINE_RE), ("验收", ACCEPT_RE))
                   if not regex.search(self.full_text)]
        if missing:
            self.add("WKS-004", None, self.title,
                     "没有找到：" + "、".join(missing),
                     "台账每条隐患都要有整改责任人、整改时限、验收人和验收情况；不知道的标【待补】，不替单位指定人和日期")

    # WKS-005 ---------------------------------------------------------------
    def check_trace(self) -> None:
        count = 0
        for number, text in self.body:
            for match in TRACE_RE.finditer(PLACEHOLDER_RE.sub("", text)):
                self.add("WKS-005", number, match.group(0),
                         f"“{match.group(0)}”是已完成的留痕表述",
                         "本包只出空白表和填写说明；签到、参加人数、考核结果由现场如实填写，不代写")
                count += 1
                if count >= MAX_PER_RULE:
                    return

    # WKS-006 ---------------------------------------------------------------
    def check_privacy(self) -> None:
        mod, lexicon, anchors = names_kit()
        for number, text in self.body:
            for match in IDCARD_RE.finditer(text):
                self.add("WKS-006", number, match.group(0)[:6] + "************",
                         "正文出现身份证号", "删去；报送单位需要的由本机在正式稿填回")
            masked = IDCARD_RE.sub("", text)
            for match in MOBILE_RE.finditer(masked):
                shown = match.group(0)[:3] + "****" + match.group(0)[7:]
                if CONTACT_LINE_RE.search(text):
                    self.add("WKS-006", number, shown,
                             "联系方式一行出现手机号，请核对是不是值班或报告人的工作电话",
                             "对外材料留值班座机；确属伤者或家属的删去", level="P1")
                else:
                    self.add("WKS-006", number, shown, "正文出现手机号", "改写为“138****0000”或删去")
            for hit in mod.find_names(text, anchors, lexicon):
                if hit.pseudo or hit.table_only:
                    continue
                level = "P0" if hit.score >= mod.SCORE_HIGH else "P1"
                excerpt = text[:hit.start] + "〔姓名〕" + text[hit.end:]
                self.add("WKS-006", number, excerpt,
                         "可能出现受伤、遇难人员实名",
                         "对外材料写“受伤人员张某”或“1名作业人员”；正式报送需实名的，由单位在本机填回", level=level)

    def run(self) -> None:
        steps = (
            ("WKS-001", self.check_elements),
            ("WKS-002", self.check_fact_numbers),
            ("WKS-003", self.check_follow_up),
            ("WKS-004", self.check_ledger),
            ("WKS-005", self.check_trace),
            ("WKS-006", self.check_privacy),
        )
        for rule_id, func in steps:
            if self.applies(rule_id):
                func()
        order = {lv: i for i, lv in enumerate(LEVELS)}
        self.issues.sort(key=lambda i: (order[i["level"]], i["line"] or 0, i["id"]))


def check_file(path: Path, kind: Optional[str] = None) -> Dict[str, Any]:
    lines, notes = read_lines(path)
    body, note_line = body_lines(lines)
    if not body:
        raise InputError("正文为空（【起草说明】之前没有内容）")
    detected, source = detect_kind(body[0][1], kind)
    checker = Checker(body, detected)
    checker.run()
    all_notes = list(notes)
    if note_line is not None:
        all_notes.append(f"第 {note_line} 行为【起草说明】，其后内容未检查。")
    if detected == "其他":
        all_notes.append("没有从标题认出文书类型，只执行了不限类型的规则；可用 --kind 指定。")
    all_notes.append("本脚本只做提示，不判断事故等级、原因和责任，也不核对数字真假；"
                     "脚本会漏报，请按 references/review-addon.md 第一部分再人工过一遍；"
                     "格式、标点、数字另行运行 python scripts/gongwen_lint.py <文件>。")
    summary = {lv: sum(1 for i in checker.issues if i["level"] == lv) for lv in LEVELS}
    return {
        "file": path.name,
        "kind": detected,
        "kind_source": source,
        "char_count": sum(nonspace_len(t) for _n, t in body),
        "summary": summary,
        "issues": checker.issues,
        "notes": all_notes,
        "version": VERSION,
    }


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------

def rules_catalog() -> List[Dict[str, Any]]:
    return [
        {"id": rid, "level": level, "category": category, "kinds": list(kinds), "message": message, "basis": basis}
        for rid, level, category, kinds, message, basis in RULES
    ]


def render_rules() -> str:
    out = [f"一线安全文书专检规则清单（共 {len(RULES)} 条，只做提示，逐条人工判断）："]
    for rid, level, category, kinds, message, basis in RULES:
        out.append(f"{rid}  [{level}]  {category}：{message}（适用：{'、'.join(kinds)}）")
        out.append(f"    依据：{basis}")
    return "\n".join(out)


def render_text(result: Dict[str, Any]) -> str:
    out = [
        f"文件：{result['file']}　类型：{result['kind']}（{result['kind_source']}）　字数：{result['char_count']}",
        "结果：P0 {P0} 条，P1 {P1} 条，P2 {P2} 条".format(**result["summary"]),
    ]
    for issue in result["issues"]:
        where = f"第 {issue['line']} 行" if issue["line"] else "全文"
        out.append(f"[{issue['level']}] {issue['id']} {where}｜{issue['excerpt']}")
        out.append(f"    问题：{issue['message']}")
        out.append(f"    建议：{issue['suggestion']}")
        out.append(f"    依据：{issue['basis']}")
    for note in result["notes"]:
        out.append(f"提示：{note}")
    return "\n".join(out)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="worksite_check.py",
        description="一线安全生产文书体检：快报必报要素、伤亡损失等级和原因责任、续报变化、隐患台账三要素、"
                    "培训和班前会留痕表述、身份证号手机号和伤者实名。",
        epilog="退出码：0 正常；1 使用 --strict 且存在 P0；2 输入错误。只做提示，不替单位下结论。",
    )
    parser.add_argument("file", nargs="?", help="要检查的文件（.txt、.md、.docx），读到单独一行的【起草说明】为止")
    parser.add_argument("--kind", choices=KINDS, help="文书类型；不填时从标题推断")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="存在 P0 时返回 1")
    parser.add_argument("--list-rules", action="store_true", help="列出全部规则及依据后退出")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:
            pass
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    if args.list_rules:
        if args.json:
            print(json.dumps({"version": VERSION, "rules": rules_catalog()}, ensure_ascii=False, indent=2))
        else:
            print(render_rules())
        return 0
    if not args.file:
        print("错误：请指定要检查的文件，或使用 --list-rules", file=sys.stderr)
        return 2
    try:
        result = check_file(Path(args.file), args.kind)
    except InputError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render_text(result))
    if args.strict and result["summary"]["P0"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
