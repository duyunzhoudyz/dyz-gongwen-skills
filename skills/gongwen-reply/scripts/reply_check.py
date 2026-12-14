#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""办理答复类文书体检（gongwen-reply）。

适用于代表建议答复函、政协提案答复函、信访事项受理告知书、信访事项处理意见书、
复查（复核）意见书、政府信息公开申请答复书（含补正告知）、12345 热线工单答复和网民留言回复。
共 12 条规则（RPL-001 至 RPL-012），只做提示，不替单位下法律结论：
1. 信访处理意见书、复查意见书有没有写复查、复核的救济告知；
2. 请求复查、复核的期限有没有写成“工作日”或写成 30 以外的数字；
3. 信息公开答复书有没有救济告知，不予公开时是否写成可以直接起诉；
4. 不予公开、部分公开有没有引用第三十六条和具体的项；
5. 信息公开答复里的期限有没有把“工作日”写成“日”；
6. 办理结果写“已解决”“已落实”，正文却还有“正在推进”“争取”“拟”；
7. “尽快”“适时”“争取早日”后面有没有具体时间；
8. 首段是不是只有“高度重视”“感谢关心”；
9. 说“不属于本机关职责”时有没有告知有权机关或途径；
10. 有没有给诉求人定性（“恶意投诉”“无理取闹”“缠访”）；
11. 正文有没有手机号、身份证号、详细住址（P0；承办单位联系方式一行的手机号报 P1）；
12. 有没有出现检举、控告、举报、揭发，提示核对是否把材料转述给了被检举方。

原则：规则只增不减，除个人信息外一律 P1，宁可提示不沉默；每条都要人工判断，脚本没报不等于没有问题。
事实认定、是否公开、是否支持诉求由单位决定，本脚本不判断。

用法：
    python scripts/reply_check.py <文件> [--kind 类型] [--json] [--strict]
    python scripts/reply_check.py --list-rules [--json]
不填 --kind 时从标题和开头几行推断。读到单独一行的【起草说明】为止。
退出码：0 正常；1 使用 --strict 且存在 P0；2 输入错误。
只用标准库；读取 .docx 时需要 python-docx。不联网，不写任何文件。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
KINDS = ("建议答复", "提案答复", "信访告知", "信访处理意见", "复查复核意见", "信息公开答复", "热线答复", "其他")
LEVELS = ("P0", "P1", "P2")
ALL = "全部"

BASIS_XF_32 = "《信访工作条例》第三十二条、第三十五条、第三十六条"
BASIS_XF_35 = "《信访工作条例》第三十五条、第三十六条（请求复查、复核均为收到书面答复之日起 30 日内，是自然日）"
BASIS_GK_51 = ("《政府信息公开条例》第五十一条；《行政复议法》第二十条、第二十三条第一款第四项；"
               "《行政诉讼法》第四十五条、第四十六条")
BASIS_GK_36 = "《政府信息公开条例》第三十六条、第三十七条"
BASIS_GK_33 = "《政府信息公开条例》第三十条、第三十二条、第三十三条（期限均以工作日计）"
BASIS_FACT = "references/redlines.md 第一条（不替单位认定事实、下结论、作承诺）；references/review-addon.md 第一部分"
BASIS_PROMISE = "references/redlines.md 第一条；references/review-addon.md 第一部分（承诺要有时间，没有的如实写清卡在哪里）"
BASIS_OPENING = "references/quick-cards.md 卡零（第一段先答复办理结果或事实）"
BASIS_DUTY = "《信访工作条例》第二十三条第一款；《政府信息公开条例》第三十六条第五项"
BASIS_LABEL = "references/redlines.md 第八条（不给诉求人定性）"
BASIS_PRIVACY = "references/redlines.md 第五条（信访人、申请人、诉求人、代表委员的个人信息默认脱敏）"
BASIS_ACCUSE = "《信访工作条例》第三十条第三款（不得将检举、揭发材料以及有关情况透露或者转给被检举、揭发的人员或者单位）"

# 规则表：(编号, 级别, 类别, 适用类型, 说明, 依据)
RULES: Tuple[Tuple[str, str, str, Tuple[str, ...], str, str], ...] = (
    ("RPL-001", "P1", "救济告知", ("信访处理意见", "复查复核意见"),
     "信访处理意见书全文没有“复查”，或复查意见书全文没有“复核”的救济告知", BASIS_XF_32),
    ("RPL-002", "P1", "期限", (ALL,),
     "请求复查、复核的期限写成了“工作日”，或数字不是 30", BASIS_XF_35),
    ("RPL-003", "P1", "救济告知", ("信息公开答复",),
     "信息公开答复书既没有“行政复议”也没有“行政诉讼”；或作出不予公开却写成可以直接提起行政诉讼", BASIS_GK_51),
    ("RPL-004", "P1", "法律依据", ("信息公开答复",),
     "作出不予公开、部分公开，却没有引用“第三十六条”或没有写明具体的“第（×）项”", BASIS_GK_36),
    ("RPL-005", "P1", "期限", ("信息公开答复",),
     "信息公开答复中的办理期限用了“日”“天”，没有写“工作日”", BASIS_GK_33),
    ("RPL-006", "P1", "结果与正文", (ALL,),
     "办理结果或开头写“已解决”“已落实”“已采纳”，正文却有“正在推进”“争取”“拟”等未完成表述", BASIS_FACT),
    ("RPL-007", "P1", "承诺", (ALL,),
     "“尽快”“适时”“争取早日”等说法所在句和下一句都没有具体时间", BASIS_PROMISE),
    ("RPL-008", "P1", "开头", ("建议答复", "提案答复", "信访处理意见", "复查复核意见", "热线答复", "其他"),
     "首段只有“高度重视”“感谢关心”一类套话，没有事实性内容", BASIS_OPENING),
    ("RPL-009", "P1", "职责告知", (ALL,),
     "称不属于本机关（单位）职责，却没有告知有权处理的机关或途径", BASIS_DUTY),
    ("RPL-010", "P1", "定性", (ALL,),
     "给诉求人定性（“恶意投诉”“无理取闹”“缠访”等）", BASIS_LABEL),
    ("RPL-011", "P0", "个人信息", (ALL,),
     "正文出现手机号、身份证号或详细住址（承办单位联系方式一行的手机号降为 P1，提示核对）", BASIS_PRIVACY),
    ("RPL-012", "P1", "检举控告", (ALL,),
     "出现检举、控告、举报、揭发，提示核对是否向被检举方转述了材料或检举人情况", BASIS_ACCUSE),
)
RULE_INDEX = {rule[0]: rule for rule in RULES}

DRAFT_NOTE_RE = re.compile(r"^\s*【起草说明】\s*$")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？；!?;])")
DATE_LINE_RE = re.compile(r"^(?:\d{4}年\d{1,2}月(?:\d{1,2}|[ 　]*)日|[〇零一二三四五六七八九]{4}年[一二三四五六七八九十]{1,2}月[一二三四五六七八九十]{1,3}日)$")
CN_DIGITS = {c: i for i, c in enumerate("零一二三四五六七八九")}
_NUM = r"\d{1,3}|[一二三四五六七八九十]{1,3}"

# RPL-002
REVIEW_REQ_RE = re.compile(r"(?:请求|申请|提出|要求)[^。；;\n]{0,15}?(复查|复核)")
PERIOD_RE = re.compile(rf"(?P<num>{_NUM})\s*(?P<unit>个工作日|工作日|日|天)(?:之|以)?内")
# RPL-003
LAWSUIT_DIRECT_RE = re.compile(r"(?:也可以?|或者?|亦可)[^。\n]{0,40}?(?:人民法院|法院)[^。\n]{0,8}?(?:提起|提出)(?:行政)?诉讼")
REVIEW_FIRST_RE = re.compile(r"先[^。\n]{0,20}?行政复议|应当先")
# RPL-004
WITHHOLD_RE = re.compile(r"不予公开|部分公开|不予提供")
ARTICLE_36_RE = re.compile(r"第三十[六七]条|第3[67]条")
ITEM_RE = re.compile(r"第[（(]?[一二三四五六七1-7][）)]?项")
# RPL-005
DAY_PERIOD_RE = re.compile(rf"(?<![\d月年])(?P<num>{_NUM})\s*(?P<unit>日|天)(?:之|以)?内")
REMEDY_WORD_RE = re.compile(r"行政复议|行政诉讼|人民法院|提起诉讼|复查|复核")
# RPL-006
RESULT_LINE_RE = re.compile(r"办理结果|办理类别|解决程度|办理情况[:：]|处理结果[:：]")
DONE_RE = re.compile(r"已(?:经)?(?:全部)?(?:解决|落实|办结|采纳|整改到位|完成整改|处理完毕)|问题已(?:经)?(?:解决|整改)")
PENDING_RE = re.compile(
    r"正在(?:推进|研究|办理|协调|制定|起草|论证|申报|走|履行)|争取|拟(?:于|在|将|对|通过|安排|列入|定于)|"
    r"计划(?:于|在|将)|下一步(?:将|拟|计划)|尚未|有待|待[^，。；\n]{0,8}?(?:批复|审批|落实|到位|确定)后"
)
# RPL-007
VAGUE_RE = re.compile(r"尽快|适时|早日|在适当时候|择机|抓紧时间")
CONCRETE_TIME_RE = re.compile(
    r"\d{1,2}月(?:\d{1,2}日|底|初|上旬|中旬|下旬|份)|\d{4}年(?:\d{1,2}月|底|内|上半年|下半年)|"
    r"(?:本|下)(?:周|月|季度)|今年|明年|年底前|月底前|\d+\s*个?(?:工作日|日|天|周|月)(?:之|以)?内|"
    r"【待补：[^】]*(?:时间|时限|期限|日期)[^】]*】"
)
# RPL-008
CLICHE_RE = re.compile(
    r"高度重视|十分重视|非常重视|(?:感谢|谢谢)[^，。；\n]{0,24}?(?:关心|支持|理解|关注|监督)|衷心感谢|非常感谢|认真研究办理"
)
FACT_RE = re.compile(r"\d|经(?:查|核|调查|现场|了解|研究[，,])|已于|《[^》]+》|收悉|现(?:将|就)?[^。\n]{0,16}?答复如下|【待补：")
SALUTATION_RE = re.compile(r"[:：]$")
# RPL-009
NOT_DUTY_RE = re.compile(
    r"不属于?(?:我|本)(?:局|委|办|厅|部|院|校|所|站|单位|机关|部门|公司|中心|镇|乡|街道|区|市|县|省)?[^。；\n]{0,14}?"
    r"(?:职责|职权|职能|管辖|受理|负责公开)|不在(?:我|本)[^。；\n]{0,10}?(?:职责|职权|管辖)范围|非(?:我|本)(?:局|单位|机关|部门)职责"
)
REFERRAL_RE = re.compile(
    r"向[^。；\n]{1,30}?(?:提出|反映|申请|咨询|举报|投诉|了解)|由[^。；\n]{1,24}?(?:负责|受理|办理|处理|答复|公开)|"
    r"已(?:将[^。；\n]{0,20}?)?(?:转|移)(?:交|送|办|至)|联系(?:方式|电话)|请(?:您)?(?:拨打|联系|前往|径向)|"
    r"建议(?:您)?[^。；\n]{0,10}?(?:向|到|联系|拨打)|【待补：[^】]*(?:机关|单位|部门|途径)[^】]*】"
)
# RPL-010
LABEL_RE = re.compile(
    r"恶意(?:投诉|举报|上访|信访|申请|诉讼|炒作)|无理(?:取闹|纠缠|上访|缠访|诉求|要求)|缠访|闹访|刁民|胡搅蛮缠|别有用心|"
    r"滥用[^，。；\n]{0,6}?(?:申请|投诉|信访)权|职业(?:投诉|举报|上访)人?|老上访户|上访专业户|多次无理"
)
# RPL-011
MOBILE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
IDCARD_RE = re.compile(r"(?<![0-9A-Za-z])[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?![0-9A-Za-z])")
ADDRESS_RE = re.compile(
    r"\d+\s*(?:号楼|幢|栋|座)[^，。；\n]{0,6}?\d+\s*(?:单元|室|号|户)|\d+\s*单元[^，。；\n]{0,4}?\d+\s*(?:室|号|户)|"
    r"(?<!\d)\d{3,4}\s*室|(?:路|街|巷|弄|里)\s*\d+\s*号[^，。；\n]{0,6}?\d+\s*(?:室|户|单元)"
)
CONTACT_LINE_RE = re.compile(r"联系人|联系电话|联系方式|咨询电话|监督电话|承办人|电话[:：]")
# RPL-012
ACCUSE_RE = re.compile(r"检举|控告|举报|揭发")
ACCUSE_EXEMPT_RE = re.compile(
    r"(?:信访|投诉)[、，]\s*(?:投诉[、，]\s*)?举报等活动|举报(?:电话|渠道|途径|方式|热线|平台|箱)|监督举报|"
    r"投诉举报(?:电话|渠道|途径|方式|热线|平台)"
)
MAX_PER_RULE = 3


class InputError(Exception):
    """输入文件错误（退出码 2）。"""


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
        return [(i, p.text) for i, p in enumerate(document.paragraphs, start=1)], notes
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


def cn_to_int(text: str) -> Optional[int]:
    """“三十”“十五”“30”转为整数（1–999 的阿拉伯数字，1–99 的中文数字）。"""
    if text.isdigit():
        return int(text)
    if text == "十":
        return 10
    if text.startswith("十"):
        return 10 + CN_DIGITS.get(text[1:], 0) if len(text) == 2 else None
    if "十" in text:
        tens, _, ones = text.partition("十")
        if tens not in CN_DIGITS:
            return None
        return CN_DIGITS[tens] * 10 + (CN_DIGITS.get(ones, 0) if ones else 0)
    return CN_DIGITS.get(text)


# ---------------------------------------------------------------------------
# 判断类型
# ---------------------------------------------------------------------------

def detect_kind(title: str, head: str, explicit: Optional[str]) -> Tuple[str, str]:
    """先看标题，再看开头几行（称呼行里的“代表”“委员”）。"""
    if explicit:
        return explicit, "参数"
    for text, source in ((title, "标题推断"), (head, "开头推断")):
        if re.search(r"政府信息公开|信息公开申请|补正告知", text):
            return "信息公开答复", source
        if re.search(r"复查意见|复核意见", text):
            return "复查复核意见", source
        if re.search(r"处理意见书|信访[^。\n]{0,12}处理意见|信访事项[^。\n]{0,8}答复", text):
            return "信访处理意见", source
        if re.search(r"信访[^。\n]{0,12}告知|受理告知|不予受理告知", text):
            return "信访告知", source
        if re.search(r"提案", text):
            return "提案答复", source
        if re.search(r"(?:代表|人大)[^。\n]{0,30}建议|建议[^。\n]{0,20}(?:答复|办理)", text):
            return "建议答复", source
        if re.search(r"12345|热线|工单|留言|网民|网友|诉求", text):
            return "热线答复", source
    if re.search(r"委员[:：]", head):
        return "提案答复", "开头推断"
    if re.search(r"代表[:：]", head):
        return "建议答复", "开头推断"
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
        # 句子列表：(行号, 句子)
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

    # RPL-001 ---------------------------------------------------------------
    def check_review_notice(self) -> None:
        if self.kind == "信访处理意见" and "复查" not in self.full_text:
            self.add("RPL-001", None, self.title,
                     "信访处理意见书全文没有“复查”，可能漏写救济告知",
                     "末段写明：对本处理意见不服的，可以自收到本意见书之日起30日内请求原办理机关、单位的上一级机关、单位复查；"
                     "复查机关名称由用户提供，没给的标【待补：复查机关名称】")
        if self.kind == "复查复核意见" and "复核意见" not in self.title and "复核" not in self.full_text:
            self.add("RPL-001", None, self.title,
                     "复查意见书全文没有“复核”，可能漏写救济告知",
                     "末段写明：对本复查意见不服的，可以自收到本意见书之日起30日内向复查机关、单位的上一级机关、单位请求复核；"
                     "复核机关名称由用户提供，没给的标【待补：复核机关名称】")

    # RPL-002 ---------------------------------------------------------------
    def check_review_period(self) -> None:
        count = 0
        for number, sentence in self.sentences:
            for req in REVIEW_REQ_RE.finditer(sentence):
                window = sentence[max(0, req.start() - 45):req.start()]
                periods = list(PERIOD_RE.finditer(window))
                if not periods:
                    continue
                period = periods[-1]
                value = cn_to_int(period.group("num"))
                unit = period.group("unit")
                wrong_unit = "工作日" in unit
                if not wrong_unit and value == 30:
                    continue
                reason = "写成了工作日" if wrong_unit else f"数字是 {period.group('num')}，不是 30"
                self.add("RPL-002", number, period.group(0) + "……" + req.group(0),
                         f"请求{req.group(1)}的期限{reason}",
                         "《信访工作条例》规定的是“自收到书面答复之日起30日内”，按自然日写；确有其他依据的请用户提供原文")
                count += 1
                if count >= MAX_PER_RULE:
                    return

    # RPL-003 ---------------------------------------------------------------
    def check_gk_remedy(self) -> None:
        if "补正" in self.title:
            return  # 补正告知不是最终处理决定
        text = self.full_text
        if "行政复议" not in text and "行政诉讼" not in text:
            self.add("RPL-003", None, self.title,
                     "信息公开答复书既没有“行政复议”也没有“行政诉讼”，可能漏写救济告知",
                     "末段写明申请行政复议、提起行政诉讼的权利和期限；复议机关、管辖法院由用户提供，没给的标【待补】。"
                     "作出不予公开的，先告知申请行政复议")
            return
        if "不予公开" in text and not REVIEW_FIRST_RE.search(text):
            match = LAWSUIT_DIRECT_RE.search(text)
            if match:
                line = next((n for n, t in self.body if match.group(0) in t), None)
                self.add("RPL-003", line, match.group(0),
                         "作出不予公开，救济告知却写成可以直接向人民法院提起行政诉讼",
                         "《行政复议法》第二十三条第一款第四项规定，申请政府信息公开、行政机关不予公开的，应当先申请行政复议，"
                         "行政机关应当告知；请本单位法制机构核对后改写")

    # RPL-004 ---------------------------------------------------------------
    def check_gk_article(self) -> None:
        match = WITHHOLD_RE.search(self.full_text)
        if not match:
            return
        line = next((n for n, t in self.body if match.group(0) in t), None)
        missing = []
        if not ARTICLE_36_RE.search(self.full_text):
            missing.append("“第三十六条”（部分公开另核“第三十七条”）")
        if not ITEM_RE.search(self.full_text):
            missing.append("具体的“第（×）项”")
        if missing:
            self.add("RPL-004", line, match.group(0),
                     f"作出“{match.group(0)}”的处理，却没有写" + "、".join(missing),
                     "条、款、项由本单位法制机构确定后填写；用户没给的标【待补：法律依据（条、款、项）】，不替单位选定情形")

    # RPL-005 ---------------------------------------------------------------
    def check_gk_workday(self) -> None:
        count = 0
        for number, sentence in self.sentences:
            if REMEDY_WORD_RE.search(sentence):
                continue  # 复议、诉讼期限按自然日，不在本规则范围
            for match in DAY_PERIOD_RE.finditer(sentence):
                self.add("RPL-005", number, match.group(0),
                         f"期限写成“{match.group(0)}”，没有写“工作日”",
                         "政府信息公开的补正告知、征求第三方意见、答复和延长答复期限都按工作日计，核对后改为“××个工作日内”")
                count += 1
                if count >= MAX_PER_RULE:
                    return

    # RPL-006 ---------------------------------------------------------------
    def check_result_conflict(self) -> None:
        done: Optional[Tuple[int, str]] = None
        head_numbers = {n for n, _t in self.body[:4]}
        for number, text in self.body:
            if number in head_numbers or RESULT_LINE_RE.search(text):
                match = DONE_RE.search(text)
                if match:
                    done = (number, match.group(0))
                    break
        if done is None:
            return
        for number, sentence in self.sentences:
            match = PENDING_RE.search(sentence)
            if match:
                self.add("RPL-006", number, sentence,
                         f"第 {done[0]} 行写“{done[1]}”，这里却是“{match.group(0)}”，结果和正文对不上",
                         "办理结果按实际进度写：已经做完的写已解决，还在做的写正在解决并写清进度，做不了的说明原因；"
                         "类别名称按交办单位的规定填写")
                return

    # RPL-007 ---------------------------------------------------------------
    def check_vague_promise(self) -> None:
        count = 0
        for index, (number, sentence) in enumerate(self.sentences):
            match = VAGUE_RE.search(sentence)
            if not match:
                continue
            following = self.sentences[index + 1][1] if index + 1 < len(self.sentences) else ""
            if REMEDY_WORD_RE.search(following):
                following = ""  # 下一句是救济告知的期限，不算承诺时间
            if CONCRETE_TIME_RE.search(sentence) or CONCRETE_TIME_RE.search(following):
                continue
            self.add("RPL-007", number, sentence,
                     f"“{match.group(0)}”没有对应的具体时间",
                     "时间由用户提供；没有的写【待补：完成时限】，确实定不了的如实写卡在哪一步，不用“尽快”“适时”代替")
            count += 1
            if count >= MAX_PER_RULE:
                return

    # RPL-008 ---------------------------------------------------------------
    def check_opening(self) -> None:
        first: Optional[Tuple[int, str]] = None
        for number, text in self.body[1:6]:
            if SALUTATION_RE.search(text) and nonspace_len(text) <= 40:
                continue
            first = (number, text)
            break
        if first is None:
            return
        number, text = first
        match = CLICHE_RE.search(text)
        if match and not FACT_RE.search(text):
            self.add("RPL-008", number, text,
                     f"首段只有“{match.group(0)}”一类套话，没有办理结果或事实",
                     "第一段先说清对方提了什么、办理结果是什么，感谢的话一句带过或放到末段")

    # RPL-009 ---------------------------------------------------------------
    def check_not_duty(self) -> None:
        count = 0
        for index, (number, sentence) in enumerate(self.sentences):
            match = NOT_DUTY_RE.search(sentence)
            if not match:
                continue
            nearby = "".join(s for _n, s in self.sentences[index:index + 3])
            if REFERRAL_RE.search(nearby):
                continue
            self.add("RPL-009", number, sentence,
                     "说不属于本机关（单位）职责，却没有告知向谁提出、怎么提出",
                     "写明有权处理的机关、单位名称和联系方式或途径；名称由用户提供，没给的标【待补：有权处理的机关、单位】")
            count += 1
            if count >= MAX_PER_RULE:
                return

    # RPL-010 ---------------------------------------------------------------
    def check_label(self) -> None:
        count = 0
        for number, text in self.body:
            for match in LABEL_RE.finditer(text):
                self.add("RPL-010", number, match.group(0),
                         f"“{match.group(0)}”是给诉求人定性的说法",
                         "删去定性词，只写事实和依据；确需说明重复提出的，写“您于×月×日反映的同一事项，我单位已于×月×日答复”")
                count += 1
                if count >= MAX_PER_RULE:
                    return

    # RPL-011 ---------------------------------------------------------------
    def check_privacy(self) -> None:
        for number, text in self.body:
            for match in IDCARD_RE.finditer(text):
                self.add("RPL-011", number, match.group(0)[:6] + "************",
                         "正文出现身份证号", "删去，或只保留前 6 位和后 4 位以外的遮蔽写法；答复书一般不需要写证件号")
            masked = IDCARD_RE.sub("", text)
            for match in MOBILE_RE.finditer(masked):
                number_text = match.group(0)
                shown = number_text[:3] + "****" + number_text[7:]
                if CONTACT_LINE_RE.search(text):
                    self.add("RPL-011", number, shown,
                             "联系方式一行出现手机号，请核对是不是承办单位的办公联系方式",
                             "对外答复一般留办公座机；确属诉求人手机号的删去或写成“138****0000”", level="P1")
                else:
                    self.add("RPL-011", number, shown,
                             "正文出现手机号", "改写为“138****0000”，或删去；公开版一律不留诉求人手机号")
            for match in ADDRESS_RE.finditer(text):
                self.add("RPL-011", number, match.group(0),
                         "正文出现详细住址（楼栋、单元、门牌）",
                         "写到小区或楼栋即可，如“某小区3号楼”；公开版写“某小区”")

    # RPL-012 ---------------------------------------------------------------
    def check_accusation(self) -> None:
        count = 0
        for number, text in self.body:
            cleaned = ACCUSE_EXEMPT_RE.sub("", text)
            match = ACCUSE_RE.search(cleaned)
            if not match:
                continue
            self.add("RPL-012", number, text,
                     f"出现“{match.group(0)}”，请核对这份答复发给谁、有没有转述检举控告材料或检举人情况",
                     "发给被检举、被举报一方的文书不复述材料原文、不写检举人任何信息；答复检举人本人的，只写受理和办理结果。"
                     "属于纪检监察机关受理的检举控告，本工具不处理")
            count += 1
            if count >= MAX_PER_RULE:
                return

    def run(self) -> None:
        steps = (
            ("RPL-001", self.check_review_notice),
            ("RPL-002", self.check_review_period),
            ("RPL-003", self.check_gk_remedy),
            ("RPL-004", self.check_gk_article),
            ("RPL-005", self.check_gk_workday),
            ("RPL-006", self.check_result_conflict),
            ("RPL-007", self.check_vague_promise),
            ("RPL-008", self.check_opening),
            ("RPL-009", self.check_not_duty),
            ("RPL-010", self.check_label),
            ("RPL-011", self.check_privacy),
            ("RPL-012", self.check_accusation),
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
    head = "\n".join(text for _n, text in body[1:5])
    detected, source = detect_kind(body[0][1], head, kind)
    checker = Checker(body, detected)
    checker.run()
    all_notes = list(notes)
    if note_line is not None:
        all_notes.append(f"第 {note_line} 行为【起草说明】，其后内容未检查。")
    if detected == "其他":
        all_notes.append("没有从标题认出文书类型，只执行了不限类型的规则；可用 --kind 指定。")
    all_notes.append("本脚本只做提示，不判断事实是否属实、信息该不该公开、诉求该不该支持；期限的起算和到期日由本单位核定。"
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
    out = [f"办理答复专检规则清单（共 {len(RULES)} 条，只做提示，逐条人工判断）："]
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
        prog="reply_check.py",
        description="办理答复类文书体检：救济告知、复查复核期限、信息公开的依据和工作日、结果与正文是否一致、"
                    "无时限承诺、套话开头、职责告知、给诉求人定性、个人信息、检举控告材料。",
        epilog="退出码：0 正常；1 使用 --strict 且存在 P0；2 输入错误。只做提示，不替单位下结论。",
    )
    parser.add_argument("file", nargs="?", help="要检查的文件（.txt、.md、.docx），读到单独一行的【起草说明】为止")
    parser.add_argument("--kind", choices=KINDS, help="文书类型；不填时从标题和开头几行推断")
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
