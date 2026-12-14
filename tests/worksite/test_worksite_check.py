# -*- coding: utf-8 -*-
"""skills/gongwen-worksite/scripts/worksite_check.py 的单元测试。

运行：python -m unittest discover -s tests/worksite -t .
每条规则（WKS-001 至 WKS-006）至少一个命中用例和一个不命中用例；
另测 --list-rules 条数与规则表一致、--json 可解析、--strict 退出码、输入错误退出码、类型推断，
以及 tests/worksite/specimens/ 下的必过、必错标本。所有单位、人名均为虚构。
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
SCRIPTS_DIR = REPO_ROOT / "skills" / "gongwen-worksite" / "scripts"
SPECIMENS = Path(__file__).resolve().parent / "specimens"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import worksite_check  # noqa: E402


PASS_KB = """某矿业公司选矿车间生产安全事故信息快报

　　一、事故发生单位概况：某矿业有限公司选矿车间。
　　二、事故发生的时间、地点以及事故现场情况：【待补：发生时间】，球磨机检修平台。
　　三、事故的简要经过：检修人员在平台作业时滑倒，具体经过正在核实。
　　四、伤亡人数和初步估计的直接经济损失：【待补：伤亡人数】；【待补：直接经济损失】。
　　五、已经采取的措施：已停止检修作业，受伤人员刘某已送医。
　　六、其他应当报告的情况：无。
"""

PASS_XB = """某矿业公司选矿车间生产安全事故信息续报（第1次）

　　首报时间：【待补：首报时间】。与首报相比，变化如下：
　　一、伤亡人数：【待补：变化后的伤亡人数】。
　　二、处置进展：球磨机检修平台已完成临时围护。
"""

PASS_LEDGER = """某水泥厂原料车间事故隐患排查治理台账

| 序号 | 隐患内容 | 整改措施 | 整改责任人 | 整改时限 | 验收人 | 验收情况 |
|---|---|---|---|---|---|---|
| 1 | 堆料机护栏松动 | 紧固护栏 | 赵某 | 【待补：整改时限】 | 【待补】 | 【待补】 |
"""

PASS_TRAIN = """某热电公司运行班组安全培训记录表

| 培训时间 | 培训地点 | 培训内容 | 授课人 | 参加人员签名 | 考核方式 | 考核结果 |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |
填写说明：签名由参加人员本人现场签写；考核结果按实际填写。
"""


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="worksite_check_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, text: str, name: str = "正文.txt") -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, text: str, kind=None) -> dict:
        return worksite_check.check_file(self.write(text), kind)

    def ids(self, text: str, kind=None) -> list:
        return [i["id"] for i in self.check(text, kind)["issues"]]

    def run_main(self, *args: str):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = worksite_check.main(list(args))
        return code, out.getvalue(), err.getvalue()


class PassTest(Base):
    def test_pass_texts_clean(self) -> None:
        for text in (PASS_KB, PASS_XB, PASS_LEDGER, PASS_TRAIN):
            result = self.check(text)
            self.assertEqual(result["issues"], [], msg=f"{result['kind']}：{result['issues']}")

    def test_kind_detection(self) -> None:
        self.assertEqual(self.check(PASS_KB)["kind"], "快报")
        self.assertEqual(self.check(PASS_XB)["kind"], "续报")
        self.assertEqual(self.check(PASS_LEDGER)["kind"], "隐患台账")
        self.assertEqual(self.check(PASS_TRAIN)["kind"], "培训记录")
        self.assertEqual(self.check("某车间班前会记录\n\n正文。")["kind"], "班前会记录")
        self.assertEqual(self.check("某厂隐患整改销号报告\n\n正文。")["kind"], "销号报告")
        self.assertEqual(self.check("关于四季度安全检查情况的通报\n\n正文。")["kind"], "检查通报")
        self.assertEqual(self.check("某事项说明\n\n正文。")["kind"], "其他")


class RuleTest(Base):
    # WKS-001
    def test_001_hit(self) -> None:
        text = "某厂事故快报\n\n　　某厂二车间发生机械伤害事故，1名作业人员受伤。\n"
        found = [i for i in self.check(text)["issues"] if i["id"] == "WKS-001"]
        self.assertTrue(found)
        self.assertIn("已采取的措施", found[0]["message"])
        self.assertIn("直接经济损失", found[0]["message"])

    def test_001_no_hit(self) -> None:
        self.assertNotIn("WKS-001", self.ids(PASS_KB))
        self.assertNotIn("WKS-001", self.ids(PASS_LEDGER))  # 台账不查快报要素

    # WKS-002
    def test_002_hit_numbers_and_grade(self) -> None:
        text = PASS_KB.replace("【待补：伤亡人数】；【待补：直接经济损失】", "造成2人轻伤，直接经济损失约8万元，属于一般事故")
        messages = " ".join(i["message"] for i in self.check(text)["issues"] if i["id"] == "WKS-002")
        for word in ("伤亡人数", "直接经济损失", "事故等级"):
            self.assertIn(word, messages)

    def test_002_hit_cause(self) -> None:
        text = PASS_KB.replace("六、其他应当报告的情况：无。", "六、其他应当报告的情况：事故原因系检修工违章作业导致，班长负主要责任。")
        messages = " ".join(i["message"] for i in self.check(text)["issues"] if i["id"] == "WKS-002")
        self.assertIn("原因定性或责任认定", messages)

    def test_002_no_hit(self) -> None:
        self.assertNotIn("WKS-002", self.ids(PASS_KB))
        text = PASS_KB.replace("六、其他应当报告的情况：无。", "六、其他应当报告的情况：事故原因正在调查。")
        self.assertNotIn("WKS-002", self.ids(text))

    # WKS-003
    def test_003_hit_no_change(self) -> None:
        text = "某厂事故信息续报\n\n　　受伤人员已转院治疗。\n"
        self.assertIn("WKS-003", self.ids(text))

    def test_003_hit_title_missing(self) -> None:
        text = PASS_KB.replace("六、其他应当报告的情况：无。", "六、其他应当报告的情况：本事故已于当日上午首报。")
        self.assertIn("WKS-003", self.ids(text))

    def test_003_no_hit(self) -> None:
        self.assertNotIn("WKS-003", self.ids(PASS_XB))
        self.assertNotIn("WKS-003", self.ids(PASS_KB))
        same = "某厂事故信息续报\n\n　　与前次报告相比无变化。\n"
        self.assertNotIn("WKS-003", self.ids(same))

    # WKS-004
    def test_004_hit(self) -> None:
        text = "某厂隐患排查台账\n\n| 序号 | 隐患内容 | 整改措施 |\n|---|---|---|\n| 1 | 护栏松动 | 紧固 |\n"
        found = [i for i in self.check(text)["issues"] if i["id"] == "WKS-004"]
        self.assertTrue(found)
        for word in ("整改责任人", "整改时限", "验收"):
            self.assertIn(word, found[0]["message"])

    def test_004_hit_report_missing_accept(self) -> None:
        text = "某厂隐患整改销号报告\n\n　　护栏松动隐患由设备科赵某负责，整改时限为本月底，现已整改完毕。\n"
        found = [i for i in self.check(text)["issues"] if i["id"] == "WKS-004"]
        self.assertTrue(found)
        self.assertIn("验收", found[0]["message"])

    def test_004_no_hit(self) -> None:
        self.assertNotIn("WKS-004", self.ids(PASS_LEDGER))

    # WKS-005
    def test_005_hit(self) -> None:
        text = "某车间班前会记录\n\n　　讲话内容：高处作业系好安全带。\n　　参会人员均已签字，效果良好。\n"
        self.assertIn("WKS-005", self.ids(text))

    def test_005_no_hit(self) -> None:
        self.assertNotIn("WKS-005", self.ids(PASS_TRAIN))
        blank = "某车间班前会记录\n\n应到人数：【待补：现场填写】　实到人数：【待补：现场填写】\n参会人员签名：\n"
        self.assertNotIn("WKS-005", self.ids(blank))

    # WKS-006
    def test_006_hit_name_p0(self) -> None:
        text = PASS_KB.replace("受伤人员刘某已送医", "受伤人员孙志强（男，38岁）已送医")
        found = [i for i in self.check(text)["issues"] if i["id"] == "WKS-006"]
        self.assertTrue(found)
        self.assertEqual(found[0]["level"], "P0")
        self.assertNotIn("孙志强", found[0]["excerpt"])

    def test_006_hit_idcard_mobile(self) -> None:
        text = PASS_KB.replace("受伤人员刘某已送医", "受伤人员刘某（身份证号110101199003071234，电话13912345678）已送医")
        found = [i for i in self.check(text)["issues"] if i["id"] == "WKS-006"]
        messages = " ".join(i["message"] for i in found)
        self.assertIn("身份证号", messages)
        self.assertIn("手机号", messages)
        self.assertTrue(all(i["level"] == "P0" for i in found))
        self.assertTrue(all("13912345678" not in i["excerpt"] for i in found))

    def test_006_contact_line_p1(self) -> None:
        text = PASS_KB + "联系人：安全员　联系电话：13900001111\n"
        found = [i for i in self.check(text)["issues"] if i["id"] == "WKS-006"]
        self.assertTrue(found)
        self.assertEqual(found[0]["level"], "P1")

    def test_006_no_hit(self) -> None:
        self.assertNotIn("WKS-006", self.ids(PASS_KB))  # “刘某”是代称
        text = PASS_KB.replace("受伤人员刘某已送医", "1名受伤人员已送医，伤员情况稳定")
        self.assertNotIn("WKS-006", self.ids(text))


class SpecimenTest(Base):
    def run_file(self, name: str) -> dict:
        return worksite_check.check_file(SPECIMENS / name)

    def test_pass_specimens(self) -> None:
        for name in ("必过-事故快报.txt", "必过-隐患台账.txt"):
            result = self.run_file(name)
            self.assertEqual(result["issues"], [], msg=f"{name}：{result['issues']}")

    def test_fail_report(self) -> None:
        result = self.run_file("必错-事故快报.txt")
        ids = {i["id"] for i in result["issues"]}
        for rule in ("WKS-001", "WKS-002", "WKS-006"):
            self.assertIn(rule, ids)
        messages = " ".join(i["message"] for i in result["issues"] if i["id"] == "WKS-002")
        self.assertIn("原因定性或责任认定", messages)

    def test_fail_training(self) -> None:
        ids = {i["id"] for i in self.run_file("必错-培训记录.txt")["issues"]}
        self.assertIn("WKS-005", ids)


class CliTest(Base):
    def test_list_rules_count(self) -> None:
        code, out, _err = self.run_main("--list-rules")
        self.assertEqual(code, 0)
        listed = [line for line in out.splitlines() if line.startswith("WKS-")]
        self.assertEqual(len(listed), len(worksite_check.RULES))
        self.assertLessEqual(len(listed), 6)

    def test_list_rules_json(self) -> None:
        code, out, _err = self.run_main("--list-rules", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual({r["id"] for r in data["rules"]}, {f"WKS-{n:03d}" for n in range(1, 7)})
        for rule in data["rules"]:
            self.assertIn(rule["level"], ("P0", "P1"))
            self.assertTrue(rule["basis"])

    def test_json_output(self) -> None:
        code, out, _err = self.run_main(str(self.write(PASS_KB)), "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        for key in ("file", "kind", "kind_source", "char_count", "summary", "issues", "notes", "version"):
            self.assertIn(key, data)

    def test_strict_exit(self) -> None:
        bad = self.write(PASS_KB.replace("刘某", "刘某（13912345678）"), "bad.txt")
        self.assertEqual(self.run_main(str(bad))[0], 0)
        self.assertEqual(self.run_main(str(bad), "--strict")[0], 1)
        good = self.write(PASS_KB, "good.txt")
        self.assertEqual(self.run_main(str(good), "--strict")[0], 0)

    def test_input_errors(self) -> None:
        self.assertEqual(self.run_main(str(self.tmp / "不存在.txt"))[0], 2)
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main(str(self.write("x", "a.pdf")))[0], 2)
        self.assertEqual(self.run_main(str(self.write("x")), "--kind", "错误类型")[0], 2)
        self.assertEqual(self.run_main(str(self.write("【起草说明】\n说明。\n", "empty.txt")))[0], 2)

    def test_draft_note_ignored(self) -> None:
        text = PASS_KB + "【起草说明】\n受伤人员孙志强电话13912345678，造成2人轻伤。\n"
        self.assertEqual(self.check(text)["issues"], [])

    def test_kind_option(self) -> None:
        result = self.check("情况\n\n　　某车间发生事故。\n", "快报")
        self.assertEqual(result["kind_source"], "参数")
        self.assertIn("WKS-001", [i["id"] for i in result["issues"]])


if __name__ == "__main__":
    unittest.main()


class Review15Test(Base):
    """v1.5.0 独立评审的回归用例。"""

    def test_occupation_plus_name_injured_hits(self):
        for text, level in (("关于二车间事故的快报\n二车间作业人员王建国被设备挤伤，已送医院救治。\n", "P0"),
                            ("关于装配车间事故的快报\n装配工李红梅受伤，送往县医院。\n", None)):
            with self.subTest(text=text):
                issues = [i for i in self.check(text)["issues"] if i["id"] == "WKS-006"]
                self.assertTrue(issues)
                if level:
                    self.assertIn(level, {i["level"] for i in issues})

    def test_no_name_no_hit(self):
        text = "关于事故的快报\n1名作业人员被设备挤伤，伤员情况稳定，已送医。\n"
        self.assertNotIn("WKS-006", self.ids(text))

    def test_injury_words_count_as_casualty_element(self):
        text = ("某厂二车间生产安全事故信息快报\n事故发生单位：某厂二车间。\n发生时间：10时20分，地点：冲压线现场。\n"
                "伤者已送医，挤伤部位为左手。直接经济损失：【待补：直接经济损失】。已采取措施：停止作业。\n")
        messages = " ".join(i["message"] for i in self.check(text)["issues"] if i["id"] == "WKS-001")
        self.assertNotIn("伤亡", messages)
