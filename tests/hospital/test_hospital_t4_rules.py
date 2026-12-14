# -*- coding: utf-8 -*-
"""HOS-040～042 的单元测试：投诉答复措辞、医保基金自查“未发现问题”无逐项结果、退回金额无所属期间。

运行：python -m unittest discover -s tests/hospital -t .
规则宁窄勿宽：每条至少 2 个命中例、2 个不命中例；必过标本不得因这三条新增告警。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "skills" / "gongwen-hospital" / "scripts"
SPECIMENS = Path(__file__).resolve().parent / "specimens"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import hospital_check as hc  # noqa: E402

NEW_RULES = ("HOS-040", "HOS-041", "HOS-042")


class NewRuleTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.ruleset = hc.load_rules()

    def ids(self, text: str, doc_type=None) -> list:
        return [i["id"] for i in hc.check_text(text, doc_type, ruleset=self.ruleset)["issues"]]

    def assert_cases(self, rule_id: str, doc_type, hits, misses) -> None:
        for text in hits:
            with self.subTest(rule=rule_id, hit=text):
                self.assertIn(rule_id, self.ids(text, doc_type))
        for text in misses:
            with self.subTest(rule=rule_id, miss=text):
                self.assertNotIn(rule_id, self.ids(text, doc_type))

    def test_hos040_complaint_reply(self) -> None:
        """投诉答复：责任认定、赔偿承诺报 P1；转述诉求、指引途径、致歉不报。"""
        self.assert_cases("HOS-040", "投诉答复", hits=(
            "经调查，我院承担全部责任。",
            "我院同意赔偿2000元。",
            "医院决定给予补偿××元。",
            "经核实，值班医师处置存在过错。",
            "经核查，我院不承担责任。",
        ), misses=(
            "您要求我院赔偿5万元的诉求已收悉。",
            "您认为我院应承担全部责任。",
            "是否构成医疗事故，以鉴定结论为准。",
            "对您就诊过程中的不便，我院深表歉意。",
            "涉及赔偿的事项，请与医患关系办公室联系，通过协商、调解或诉讼途径解决。",
        ))
        levels = {i["level"] for i in hc.check_text("我院同意赔偿2000元。", "投诉答复", ruleset=self.ruleset)["issues"]
                  if i["id"] == "HOS-040"}
        self.assertEqual(levels, {"P1"})

    def test_hos040_only_for_complaint_reply_type(self) -> None:
        """不指定 --type 投诉答复 时不执行：RCA、整改等材料写处理意见另有规则管。"""
        for doc_type in (None, "整改", "质量分析", "行风"):
            with self.subTest(doc_type=doc_type):
                self.assertNotIn("HOS-040", self.ids("我院同意赔偿2000元。", doc_type))

    def test_hos041_insurance_self_check_without_items(self) -> None:
        self.assert_cases("HOS-041", None, hits=(
            "经自查，我院医保基金使用未发现问题。",
            "某医院关于医保基金使用自查自纠情况的报告\n本次自查自纠未发现违规使用医保基金问题。",
            "我院对医保基金使用情况开展自查，无违规。",
            "医保基金自查未逐项开展，未发现问题。",
        ), misses=(
            "自查范围为2024年1月至2025年12月医保结算病例。\n对照问题清单逐项自查，心血管内科领域未发现违规使用医保基金问题。",
            "本次医保基金自查自纠未发现问题，【待补：问题清单及逐项自查结果】。",
            "医保办抽查病历200份，未发现违规使用医保基金问题。",
            "本次自查有无违规使用医保基金情况，由医保办核实。",
            "经核查，未发现问题。",
        ))

    def test_hos042_refund_without_period(self) -> None:
        self.assert_cases("HOS-042", None, hits=(
            "我院已主动退回医保基金12.6万元。",
            "共追回违规费用3,200.5元。",
            "违规使用医保基金12.6万元，已于2026年5月10日全部退回。",
        ), misses=(
            "2024年1月至2025年12月期间违规费用12.6万元，已全部退回医保基金账户。",
            "自查期间为2024年至2025年。\n我院已主动退回医保基金12.6万元。",
            "已退回2025年度违规使用的医保基金3.2万元。",
            "退回患方红包2000元。",
            "应退回医保基金【待补：金额及所属期间】。",
        ))

    def test_must_pass_specimens_not_hit_by_new_rules(self) -> None:
        """既有必过标本按本类型、不指定类型、投诉答复三种方式检查，新规则都不得报出。"""
        for path in sorted(SPECIMENS.glob("必过-*.txt")):
            for mode in (None, "整改", "投诉答复"):
                with self.subTest(file=path.name, mode=mode):
                    got = [i for i in hc.check_file(path, mode, ruleset=self.ruleset)["issues"] if i["id"] in NEW_RULES]
                    self.assertEqual(got, [])

    def test_hos032_covers_complaint_reply(self) -> None:
        """投诉答复类型下，当事医务人员、投诉人实名照样报 HOS-032；岗位代称不报。"""
        self.assertIn("HOS-032", self.ids("当班护士李娜穿刺三次未请高年资护士协助。", "投诉答复"))
        self.assertNotIn("HOS-032", self.ids("当班护士穿刺三次未请高年资护士协助。", "投诉答复"))

    def test_rules_listed_with_basis(self) -> None:
        listed = {r.id: r for r in self.ruleset.rules + self.ruleset.procedural}
        for rid in NEW_RULES:
            with self.subTest(rule=rid):
                self.assertIn(rid, listed)
                self.assertEqual(listed[rid].level, "P1")
                self.assertTrue(listed[rid].basis)
        self.assertIn("投诉答复", self.ruleset.types)


if __name__ == "__main__":
    unittest.main()
