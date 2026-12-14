# -*- coding: utf-8 -*-
"""skills/gongwen-personnel/scripts/personnel_check.py 的单元测试。

运行：python -m unittest discover -s tests/personnel -t .
每条规则（PSN-001 至 PSN-008）至少一个命中用例和一个不命中用例；
另测 --list-rules 条数与规则表一致、--json 可解析、--strict 退出码、输入错误退出码、类型推断、--ref，
以及 tests/personnel/specimens/ 下成对的必过、必错标本。
"""
from __future__ import annotations

import datetime
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "skills" / "gongwen-personnel" / "scripts"
SPECIMENS = Path(__file__).resolve().parent / "specimens"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import personnel_check  # noqa: E402


# ---------------------------------------------------------------------------
# 标本文本
# ---------------------------------------------------------------------------

PASS_GS = """干部任职前公示

　　经区委常委会研究，现对下列同志进行任职前公示：
　　冯一鸣，男，1985年3月生，研究生学历，现任区统计局副局长，拟任区统计局局长。
　　公示时间：2026年10月12日至10月16日。
　　受理电话：0731-82000000
　　来信地址：某区行政中心3楼区委组织部

中共某区委组织部
2026年10月9日
"""

PASS_ZP = """某市第三人民医院2027年公开招聘工作人员公告

　　一、单位简介
　　我院为市卫生健康委员会所属公益二类事业单位。
　　二、招聘岗位、人数及待遇
　　护理岗位6名，待遇按国家和本市有关规定执行。
　　三、应聘条件
　　具有护士执业资格，大专及以上学历。
　　四、报名时间：2027年3月1日至3月5日。
　　五、考试：笔试和面试，时间另行通知。
　　六、咨询电话：0731-83000000
"""

PASS_SJ = """扎根一线的守井人
——某县自来水公司管网所先进事迹

　　管网所现有职工12名，负责城区供水管网巡检和抢修。
　　2026年，管网所完成管网巡检1800公里，抢修爆管43次。
　　2024年，管网所被市总工会授予“工人先锋号”称号。
"""


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="personnel_check_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, text: str, name: str = "正文.txt") -> Path:
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, text: str, kind=None, ref: str = None) -> dict:
        ref_path = self.write(ref, "材料.txt") if ref is not None else None
        return personnel_check.check_file(self.write(text), kind, ref_path)

    def ids(self, text: str, kind=None, ref: str = None) -> list:
        return [i["id"] for i in self.check(text, kind, ref)["issues"]]

    def run_main(self, *args: str):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = personnel_check.main(list(args))
        return code, out.getvalue(), err.getvalue()


class PassSpecimenTest(Base):
    def test_pass_texts_clean(self) -> None:
        for text in (PASS_GS, PASS_ZP, PASS_SJ):
            result = self.check(text)
            self.assertEqual(result["issues"], [], msg=f"{result['kind']}：{result['issues']}")

    def test_kind_detection(self) -> None:
        self.assertEqual(self.check(PASS_GS)["kind"], "任前公示")
        self.assertEqual(self.check(PASS_ZP)["kind"], "招聘公告")
        self.assertEqual(self.check(PASS_SJ)["kind"], "先进事迹")
        self.assertEqual(self.check("关于张某同志现实表现的材料\n\n正文。")["kind"], "现实表现")
        self.assertEqual(self.check("2026年度个人总结\n\n正文。")["kind"], "考核总结")
        self.assertEqual(self.check("年度考核评语\n\n正文。")["kind"], "考核评语")
        self.assertEqual(self.check("关于某某同志的考察材料\n\n正文。")["kind"], "考察材料")
        self.assertEqual(self.check("工作情况\n\n正文。")["kind"], "其他")


class HelperTest(unittest.TestCase):
    def test_weekdays_between(self) -> None:
        # 2026年10月12日是周一
        monday = datetime.date(2026, 10, 12)
        self.assertEqual(personnel_check.weekdays_between(monday, monday + datetime.timedelta(days=4)), 5)
        self.assertEqual(personnel_check.weekdays_between(monday, monday + datetime.timedelta(days=6)), 5)
        self.assertEqual(personnel_check.weekdays_between(monday + datetime.timedelta(days=2),
                                                          monday + datetime.timedelta(days=4)), 3)
        self.assertEqual(personnel_check.weekdays_between(monday, monday - datetime.timedelta(days=1)), 0)

    def test_cn_to_int(self) -> None:
        self.assertEqual(personnel_check.cn_to_int("五"), 5)
        self.assertEqual(personnel_check.cn_to_int("十五"), 15)
        self.assertEqual(personnel_check.cn_to_int("7"), 7)


class RuleTest(Base):
    # PSN-001
    def test_001_hit_missing_period(self) -> None:
        text = PASS_GS.replace("　　公示时间：2026年10月12日至10月16日。\n", "")
        found = [i for i in self.check(text)["issues"] if i["id"] == "PSN-001"]
        self.assertTrue(found)
        self.assertIn("起止", found[0]["message"])

    def test_001_hit_missing_channel(self) -> None:
        text = (PASS_GS.replace("　　受理电话：0731-82000000\n", "")
                .replace("　　来信地址：某区行政中心3楼区委组织部\n", ""))
        found = [i for i in self.check(text)["issues"] if i["id"] == "PSN-001"]
        self.assertTrue(found)
        self.assertIn("渠道", found[0]["message"])

    def test_001_no_hit(self) -> None:
        self.assertNotIn("PSN-001", self.ids(PASS_GS))
        text = PASS_GS.replace("2026年10月12日至10月16日", "【待补：公示期起止日期】")
        self.assertNotIn("PSN-001", self.ids(text))

    # PSN-002
    def test_002_hit_short_range(self) -> None:
        text = PASS_GS.replace("10月12日至10月16日", "10月14日至10月16日")
        found = [i for i in self.check(text)["issues"] if i["id"] == "PSN-002"]
        self.assertTrue(found)
        self.assertIn("3 个工作日", found[0]["message"])

    def test_002_hit_workday_count_and_natural_day(self) -> None:
        self.assertIn("PSN-002", self.ids(PASS_GS.replace("公示时间：2026年10月12日至10月16日",
                                                          "公示期为3个工作日（2026年10月12日至10月16日）")))
        self.assertIn("PSN-002", self.ids(PASS_GS.replace("公示时间：2026年10月12日至10月16日",
                                                          "公示期7天（2026年10月12日至10月18日）")))

    def test_002_no_hit(self) -> None:
        self.assertNotIn("PSN-002", self.ids(PASS_GS))
        # 跨周末：周四至下周三，5 个工作日
        self.assertNotIn("PSN-002", self.ids(PASS_GS.replace("10月12日至10月16日", "10月15日至10月21日")))
        self.assertNotIn("PSN-002", self.ids(PASS_GS.replace("公示时间：", "公示期为5个工作日，")))
        # 起止日期用破折号连接，“16日”不算自然日写法
        self.assertNotIn("PSN-002", self.ids(PASS_GS.replace("2026年10月12日至10月16日", "2026年10月12日—10月16日")))

    # PSN-003
    def test_003_hit(self) -> None:
        self.assertIn("PSN-003", self.ids(PASS_SJ.replace("抢修爆管43次。", "抢修爆管43次。所长在民主测评中得票28票。")))
        self.assertIn("PSN-003", self.ids("关于张某同志现实表现的材料\n\n该同志民主测评优秀率为90%。\n"))

    def test_003_no_hit(self) -> None:
        self.assertNotIn("PSN-003", self.ids(PASS_SJ))
        self.assertNotIn("PSN-003", self.ids("关于张某同志现实表现的材料\n\n该同志负责投票站的组织工作。\n"))

    # PSN-004
    def test_004_hit_p0(self) -> None:
        text = PASS_SJ.replace("负责城区供水管网巡检和抢修。", "负责巡检。所长手机13912345678，身份证号110101199003071234。")
        found = [i for i in self.check(text)["issues"] if i["id"] == "PSN-004"]
        messages = " ".join(i["message"] for i in found)
        self.assertIn("身份证号", messages)
        self.assertIn("手机号", messages)
        self.assertTrue(all(i["level"] == "P0" for i in found))
        self.assertTrue(all("13912345678" not in i["excerpt"] for i in found))

    def test_004_hit_address_and_health(self) -> None:
        text = "关于张某同志现实表现的材料\n\n该同志家庭住址：某县城关镇桂花路18号。该同志患有糖尿病。\n"
        found = [i for i in self.check(text)["issues"] if i["id"] == "PSN-004"]
        levels = {i["message"]: i["level"] for i in found}
        self.assertIn("P0", levels.values())
        self.assertIn("P1", levels.values())

    def test_004_contact_line_p1(self) -> None:
        text = PASS_GS.replace("0731-82000000", "13900001111")
        found = [i for i in self.check(text)["issues"] if i["id"] == "PSN-004"]
        self.assertTrue(found)
        self.assertEqual(found[0]["level"], "P1")

    def test_004_no_hit(self) -> None:
        self.assertNotIn("PSN-004", self.ids(PASS_GS))
        self.assertNotIn("PSN-004", self.ids(PASS_SJ))
        self.assertNotIn("PSN-004", self.ids("关于张某同志现实表现的材料\n\n该同志带病坚持工作，手机号已删去。\n"))

    # PSN-005
    def test_005_hit(self) -> None:
        self.assertIn("PSN-005", self.ids("2026年度个人总结\n\n本人年度考核被评为优秀。\n"))
        self.assertIn("PSN-005", self.ids("年度考核评语\n\n建议确定为优秀等次。\n"))
        self.assertIn("PSN-005", self.ids(PASS_SJ.replace("抢修爆管43次。", "抢修爆管43次，所长连续三年年度考核优秀。")))

    def test_005_no_hit(self) -> None:
        self.assertNotIn("PSN-005", self.ids(PASS_SJ))
        self.assertNotIn("PSN-005", self.ids("关于张某同志现实表现的材料\n\n该同志2025年被评为优秀共产党员。\n"))
        # 用户材料给了优秀等次
        text = "年度考核评语\n\n该同志年度考核确定为优秀等次。\n"
        self.assertNotIn("PSN-005", self.ids(text, ref="考核结果通知：张某，2026年度考核确定为优秀等次。"))
        self.assertIn("PSN-005", self.ids(text, ref="张某今年负责综合文字工作。"))

    # PSN-006
    def test_006_hit_missing(self) -> None:
        text = PASS_ZP.replace("　　四、报名时间：2027年3月1日至3月5日。\n", "").replace("　　六、咨询电话：0731-83000000\n", "")
        found = [i for i in self.check(text)["issues"] if i["id"] == "PSN-006"]
        self.assertTrue(found)
        self.assertIn("报名时间", found[0]["message"])
        self.assertIn("咨询方式", found[0]["message"])

    def test_006_hit_missing_condition(self) -> None:
        text = PASS_ZP.replace("　　三、应聘条件\n　　具有护士执业资格，大专及以上学历。\n", "")
        self.assertIn("PSN-006", self.ids(text))

    def test_006_hit_short_signup(self) -> None:
        text = PASS_ZP.replace("3月1日至3月5日", "3月3日至3月5日")
        found = [i for i in self.check(text)["issues"] if i["id"] == "PSN-006"]
        self.assertTrue(found)
        self.assertIn("3 个工作日", found[0]["message"])

    def test_006_no_hit(self) -> None:
        self.assertNotIn("PSN-006", self.ids(PASS_ZP))

    # PSN-007
    def test_007_hit(self) -> None:
        self.assertIn("PSN-007", self.ids(PASS_SJ.replace("抢修爆管43次。", "抢修爆管43次，抢修速度全省第一。")))
        self.assertIn("PSN-007", self.ids(PASS_SJ.replace("抢修爆管43次。", "抢修爆管43次，在全市首创夜间巡检制度。")))

    def test_007_no_hit(self) -> None:
        self.assertNotIn("PSN-007", self.ids(PASS_SJ))
        text = PASS_SJ.replace("抢修爆管43次。", "抢修爆管43次，据市住建局2026年通报，抢修时效全市第一。")
        self.assertNotIn("PSN-007", self.ids(text))
        self.assertNotIn("PSN-007", self.ids(PASS_SJ.replace("抢修爆管43次。", "抢修爆管43次，全省第一【待核实：排名出处】。")))
        self.assertNotIn("PSN-007", self.ids(PASS_SJ.replace("抢修爆管43次。", "抢修爆管43次，统一调度。")))

    # PSN-008
    def test_008_hit(self) -> None:
        self.assertIn("PSN-008", self.ids("关于张某同志现实表现的材料\n\n考察谈话中多数同志认为该同志作风扎实。\n"))
        self.assertIn("PSN-008", self.ids("关于张某同志现实表现的材料\n\n政审意见：合格。\n"))
        self.assertIn("PSN-008", self.ids("关于张某同志现实表现的材料\n\n2023年给予警告处分。\n"))

    def test_008_no_hit(self) -> None:
        self.assertNotIn("PSN-008", self.ids("关于张某同志现实表现的材料\n\n该同志未受过党纪政务处分。\n"))
        self.assertNotIn("PSN-008", self.ids(PASS_SJ))


class SpecimenTest(Base):
    def run_file(self, name: str) -> dict:
        return personnel_check.check_file(SPECIMENS / name)

    def test_pass_specimens(self) -> None:
        for name in ("必过-任前公示.txt", "必过-先进事迹.txt"):
            result = self.run_file(name)
            self.assertEqual(result["issues"], [], msg=f"{name}：{result['issues']}")

    def test_fail_gs(self) -> None:
        ids = {i["id"] for i in self.run_file("必错-任前公示.txt")["issues"]}
        for rule in ("PSN-001", "PSN-002", "PSN-003", "PSN-004", "PSN-008"):
            self.assertIn(rule, ids)

    def test_fail_sj(self) -> None:
        ids = {i["id"] for i in self.run_file("必错-先进事迹.txt")["issues"]}
        for rule in ("PSN-003", "PSN-004", "PSN-005", "PSN-007", "PSN-008"):
            self.assertIn(rule, ids)


class CliTest(Base):
    def test_list_rules_count(self) -> None:
        code, out, _err = self.run_main("--list-rules")
        self.assertEqual(code, 0)
        listed = [line for line in out.splitlines() if line.startswith("PSN-")]
        self.assertEqual(len(listed), len(personnel_check.RULES))
        self.assertLessEqual(len(listed), 8)
        basis_lines = [line for line in out.splitlines() if line.startswith("    依据：")]
        self.assertEqual(len(basis_lines), len(personnel_check.RULES))

    def test_list_rules_json(self) -> None:
        code, out, _err = self.run_main("--list-rules", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual({r["id"] for r in data["rules"]}, {f"PSN-{n:03d}" for n in range(1, 9)})
        for rule in data["rules"]:
            self.assertIn(rule["level"], ("P0", "P1"))
            self.assertTrue(rule["basis"])

    def test_json_output(self) -> None:
        code, out, _err = self.run_main(str(self.write(PASS_GS)), "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        for key in ("file", "kind", "kind_source", "char_count", "summary", "issues", "notes", "version"):
            self.assertIn(key, data)

    def test_strict_exit(self) -> None:
        bad = self.write(PASS_SJ.replace("负责城区供水管网巡检和抢修。", "所长手机13912345678。"), "bad.txt")
        self.assertEqual(self.run_main(str(bad))[0], 0)
        self.assertEqual(self.run_main(str(bad), "--strict")[0], 1)
        self.assertEqual(self.run_main(str(self.write(PASS_GS, "good.txt")), "--strict")[0], 0)

    def test_input_errors(self) -> None:
        self.assertEqual(self.run_main(str(self.tmp / "不存在.txt"))[0], 2)
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main(str(self.write("x", "a.pdf")))[0], 2)
        self.assertEqual(self.run_main(str(self.write("x")), "--kind", "错误类型")[0], 2)
        self.assertEqual(self.run_main(str(self.write("【起草说明】\n说明。\n", "empty.txt")))[0], 2)
        self.assertEqual(self.run_main(str(self.write(PASS_GS)), "--ref", str(self.tmp / "无.txt"))[0], 2)

    def test_draft_note_ignored(self) -> None:
        text = PASS_GS + "【起草说明】\n联系人手机13912345678，民主测评得票30票。\n"
        self.assertEqual(self.check(text)["issues"], [])

    def test_kind_option(self) -> None:
        result = self.check("说明\n\n公示对象：张某。\n", "任前公示")
        self.assertEqual(result["kind_source"], "参数")
        self.assertIn("PSN-001", [i["id"] for i in result["issues"]])


if __name__ == "__main__":
    unittest.main()


class Review15Test(Base):
    """v1.5.0 独立评审的回归用例。"""

    def test_office_address_with_room_is_p1_not_p0(self):
        text = "关于某某同志任职前的公示\n公示期为2026年12月14日至12月18日。\n来信地址：某县人民路8号县委组织部302室。\n"
        issues = [i for i in self.check(text)["issues"] if i["id"] == "PSN-004"]
        self.assertTrue(issues)
        self.assertEqual({i["level"] for i in issues}, {"P1"})

    def test_home_address_still_p0(self):
        text = "某某同志现实表现材料\n家庭住址：某市人民路8号3单元201室。\n"
        levels = {i["level"] for i in self.check(text)["issues"] if i["id"] == "PSN-004"}
        self.assertIn("P0", levels)

    def test_title_with_de_detected_and_holiday_hint(self):
        text = "关于某某同志任职前的公示\n公示期为2026年12月29日至2027年1月4日。\n受理电话：0851-1234567。\n"
        result = self.check(text)
        self.assertEqual(result["kind"], "任前公示")
        self.assertTrue(any(i["id"] == "PSN-002" and "节假日" in i["message"] for i in result["issues"]))

    def test_no_holiday_no_hint(self):
        text = "关于某某同志任职前的公示\n公示期为2026年12月14日至12月18日。\n受理电话：0851-1234567。\n"
        self.assertNotIn("PSN-002", self.ids(text))

    def test_excerpts_mask_id_and_mobile(self):
        text = "先进事迹\n民主测评得票率95%，身份证号520102199001011234，手机13800001111。\n"
        for issue in self.check(text)["issues"]:
            self.assertNotIn("520102199001011234", issue["excerpt"])
            self.assertNotIn("13800001111", issue["excerpt"])
