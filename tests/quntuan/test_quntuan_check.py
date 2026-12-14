# -*- coding: utf-8 -*-
"""skills/gongwen-quntuan/scripts/quntuan_check.py 的单元测试。

运行：python -m unittest discover -s tests/quntuan -t .
每条规则（QTN-001 至 QTN-006）至少一个命中用例和一个不命中用例；
另测 --list-rules 条数与规则表一致、--json 可解析、--strict 退出码、输入错误退出码、类型推断、--ref，
以及 tests/quntuan/specimens/ 下成对的必过、必错标本。
"""
from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "skills" / "gongwen-quntuan" / "scripts"
SPECIMENS = Path(__file__).resolve().parent / "specimens"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import quntuan_check  # noqa: E402


# ---------------------------------------------------------------------------
# 标本文本（虚构单位、虚构人名）
# ---------------------------------------------------------------------------

PASS_BF = """困难职工帮扶对象公示

　　经分工会推荐、工会委员会研究，拟对以下2名职工给予帮扶，现予公示：
　　一、周某，机修车间，因病致困，拟帮扶2500元。
　　二、吴某，后勤科，因灾致困，拟帮扶1800元。
　　公示时间：2027年1月11日至1月15日。
　　监督电话：0731-84000000（工会办公室）。

某机械厂工会委员会
2027年1月11日
"""

PASS_YY = """关于开展工资集体协商的要约书

某电缆有限公司：
　　公司工会代表全体职工，向公司提出开展工资集体协商的要求。
　　一、协商事项：年度工资调整办法、津贴补贴标准。
　　二、请公司自收到本要约书之日起20日内以书面形式回应。

某电缆有限公司工会委员会
"""

PASS_TA = """关于第三届职代会第二次会议提案处理情况的报告

　　本次会议共收到提案6件，经提案工作委员会审查，立案4件。
　　1号提案：关于增设职工休息室。承办部门：后勤保障部。办理结果：已落实，于三季度投入使用。
　　2号提案：关于调整夜班补贴。承办部门：人力资源部。办理结果：列入明年工资集体协商议题。
"""

PASS_TD = """某中学团支部2027年3月主题团日活动方案

　　一、活动主题：学雷锋志愿服务。
　　二、活动时间：3月第二周周五下午。
　　三、参加人员：本支部全体团员。
　　四、活动安排：集中学习、社区志愿服务、交流分享。
　　五、注意事项：记录表由记录人按实际情况填写，不预填“一致同意”等内容。
"""


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="quntuan_check_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, text: str, name: str = "正文.txt") -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, text: str, kind=None, ref: str = None) -> dict:
        ref_path = self.write(ref, "材料.txt") if ref is not None else None
        return quntuan_check.check_file(self.write(text), kind, ref_path)

    def ids(self, text: str, kind=None, ref: str = None) -> list:
        return [i["id"] for i in self.check(text, kind, ref)["issues"]]

    def found(self, rule: str, text: str, kind=None, ref: str = None) -> list:
        return [i for i in self.check(text, kind, ref)["issues"] if i["id"] == rule]

    def run_main(self, *args: str):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = quntuan_check.main(list(args))
        return code, out.getvalue(), err.getvalue()


class PassSpecimenTest(Base):
    def test_pass_texts_clean(self) -> None:
        for text in (PASS_BF, PASS_YY, PASS_TA, PASS_TD):
            result = self.check(text)
            self.assertEqual(result["issues"], [], msg=f"{result['kind']}：{result['issues']}")

    def test_kind_detection(self) -> None:
        self.assertEqual(self.check(PASS_BF)["kind"], "帮扶公示")
        self.assertEqual(self.check(PASS_YY)["kind"], "协商要约")
        self.assertEqual(self.check(PASS_TA)["kind"], "提案答复")
        self.assertEqual(self.check(PASS_TD)["kind"], "团支部方案")
        self.assertEqual(self.check("关于征集职工代表提案的通知\n\n正文。")["kind"], "提案征集")
        self.assertEqual(self.check("第三届职工代表大会第二次会议筹备工作方案\n\n正文。")["kind"], "职代会方案")
        self.assertEqual(self.check("2027年一线班组劳动竞赛方案\n\n正文。")["kind"], "劳动竞赛")
        self.assertEqual(self.check("团支部组织生活会记录表\n\n正文。")["kind"], "团支部记录")
        self.assertEqual(self.check("团员教育评议工作方案\n\n正文。")["kind"], "团支部方案")
        self.assertEqual(self.check("工作情况\n\n正文。")["kind"], "其他")

    def test_party_title_note(self) -> None:
        result = self.check("党支部组织生活会方案\n\n正文。")
        self.assertEqual(result["kind"], "其他")
        self.assertTrue(any("gongwen-party" in n for n in result["notes"]))


class RuleTest(Base):
    # QTN-001
    def test_001_hit_missing_period(self) -> None:
        found = self.found("QTN-001", PASS_BF.replace("　　公示时间：2027年1月11日至1月15日。\n", ""))
        self.assertTrue(found)
        self.assertIn("公示期", found[0]["message"])

    def test_001_hit_missing_channel(self) -> None:
        found = self.found("QTN-001", PASS_BF.replace("　　监督电话：0731-84000000（工会办公室）。\n", ""))
        self.assertTrue(found)
        self.assertIn("渠道", found[0]["message"])

    def test_001_no_hit(self) -> None:
        self.assertNotIn("QTN-001", self.ids(PASS_BF))
        text = PASS_BF.replace("2027年1月11日至1月15日", "【待补：公示期起止日期（按本地工会规定）】")
        self.assertNotIn("QTN-001", self.ids(text))
        text = PASS_BF.replace("公示时间：2027年1月11日至1月15日", "公示期为5个工作日")
        self.assertNotIn("QTN-001", self.ids(text))
        # 不是帮扶公示的不查
        self.assertNotIn("QTN-001", self.ids(PASS_YY))

    # QTN-002
    def test_002_hit_p0(self) -> None:
        text = PASS_BF.replace("周某，机修车间，", "周某，身份证号110101199003071234，手机13912345678，银行卡号6222 0212 0200 1234 567，")
        found = self.found("QTN-002", text)
        messages = " ".join(i["message"] for i in found)
        self.assertIn("身份证号", messages)
        self.assertIn("手机号", messages)
        self.assertIn("银行卡号", messages)
        self.assertTrue(all(i["level"] == "P0" for i in found))
        self.assertTrue(all("13912345678" not in i["excerpt"] and "110101199003071234" not in i["excerpt"] for i in found))

    def test_002_hit_address_and_health(self) -> None:
        text = PASS_BF.replace("周某，机修车间，因病致困，", "周某，家庭住址：某县城关镇桂花路18号，罹患肿瘤，")
        found = self.found("QTN-002", text)
        levels = {i["level"] for i in found}
        self.assertIn("P0", levels)
        self.assertIn("P1", levels)
        self.assertIn("QTN-002", self.ids(PASS_BF.replace("机修车间", "某小区5栋2单元301室")))

    def test_002_contact_line_p1(self) -> None:
        found = self.found("QTN-002", PASS_BF.replace("0731-84000000", "13900001111"))
        self.assertTrue(found)
        self.assertEqual(found[0]["level"], "P1")

    def test_002_no_hit(self) -> None:
        self.assertNotIn("QTN-002", self.ids(PASS_BF))
        self.assertNotIn("QTN-002", self.ids(PASS_YY))
        self.assertNotIn("QTN-002", self.ids(PASS_BF.replace("因病致困", "因病、因残致困")))

    # QTN-003
    def test_003_hit_missing_reply(self) -> None:
        found = self.found("QTN-003", PASS_YY.replace("　　二、请公司自收到本要约书之日起20日内以书面形式回应。\n", ""))
        self.assertTrue(found)
        self.assertIn("回应期限", found[0]["message"])

    def test_003_hit_missing_topic(self) -> None:
        text = """集体协商要约书

某公司：
　　公司工会代表全体职工，向公司提出开展集体协商的要求。
　　请公司自收到本要约书之日起20日内以书面形式回应。
"""
        found = self.found("QTN-003", text)
        self.assertTrue(found)
        self.assertIn("协商事项", found[0]["message"])

    def test_003_no_hit(self) -> None:
        self.assertNotIn("QTN-003", self.ids(PASS_YY))
        text = PASS_YY.replace("自收到本要约书之日起20日内以书面形式回应", "在【待补：回应期限】内书面回应")
        self.assertNotIn("QTN-003", self.ids(text))
        text = PASS_YY.replace("自收到本要约书之日起20日内以书面形式回应", "于二十日内书面答复")
        self.assertNotIn("QTN-003", self.ids(text))

    # QTN-004
    def test_004_hit_missing_result(self) -> None:
        text = """提案处理情况报告

　　1号提案：关于增设职工休息室。承办部门：后勤保障部。
"""
        found = self.found("QTN-004", text)
        self.assertTrue(found)
        self.assertIn("办理结果", found[0]["message"])

    def test_004_hit_missing_dept(self) -> None:
        text = """关于提案办理情况的报告

　　1号提案：关于增设职工休息室。办理结果：已落实。
"""
        found = self.found("QTN-004", text)
        self.assertTrue(found)
        self.assertIn("承办", found[0]["message"])

    def test_004_title_does_not_count(self) -> None:
        # 标题里的“办理情况”不能当作办理结果
        text = "关于提案办理结果的报告\n\n　　1号提案：关于增设职工休息室。承办部门：后勤保障部。\n"
        self.assertIn("QTN-004", self.ids(text))

    def test_004_no_hit(self) -> None:
        self.assertNotIn("QTN-004", self.ids(PASS_TA))
        text = "提案处理情况报告\n\n　　1号提案：承办部门：【待补：承办部门】。办理结果：【待补：办理结果】。\n"
        self.assertNotIn("QTN-004", self.ids(text))

    # QTN-005
    def test_005_hit(self) -> None:
        self.assertIn("QTN-005", self.ids("团支部组织生活会记录\n\n与会团员一致同意。\n"))
        self.assertIn("QTN-005", self.ids("团支部组织生活会记录\n\n应到12人，实到11人。\n"))
        self.assertIn("QTN-005", self.ids("团员教育评议登记表\n\n评议等次为优秀。\n"))
        self.assertIn("QTN-005", self.ids("主题团日活动记录\n\n活动顺利召开，书记作了总结。\n"))
        self.assertIn("QTN-005", self.ids(PASS_TD.replace("交流分享。", "交流分享。会议一致认为效果良好。")))

    def test_005_cap(self) -> None:
        text = "团支部组织生活会记录\n\n一致同意。一致通过。全票通过。顺利召开。\n"
        self.assertEqual(len(self.found("QTN-005", text)), 3)

    def test_005_no_hit(self) -> None:
        self.assertNotIn("QTN-005", self.ids(PASS_TD))
        self.assertNotIn("QTN-005", self.ids("团支部组织生活会记录表\n\n应到人数：　　实到人数：\n评议等次：□优秀　□合格\n"))
        # 不是团支部材料的不查
        self.assertNotIn("QTN-005", self.ids(PASS_TA.replace("立案4件。", "立案4件，与会代表一致同意。")))

    # QTN-006
    def test_006_hit_with_ref(self) -> None:
        found = self.found("QTN-006", PASS_BF, ref="周某，机修车间，因病，2500元。")
        values = [i["excerpt"] for i in found]
        self.assertIn("1800元", values)
        self.assertNotIn("2500元", values)

    def test_006_no_hit(self) -> None:
        # 不传 --ref 不执行
        self.assertNotIn("QTN-006", self.ids(PASS_BF))
        ref = "拟帮扶2名：周某2500元，吴某1,800元。"
        self.assertNotIn("QTN-006", self.ids(PASS_BF, ref=ref))
        text = PASS_BF.replace("1800元", "【待补：帮扶金额】")
        self.assertNotIn("QTN-006", self.ids(text, ref="周某2500元；2名"))


class ReviewFixTest(Base):
    """独立评审意见的回归用例（每条正反例）。"""

    # P1-1 单位来信地址降 P1；竞赛编组不算住址
    def test_002_office_address_p1(self) -> None:
        text = PASS_BF.replace("监督电话：0731-84000000（工会办公室）。",
                               "监督电话：0731-84000000；来信地址：贵阳市观山湖区长岭路100号工会办公室301室。")
        found = self.found("QTN-002", text)
        self.assertTrue(found)
        self.assertTrue(all(i["level"] == "P1" for i in found), found)
        # 没有地址标签，但命中处前 8 字内有工会
        text = PASS_BF.replace("监督电话：0731-84000000（工会办公室）。",
                               "监督电话：0731-84000000，市总工会服务中心长岭路100号2楼203室受理。")
        found = self.found("QTN-002", text)
        self.assertTrue(found)
        self.assertTrue(all(i["level"] == "P1" for i in found), found)

    def test_002_home_address_still_p0(self) -> None:
        found = self.found("QTN-002", PASS_BF.replace("机修车间", "家住某区幸福路12号3单元502室，工会办公室核实"))
        self.assertIn("P0", {i["level"] for i in found})
        found = self.found("QTN-002", PASS_BF.replace("机修车间", "某小区5栋2单元301室"))
        self.assertEqual({i["level"] for i in found}, {"P0"})
        found = self.found("QTN-002", PASS_BF.replace("机修车间", "某村3组12号"))
        self.assertEqual({i["level"] for i in found}, {"P0"})

    def test_002_contest_station_not_address(self) -> None:
        text = "2027年一线班组劳动竞赛方案\n\n　　比赛在A区1组2号工位进行，3组5号选手为替补，2组4号机台备用。\n"
        self.assertNotIn("QTN-002", self.ids(text))

    # P1-2 助学、送温暖公示认作帮扶公示
    def test_kind_aid_publicity(self) -> None:
        for title in ("金秋助学名单公示", "2026年春节送温暖对象公示", "困难职工补助发放公示"):
            result = self.check(title + "\n\n　　张某，机修车间，拟发放2000元。\n")
            self.assertEqual(result["kind"], "帮扶公示", title)
            self.assertIn("QTN-001", [i["id"] for i in result["issues"]], title)

    def test_kind_aid_not_publicity(self) -> None:
        self.assertEqual(self.check("金秋助学活动方案\n\n正文。")["kind"], "其他")
        self.assertEqual(self.check("关于开展送温暖活动的通知\n\n正文。")["kind"], "其他")

    # P1-3 --ref 数字前不能紧接数字或小数点
    BF_NUM = ("困难职工帮扶对象公示\n\n　　拟帮扶5人，每人帮扶金500元，占比5%。\n"
              "　　公示时间：1月11日至1月15日。监督电话：0731-84000000。\n")

    def test_006_no_substring_match(self) -> None:
        found = self.found("QTN-006", self.BF_NUM, ref="共15人，每人1500元，占比0.5%。")
        values = {i["excerpt"] for i in found}
        self.assertEqual(values, {"5人", "500元", "5%"})

    def test_006_exact_match_passes(self) -> None:
        self.assertNotIn("QTN-006", self.ids(self.BF_NUM, ref="共5人，每人500元，占比5%。"))
        self.assertNotIn("QTN-006", self.ids(self.BF_NUM, ref="名单：5人；标准：500元/人；5%。"))

    # P2-1 说明性文字不算留痕
    def test_005_explanatory_no_hit(self) -> None:
        text = ("团员教育评议工作方案\n\n　　评议等次为优秀、合格、基本合格、不合格四个等次。\n"
                "　　每名团员限投1票。\n　　计划参会团员30人。\n　　评议等次为合格和基本合格的，按程序报上级团委。\n")
        self.assertEqual(self.found("QTN-005", text), [])

    def test_005_explanatory_still_hit(self) -> None:
        self.assertIn("QTN-005", self.ids("团支部组织生活会记录\n\n计划参会30人，与会团员一致同意。\n"))
        self.assertIn("QTN-005", self.ids("团员教育评议记录\n\n经投票，赞成16票。\n"))
        self.assertIn("QTN-005", self.ids("团员教育评议记录\n\n张某评议等次为优秀。\n"))
        self.assertIn("QTN-005", self.ids("团员教育评议记录\n\n应到18人，实到17人。\n"))

    def test_005_truncation_note(self) -> None:
        text = "团支部组织生活会记录\n\n一致同意。一致通过。全票通过。顺利召开。圆满完成。\n"
        result = self.check(text)
        found = [i for i in result["issues"] if i["id"] == "QTN-005"]
        self.assertEqual(len(found), 3)
        self.assertTrue(any("另有 2 处未列出" in i["message"] for i in found))
        self.assertTrue(any("QTN-005" in n and "另有 2 处未列出" in n for n in result["notes"]))
        # 不超过上限的不加
        result = self.check("团支部组织生活会记录\n\n一致同意。一致通过。全票通过。\n")
        self.assertFalse(any("未列出" in i["message"] for i in result["issues"]))
        self.assertFalse(any("未列出" in n for n in result["notes"]))

    def test_006_truncation_note(self) -> None:
        text = "工作情况\n\n　　11元，12元，13元，14元，15元，16元，17元。\n"
        result = self.check(text, ref="无数字")
        found = [i for i in result["issues"] if i["id"] == "QTN-006"]
        self.assertEqual(len(found), 5)
        self.assertTrue(any("另有 2 处未列出" in n for n in result["notes"]))
        result = self.check("工作情况\n\n　　11元，12元。\n", ref="无数字")
        self.assertFalse(any("未列出" in n for n in result["notes"]))

    # P2-2 瘫痪、中风加语境
    def test_002_sensitive_context_no_hit(self) -> None:
        self.assertNotIn("QTN-002", self.ids("工作情况\n\n　　网络瘫痪两小时，系统瘫痪后恢复，属中风险事件，交通瘫痪。\n"))

    def test_002_sensitive_context_hit(self) -> None:
        for phrase in ("中风后行动不便", "长期瘫痪在床"):
            found = self.found("QTN-002", PASS_BF.replace("因病致困", phrase))
            self.assertTrue(found, phrase)
            self.assertEqual(found[0]["level"], "P1")

    # P2-3 公示期只写天数放行
    def test_001_period_days_only(self) -> None:
        old = "公示时间：2027年1月11日至1月15日"
        for new in ("自1月11日起公示5个工作日", "公示期为5个工作日", "公示7天", "公示期为五个工作日"):
            self.assertNotIn("QTN-001", self.ids(PASS_BF.replace(old, new)), new)

    def test_001_single_date_not_period(self) -> None:
        old = "公示时间：2027年1月11日至1月15日"
        for new in ("公示时间：1月11日", "公示时间：十二月十五日", "现予公示"):
            found = self.found("QTN-001", PASS_BF.replace(old, new))
            self.assertTrue(any("公示期" in i["message"] for i in found), new)


class SpecimenTest(Base):
    def run_file(self, name: str) -> dict:
        return quntuan_check.check_file(SPECIMENS / name)

    def test_pass_specimens(self) -> None:
        for name in ("必过-帮扶公示.txt", "必过-协商要约书.txt"):
            result = self.run_file(name)
            self.assertEqual(result["issues"], [], msg=f"{name}：{result['issues']}")

    def test_fail_bf(self) -> None:
        result = self.run_file("必错-帮扶公示.txt")
        ids = {i["id"] for i in result["issues"]}
        for rule in ("QTN-001", "QTN-002"):
            self.assertIn(rule, ids)
        self.assertGreater(result["summary"]["P0"], 0)

    def test_fail_record(self) -> None:
        ids = {i["id"] for i in self.run_file("必错-团员评议记录.txt")["issues"]}
        for rule in ("QTN-002", "QTN-005"):
            self.assertIn(rule, ids)


class CliTest(Base):
    def test_list_rules_count(self) -> None:
        code, out, _err = self.run_main("--list-rules")
        self.assertEqual(code, 0)
        listed = [line for line in out.splitlines() if line.startswith("QTN-")]
        self.assertEqual(len(listed), len(quntuan_check.RULES))
        self.assertLessEqual(len(listed), 6)
        basis_lines = [line for line in out.splitlines() if line.startswith("    依据：")]
        self.assertEqual(len(basis_lines), len(quntuan_check.RULES))

    def test_list_rules_json(self) -> None:
        code, out, _err = self.run_main("--list-rules", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual({r["id"] for r in data["rules"]}, {f"QTN-{n:03d}" for n in range(1, 7)})
        for rule in data["rules"]:
            self.assertIn(rule["level"], ("P0", "P1"))
            self.assertTrue(rule["basis"])

    def test_json_output(self) -> None:
        code, out, _err = self.run_main(str(self.write(PASS_BF)), "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        for key in ("file", "kind", "kind_source", "char_count", "summary", "issues", "notes", "version"):
            self.assertIn(key, data)

    def test_strict_exit(self) -> None:
        bad = self.write(PASS_BF.replace("机修车间", "手机13912345678"), "bad.txt")
        self.assertEqual(self.run_main(str(bad))[0], 0)
        self.assertEqual(self.run_main(str(bad), "--strict")[0], 1)
        self.assertEqual(self.run_main(str(self.write(PASS_BF, "good.txt")), "--strict")[0], 0)

    def test_input_errors(self) -> None:
        self.assertEqual(self.run_main(str(self.tmp / "不存在.txt"))[0], 2)
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main(str(self.write("x", "a.pdf")))[0], 2)
        self.assertEqual(self.run_main(str(self.write("x")), "--kind", "错误类型")[0], 2)
        self.assertEqual(self.run_main(str(self.write("【起草说明】\n说明。\n", "empty.txt")))[0], 2)
        self.assertEqual(self.run_main(str(self.write(PASS_BF)), "--ref", str(self.tmp / "无.txt"))[0], 2)

    def test_draft_note_ignored(self) -> None:
        text = PASS_BF + "【起草说明】\n联系人手机13912345678，身份证号110101199003071234。\n"
        self.assertEqual(self.check(text)["issues"], [])

    def test_kind_option(self) -> None:
        result = self.check("说明\n\n帮扶对象：张某。\n", "帮扶公示")
        self.assertEqual(result["kind_source"], "参数")
        self.assertIn("QTN-001", [i["id"] for i in result["issues"]])

    def test_no_subprocess_or_network(self) -> None:
        source = (SCRIPTS_DIR / "quntuan_check.py").read_text(encoding="utf-8")
        for banned in ("import subprocess", "import socket", "import urllib", "requests"):
            self.assertNotIn(banned, source)


if __name__ == "__main__":
    unittest.main()
