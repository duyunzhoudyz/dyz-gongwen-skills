#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""群团文书体检（gongwen-quntuan，本版只管工会和团支部）。

适用于职代会筹备工作方案、职工代表提案征集通知和提案处理情况报告、集体协商要约书、
劳动竞赛方案、困难职工帮扶公示，以及团支部组织生活会、主题团日、团员教育评议的方案和空白记录表。
共 6 条规则（QTN-001 至 QTN-006），只做提示：
1. 困难职工帮扶公示缺公示期（起止日期或天数），或缺监督电话等反映渠道；
2. 出现身份证号、手机号、银行卡号、详细住址（P0；联系方式一行的手机号和病名、残疾、婚姻、宗教等信息报 P1）；
3. 集体协商要约书缺回应期限，或缺协商事项；
4. 职代会提案处理情况报告（提案答复）缺办理结果，或缺承办（责任）部门；
5. 团支部组织生活会、主题团日、团员教育评议的方案和记录里出现“一致同意”“实到×人”“评议等次为优秀”等已发生的留痕表述；
6. 传入 --ref（用户材料）时，正文里的金额、人数、百分比在材料里找不到的，提示核对。

原则：规则只增不减，除个人信息外一律 P1，宁可提示不沉默；每条都要人工判断，脚本没报不等于没有问题。
帮扶对象和金额、评议等次、提案是否立案、协商结果由工会、团组织和单位按程序确定，本脚本不判断。

用法：
    python scripts/quntuan_check.py <文件> [--kind 类型] [--ref 用户材料] [--json] [--strict]
    python scripts/quntuan_check.py --list-rules [--json]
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
KINDS = ("职代会方案", "提案征集", "提案答复", "协商要约", "劳动竞赛", "帮扶公示", "团支部方案", "团支部记录", "其他")
LEVELS = ("P0", "P1", "P2")
ALL = "全部"

BASIS_BF = ("references/redlines.md 第七条（公示期和监督渠道写全，期限按本地工会规定由用户提供）；"
            "references/templates/kunnan-bangfu.md 要素表")
BASIS_PRIVACY = "references/redlines.md 第五条；《中华人民共和国个人信息保护法》第二十八条（敏感个人信息）、第二十九条（单独同意）"
BASIS_YY = ("《集体合同规定》（劳动和社会保障部令第22号）第三十二条（以书面形式提出协商要求，另一方收到之日起20日内书面回应）、"
            "第八条（可协商的事项）")
BASIS_TA = ("《企业民主管理规定》（总工发〔2012〕12号）第二十二条第（五）项（向职工代表大会报告提案的办理情况）；"
            "references/templates/zhidaihui-tian.md")
BASIS_TRACE = ("references/redlines.md 第二条（记录类只出空白表和填写说明，不代写已开展、已发言、已表决的留痕内容）；"
               "《中国共产主义青年团支部工作条例（试行）》第十七条（评议等次由团支部建议、报上级团委批准）")
BASIS_NUM = "references/redlines.md 第三条（金额、标准、人数、增幅只用用户给的）"

# 规则表：(编号, 级别, 类别, 适用类型, 说明, 依据)
RULES: Tuple[Tuple[str, str, str, Tuple[str, ...], str, str], ...] = (
    ("QTN-001", "P1", "公示要素", ("帮扶公示",),
     "困难职工帮扶公示缺公示期（起止日期或天数），或缺监督电话、来信地址、意见箱等反映渠道", BASIS_BF),
    ("QTN-002", "P0", "个人信息", (ALL,),
     "出现身份证号、手机号、银行卡号、详细住址（联系方式一行的手机号、单位来信或办公地址，病名、残疾、婚姻、宗教、特定身份等信息降为 P1）",
     BASIS_PRIVACY),
    ("QTN-003", "P1", "要约要素", ("协商要约",),
     "集体协商要约书缺回应期限，或缺协商事项（议题）", BASIS_YY),
    ("QTN-004", "P1", "提案办理", ("提案答复",),
     "提案处理情况报告（提案答复）缺办理结果，或缺承办（责任）部门", BASIS_TA),
    ("QTN-005", "P1", "留痕表述", ("团支部方案", "团支部记录"),
     "团支部方案、记录里出现“一致同意”“实到×人”“评议等次为优秀”“作了发言”等已发生的留痕表述", BASIS_TRACE),
    ("QTN-006", "P1", "数字核对", (ALL,),
     "传入 --ref 时，正文里的金额、人数、百分比在用户材料里找不到", BASIS_NUM),
)
RULE_INDEX = {rule[0]: rule for rule in RULES}

DRAFT_NOTE_RE = re.compile(r"^\s*【起草说明】\s*$")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？；!?;])")
MAX_PER_RULE = 3
MAX_NUM_ISSUES = 5

# QTN-001
_DATE = r"\d{1,2}\s*月\s*\d{1,2}\s*日"
PERIOD_RE = re.compile(
    _DATE + r"[^。；;\n]{0,16}?(?:至|到|～|~|—|－|-)\s*(?:\d{4}\s*年\s*)?" + _DATE + r"|"
    # 天数口径：“公示期为5个工作日”“自12月15日起公示5个工作日”“公示7天”；
    # 间隔里不跨数字、数字前不能紧接“月”或数字，免得把“公示时间：12月15日”这类单个日期当成公示期
    r"公示(?:期|时间)?[^。；;\n\d]{0,8}?(?<![月\d一二三四五六七八九十])(?:\d{1,3}|[一二三四五六七八九十]{1,3})\s*个?(?:工作日|天|日)|"
    r"【待补：[^】]*公示[^】]*】")
CHANNEL_RE = re.compile(
    r"(?:监督|举报|受理|咨询|联系|投诉)电话|电话[:：]|意见箱|信箱|邮箱|来信|来访|"
    r"【待补：[^】]*(?:电话|渠道|方式|地址)[^】]*】")
# QTN-002
MOBILE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
IDCARD_RE = re.compile(r"(?<![0-9A-Za-z])[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]"
                       r"(?![0-9A-Za-z])")
BANK_RE = re.compile(r"(?:银行卡|卡号|账号|帐号|账户|帐户)[^\d\n]{0,8}(\d[\d ]{11,22}\d)")
ADDRESS_RE = re.compile(
    r"\d+\s*(?:号楼|幢|栋|座)[^，。；\n]{0,6}?\d+\s*(?:单元|室|号|户)|\d+\s*单元[^，。；\n]{0,4}?\d+\s*(?:室|号|户)|"
    r"(?:路|街|巷|弄|里)\s*\d+\s*号[^，。；\n]{0,6}?\d+\s*(?:室|户|单元)|"
    # 村民小组门牌；“1组2号工位”“3组5号选手”是竞赛编组，不算住址
    r"\d+\s*组\s*\d+\s*号(?!\s*(?:工位|选手|机台|赛位|赛道|展位|座位|桌|参赛))")
ADDRESS_LABEL_RE = re.compile(r"(?:家庭|户籍|居住|现)(?:住址|地址)\s*[:：]\s*(?!【)\S{4,}")
# 单位地址的语境：帮扶公示本来就要写来信地址。整行有“来信地址”等标签，或命中处连同其前 8 字内有工会、办公室等，
# 降为 P1 提示核对；同一行出现家庭住址字样的仍报 P0。
OFFICE_ADDR_LABEL_RE = re.compile(r"(?:来信|通讯|通信|办公|联系|受理|来访|邮寄)地址")
OFFICE_ADDR_NEAR_RE = re.compile(r"工会|受理|办公室|办公楼|会议室|机关|服务中心|服务站")
HOME_ADDR_RE = re.compile(r"家庭|户籍|现住|居住|家住|住在|住址")
SENSITIVE_RE = re.compile(
    r"病史|确诊|罹患|身患|患有|癌症?(?!变)|肿瘤|尿毒症|白血病|透析|脑梗|中风(?!险|采)|"
    # “系统瘫痪”“交通瘫痪”不是健康信息
    r"(?<!系统|交通|网络|通信|通讯|电网|服务|平台|运输|物流|生产|供电|供水|设备|机器|业务|管理|组织|工作)瘫痪|"
    r"精神(?:疾病|障碍|病)|抑郁症|艾滋|传染病|"
    r"残疾等级|[一二三四]级(?:伤)?残疾?|婚姻状况|离异|离婚|丧偶|宗教信仰|信仰[^，。；\n]{0,4}?教|服刑|刑满释放|吸毒")
CONTACT_LINE_RE = re.compile(r"联系人|联系电话|联系方式|咨询电话|监督电话|受理电话|举报电话|电话[:：]")
# QTN-003
_CN_OR_NUM = r"(?:\d{1,3}|[一二三四五六七八九十]{1,3})"
REPLY_RE = re.compile(
    rf"{_CN_OR_NUM}\s*(?:个工作日|日|天)内[^。；\n]{{0,24}}?(?:回应|答复|回复|函复)|"
    rf"(?:回应|答复|回复|函复)[^。；\n]{{0,24}}?{_CN_OR_NUM}\s*(?:个工作日|日|天)内|"
    r"收到[^。；\n]{0,12}?之日起[^。；\n]{0,12}?日内|【待补：[^】]*(?:回应|答复|期限)[^】]*】")
TOPIC_RE = re.compile(
    r"协商(?:事项|内容|议题)|(?:劳动报酬|工资|工作时间|休息休假|劳动安全|补充保险|福利|女职工|未成年工|职业技能培训|"
    r"劳动合同管理|奖惩|裁员)|【待补：[^】]*(?:事项|议题|内容)[^】]*】")
# QTN-004
RESULT_RE = re.compile(
    r"办理(?:结果|意见)|答复(?:意见|如下)|处理(?:结果|意见)|已(?:解决|落实|完成|办结|采纳|实施)|正在(?:办理|落实|推进)|"
    r"列入[^。；\n]{0,10}?计划|暂不具备|暂缓|不予立案|留作参考|作为参考|并案|转为(?:意见|建议)|【待补：[^】]*(?:结果|进展|意见)[^】]*】")
DEPT_RE = re.compile(
    r"(?:承办|责任|牵头|主办|协办|办理)(?:部门|单位|科室|处室)|责任人|【待补：[^】]*(?:部门|单位|责任)[^】]*】")
# QTN-005
TRACE_RE = re.compile(
    r"(?:顺利|圆满|胜利)(?:召开|完成|结束|举行)|已(?:经)?(?:召开|开展|完成|举行)|会议(?:一致)?认为|一致(?:同意|通过|认为|表示)|"
    r"全票通过|(?:赞成|同意|反对|弃权)\s*\d+\s*票|\d+\s*票|(?:应到|实到|参会|出席)[^，。；\n]{0,4}?\d+\s*(?:人|名)|"
    r"(?:评议|测评)?等次(?:为|是|：|:)\s*(?:优秀|合格|基本合格|不合格)|被评(?:议)?为\s*(?:优秀|合格|基本合格|不合格)|"
    r"(?:作|进行)了(?:发言|表态|点评|总结|自我批评)|(?:发言|点评)(?:中)?(?:指出|表示|认为|强调)|"
    r"(?:大家|团员们|与会人员)(?:纷纷|均)?表示")
TRACE_EXEMPT_RE = re.compile(r"不得|不要|不写|不预填|禁止|勿|严禁|避免|不能|不代写|【待补")
# 说明性写法不算留痕：列举等次名称（“优秀、合格、基本合格、不合格四个等次”）只豁免等次类命中；
# “限投1票”“计划参会30人”等前瞻性说法只豁免带数字的票数、人数类命中
TRACE_ENUM_RE = re.compile(
    r"(?:优秀|合格|基本合格|不合格)\s*[、和及或/]\s*(?:优秀|合格|基本合格|不合格)|[两三四五2-5]\s*个?等次")
TRACE_PLAN_RE = re.compile(r"限投|最多投|每人(?:可|限)?投|计划|拟|预计|预定")
# QTN-006
NUM_TOKEN_RE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:万元|元)|\d+(?:\.\d+)?\s*(?:%|％)|\d+\s*(?:名|人|户|个班组|个车间)(?![次民])")

PARTY_TITLE_RE = re.compile(r"党支部|党总支|党委|党小组|三会一课|党员")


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
        lines = [p.text for p in document.paragraphs]
        for table in document.tables:  # 空白表多在表格里，逐行拼接单元格
            for row in table.rows:
                lines.append("｜".join(cell.text for cell in row.cells))
        return [(i, t) for i, t in enumerate(lines, start=1)], notes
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


def normalize_number(token: str) -> str:
    """去掉空白、千分位逗号，全角百分号统一为半角。"""
    return re.sub(r"[\s,，]", "", token).replace("％", "%")


# ---------------------------------------------------------------------------
# 判断类型
# ---------------------------------------------------------------------------

def detect_kind(title: str, head: str, explicit: Optional[str]) -> Tuple[str, str]:
    """先看标题，再看开头几行。"""
    if explicit:
        return explicit, "参数"
    for text, source in ((title, "标题推断"), (head, "开头推断")):
        if re.search(r"提案", text):
            if re.search(r"征集", text):
                return "提案征集", source
            if re.search(r"答复|办理|处理|落实", text):
                return "提案答复", source
        if re.search(r"要约|集体协商(?:要求|建议)书|协商要求书", text):
            return "协商要约", source
        if re.search(r"(?:帮扶|困难职工|救助|慰问|送温暖|助学|金秋|补助)[^。\n]{0,16}公示|"
                     r"公示[^。\n]{0,10}(?:帮扶|困难职工|送温暖|助学|救助|补助|慰问)", text):
            return "帮扶公示", source
        if re.search(r"(?:劳动|技能|岗位)竞赛|比武|立功竞赛", text):
            return "劳动竞赛", source
        if re.search(r"职工代表大会|职代会|会员代表大会", text):
            return "职代会方案", source
        if re.search(r"团支部|团员|主题团日|团日|团小组|团委", text) and not re.search(r"党支部|党员大会", text):
            if re.search(r"记录|登记表|评议表|测评表|签到|汇总表", text):
                return "团支部记录", source
            return "团支部方案", source
    return "其他", "默认"


# ---------------------------------------------------------------------------
# 检查
# ---------------------------------------------------------------------------

class Checker:
    def __init__(self, body: List[Tuple[int, str]], kind: str, ref_text: Optional[str] = None) -> None:
        self.body = body
        self.kind = kind
        self.ref_text = ref_text
        self.issues: List[Dict[str, Any]] = []
        self.notes: List[str] = []
        self.title = body[0][1] if body else ""
        self.full_text = "\n".join(text for _n, text in body)
        self.rest_text = "\n".join(text for _n, text in body[1:])  # 不含标题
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

    def note_truncated(self, rule_id: str, total: int, cap: int) -> None:
        """超过上限只列前 cap 处，在最后一条和提示里写明另有几处。"""
        if total <= cap:
            return
        hidden = total - cap
        last = next(i for i in reversed(self.issues) if i["id"] == rule_id)
        last["message"] += f"（另有 {hidden} 处未列出）"
        self.notes.append(f"{rule_id} 只列出前 {cap} 处，另有 {hidden} 处未列出，请全文检索后逐处核对。")

    # QTN-001 ---------------------------------------------------------------
    def check_bf_elements(self) -> None:
        text = self.full_text
        if not PERIOD_RE.search(text):
            self.add("QTN-001", None, self.title,
                     "没有找到公示期（“×月×日至×月×日”或“公示期为×个工作日”）",
                     "写明公示期起止日期；公示期长短按本地工会规定，用户没给的写【待补：公示期起止日期（按本地工会规定）】")
        if not CHANNEL_RE.search(text):
            self.add("QTN-001", None, self.title,
                     "没有找到监督电话、来信地址、意见箱等反映渠道",
                     "写明受理单位和监督电话（办公座机）、来信地址；用户没给的写【待补：监督电话和受理部门】")

    # QTN-002 ---------------------------------------------------------------
    def check_privacy(self) -> None:
        for number, text in self.body:
            for match in IDCARD_RE.finditer(text):
                self.add("QTN-002", number, match.group(0)[:6] + "************",
                         "正文出现身份证号", "删去；公示、方案、记录都不需要写证件号，核对身份由工会在内部台账完成")
            masked = IDCARD_RE.sub("", text)
            for match in BANK_RE.finditer(masked):
                digits = re.sub(r"\s", "", match.group(1))
                self.add("QTN-002", number, digits[:4] + "****" + digits[-4:],
                         "正文出现银行卡号或账号", "删去；发放账户只留在工会内部台账，不进公示")
            masked = BANK_RE.sub("", masked)
            for match in MOBILE_RE.finditer(masked):
                shown = match.group(0)[:3] + "****" + match.group(0)[7:]
                if CONTACT_LINE_RE.search(text):
                    self.add("QTN-002", number, shown,
                             "联系方式一行出现手机号，请核对是不是工会的办公联系方式",
                             "公示、通知对外一般留办公座机；个人手机号删去", level="P1")
                else:
                    self.add("QTN-002", number, shown, "正文出现手机号", "删去，或改写为“138****0000”")
            for match in ADDRESS_RE.finditer(text):
                near = text[max(0, match.start() - 8):match.end()]
                if not HOME_ADDR_RE.search(text) and (OFFICE_ADDR_LABEL_RE.search(text)
                                                      or OFFICE_ADDR_NEAR_RE.search(near)):
                    self.add("QTN-002", number, match.group(0),
                             "出现带房间号的地址，请核对是不是工会或单位的来信、办公地址",
                             "工会受理来信的地址可以写；个人住址删去", level="P1")
                    continue
                self.add("QTN-002", number, match.group(0),
                         "正文出现详细住址（楼栋、单元、门牌）", "删去；帮扶公示写到所在部门（车间、科室）即可")
            for match in ADDRESS_LABEL_RE.finditer(text):
                self.add("QTN-002", number, match.group(0)[:12],
                         "正文出现家庭住址", "公示、方案、记录不写家庭住址，删去")
            match = SENSITIVE_RE.search(text)
            if match:
                self.add("QTN-002", number, text,
                         f"出现“{match.group(0)}”，涉及健康、婚姻、宗教、特定身份等个人隐私（医疗健康、宗教信仰、特定身份属于敏感个人信息）",
                         "帮扶公示的致困原因写到“因病”“因残”“因灾”一类类别，不写病名和残疾等级；"
                         "确需写的，提示工会核对本人是否单独同意和本地规定", level="P1")

    # QTN-003 ---------------------------------------------------------------
    def check_yy_elements(self) -> None:
        missing = []
        if not REPLY_RE.search(self.full_text):
            missing.append("回应期限")
        if not TOPIC_RE.search(self.full_text):
            missing.append("协商事项")
        if missing:
            self.add("QTN-003", None, self.title,
                     "集体协商要约书缺" + "、".join(missing),
                     "写明拟协商的事项（如劳动报酬、工作时间、休息休假等，照工会确定的议题写），并写明请对方自收到之日起20日内"
                     "以书面形式回应（《集体合同规定》第三十二条）；没定的标【待补】")

    # QTN-004 ---------------------------------------------------------------
    def check_ta_elements(self) -> None:
        missing = []
        if not RESULT_RE.search(self.rest_text):
            missing.append("办理结果")
        if not DEPT_RE.search(self.rest_text):
            missing.append("承办（责任）部门")
        if missing:
            self.add("QTN-004", None, self.title,
                     "提案处理情况报告（提案答复）缺" + "、".join(missing),
                     "逐件写明：提案编号和案由、承办部门、办理结果（已解决、正在办理、列入计划、暂不具备条件并说明理由）；"
                     "承办部门和办理结果只照用户给的写，没有的标【待补】")

    # QTN-005 ---------------------------------------------------------------
    @staticmethod
    def _trace_benign(match: "re.Match[str]", sentence: str) -> bool:
        text = match.group(0)
        if re.search(r"\d", text) and TRACE_PLAN_RE.search(sentence):
            return True
        if re.search(r"等次|被评", text) and TRACE_ENUM_RE.search(sentence):
            return True
        return False

    def check_trace(self) -> None:
        count = 0
        for number, sentence in self.sentences:
            if TRACE_EXEMPT_RE.search(sentence):
                continue
            match = next((m for m in TRACE_RE.finditer(sentence) if not self._trace_benign(m, sentence)), None)
            if match is None:
                continue
            count += 1
            if count > MAX_PER_RULE:
                continue
            self.add("QTN-005", number, sentence,
                     f"出现“{match.group(0)}”，像是已开展、已发言、已表决的留痕内容",
                     "方案写将要做什么，记录表只留空栏，由记录人按会上实际情况填写；评议等次由团支部建议、报上级团委批准，"
                     "不预填")
        self.note_truncated("QTN-005", count, MAX_PER_RULE)

    # QTN-006 ---------------------------------------------------------------
    def check_numbers(self) -> None:
        if self.ref_text is None:
            return
        ref = normalize_number(self.ref_text)
        seen = set()
        count = 0
        for number, text in self.body:
            cleaned = re.sub(r"【[^】]*】", "", text)
            for match in NUM_TOKEN_RE.finditer(cleaned):
                token = normalize_number(match.group(0))
                if token in seen:
                    continue
                seen.add(token)
                # 前面不能紧接数字或小数点：“500元”不能被材料里的“1500元”、“5人”不能被“15人”吃掉
                if re.search(r"(?<![\d.])" + re.escape(token), ref):
                    continue
                count += 1
                if count > MAX_NUM_ISSUES:
                    continue
                self.add("QTN-006", number, match.group(0),
                         f"“{match.group(0)}”在用户材料里没有找到",
                         "核对来源；金额、标准、人数只用工会和单位给的，找不到出处的改为【待补】")
        self.note_truncated("QTN-006", count, MAX_NUM_ISSUES)

    def run(self) -> None:
        steps = (
            ("QTN-001", self.check_bf_elements),
            ("QTN-002", self.check_privacy),
            ("QTN-003", self.check_yy_elements),
            ("QTN-004", self.check_ta_elements),
            ("QTN-005", self.check_trace),
            ("QTN-006", self.check_numbers),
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
    ref_text: Optional[str] = None
    if ref is not None:
        ref_lines, ref_notes = read_lines(ref)
        notes.extend(ref_notes)
        ref_text = "\n".join(t for _n, t in ref_lines)
    head = "\n".join(text for _n, text in body[1:5])
    detected, source = detect_kind(body[0][1], head, kind)
    checker = Checker(body, detected, ref_text)
    checker.run()
    all_notes = list(notes) + checker.notes
    if note_line is not None:
        all_notes.append(f"第 {note_line} 行为【起草说明】，其后内容未检查。")
    if detected == "其他":
        all_notes.append("没有从标题认出文书类型，只执行了不限类型的规则；可用 --kind 指定。")
        if PARTY_TITLE_RE.search(body[0][1]):
            all_notes.append("标题像是党组织的材料，党支部组织生活会、三会一课、党员评议交 gongwen-party。")
    if ref_text is None:
        all_notes.append("没有传 --ref，QTN-006（金额、人数核对）未执行；传入用户材料后可核对数字来源。")
    all_notes.append("本脚本只做提示，不判断帮扶对象和金额是否恰当、评议等次是否合适、提案是否该立案；"
                     "公示期长短按本地工会规定，脚本只查有没有写。脚本会漏报，请按 references/review-addon.md 第一部分再人工过一遍；"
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
    out = [f"群团文书专检规则清单（共 {len(RULES)} 条，只做提示，逐条人工判断）："]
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
        prog="quntuan_check.py",
        description="群团文书体检（工会、团支部）：帮扶公示的公示期和监督渠道、个人敏感信息、集体协商要约书的回应期限和协商事项、"
                    "提案办理结果和承办部门、团支部方案和记录里的留痕表述、金额人数来源。",
        epilog="退出码：0 正常；1 使用 --strict 且存在 P0；2 输入错误。只做提示，不替工会、团组织下结论。",
    )
    parser.add_argument("file", nargs="?", help="要检查的文件（.txt、.md、.docx），读到单独一行的【起草说明】为止")
    parser.add_argument("--kind", choices=KINDS, help="文书类型；不填时从标题和开头几行推断")
    parser.add_argument("--ref", help="用户提供的原始材料（.txt、.md、.docx）；传入后核对正文里的金额、人数、百分比（QTN-006）")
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
