# -*- coding: utf-8 -*-
"""tools/install.py 的单元测试（用临时 home 和 cwd，不写入真实用户目录）。"""
from __future__ import annotations

import errno
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.tools.fixtures import TempRepoTestCase, run_quiet, write_text

import install


class InstallTest(TempRepoTestCase):

    def setUp(self):
        super().setUp()
        self.home = self.tmp / "用户 目录"
        self.cwd = self.tmp / "项目 目录"
        self.home.mkdir()
        self.cwd.mkdir()

    def install(self, *args: str, stamp: str = "20261016-120000"):
        return run_quiet(
            install.main,
            ["--root", str(self.root), *args],
            home=self.home,
            cwd=self.cwd,
            stamp=stamp,
        )

    def all_files(self, base: Path):
        return sorted(p.relative_to(base).as_posix() for p in base.rglob("*"))

    def test_list_targets(self):
        code, out = self.install("--list-targets")
        self.assertEqual(code, 0)
        for key in ("claude", "codex", "agents", "cursor", "gemini", "copilot",
                    "qwen", "kimi", "codebuddy", "trae"):
            self.assertIn(key, out)
        self.assertIn("~/.kimi-code/skills", out)
        self.assertIn(".github/skills", out)

    def test_requires_target(self):
        self.repo.add_skill()
        self.assertEqual(self.install()[0], 2)
        self.assertEqual(self.install("--target", "nope")[0], 2)
        self.assertEqual(self.install("--target", "claude", "--skills", "gongwen-none")[0], 2)

    def test_empty_repo(self):
        code, out = self.install("--target", "claude")
        self.assertEqual(code, 0)
        self.assertIn("还没有可安装的 skill", out)

    def test_dry_run_changes_nothing(self):
        self.repo.add_skill()
        code, out = self.install("--target", "claude,trae", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("[dry-run]", out)
        self.assertEqual(self.all_files(self.home), [])
        self.assertEqual(self.all_files(self.cwd), [])

    def test_install_user_scope(self):
        d = self.repo.add_skill()
        write_text(d / "scripts/__pycache__/x.pyc", "缓存")
        code, out = self.install("--target", "claude", "--target", "qwen")
        self.assertEqual(code, 0, out)
        for rel in (".claude/skills", ".qwen/skills"):
            dest = self.home / rel / "gongwen-demo"
            self.assertEqual(
                (dest / "SKILL.md").read_bytes(), (d / "SKILL.md").read_bytes()
            )
            self.assertTrue((dest / "references/_shared/guardrails.md").is_file())
            self.assertFalse((dest / "scripts/__pycache__").exists())

    def test_user_dirs_not_copied(self):
        # 仓库内 skill 目录下的单位画像、用户产出不得复制到安装目录
        d = self.repo.add_skill()
        write_text(d / ".gongwen/单位画像.md", "内部信息\n")
        write_text(d / "公文/20261016-测试/正文.txt", "用户草稿\n")
        code, out = self.install("--target", "claude", "--scope", "project")
        self.assertEqual(code, 0, out)
        dest = self.cwd / ".claude/skills/gongwen-demo"
        self.assertTrue((dest / "SKILL.md").is_file())
        self.assertFalse((dest / ".gongwen").exists())
        self.assertFalse((dest / "公文").exists())

    def test_project_scope(self):
        self.repo.add_skill()
        code, out = self.install("--target", "copilot", "--scope", "project")
        self.assertEqual(code, 0, out)
        self.assertTrue((self.cwd / ".github/skills/gongwen-demo/SKILL.md").is_file())
        self.assertEqual(self.all_files(self.home), [])

    def test_skills_filter(self):
        self.repo.add_skill("gongwen-a")
        self.repo.add_skill("gongwen-b")
        code, out = self.install("--target", "cursor", "--skills", "gongwen-b")
        self.assertEqual(code, 0, out)
        base = self.home / ".cursor/skills"
        self.assertEqual(sorted(p.name for p in base.iterdir()), ["gongwen-b"])

    def test_existing_unidentified_directory_is_kept(self):
        self.repo.add_skill()
        dest = self.home / ".claude/skills/gongwen-demo"
        write_text(dest / "mine.txt", "用户自己的修改")
        code, out = self.install("--target", "claude")
        self.assertEqual(code, 1, out)
        self.assertIn("保留", out)
        self.assertEqual(self.all_files(dest), ["mine.txt"])

    def test_force_backs_up_without_deleting(self):
        self.repo.add_skill()
        base = self.home / ".claude/skills"
        backups = base.parent / "gongwen-backups"
        self.assertEqual(self.install("--target", "claude")[0], 0)
        for count in (1, 2):
            code, out = self.install("--target", "claude", "--force")
            self.assertEqual(code, 0, out)
            self.assertIn("已更新 1", out)
            copies = sorted(backups.glob("*/gongwen-demo/SKILL.md"))
            self.assertEqual(len(copies), count)
            self.assertTrue(all(p.read_bytes() == (base / "gongwen-demo/SKILL.md").read_bytes()
                                for p in copies))
            self.assertEqual([p.name for p in base.iterdir()], ["gongwen-demo"])

    def test_compare_bytes_even_with_same_size_and_mtime(self):
        src = self.repo.add_skill()
        payload = write_text(src / "版本.txt", "AA")
        (src / "空目录").mkdir()
        write_text(src / "__pycache__/x.pyc", "缓存")
        base = self.cwd / ".cursor/skills"
        args = ("--target", "cursor", "--scope", "project")
        self.assertEqual(self.install(*args)[0], 0)
        live = base / src.name / payload.name
        before = live.stat()
        code, out = self.install(*args)
        self.assertEqual(code, 0, out)
        self.assertIn("已是最新 1", out)
        self.assertEqual(live.stat().st_mtime_ns, before.st_mtime_ns)
        self.assertFalse((base.parent / "gongwen-backups").exists())

        live.write_bytes(b"BB")
        os.utime(live, ns=(before.st_atime_ns, before.st_mtime_ns))
        code, out = self.install(*args)
        self.assertEqual(code, 0, out)
        self.assertIn("已更新 1", out)
        self.assertEqual(live.read_bytes(), b"AA")
        backup = base.parent / "gongwen-backups/20261016-120000" / src.name
        self.assertEqual((backup / payload.name).read_bytes(), b"BB")

    def test_runtime_files_are_ignored_on_both_sides(self):
        src = self.repo.add_skill()
        args = ("--target", "claude")
        live = self.home / ".claude/skills" / src.name
        names = ("__pycache__/module", "module.pyc", "module.pyo", ".DS_Store", "Thumbs.db")
        for name in names:
            write_text(src / "references" / name, "源缓存")
        self.assertEqual(self.install(*args)[0], 0)
        for name in names:
            self.assertFalse((live / "references" / name).exists())
            write_text(live / "references" / name, "运行后生成")
        for extra in (("--dry-run",), ()):
            code, out = self.install(*args, *extra)
            self.assertEqual(code, 0, out)
            self.assertIn("已是最新 1", out)
            self.assertIn(("[dry-run] " if extra else "") + "本次没有产生备份。", out.splitlines())
        self.assertFalse((live.parent.parent / "gongwen-backups").exists())
        for name in names:
            self.assertEqual((live / "references" / name).read_text(encoding="utf-8"), "运行后生成")

    def test_reports_custom_files_including_private_dirs_with_limit(self):
        src = self.repo.add_skill()
        args = ("--target", "claude")
        live = self.home / ".claude/skills" / src.name
        backup = live.parent.parent / "gongwen-backups/20261016-120000" / src.name
        self.assertEqual(self.install(*args)[0], 0)
        extras = [".gongwen/画像.md", "公文/稿.txt"] + [f"资产/{i}.pyc.bak" for i in range(5)]
        for name in extras + ["公文/__pycache__/module.pyc", "公文/Thumbs.db"]:
            write_text(live / name, "私人资料")
        write_text(src / "公文/稿.txt", "安装源里排除的资料")
        for extra in (("--force", "--dry-run"), ()):
            code, out = self.install(*args, *extra)
            self.assertEqual(code, 0, out)
            note, = [s for s in out.splitlines() if "你自己加的文件" in s]
            self.assertIn(src.name, note)
            self.assertIn("共 7 个", note)
            self.assertIn("没有带到新版", note)
            self.assertIn(str(backup), note)
            self.assertEqual("[dry-run]" in note, bool(extra))
            for name in extras[:5]:
                self.assertIn(name, note)
            for name in extras[5:] + ["Thumbs.db", "__pycache__"]:
                self.assertNotIn(name, note)
        for name in extras:
            self.assertEqual((backup / name).read_text(encoding="utf-8"), "私人资料")
            self.assertFalse((live / name).exists())

    def test_backup_summary_only_lists_changed_targets_and_warns_copilot_project(self):
        self.repo.add_skill()
        args = ("--target", "copilot,qwen", "--scope", "project")
        code, out = self.install(*args)
        self.assertEqual(code, 0, out)
        self.assertIn("本次没有产生备份。", out.splitlines())
        self.assertNotIn("提交到 Git", out)
        base = self.cwd / ".github"
        write_text(base / "skills/gongwen-demo/个人模板", "旧文件")
        for extra in (("--dry-run",), ()):
            code, out = self.install(*args, *extra)
            self.assertEqual(code, 0, out)
            prefix = "[dry-run] " if extra else ""
            self.assertIn(prefix + "备份位置：" + str(base / "gongwen-backups"), out.splitlines())
            self.assertIn(prefix + "请勿把 .github/gongwen-backups/ 备份文件夹提交到 Git。", out)
            self.assertFalse((self.cwd / ".qwen/gongwen-backups").exists())
        code, out = self.install(*args)
        self.assertEqual(code, 0, out)
        self.assertIn("本次没有产生备份。", out)
        self.assertNotIn("提交到 Git", out)

    def test_partial_copy_failure_preserves_old_and_never_publishes_new(self):
        self.repo.add_skill("gongwen-a")
        args = ("--target", "codex")
        self.assertEqual(self.install(*args)[0], 0)
        self.repo.add_skill("gongwen-b")
        base = self.home / ".agents/skills"
        write_text(base / "gongwen-a/旧文件.txt", "旧稿")
        before = self.all_files(base)

        def fail_copy(src, staged, **kwargs):
            write_text(Path(staged) / "一半.txt", "复制中断")
            raise OSError("写入失败")

        with mock.patch.object(install.shutil, "copytree", side_effect=fail_copy):
            code, out = self.install(*args)
        self.assertEqual(code, 1, out)
        self.assertIn("写入失败", out)
        self.assertEqual(self.all_files(base), before)
        self.assertFalse((base.parent / "gongwen-backups").exists())
        self.assertEqual((base / "gongwen-a/旧文件.txt").read_text(encoding="utf-8"), "旧稿")

    def test_publish_failure_restores_backup_and_other_skill_still_installs(self):
        src = self.repo.add_skill("gongwen-a")
        args = ("--target", "codex")
        self.assertEqual(self.install(*args)[0], 0)
        dest = self.home / ".agents/skills/gongwen-a"
        self.repo.add_skill("gongwen-b")
        original = (dest / "README.md").read_bytes()
        write_text(src / "README.md", "新版")
        rename = Path.rename

        def fail_publish(path, target):
            if path.parent.name.startswith(".gongwen-") and target == dest:
                raise OSError("目标目录被占用")
            return rename(path, target)

        with mock.patch.object(Path, "rename", fail_publish):
            code, out = self.install(*args)
        self.assertEqual(code, 1, out)
        self.assertIn("目标目录被占用", out)
        self.assertIn("新装 1、已更新 0", out)
        self.assertEqual((dest / "README.md").read_bytes(), original)
        self.assertTrue((dest.parent / "gongwen-b/SKILL.md").is_file())
        self.assertFalse((dest.parent.parent / "gongwen-backups").exists())

    def test_failed_restore_reports_where_to_recover_only_backup(self):
        src = self.repo.add_skill()
        args = ("--target", "qwen")
        self.assertEqual(self.install(*args)[0], 0)
        dest = self.home / ".qwen/skills" / src.name
        backup = self.home / ".qwen/gongwen-backups/20261016-120000" / src.name
        original = (dest / "SKILL.md").read_bytes()
        rename = Path.rename

        def deny_move_back(path, target):
            if target == dest:
                raise PermissionError("目录被占用")
            return rename(path, target)

        with mock.patch.object(Path, "rename", deny_move_back):
            code, out = self.install(*args, "--force")
        self.assertEqual(code, 1, out)
        line, = [s for s in out.splitlines() if "失败  " in s]
        self.assertIn(str(backup), line)
        self.assertIn("可以手工挪回 skills 目录", line)
        self.assertIn("备份位置：" + str(backup.parent.parent), out.splitlines())
        self.assertFalse(dest.exists())
        self.assertEqual((backup / "SKILL.md").read_bytes(), original)

    def test_cross_device_fresh_upgrade_and_legacy_move(self):
        src = self.repo.add_skill()
        args = ("--target", "claude")
        base = self.home / ".claude/skills"
        archive = base.parent / "gongwen-backups"
        dest = base / src.name
        legacy = base / (src.name + ".bak-20250101-010101")
        rename = Path.rename
        crossings = []

        def separate_volumes(path, target):
            if (base in path.parents) != (base in target.parents):
                crossings.append(path)
                raise OSError(errno.EXDEV, "跨文件系统")
            return rename(path, target)

        with mock.patch.object(Path, "rename", separate_volumes):
            code, out = self.install(*args)
            self.assertEqual(code, 0, out)
            self.assertEqual(crossings, [])
            write_text(legacy / "SKILL.md", (dest / "SKILL.md").read_text(encoding="utf-8"))
            write_text(legacy / "旧稿", "历史")
            write_text(dest / "旧稿", "用户")
            code, out = self.install(*args)
        self.assertEqual(code, 0, out)
        self.assertEqual(crossings, [legacy, dest])
        self.assertIn("已更新 1", out)
        self.assertIn("移走旧备份 1", out)
        self.assertEqual(list(base.iterdir()), [dest])
        self.assertEqual((dest / "SKILL.md").read_bytes(), (src / "SKILL.md").read_bytes())
        self.assertEqual((archive / "legacy" / legacy.name / "旧稿").read_text(encoding="utf-8"), "历史")
        self.assertEqual((archive / "20261016-120000" / src.name / "旧稿").read_text(encoding="utf-8"), "用户")

    def test_unverified_reminder(self):
        self.repo.add_skill()
        note = install.UNVERIFIED_NOTE
        code, out = self.install("--target", "trae", "--dry-run")
        self.assertIn(note, out)
        code, out = self.install("--target", "codebuddy", "--dry-run")
        self.assertIn(note, out)
        code, out = self.install("--target", "codebuddy", "--scope", "project", "--dry-run")
        self.assertNotIn(note, out)
        code, out = self.install("--target", "claude", "--dry-run")
        self.assertNotIn(note, out)

    def test_shared_directory_installed_once(self):
        self.repo.add_skill()
        code, out = self.install("--target", "codex,agents")
        self.assertEqual(code, 0, out)
        self.assertIn("目录相同", out)
        self.assertNotIn("跳过  gongwen-demo", out)
        self.assertTrue((self.home / ".agents/skills/gongwen-demo/SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
