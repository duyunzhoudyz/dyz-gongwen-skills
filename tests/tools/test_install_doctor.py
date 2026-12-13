# -*- coding: utf-8 -*-
"""tools/install.py --doctor 的单元测试：只读体检，不写入任何文件。"""
from __future__ import annotations

from tests.tools import test_install_auto_pack_uninstall as base
from tests.tools.fixtures import write_text

CORE = ["gongwen", "gongwen-draft"]
PACKS = {"hospital": ["gongwen-hospital"]}


class DoctorTest(base.InstallTestBase):

    def setUp(self):
        super().setUp()
        self.add_skills("gongwen", "gongwen-draft", "gongwen-hospital")
        self.make_marketplace(core=CORE, packs=PACKS)
        self.skills = self.home / ".claude" / "skills"

    def doctor(self, *args: str):
        return self.run_install("--doctor", "--target", "claude", *args)

    def test_nothing_installed_is_healthy(self):
        code, out = self.doctor()
        self.assertEqual(code, 0, out)
        self.assertIn("未安装本项目的 skill", out)
        self.assertIn("没有需要处理的问题", out)
        self.assertIn("Python", out)

    def test_fresh_install_is_healthy_and_doctor_writes_nothing(self):
        self.assertEqual(self.run_install("--target", "claude", "--pack", "hospital")[0], 0)
        before = self.snapshot(self.home)
        code, out = self.doctor()
        self.assertEqual(code, 0, out)
        self.assertIn("已装 3 个，其中 3 个与本仓库一致", out)
        self.assertEqual(self.snapshot(self.home), before)

    def test_local_change_is_reported(self):
        self.assertEqual(self.run_install("--target", "claude")[0], 0)
        write_text(self.skills / "gongwen-draft" / "SKILL.md", "---\nname: gongwen-draft\n---\n本地改过\n")
        code, out = self.doctor()
        self.assertEqual(code, 1, out)
        self.assertIn("需处理  gongwen-draft：已装 0.1.0，本仓库 0.1.0，内容不一致", out)
        self.assertIn("已装 2 个，其中 1 个与本仓库一致", out)

    def test_incomplete_core_is_reported(self):
        self.assertEqual(self.run_install("--target", "claude", "--skills", "gongwen")[0], 0)
        code, out = self.doctor()
        self.assertEqual(code, 1, out)
        self.assertIn("核心 skill 没装全，缺：gongwen-draft", out)

    def test_foreign_directory_with_same_name_is_flagged(self):
        write_text(self.skills / "gongwen" / "别人的文件.txt", "不是本项目的 skill\n")
        code, out = self.doctor()
        self.assertEqual(code, 1, out)
        self.assertIn("需留意  gongwen：同名路径无法确认为本项目的 skill", out)

    def test_missing_fonts_are_listed_by_name_only(self):
        stub = ("import json\n"
                "print(json.dumps({'missing_fonts': [{'font': '方正小标宋简体', 'role': '小标宋', 'guide': {'usage': '标题'}}]}))\n")
        write_text(self.root / "skills" / "gongwen-format" / "scripts" / "gw_fonts.py", stub)
        code, out = self.doctor()
        self.assertEqual(code, 0, out)
        self.assertIn("标准字体     缺 1 款：方正小标宋简体；", out)
        self.assertNotIn("guide", out)

    def test_without_target_checks_detected_tools(self):
        (self.home / ".claude").mkdir(exist_ok=True)
        code, out = self.run_install("--doctor")
        self.assertEqual(code, 0, out)
        self.assertIn("目标 claude", out)

    def test_without_target_and_no_tool_returns_3(self):
        code, _out = self.run_install("--doctor")
        self.assertEqual(code, 3)
