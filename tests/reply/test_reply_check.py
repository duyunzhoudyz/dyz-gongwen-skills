# -*- coding: utf-8 -*-
"""skills/gongwen-reply/scripts/reply_check.py 的单元测试。

运行：python -m unittest discover -s tests/reply -t .
每条规则（RPL-001 至 RPL-012）至少一个命中用例和一个不命中用例；
另测 --list-rules 条数与规则表一致、--json 可解析、--strict 退出码、输入错误退出码、类型推断，
以及 tests/reply/specimens/ 下成对的必过、必错标本。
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
SCRIPTS_DIR = REPO_ROOT / "skills" / "gongwen-reply" / "scripts"
SPECIMENS = Path(__file__).resolve().parent / "specimens"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import reply_check  # noqa: E402


# ---------------------------------------------------------------------------
# 标本文本
# ---------------------------------------------------------------------------

PASS_XF = """信访事项处理意见书

张某：
　　你反映的小区车位问题，我局已受理。现将处理意见告知如下：
　　经查，该项目规划许可中没有地下车位的内容。依据《某省城乡规划条例》第三十二条的规定，对你的请求不予支持。
　　如对本处理意见不服，可以自收到本意见书之日起30日内，向某市住房和城乡建设局请求复查。

某县住房和城乡建设局
2026年8月　日
"""

PASS_GK = """政府信息公开申请答复书

刘某：
　　本机关收到你提出的政府信息公开申请，你申请获取某项目专家评审会议记录。
　　经审查，根据《中华人民共和国政府信息公开条例》第三十六条第（三）项的规定，本机关决定不予公开，理由是该信息属于过程性信息。
　　如对本答复不服，可以在收到本答复之日起六十日内向某市人民政府申请行政复议；对复议决定不服的，可以依法向人民法院提起行政诉讼。

某市自然资源和规划局
2026年9月　日
"""

PASS_REPLY = """关于对第××号建议的答复

××代表：
　　您提出的《关于优化公交线路的建议》收悉。现答复如下：
　　新增站点已于5月10日投入使用。末班车延长事项今年暂不实施，原因是夜间客流不足。
　　联系人：李某　联系电话：0571-87000000

某区交通运输局
2026年6月　日
"""


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="reply_check_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, text: str, name: str = "正文.txt") -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, text: str, kind=None) -> dict:
        return reply_check.check_file(self.write(text), kind)

    def ids(self, text: str, kind=None) -> list:
        return [i["id"] for i in self.check(text, kind)["issues"]]

    def run_main(self, *args: str):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = reply_check.main(list(args))
        return code, out.getvalue(), err.getvalue()


class PassSpecimenTest(Base):
    def test_pass_specimens_clean(self) -> None:
        for text, kind in ((PASS_XF, None), (PASS_GK, None), (PASS_REPLY, None)):
            result = self.check(text, kind)
            self.assertEqual(result["issues"], [], msg=f"{result['kind']}：{result['issues']}")

    def test_kind_detection(self) -> None:
        self.assertEqual(self.check(PASS_XF)["kind"], "信访处理意见")
        self.assertEqual(self.check(PASS_GK)["kind"], "信息公开答复")
        self.assertEqual(self.check(PASS_REPLY)["kind"], "建议答复")
        self.assertEqual(self.check("复查意见书\n\n张某：\n正文。")["kind"], "复查复核意见")
        self.assertEqual(self.check("关于政协第3号提案的答复\n\n王某委员：\n正文。")["kind"], "提案答复")
        self.assertEqual(self.check("12345工单回复\n\n您好！正文。")["kind"], "热线答复")
        self.assertEqual(self.check("信访事项受理告知书\n\n张某：\n正文。")["kind"], "信访告知")


class RuleTest(Base):
    # RPL-001
    def test_001_hit_missing_review(self) -> None:
        text = PASS_XF.replace("　　如对本处理意见不服，可以自收到本意见书之日起30日内，向某市住房和城乡建设局请求复查。\n", "")
        self.assertIn("RPL-001", self.ids(text))

    def test_001_hit_missing_recheck(self) -> None:
        text = "信访事项复查意见书\n\n张某：\n　　经复查，原处理意见认定事实清楚，予以维持。\n\n某市人民政府\n"
        self.assertIn("RPL-001", self.ids(text))

    def test_001_no_hit(self) -> None:
        self.assertNotIn("RPL-001", self.ids(PASS_XF))
        text = "信访事项复查意见书\n\n张某：\n　　经复查，予以维持。如对本复查意见不服，可以自收到本意见书之日起30日内向某省人民政府请求复核。\n"
        self.assertNotIn("RPL-001", self.ids(text))

    # RPL-002
    def test_002_hit_workday(self) -> None:
        text = PASS_XF.replace("30日内，向", "15个工作日内，向")
        found = [i for i in self.check(text)["issues"] if i["id"] == "RPL-002"]
        self.assertTrue(found)
        self.assertIn("工作日", found[0]["message"])

    def test_002_hit_wrong_number(self) -> None:
        text = PASS_XF.replace("30日内，向", "十五日内，向")
        self.assertIn("RPL-002", self.ids(text))

    def test_002_no_hit(self) -> None:
        self.assertNotIn("RPL-002", self.ids(PASS_XF))
        self.assertNotIn("RPL-002", self.ids(PASS_XF.replace("30日内", "三十日内")))

    # RPL-003
    def test_003_hit_no_remedy(self) -> None:
        text = PASS_GK.replace(
            "　　如对本答复不服，可以在收到本答复之日起六十日内向某市人民政府申请行政复议；对复议决定不服的，可以依法向人民法院提起行政诉讼。\n", "")
        self.assertIn("RPL-003", self.ids(text))

    def test_003_hit_direct_lawsuit_on_withhold(self) -> None:
        text = PASS_GK.replace("对复议决定不服的，可以依法向人民法院提起行政诉讼",
                               "也可以在六个月内向人民法院提起行政诉讼")
        self.assertIn("RPL-003", self.ids(text))

    def test_003_no_hit(self) -> None:
        self.assertNotIn("RPL-003", self.ids(PASS_GK))
        notice = "政府信息公开申请补正告知书\n\n刘某：\n　　请你在收到本告知书之日起10个工作日内补正。\n"
        self.assertNotIn("RPL-003", self.ids(notice))

    # RPL-004
    def test_004_hit(self) -> None:
        text = PASS_GK.replace("《中华人民共和国政府信息公开条例》第三十六条第（三）项", "有关规定")
        found = [i for i in self.check(text)["issues"] if i["id"] == "RPL-004"]
        self.assertTrue(found)
        self.assertIn("第三十六条", found[0]["message"])

    def test_004_hit_missing_item(self) -> None:
        text = PASS_GK.replace("第三十六条第（三）项", "第三十六条")
        self.assertIn("RPL-004", self.ids(text))

    def test_004_no_hit(self) -> None:
        self.assertNotIn("RPL-004", self.ids(PASS_GK))

    # RPL-005
    def test_005_hit(self) -> None:
        text = PASS_GK.replace("你申请获取某项目专家评审会议记录。", "你申请获取某项目专家评审会议记录，本机关依法在15日内答复。")
        self.assertIn("RPL-005", self.ids(text))

    def test_005_no_hit(self) -> None:
        text = PASS_GK.replace("你申请获取某项目专家评审会议记录。", "你申请获取某项目专家评审会议记录，本机关依法在20个工作日内答复。")
        self.assertNotIn("RPL-005", self.ids(text))
        self.assertNotIn("RPL-005", self.ids(PASS_GK))  # 复议“六十日”不计

    # RPL-006
    def test_006_hit(self) -> None:
        text = ("关于对第××号建议的答复\n\n××代表：\n　　办理结果：已解决。\n"
                "　　港湾式停靠站正在推进前期工作，争取明年实施。\n")
        self.assertIn("RPL-006", self.ids(text))

    def test_006_no_hit(self) -> None:
        text = ("关于对第××号建议的答复\n\n××代表：\n　　办理结果：已解决。\n"
                "　　新增站点已于5月10日投入使用。\n")
        self.assertNotIn("RPL-006", self.ids(text))
        self.assertNotIn("RPL-006", self.ids(PASS_REPLY))

    # RPL-007
    def test_007_hit(self) -> None:
        text = PASS_REPLY.replace("原因是夜间客流不足。", "原因是夜间客流不足。我局将尽快研究解决。")
        self.assertIn("RPL-007", self.ids(text))

    def test_007_no_hit(self) -> None:
        text = PASS_REPLY.replace("原因是夜间客流不足。", "原因是夜间客流不足。我局将尽快研究，在10月底前提出方案。")
        self.assertNotIn("RPL-007", self.ids(text))

    # RPL-008
    def test_008_hit(self) -> None:
        text = PASS_REPLY.replace("　　您提出的《关于优化公交线路的建议》收悉。现答复如下：",
                                  "　　感谢您对交通工作的关心和支持！我局高度重视。")
        self.assertIn("RPL-008", self.ids(text))

    def test_008_no_hit(self) -> None:
        text = PASS_REPLY.replace("　　您提出的《关于优化公交线路的建议》收悉。现答复如下：",
                                  "　　感谢您的关心。新增站点已于5月10日投入使用。")
        self.assertNotIn("RPL-008", self.ids(text))
        self.assertNotIn("RPL-008", self.ids(PASS_REPLY))

    # RPL-009
    def test_009_hit(self) -> None:
        text = "12345工单回复\n\n您好！您反映的噪声问题不属于我单位职责范围，已退单。\n"
        self.assertIn("RPL-009", self.ids(text))

    def test_009_no_hit(self) -> None:
        text = ("12345工单回复\n\n您好！您反映的噪声问题不属于我单位职责范围，"
                "请向某区生态环境分局反映，联系电话：0571-86000000。\n")
        self.assertNotIn("RPL-009", self.ids(text))

    # RPL-010
    def test_010_hit(self) -> None:
        text = "12345工单回复\n\n您好！经核实您属于恶意投诉。\n"
        self.assertIn("RPL-010", self.ids(text))
        self.assertIn("RPL-010", self.ids("信访事项处理意见书\n\n赵某：\n你多次缠访。可以在30日内请求复查。\n"))
        self.assertIn("RPL-010", self.ids("信访事项处理意见书\n\n赵某：\n你的诉求属于无理诉求。可以在30日内请求复查。\n"))

    def test_010_no_hit(self) -> None:
        text = "12345工单回复\n\n您好！您反映的同一事项，我单位已于5月8日答复。\n"
        self.assertNotIn("RPL-010", self.ids(text))

    # RPL-011
    def test_011_hit_p0(self) -> None:
        text = "12345工单回复\n\n您好！市民陈某（13912345678）反映的问题已处理。\n"
        found = [i for i in self.check(text)["issues"] if i["id"] == "RPL-011"]
        self.assertTrue(found)
        self.assertEqual(found[0]["level"], "P0")
        self.assertNotIn("13912345678", found[0]["excerpt"])

    def test_011_hit_idcard_and_address(self) -> None:
        text = ("信访事项受理告知书\n\n张某：\n　　你（身份证号110101199003071234，住和平小区5号楼2单元301室）反映的问题已收到。\n")
        found = [i for i in self.check(text)["issues"] if i["id"] == "RPL-011"]
        messages = " ".join(i["message"] for i in found)
        self.assertIn("身份证号", messages)
        self.assertIn("住址", messages)
        self.assertTrue(all(i["level"] == "P0" for i in found))

    def test_011_contact_line_p1(self) -> None:
        text = PASS_REPLY.replace("0571-87000000", "13900001111")
        found = [i for i in self.check(text)["issues"] if i["id"] == "RPL-011"]
        self.assertTrue(found)
        self.assertEqual(found[0]["level"], "P1")

    def test_011_no_hit(self) -> None:
        text = "12345工单回复\n\n您好！您反映的和平小区5号楼门口路灯问题已修复，电话138****0000已告知。\n"
        self.assertNotIn("RPL-011", self.ids(text))
        self.assertNotIn("RPL-011", self.ids(PASS_REPLY))

    # RPL-012
    def test_012_hit(self) -> None:
        text = "情况通报\n\n王某：\n　　有群众举报你收受礼金，举报信内容如下。\n"
        self.assertIn("RPL-012", self.ids(text))

    def test_012_no_hit(self) -> None:
        text = ("政府信息公开申请答复书\n\n刘某：\n　　你以政府信息公开申请的形式进行信访、投诉、举报等活动，"
                "本机关不作为政府信息公开申请处理。可以拨打投诉举报电话反映。\n")
        self.assertNotIn("RPL-012", self.ids(text, "其他"))
        self.assertNotIn("RPL-012", self.ids(PASS_REPLY))


class SpecimenTest(Base):
    def run_file(self, name: str) -> dict:
        return reply_check.check_file(SPECIMENS / name)

    def test_pass_specimens(self) -> None:
        for name in ("必过-处理意见书.txt", "必过-信息公开答复.txt"):
            result = self.run_file(name)
            self.assertEqual(result["summary"]["P0"] + result["summary"]["P1"], 0, msg=f"{name}：{result['issues']}")

    def test_fail_xf(self) -> None:
        ids = {i["id"] for i in self.run_file("必错-处理意见书.txt")["issues"]}
        for rule in ("RPL-002", "RPL-007", "RPL-008", "RPL-010", "RPL-011"):
            self.assertIn(rule, ids)

    def test_fail_gk(self) -> None:
        ids = {i["id"] for i in self.run_file("必错-信息公开答复.txt")["issues"]}
        for rule in ("RPL-003", "RPL-004", "RPL-005"):
            self.assertIn(rule, ids)


class CliTest(Base):
    def test_list_rules_count(self) -> None:
        code, out, _err = self.run_main("--list-rules")
        self.assertEqual(code, 0)
        listed = [line for line in out.splitlines() if line.startswith("RPL-")]
        self.assertEqual(len(listed), len(reply_check.RULES))
        self.assertLessEqual(len(listed), 12)
        basis_lines = [line for line in out.splitlines() if line.startswith("    依据：")]
        self.assertEqual(len(basis_lines), len(reply_check.RULES))

    def test_list_rules_json(self) -> None:
        code, out, _err = self.run_main("--list-rules", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data["rules"]), len(reply_check.RULES))
        self.assertEqual({r["id"] for r in data["rules"]}, {f"RPL-{n:03d}" for n in range(1, 13)})
        for rule in data["rules"]:
            self.assertIn(rule["level"], ("P0", "P1"))
            self.assertTrue(rule["basis"])

    def test_json_output(self) -> None:
        path = self.write(PASS_XF)
        code, out, _err = self.run_main(str(path), "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        for key in ("file", "kind", "kind_source", "char_count", "summary", "issues", "notes", "version"):
            self.assertIn(key, data)

    def test_strict_exit(self) -> None:
        bad = self.write("12345工单回复\n\n您好！市民陈某（13912345678）反映的问题已处理。\n", "bad.txt")
        self.assertEqual(self.run_main(str(bad))[0], 0)
        self.assertEqual(self.run_main(str(bad), "--strict")[0], 1)
        good = self.write(PASS_XF, "good.txt")
        self.assertEqual(self.run_main(str(good), "--strict")[0], 0)

    def test_input_errors(self) -> None:
        self.assertEqual(self.run_main(str(self.tmp / "不存在.txt"))[0], 2)
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main(str(self.write("x", "a.pdf")))[0], 2)
        self.assertEqual(self.run_main(str(self.write("x")), "--kind", "错误类型")[0], 2)
        empty = self.write("【起草说明】\n说明。\n", "empty.txt")
        self.assertEqual(self.run_main(str(empty))[0], 2)

    def test_draft_note_ignored(self) -> None:
        text = PASS_XF + "【起草说明】\n联系人手机13912345678，已尽快核对。\n"
        self.assertEqual(self.check(text)["issues"], [])

    def test_kind_option(self) -> None:
        result = self.check("答复\n\n张某：\n正文没写救济途径。\n", "信访处理意见")
        self.assertEqual(result["kind_source"], "参数")
        self.assertIn("RPL-001", [i["id"] for i in result["issues"]])


if __name__ == "__main__":
    unittest.main()
