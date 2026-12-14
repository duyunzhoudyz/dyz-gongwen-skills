#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""组织人事外围文书体检（gongwen-personnel）。

适用于干部现实表现材料、先进事迹材料、个人年度考核总结、考核评语、任职前公示、
公开招聘公告，以及考察材料结构稿。共 8 条规则（PSN-001 至 PSN-008），只做提示：
1. 任职前公示缺公示期起止日期，或缺受理电话、地址等反映渠道；
2. 任职前公示的公示期少于 5 个工作日，或只写了“×天”没写工作日；
3. 出现票数、得票率、测评优秀率等不在本包范围的数据；
4. 出现身份证号、手机号、详细住址等个人敏感信息（P0；联系方式一行的手机号和健康、婚姻等信息报 P1）；
5. 写了“优秀”等次，提示核对是否来自考核结果（用 --ref 传入用户材料且材料里有的，不报）；
6. 公开招聘公告缺报名时间、应聘条件或咨询方式，或报名起止不足 5 个工作日；
7. 先进事迹、现实表现里有“全省第一”“唯一”“首创”等绝对化评价，同句没有出处；
8. 出现考察谈话内容、政审意见、档案审核结论、处分决定等本包不写的内容。

原则：规则只增不减，除个人信息外一律 P1，宁可提示不沉默；每条都要人工判断，脚本没报不等于没有问题。
人事决策（等次、任免、聘用）由组织人事部门和单位决定，本脚本不判断。

用法：
    python scripts/personnel_check.py <文件> [--kind 类型] [--ref 用户材料] [--json] [--strict]
    python scripts/personnel_check.py --list-rules [--json]
不填 --kind 时从标题和开头几行推断。读到单独一行的【起草说明】为止。
退出码：0 正常；1 使用 --strict 且存在 P0；2 输入错误。
只用标准库；读取 .docx 时需要 python-docx。不联网，不写任何文件。
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.1"
KINDS = ("现实表现", "先进事迹", "考核总结", "考核评语", "任前公示", "招聘公告", "考察材料", "其他")
LEVELS = ("P0", "P1", "P2")
ALL = "全部"

BASIS_GS = "《党政领导干部选拔任用工作条例》第四十二条（公示内容应当真实准确，便于监督）；references/templates/renqian-gongshi.md 要素表"
BASIS_GS_DAYS = "《党政领导干部选拔任用工作条例》第四十二条（公示期不少于五个工作日）"
BASIS_SCOPE = "references/redlines.md 第二条（民主推荐、测评票数和考察谈话情况不在本包范围）；《党政领导干部选拔任用工作条例》第三十二条"
BASIS_PRIVACY = "references/redlines.md 第五条；《中华人民共和国个人信息保护法》第二十八条（敏感个人信息）"
BASIS_GRADE = ("references/redlines.md 第一条（等次只写考核结果通知或用户材料给出的）；"
               "《公务员考核规定》第六条、第十四条；《事业单位工作人员考核规定》第十条、第十七条（事业单位用“档次”）")
BASIS_ZP = ("《事业单位公开招聘人员暂行规定》第十四条（招聘信息应当载明的事项）；"
            "人社部发〔2024〕57号第二部分（五）（报名时间不得少于5个工作日）")
BASIS_ABS = "references/redlines.md 第三条（事迹和评价只用用户给的，排名、首创要有出处）"
BASIS_OUT = "references/redlines.md 第二条（谈话记录、政审意见、档案审核、处分决定不写）"

# 规则表：(编号, 级别, 类别, 适用类型, 说明, 依据)
RULES: Tuple[Tuple[str, str, str, Tuple[str, ...], str, str], ...] = (
    ("PSN-001", "P1", "公示要素", ("任前公示",),
     "任职前公示缺公示期起止日期，或缺受理电话、地址、信箱等反映渠道", BASIS_GS),
    ("PSN-002", "P1", "公示期", ("任前公示",),
     "公示期少于 5 个工作日（按周一至周五计，不扣节假日），或只写“×天”“×日”没写工作日", BASIS_GS_DAYS),
    ("PSN-003", "P1", "范围外数据", (ALL,),
     "出现票数、得票率、推荐票、测评优秀率等民主推荐和测评数据", BASIS_SCOPE),
    ("PSN-004", "P0", "个人信息", (ALL,),
     "出现身份证号、手机号、详细住址（联系方式一行的手机号，健康、婚姻、宗教等信息降为 P1）", BASIS_PRIVACY),
    ("PSN-005", "P1", "考核等次", ("现实表现", "先进事迹", "考核总结", "考核评语", "考察材料", "其他"),
     "写了“优秀”等次，提示核对是否来自考核结果通知或用户材料", BASIS_GRADE),
    ("PSN-006", "P1", "招聘要素", ("招聘公告",),
     "公开招聘公告缺报名时间、应聘条件或咨询方式；报名起止按周一至周五计少于 5 个工作日", BASIS_ZP),
    ("PSN-007", "P1", "绝对化评价", ("现实表现", "先进事迹", "考核总结", "考核评语", "其他"),
     "“全省第一”“唯一”“首创”“填补空白”等绝对化评价，同句没有出处", BASIS_ABS),
    ("PSN-008", "P1", "越界内容", (ALL,),
     "出现考察谈话内容、政审意见、档案审核结论、处分决定等本包不写的内容", BASIS_OUT),
)
RULE_INDEX = {rule[0]: rule for rule in RULES}

DRAFT_NOTE_RE = re.compile(r"^\s*【起草说明】\s*$")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？；!?;])")
CN_DIGITS = {c: i for i, c in enumerate("零一二三四五六七八九")}
_NUM = r"\d{1,3}|[一二三四五六七八九十]{1,3}"
MAX_PER_RULE = 3

# PSN-001、PSN-002
_DATE = r"(?:(?P<{p}y>\d{{4}})\s*年\s*)?(?P<{p}m>\d{{1,2}})\s*月\s*(?P<{p}d>\d{{1,2}})\s*日"
DATE_RANGE_RE = re.compile(
    _DATE.format(p="a") + r"[^。；;\n]{0,16}?(?:至|到|～|~|—|－|-)\s*" + _DATE.format(p="b"))
TODO_PERIOD_RE = re.compile(r"【待补：[^】]*(?:公示期|公示时间|起止|日期)[^】]*】")
CHANNEL_RE = re.compile(
    r"(?:受理|举报|监督|联系|咨询|反映)电话|电话[:：]|来信|来访|信箱|邮箱|地址[:：]|通讯地址|12380|"
    r"网站|网址|【待补：[^】]*(?:电话|地址|渠道|方式)[^】]*】")
YEAR_RE = re.compile(r"(?<!\d)(20\d{2})\s*年")
WORKDAY_COUNT_RE = re.compile(rf"(?:公示期|公示时间)[^。；;\n]{{0,8}}?(?P<num>{_NUM})\s*个?工作日")
NATURAL_DAY_RE = re.compile(
    rf"(?:公示期|公示时间)[^。；;\n]{{0,8}}?(?<![月\d])(?P<num>{_NUM})\s*(?:天|日)(?!\s*[至到～~—－\-])")
# PSN-003
VOTE_RE = re.compile(
    r"得票(?:率|数)?|票数|(?:赞成|反对|弃权|推荐|测评|优秀|称职|有效|满)票|"
    r"民主(?:推荐|测评)[^，。；\n]{0,8}?(?:\d|率|得分|排名|结果为|名列)|"
    r"测评[^，。；\n]{0,6}?(?:优秀率|称职率|好评率|满意率|得分|排名)|推荐率")
# PSN-004
MOBILE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
IDCARD_RE = re.compile(r"(?<![0-9A-Za-z])[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?![0-9A-Za-z])")
ADDRESS_RE = re.compile(
    r"\d+\s*(?:号楼|幢|栋|座)[^，。；\n]{0,6}?\d+\s*(?:单元|室|号|户)|\d+\s*单元[^，。；\n]{0,4}?\d+\s*(?:室|号|户)|"
    r"(?:路|街|巷|弄|里)\s*\d+\s*号[^，。；\n]{0,6}?\d+\s*(?:室|户|单元)")
ADDRESS_LABEL_RE = re.compile(r"(?:家庭|户籍|居住|现)(?:住址|地址)\s*[:：]\s*(?!【)\S{4,}")
SENSITIVE_RE = re.compile(
    r"病史|病情|确诊|罹患|身患|患有|癌症?(?!变)|肿瘤|抑郁|精神(?:疾病|障碍|病)|传染病|艾滋|残疾等级|"
    r"婚姻状况|离异|离婚|宗教信仰|信仰[^，。；\n]{0,4}?教")
CONTACT_LINE_RE = re.compile(r"联系人|联系电话|联系方式|咨询电话|监督电话|受理电话|举报电话|电话[:：]")
# 单位办公地址的语境：公示、公告本来就要写来信、咨询地址，带房间号的只提示核对，不按家庭住址报 P0。
OFFICE_ADDR_RE = re.compile(r"地址|来信|来访|咨询|受理|报名地点|办公|局|部|委|办公室|中心|机关|单位|公司|学校|医院")
HOME_ADDR_RE = re.compile(r"家庭|户籍|现住|居住|家住|住在|住址")
# 固定日期的法定节假日（春节、清明、端午、中秋按农历，不在此列，提示语里一并提醒）
FIXED_HOLIDAYS = ((1, 1), (5, 1), (5, 2), (5, 3), (10, 1), (10, 2), (10, 3))
# PSN-005
_HONOR_AFTER = r"(?![一-鿿]{0,2}(?:党员|干部|教师|工作者|员工|个人|集体|标兵|班主任|辅导员))"
GRADE_RE = re.compile(
    r"(?:确定|评定|评|定)为?\s*[“\"]?优秀[”\"]?\s*(?:等次|档次)|优秀(?:等次|档次)|"
    r"考核(?:结果|等次|档次)?(?:均|都)?(?:为|是|被评为|评为|确定为|被确定为)\s*[“\"]?优秀" + _HONOR_AFTER + "|"
    r"考核(?:连续[一-鿿\d]{0,4}|均)?优秀" + _HONOR_AFTER)
# PSN-006
SIGNUP_RE = re.compile(r"报名(?:时间|日期|期限|起止)|报名[^。；\n]{0,6}?(?:于|自)[^。；\n]{0,10}?\d{1,2}\s*月|"
                       r"【待补：[^】]*报名[^】]*】")
COND_RE = re.compile(r"(?:应聘|报考|报名|招聘|资格|岗位|基本)条件|应(?:当)?具备(?:以下|下列)?[^。；\n]{0,4}?条件|"
                     r"【待补：[^】]*条件[^】]*】")
CONSULT_RE = re.compile(r"咨询(?:电话|方式|地址|时间)|联系(?:电话|方式)|监督电话|【待补：[^】]*(?:咨询|电话)[^】]*】")
# PSN-007
ABS_RE = re.compile(
    r"全(?:国|省|市|区|县|系统|行业)(?:第一|首个|首家|首创|唯一|最高|最早|领先)|"
    r"(?<!统)唯一|首创|第一人|史无前例|前所未有|填补[^，。；\n]{0,8}?空白|(?:全国|全省|国内|国际)领先|最高水平")
SOURCE_RE = re.compile(r"《[^》]+》|据[^，。；\n]{1,20}?(?:统计|通报|认定|公布|评定|发布)|经[^，。；\n]{1,20}?(?:认定|评定|评审|鉴定|验收)|"
                       r"(?:来源|出处)[:：]|【待(?:补|核实)：")
# PSN-008
OUT_RE = re.compile(
    r"(?:考察|个别|民主)?谈话中[^，。；\n]{0,6}?(?:反映|认为|提到|指出)|谈话对象[^，。；\n]{0,4}?(?:反映|认为)|"
    r"(?:考察|个别)谈话(?:情况|内容|记录)|政审(?:意见|结论|材料)|(?:干部人事)?档案审核(?:意见|结论|情况)|"
    r"(?:党纪|政务)?处分决定|给予[^，。；\n]{0,10}?(?:警告|记过|记大过|降级|撤职|开除|留党察看)(?:处分)?")
OUT_EXEMPT_RE = re.compile(r"未(?:曾)?受过[^，。；\n]{0,8}?处分|无[^，。；\n]{0,6}?处分|没有受过")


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
                notes.append(f"{path.name} 不是 UTF-8 编码，已按 GB18030 读取。")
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
    """“五”“十五”“7”转为整数（阿拉伯数字 1–999，中文数字 1–99）。"""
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


def mask_excerpt(text: str) -> str:
    """摘录里的身份证号、手机号一律打码，避免从报告里泄露。"""
    text = IDCARD_RE.sub(lambda m: m.group(0)[:6] + "************", text)
    return MOBILE_RE.sub(lambda m: m.group(0)[:3] + "****" + m.group(0)[7:], text)


def has_fixed_holiday(start: datetime.date, end: datetime.date) -> bool:
    """起止区间是否含元旦、劳动节、国庆等固定日期的法定节假日。"""
    if end < start:
        return False
    day = start
    while day <= end:
        if (day.month, day.day) in FIXED_HOLIDAYS and day.weekday() < 5:
            return True
        day += datetime.timedelta(days=1)
    return False


def weekdays_between(start: datetime.date, end: datetime.date) -> int:
    """起止两天都算在内的周一至周五天数（不扣法定节假日，不加调休上班日）。"""
    if end < start:
        return 0
    days = (end - start).days + 1
    return sum(1 for i in range(days) if (start + datetime.timedelta(days=i)).weekday() < 5)


# ---------------------------------------------------------------------------
# 判断类型
# ---------------------------------------------------------------------------

def detect_kind(title: str, head: str, explicit: Optional[str]) -> Tuple[str, str]:
    """先看标题，再看开头几行。"""
    if explicit:
        return explicit, "参数"
    for text, source in ((title, "标题推断"), (head, "开头推断")):
        if re.search(r"任前公示|任职前的?公示|同志[^。\n]{0,6}任职[^。\n]{0,4}公示|干部[^。\n]{0,10}公示|拟(?:提拔|任用|任职)[^。\n]{0,12}公示", text):
            return "任前公示", source
        if re.search(r"招聘[^。\n]{0,10}(?:公告|简章|启事)|公开招聘", text):
            return "招聘公告", source
        if re.search(r"考察材料|考察报告", text):
            return "考察材料", source
        if re.search(r"先进事迹|事迹材料|典型事迹", text):
            return "先进事迹", source
        if re.search(r"现实表现", text):
            return "现实表现", source
        if re.search(r"考核评语|评语|鉴定意见", text):
            return "考核评语", source
        if re.search(r"年度考核|考核(?:个人)?总结|个人总结|考核登记", text):
            return "考核总结", source
    return "其他", "默认"


# ---------------------------------------------------------------------------
# 检查
# ---------------------------------------------------------------------------

class Checker:
    def __init__(self, body: List[Tuple[int, str]], kind: str, ref_text: str = "") -> None:
        self.body = body
        self.kind = kind
        self.ref_text = ref_text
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
            "excerpt": mask_excerpt(excerpt)[:60],
            "message": message,
            "suggestion": suggestion,
            "basis": rule[5],
        })

    def line_of(self, fragment: str) -> Optional[int]:
        return next((n for n, t in self.body if fragment in t), None)

    @staticmethod
    def date_span(match: "re.Match[str]", default_year: Optional[int]) -> Optional[Tuple[datetime.date, datetime.date]]:
        """把“×年×月×日至×月×日”转成起止日期；止日没写年份且早于起日的按跨年处理；缺年份时返回 None。"""
        year_a_text = match.group("ay") or match.group("by")
        year_a = int(year_a_text) if year_a_text else default_year
        year_b = int(match.group("by")) if match.group("by") else year_a
        if year_a is None or year_b is None:
            return None
        try:
            start = datetime.date(year_a, int(match.group("am")), int(match.group("ad")))
            end = datetime.date(year_b, int(match.group("bm")), int(match.group("bd")))
            if end < start and not match.group("by"):
                end = datetime.date(year_b + 1, end.month, end.day)  # 跨年未写年份
        except ValueError:
            return None
        return start, end

    # PSN-001 ---------------------------------------------------------------
    def check_gs_elements(self) -> None:
        text = self.full_text
        if not DATE_RANGE_RE.search(text) and not TODO_PERIOD_RE.search(text):
            self.add("PSN-001", None, self.title,
                     "没有找到公示期的起止日期（“×年×月×日至×月×日”）",
                     "写明公示期起止日期；日期未定的写【待补：公示期起止日期】，公示期不少于五个工作日")
        if not CHANNEL_RE.search(text):
            self.add("PSN-001", None, self.title,
                     "没有找到受理电话、来信地址、信箱等反映渠道",
                     "写明受理单位、电话、来信来访地址等；本地有 12380 举报网站的照本地规定写，没给的标【待补：受理电话和地址】")

    # PSN-002 ---------------------------------------------------------------
    def check_gs_days(self) -> None:
        text = self.full_text
        for match in WORKDAY_COUNT_RE.finditer(text):
            value = cn_to_int(match.group("num"))
            if value is not None and value < 5:
                self.add("PSN-002", self.line_of(match.group(0)), match.group(0),
                         f"公示期写成 {match.group('num')} 个工作日，少于五个工作日",
                         "按《党政领导干部选拔任用工作条例》第四十二条，公示期不少于五个工作日；本地规定更长的从其规定")
                return
        for match in NATURAL_DAY_RE.finditer(text):
            self.add("PSN-002", self.line_of(match.group(0)), match.group(0),
                     "公示期写成“天”“日”，没写工作日",
                     "条例的口径是“不少于五个工作日”，写成“公示期为×个工作日（×月×日至×月×日）”")
            break  # 起止日期另行计算
        years = YEAR_RE.findall(text)
        default_year = int(years[0]) if years else None
        for match in DATE_RANGE_RE.finditer(text):
            span = self.date_span(match, default_year)
            if span is None:
                continue
            count = weekdays_between(*span)
            if count < 5:
                self.add("PSN-002", self.line_of(match.group(0)), match.group(0),
                         f"按周一至周五计算，这段公示期只有 {count} 个工作日",
                         "公示期不少于五个工作日；本脚本没有扣除法定节假日，也没有计入调休上班日，请按当年放假安排再核一遍")
                return
            if has_fixed_holiday(*span):
                self.add("PSN-002", self.line_of(match.group(0)), match.group(0),
                         "公示期含元旦、劳动节或国庆假期，扣除节假日后可能不足五个工作日",
                         "按当年国务院办公厅放假安排核对工作日数；春节、清明、端午、中秋本脚本不识别，同样请人工核")
                return

    # PSN-003 ---------------------------------------------------------------
    def check_votes(self) -> None:
        count = 0
        for number, text in self.body:
            match = VOTE_RE.search(text)
            if not match:
                continue
            self.add("PSN-003", number, text,
                     f"出现“{match.group(0)}”，民主推荐、测评的票数和比率不在本包范围",
                     "删去票数、得票率和测评比率；需要写的由组织人事部门按规定另行处理，本包不代写")
            count += 1
            if count >= MAX_PER_RULE:
                return

    # PSN-004 ---------------------------------------------------------------
    def check_privacy(self) -> None:
        for number, text in self.body:
            for match in IDCARD_RE.finditer(text):
                self.add("PSN-004", number, match.group(0)[:6] + "************",
                         "正文出现身份证号", "删去；公示、事迹材料和公告都不需要写证件号")
            masked = IDCARD_RE.sub("", text)
            for match in MOBILE_RE.finditer(masked):
                shown = match.group(0)[:3] + "****" + match.group(0)[7:]
                if CONTACT_LINE_RE.search(text):
                    self.add("PSN-004", number, shown,
                             "联系方式一行出现手机号，请核对是不是单位的办公联系方式",
                             "对外公示、公告一般留办公座机；个人手机号删去", level="P1")
                else:
                    self.add("PSN-004", number, shown, "正文出现手机号", "删去，或改写为“138****0000”")
            for match in ADDRESS_RE.finditer(text):
                if OFFICE_ADDR_RE.search(text) and not HOME_ADDR_RE.search(text):
                    self.add("PSN-004", number, match.group(0),
                             "出现带房间号的地址，请核对是不是单位办公地址",
                             "单位的来信、咨询地址可以写；个人住址删去", level="P1")
                    continue
                self.add("PSN-004", number, match.group(0),
                         "正文出现详细住址（楼栋、单元、门牌）", "删去；确需写的只写到县（市、区）")
            for match in ADDRESS_LABEL_RE.finditer(text):
                self.add("PSN-004", number, match.group(0)[:12],
                         "正文出现家庭住址", "公示、事迹材料不写家庭住址，删去")
            match = SENSITIVE_RE.search(text)
            if match:
                self.add("PSN-004", number, text,
                         f"出现“{match.group(0)}”，涉及健康、婚姻或宗教等敏感个人信息",
                         "核对本人是否同意写入、材料用途是否需要；对外公开的材料一般删去，或改写为不指向具体病症的表述",
                         level="P1")

    # PSN-005 ---------------------------------------------------------------
    def check_grade(self) -> None:
        if "优秀" in self.ref_text and GRADE_RE.search(self.ref_text):
            return  # 用户材料给出了优秀等次
        for number, sentence in self.sentences:
            match = GRADE_RE.search(sentence)
            if not match:
                continue
            self.add("PSN-005", number, sentence,
                     f"写了“{match.group(0)}”，请核对等次是否来自考核结果通知或用户材料",
                     "等次由本机关负责人或考核委员会确定；个人总结在等次确定前不写自评等次；"
                     "材料没给的删去或标【待补：考核等次（以考核结果通知为准）】")
            return

    # PSN-006 ---------------------------------------------------------------
    def check_zp_elements(self) -> None:
        text = self.full_text
        missing = []
        if not SIGNUP_RE.search(text):
            missing.append("报名时间")
        if not COND_RE.search(text):
            missing.append("应聘条件")
        if not CONSULT_RE.search(text):
            missing.append("咨询方式")
        if missing:
            self.add("PSN-006", None, self.title,
                     "招聘公告缺" + "、".join(missing),
                     "按要素表补齐：单位情况简介、岗位和人数及待遇、应聘人员条件、招聘办法、考试考核的时间内容范围、报名方法；"
                     "用户没给的标【待补】，不自拟条件和时间")
        years = YEAR_RE.findall(text)
        default_year = int(years[0]) if years else None
        for number, sentence in self.sentences:
            if "报名" not in sentence:
                continue
            match = DATE_RANGE_RE.search(sentence)
            if not match:
                continue
            span = self.date_span(match, default_year)
            if span is None:
                continue
            count = weekdays_between(*span)
            if count < 5:
                self.add("PSN-006", number, match.group(0),
                         f"报名起止按周一至周五计算只有 {count} 个工作日",
                         "事业单位按人社部发〔2024〕57号，报名时间不得少于5个工作日、公告发布至报名结束不得少于7个工作日；"
                         "国企按本企业和上级规定；本脚本未扣节假日")
                return

    # PSN-007 ---------------------------------------------------------------
    def check_absolute(self) -> None:
        count = 0
        for number, sentence in self.sentences:
            match = ABS_RE.search(sentence)
            if not match or SOURCE_RE.search(sentence):
                continue
            self.add("PSN-007", number, sentence,
                     f"“{match.group(0)}”是绝对化评价，同句没有出处",
                     "写明出处（哪个部门、哪份通报、哪年评定），用户给不出的删去或标【待核实：排名出处】")
            count += 1
            if count >= MAX_PER_RULE:
                return

    # PSN-008 ---------------------------------------------------------------
    def check_out_of_scope(self) -> None:
        count = 0
        for number, text in self.body:
            cleaned = OUT_EXEMPT_RE.sub("", text)
            match = OUT_RE.search(cleaned)
            if not match:
                continue
            self.add("PSN-008", number, text,
                     f"出现“{match.group(0)}”，考察谈话、政审、档案审核、处分决定不在本包范围",
                     "删去这部分内容，由组织人事部门、纪检监察机关按规定办理；现实表现材料写“未受过处分”这类事实陈述的不算")
            count += 1
            if count >= MAX_PER_RULE:
                return

    def run(self) -> None:
        steps = (
            ("PSN-001", self.check_gs_elements),
            ("PSN-002", self.check_gs_days),
            ("PSN-003", self.check_votes),
            ("PSN-004", self.check_privacy),
            ("PSN-005", self.check_grade),
            ("PSN-006", self.check_zp_elements),
            ("PSN-007", self.check_absolute),
            ("PSN-008", self.check_out_of_scope),
        )
        for rule_id, func in steps:
            if self.applies(rule_id):
                func()
        order = {lv: i for i, lv in enumerate(LEVELS)}
        self.issues.sort(key=lambda i: (order[i["level"]], i["line"] or 0, i["id"]))


def check_file(path: Path, kind: Optional[str] = None, ref: Optional[Path] = None) -> Dict[str, Any]:
    lines, notes = read_lines(path)
    body, note_line = body_lines(lines)
    if not body:
        raise InputError("正文为空（【起草说明】之前没有内容）")
    ref_text = ""
    if ref is not None:
        ref_lines, ref_notes = read_lines(ref)
        notes.extend(ref_notes)
        ref_text = "\n".join(t for _n, t in ref_lines)
    head = "\n".join(text for _n, text in body[1:5])
    detected, source = detect_kind(body[0][1], head, kind)
    checker = Checker(body, detected, ref_text)
    checker.run()
    all_notes = list(notes)
    if note_line is not None:
        all_notes.append(f"第 {note_line} 行为【起草说明】，其后内容未检查。")
    if detected == "其他":
        all_notes.append("没有从标题认出文书类型，只执行了不限类型的规则；可用 --kind 指定。")
    if detected == "考察材料":
        all_notes.append("本包对考察材料只给结构卡，不代写正文；正文由考察组按掌握的情况撰写。")
    all_notes.append("本脚本只做提示，不判断事迹是否属实、等次是否恰当、人选是否合适；公示期按周一至周五计，"
                     "未扣节假日。脚本会漏报，请按 references/review-addon.md 第一部分再人工过一遍；"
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
    out = [f"组织人事外围文书专检规则清单（共 {len(RULES)} 条，只做提示，逐条人工判断）："]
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
        prog="personnel_check.py",
        description="组织人事外围文书体检：任前公示要素和公示期、范围外的票数测评数据、个人敏感信息、"
                    "优秀等次来源、招聘公告要素、绝对化评价、考察谈话和政审等越界内容。",
        epilog="退出码：0 正常；1 使用 --strict 且存在 P0；2 输入错误。只做提示，不替组织人事部门下结论。",
    )
    parser.add_argument("file", nargs="?", help="要检查的文件（.txt、.md、.docx），读到单独一行的【起草说明】为止")
    parser.add_argument("--kind", choices=KINDS, help="文书类型；不填时从标题和开头几行推断")
    parser.add_argument("--ref", help="用户提供的原始材料（.txt、.md、.docx）；材料里写了优秀等次的，PSN-005 不报")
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
        result = check_file(Path(args.file), args.kind, Path(args.ref) if args.ref else None)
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
