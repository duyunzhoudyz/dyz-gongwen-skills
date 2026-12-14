"""渠道布局、历史覆盖守卫、ZIP 可重复性和只读对账。"""
import ast
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools import build_channel_packages as build


class ChannelPackagesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.name = "gongwen-brief"
        self.skill = self.root / "skills" / self.name
        self.skill.mkdir(parents=True)
        self.output = self.root / "out"
        self.materials = self.root / "materials"
        self.records = self.materials / "redskill"
        self.records.mkdir(parents=True)
        self.put("SKILL.md", "---\nname: gongwen-brief\ndescription: 样稿\n---\n\n# 简报\n\n"
                 "读 \x60references/_shared/style/样稿.md\x60 和 \x60references/_shared/style/\x60。"
                 "见 \x60style/样稿.md\x60 和 \x60style/样稿\x60。\n")
        self.put("README.md", "读 references/_shared/style/样稿.md。\n")
        self.put("references/_shared/style/样稿.md", "样稿\n")
        self.put("scripts/check.py", "print('检查')\n")
        self.put("evals/case.json", "{}")
        self.put("manifest.json", json.dumps({
            "name": self.name, "version": "1.3.1",
            "shared": [{"src": "style/样稿.md"}, {"src": "scripts/check.py", "dest": "scripts/check.py"}],
            "prompt_bundle": ["references/_shared/style/样稿.md"]}))
        self.record("packages.json", [{"name": self.name, "display_name": "旧称", "description": "旧说明"}])
        self.record(self.name + ".submission.json", {
            "name": self.name, "version": "1.0.0", "previousSubmissions": [{"sha256": "旧哈希"}]})
        for name in build.RECORD_FILES:
            (self.records / name).write_bytes('{\r\n  "历史": true\r\n}\r\n'.encode())

    def put(self, path, text):
        f = self.skill / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text.encode())

    def record(self, path, data):
        (self.records / path).write_bytes(build.json_bytes(data))

    def invoke(self, *args, specify_materials=True):
        out = io.StringIO()
        options = ["--materials-dir", str(self.materials)] if specify_materials else []
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            status = build.main(["--skills-dir", str(self.skill.parent), "--output-dir",
                                 str(self.output), *options, *args])
        return status, out.getvalue()

    def test_layout_metadata_exclusions_and_reproducibility(self):
        hidden = ("__pycache__/x", "scripts/a.pyc", ".DS_Store", "Thumbs.db", ".env.sample",
                  ".gongwen/notes", "公文/稿.md", "a.key.local.bak")
        for path in hidden:
            self.put(path, "不分发")
        code, log = self.invoke()
        self.assertEqual(code, 0, log)
        hashes = {}
        for channel in build.CHANNELS:
            out = self.output / channel
            archive = out / (self.name + ".zip")
            hashes[channel] = hashlib.sha256(archive.read_bytes()).hexdigest()
            with zipfile.ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.namelist(), sorted(z.namelist()))
                self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in z.infolist()))
                self.assertFalse(set(hidden) & set(z.namelist()))
                self.assertEqual("evals/case.json" in z.namelist(), channel != "workbuddy")
                if channel == "publish":
                    self.assertEqual(set(p.name for p in out.iterdir()), {archive.name})
                else:
                    self.assertEqual({n: z.read(n) for n in z.namelist()}, {
                        p.relative_to(out / self.name).as_posix(): p.read_bytes()
                        for p in (out / self.name).rglob("*") if p.is_file()})
        red = self.output / "redskill"
        for path in build.RECORD_FILES:
            self.assertEqual((red / path).read_bytes(), (self.records / path).read_bytes())
        index = json.loads((red / "packages.json").read_bytes())[0]
        receipt = json.loads((red / (self.name + ".submission.json")).read_bytes())
        self.assertEqual(index["description"], "旧说明")
        self.assertEqual(index["zip"], self.name + ".zip")
        self.assertEqual(index["folder"], self.name)
        self.assertEqual(index["sha256"], receipt["sha256"])
        self.assertEqual(index["sha256"], hashes["redskill"])
        self.assertEqual(index["bytes"], (red / (self.name + ".zip")).stat().st_size)
        self.assertEqual(index["files"], len(build.list_files(red / self.name)))
        self.assertEqual(receipt["previousSubmissions"], [{"sha256": "旧哈希"}])
        self.assertEqual(receipt["version"], "1.0.0")
        for path, src in build.NOTICES.items():
            self.assertEqual((red / self.name / path).read_bytes(), (build.ROOT / src).read_bytes())
        readme = (red / self.name / "README.md").read_text(encoding="utf8")
        self.assertIn("旧称", readme)
        self.assertIn("样稿", readme)
        self.assertIn(build.RED_SIGN, readme)
        wb = self.output / "workbuddy" / self.name
        card = (wb / "SKILL.md").read_bytes()
        for line in ("name: dyz-gongwen-brief", "examples_en:", "version: 1.3.1",
                     "references/style-样稿.md", "references/style-*.md"):
            self.assertIn(line.encode(), card)
        self.assertIn(b"\r\n", card)
        self.assertEqual(card.count("references/style-样稿.md".encode()), 3)
        self.assertEqual((wb / "references/style-样稿.md").read_bytes(), "样稿\n".encode())
        manifest = json.loads((wb / "manifest.json").read_bytes())
        self.assertEqual(manifest["prompt_bundle"], ["references/style-样稿.md"])
        self.assertEqual(manifest["shared"][0]["dest"], "references/style-样稿.md")
        code, log = self.invoke()
        self.assertEqual(code, 0, log)
        for channel, digest in hashes.items():
            data = (self.output / channel / (self.name + ".zip")).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest)

    def test_read_only_check_and_channel_selection(self):
        code, _ = self.invoke("--check", "--channel", "workbuddy")
        self.assertEqual(code, 1)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.invoke("--channel", "workbuddy")[0], 0)
        self.assertEqual([p.name for p in self.output.iterdir()], ["workbuddy"])
        before = {p: p.stat().st_mtime_ns for p in self.output.rglob("*")}
        self.assertEqual(self.invoke("--check", "--channel", "workbuddy")[0], 0)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.output.rglob("*")})
        out = self.output / "workbuddy"
        for p in [out / (self.name + ".zip"), out / self.name / "README.md", out / "额外.txt"]:
            p.write_bytes(b"broken")
        code, log = self.invoke("--check", "--channel", "workbuddy")
        self.assertEqual(code, 1)
        for kind in ("多出 额外.txt", "内容不同 gongwen-brief.zip", "内容不同 gongwen-brief/README.md"):
            self.assertIn(kind, log)

    def test_publish_historical_changes_and_review_versions(self):
        pkg = build.Package("gongwen-humanize", {"SKILL.md": b"# Title\n",
                            "README.md": (build.FACT_CLAIM[0] + "\n").encode()}, {})
        build.publish_text(pkg, {})
        build.publish_text(pkg, {})
        self.assertEqual(pkg.text("SKILL.md").count(build.SIGN), 1)
        self.assertEqual(pkg.text("README.md").strip(), build.FACT_CLAIM[1])
        build.sign(pkg, build.RED_SIGN)
        self.assertNotIn(build.SIGN, pkg.text("SKILL.md"))
        for name, floor in build.RED_FLOORS.items():
            with self.subTest(name=name):
                self.assertEqual(build.version_at_least("1.0.0", floor), "1.0.1")
                self.assertEqual(build.version_at_least("1.10.0", floor), "1.10.0")
        self.assertEqual(build.version_at_least("0.9.9", build.WB_FLOOR), "1.0.0")

    def test_each_review_hunk_and_future_source_guard(self):
        for name in build.RED_FLOORS:
            original = build.source_package(build.ROOT / "skills" / name, (), str)
            pkg = build.Package(name, dict(original.files), original.sources)
            build.red_review(pkg, {})
            for names, path, label, old, new in build.REVIEW_PATCHES:
                if name not in names:
                    continue
                with self.subTest(name=name, rule=label):
                    self.assertIn(new, pkg.text(path))
                    broken = build.Package(name, dict(original.files), original.sources)
                    broken.files[path] = broken.text(path).replace(old, "上游另有改动").encode()
                    with self.assertRaisesRegex(build.BuildError, label):
                        build.red_review(broken, {})
            for names, path, label, legacy, old, new in build.MAIN_MERGES:
                if name not in names:
                    continue
                self.assertIn(new, pkg.text(path))
                for change in ("未来新句", legacy):
                    broken = build.Package(name, dict(original.files), original.sources)
                    broken.files[path] = broken.text(path).replace(old, change).encode()
                    with self.assertRaisesRegex(build.BuildError, label):
                        build.red_review(broken, {})
        with self.assertRaisesRegex(build.BuildError, "重复"):
            build.require_once("a\na\n", "a", "b", "审核")

    def test_crlf_review_matches_whole_lines_and_preserves_line_endings(self):
        source = "第一行\r\n目标原句\r\n第三行\r\n"
        self.assertEqual(build.require_once(source, "目标原句", "替换\n续行", "审核"),
                         "第一行\r\n替换\r\n续行\r\n第三行\r\n")
        self.assertEqual(build.require_once(source, "目标原句\n第三行", "替换", "审核"),
                         "第一行\r\n替换\r\n")
        for text in (source + "目标原句\n", source.replace("目标原句", "目标原句续")):
            with self.assertRaisesRegex(build.BuildError, "审核：原句缺失或重复"):
                build.require_once(text, "目标原句", "替换", "审核")
        pkg = build.Package(self.name, {"SKILL.md": b"# Title\r\n\r\nBody\r\n"}, {})
        build.sign(pkg, build.SIGN)
        self.assertEqual(pkg.text("SKILL.md"), "# Title\r\n\r\n" + build.SIGN + "\r\n\r\nBody\r\n")

    def test_named_runtime_path_and_references(self):
        config = build.CHANNELS["workbuddy"]
        pkg = build.source_package(build.ROOT / "skills/gongwen-review", config.exclude, config.rename)
        for rule in config.rules:
            rule(pkg, {})
        build.verify_references(pkg)
        code = pkg.text("scripts/gongwen_lint.py")
        self.assertIn('("references", "style-baseline.json")', code)
        self.assertIn("references/style-baseline.json", pkg.files)
        ast.parse(code)
        pkg.files["SKILL.md"] += b"\nreferences/not-here.md\n"
        with self.assertRaisesRegex(build.BuildError, "not-here.md"):
            build.verify_references(pkg)
        self.put("references/style-样稿.md", "重名")
        with self.assertRaisesRegex(build.BuildError, "重名"):
            build.source_package(self.skill, config.exclude, config.rename)
        for path in ("../a", "/a", "C:/a", "C:a", "a\\b", "a//b", "a/./b"):
            with self.subTest(path=path), self.assertRaises(build.BuildError):
                build.safe_path(path)

    def test_failed_switch_preserves_previous_channel(self):
        self.assertEqual(self.invoke("--channel", "publish")[0], 0)
        archive = self.output / "publish" / (self.name + ".zip")
        before = archive.read_bytes()
        self.put("README.md", "新版")
        original = build.rename_dir
        def fail_install(src, dest):
            if "-new-" in src.parent.name:
                raise PermissionError("测试切换失败")
            original(src, dest)
        with patch.object(build, "rename_dir", side_effect=fail_install):
            self.assertEqual(self.invoke("--channel", "publish")[0], 1)
        self.assertEqual(archive.read_bytes(), before)
        self.assertEqual([p.name for p in self.output.iterdir()], ["publish"])

    def test_missing_materials_leave_existing_outputs_untouched(self):
        missing = self.root / "missing"
        for channel in ("publish", "workbuddy"):
            code, log = self.invoke("--materials-dir", str(missing), "--channel", channel)
            self.assertEqual(code, 0, log)
        before = {p: p.stat().st_mtime_ns for p in self.output.rglob("*")}
        for selection in ((), ("--channel", "redskill")):
            code, log = self.invoke("--materials-dir", str(missing), *selection)
            self.assertEqual(code, 1)
            for message in (str(missing / "redskill/packages.json"), "维护者", "--materials-dir", build.MATERIALS_ENV):
                self.assertIn(message, log)
            self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.output.rglob("*")})
        (self.records / build.RECORD_FILES[-1]).unlink()
        code, log = self.invoke()
        self.assertEqual(code, 1)
        self.assertIn(build.RECORD_FILES[-1], log)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.output.rglob("*")})

    def test_materials_environment_and_cli_precedence(self):
        with patch.dict(os.environ, {build.MATERIALS_ENV: str(self.materials)}):
            code, log = self.invoke("--channel", "redskill", specify_materials=False)
            self.assertEqual(code, 0, log)
        with patch.dict(os.environ, {build.MATERIALS_ENV: str(self.root / "missing")}):
            code, log = self.invoke("--check", "--channel", "redskill")
            self.assertEqual(code, 0, log)
            code, log = self.invoke("--check", "--channel", "redskill", "--records-dir",
                                    str(self.records), specify_materials=False)
            self.assertEqual(code, 0, log)

    def test_descriptions_with_crlf(self):
        self.put("SKILL.md", "---\r\nname: gongwen-brief\r\ndescription: 样稿\r\nextra: true\r\n---\r\n# 简报\r\n")
        pkg = build.source_package(self.skill, (), str)
        build.red_assets(pkg, {"cards": {self.name: {"display_name": "示例"}}})
        self.assertNotIn("\r", pkg.text("README.md"))
        build.wb_card(pkg, {})
        self.assertIn("description: 样稿\ndescription_zh:", pkg.text("SKILL.md"))

    def test_format_platform_description_and_receipt(self):
        name = "gongwen-format"
        self.skill = self.skill.rename(self.skill.with_name(name))
        self.record("packages.json", [{"name": name, "display_name": "样例", "description": "排成 Word。仅改格式。"}])
        self.record(name + ".submission.json", {"name": name, "version": "1.0.0",
                    "description": "旧简介。", "summary": "排成 Word。 样例署名。"})
        out = self.output / "redskill"
        html = ("日常通知可生成单文件 HTML，不用装 python-docx 等额外依赖，浏览器里就能打印、存 PDF 或一键复制；"
                "没装国标字体时按系统字体显示，正式送签仍用 Word 版。")
        for addition in ("", html):
            with self.subTest(has_html=bool(addition)):
                if addition:
                    self.put("scripts/build_html.py", "# 合成夹具\n")
                code, log = self.invoke("--channel", "redskill")
                self.assertEqual(code, 0, log)
                description = json.loads((out / "packages.json").read_bytes())[0]["description"]
                receipt = json.loads((out / (name + ".submission.json")).read_bytes())
                self.assertEqual(description, "排成 Word。" + addition + "仅改格式。")
                self.assertEqual(receipt["description"], "旧简介。" + addition)
                self.assertEqual(receipt["summary"], "排成 Word。" + addition + " 样例署名。")
                self.assertEqual(receipt["version"], "1.0.0")
        self.assertEqual(build.add_format_html_description(description), description)
        previous = "日常通知可生成单文件 HTML，无需安装字体或额外依赖，浏览器里就能打印、存 PDF 或一键复制。"
        self.assertEqual(build.add_format_html_description("排成 Word。" + previous + "仅改格式。"),
                         "排成 Word。" + html + "仅改格式。")

    def test_redskill_skips_skill_without_submission_record(self):
        # 新技能尚未在 RedSkill 投稿：本渠道跳过并提示，其他渠道照常打包。
        fresh = self.skill.parent / "gongwen-reply"
        shutil.copytree(self.skill, fresh)
        manifest = json.loads((fresh / "manifest.json").read_bytes())
        manifest["name"] = fresh.name
        (fresh / "manifest.json").write_bytes(json.dumps(manifest).encode())
        card = fresh / "SKILL.md"
        card.write_bytes(card.read_bytes().replace(b"name: gongwen-brief", b"name: gongwen-reply"))
        code, log = self.invoke("--channel", "redskill")
        self.assertEqual(code, 0, log)
        red = self.output / "redskill"
        self.assertTrue((red / (self.name + ".zip")).is_file())
        self.assertFalse((red / (fresh.name + ".zip")).exists())
        self.assertEqual([c["name"] for c in json.loads((red / "packages.json").read_bytes())], [self.name])
        self.assertIn("跳过 gongwen-reply", log)
        code, log = self.invoke("--channel", "publish")
        self.assertEqual(code, 0, log)
        self.assertTrue((self.output / "publish" / (fresh.name + ".zip")).is_file())

    def test_second_channel_guard_failure_leaves_output_untouched(self):
        archive = self.output / "publish" / "old.zip"
        archive.parent.mkdir(parents=True)
        archive.write_bytes(b"previous release")
        before = {p: p.stat().st_mtime_ns for p in self.output.rglob("*")}
        direct = self.skill.parent / "gongwen-direct"
        shutil.copytree(build.ROOT / "skills" / direct.name, direct)
        card = direct / "SKILL.md"
        card.write_bytes(card.read_bytes().replace("共用稀缺配额".encode(), "上游改词".encode()))
        self.record("packages.json", [{"name": name, "display_name": name}
                                      for name in (self.name, direct.name)])
        channels = {name: build.CHANNELS[name] for name in ("publish", "redskill")}
        with patch.dict(build.CHANNELS, channels, clear=True):
            code, log = self.invoke()
        self.assertEqual(code, 1, log)
        self.assertIn("gongwen-direct/SKILL.md（新版确认义务·85）：原句缺失或重复", log)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.output.rglob("*")})
        self.assertEqual(archive.read_bytes(), b"previous release")

    def test_default_output_without_local_backup_only_blocks_the_historical_set(self):
        self.output = self.root / "dist"
        with patch.object(build, "ROOT", self.root), patch.object(build, "BACKUP", self.output / "旧版"):
            for _ in range(2):
                self.assertEqual(self.invoke("--channel", "publish")[0], 0)
            old = self.output / "publish" / "gongwen.zip"
            old.write_bytes(b"historical fixture")
            digest = hashlib.sha256(old.read_bytes()).hexdigest()
            with patch.dict(build.OLD_ROUTER_SHA256, publish=digest):
                code, log = self.invoke("--channel", "publish")
                self.assertEqual(code, 1)
                self.assertIn("移存 11 月旧包", log)
                self.assertEqual(old.read_bytes(), b"historical fixture")


class RealMaterialsTest(unittest.TestCase):
    def test_redskill_records_and_versions(self):
        materials = Path(os.environ.get(build.MATERIALS_ENV) or build.BACKUP)
        records = materials / "redskill"
        if not records.is_dir():
            self.skipTest("未提供真实 RedSkill 渠道素材，可设置 " + build.MATERIALS_ENV)
        files, _ = build.plan(build.ROOT / "skills", "redskill", records)
        cards = json.loads(files["packages.json"])
        self.assertEqual(len(cards), 22)
        for key in build.RECORD_FILES:
            self.assertEqual(files[key], (records / key).read_bytes())
        for card in cards:
            name = card["name"]
            receipt = name + ".submission.json"
            self.assertEqual(json.loads(files[receipt])["version"], json.loads((records / receipt).read_bytes())["version"])
            self.assertEqual(hashlib.sha256(files[card["zip"]]).hexdigest(), card["sha256"])
            source = json.loads((build.ROOT / "skills" / name / "manifest.json").read_bytes())
            self.assertEqual(json.loads(files[name + "/manifest.json"])["version"], source["version"])


if __name__ == "__main__":
    unittest.main()
