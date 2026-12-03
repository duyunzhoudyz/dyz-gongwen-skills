# -*- coding: utf-8 -*-
"""Windows 发布升级演练。仓库根目录运行 python -X utf8 tests/tools/install_upgrade_trial.py。"""
import hashlib
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
TAGS = ("v1.2.0", "v1.1.0", "v1.3.0")


def manifest(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file()}


def wrapper(shell, source, project, *extra):
    if shell.endswith("bash.exe"):
        cmd = [shell, (source / "install.sh").as_posix()]
    else:
        cmd = [shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
               "-File", str(source / "install.ps1")]
    cmd.extend(["--target", "claude", "--scope", "project", *extra])
    env = dict(os.environ, PYTHONUTF8="0", PYTHONIOENCODING="gbk", PYTHONDONTWRITEBYTECODE="1",
               USERPROFILE=str(project), HOME=str(project), BASH_ENV="")
    result = subprocess.run(cmd, cwd=project, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = result.stdout.decode("utf-8").replace("\r\n", "\n")
    print(subprocess.list2cmdline(cmd), "退出码", result.returncode, flush=True)
    if result.returncode:
        raise RuntimeError(output)
    return output


def main():
    bash = Path(shutil.which("git.exe")).resolve().parents[1] / "bin/bash.exe"
    names = sorted(p.name for p in (ROOT / "skills").iterdir() if p.is_dir() and (p / "SKILL.md").is_file())
    assert len(names) == 22
    with tempfile.TemporaryDirectory(prefix="公文 升级-") as tmp:
        work = Path(tmp)
        # 本地运行过脚本的源码树可能已有缓存。只在构造预期安装清单时排除它们，备份仍逐文件核对。
        clean_source = work / "安装源"
        shutil.copytree(ROOT / "skills", clean_source, ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", "*.pyo", ".DS_Store", "Thumbs.db", ".gongwen", "公文"))
        expected = manifest(clean_source)
        for tag in TAGS:
            archive = work / (tag + ".zip")
            subprocess.run(["git", "archive", "--format=zip", "-o", str(archive), tag, "--",
                            "skills", ".claude-plugin/marketplace.json", "tools/install.py",
                            "install.ps1", "install.sh"], cwd=ROOT, check=True)
            source = work / tag
            with zipfile.ZipFile(archive) as package:
                package.extractall(source)
            old = manifest(source / "skills")
            changed = {p.split("/", 1)[0] for p in old.keys() | expected.keys()
                       if old.get(p) != expected.get(p)}
            expected_backup = {p: digest for p, digest in old.items() if p.split("/", 1)[0] in changed}
            for shell in ("powershell.exe", "pwsh.exe", str(bash)):
                project = work / tag / Path(shell).stem
                project.mkdir()
                active = project / ".claude/skills"
                wrapper(shell, source, project, "--pack", "all")
                assert manifest(active) == old, (tag, shell, "旧版安装不完整")
                output = wrapper(shell, ROOT, project)
                print(output[output.index("汇总："):].strip(), flush=True)
                assert sorted(p.name for p in active.iterdir()) == names, (tag, shell, "目录清单不同")
                assert manifest(active) == expected, (tag, shell, "文件内容不同")
                backups = active.parent / "gongwen-backups"
                if changed:
                    runs = list(backups.iterdir())
                    assert len(runs) == 1 and manifest(runs[0]) == expected_backup, (tag, shell, "旧版备份不完整")
                else:
                    assert not backups.exists(), (tag, shell, "内容相同时生成了备份")
                print(f"{tag} {Path(shell).stem}：{len(names)} 个目录，0 个 .bak-，"
                      f"{len(expected)} 个文件 SHA-256 一致，备份 {len(changed)} 个包", flush=True)
        source = work / "v1.3.0"
        project = work / "真实旧备份"
        project.mkdir()
        active = project / ".claude/skills"
        wrapper("pwsh.exe", source, project, "--pack", "all")
        for run in (1, 2):
            (active / "gongwen/旧版手稿.txt").write_text(f"第 {run} 次升级前的草稿", encoding="utf-8")
            wrapper("pwsh.exe", source, project, "--pack", "all", "--force")
        old_backups = {p.name: manifest(p) for p in active.glob("*.bak-*")}
        assert len(old_backups) == 2 * len(names)
        output = wrapper("pwsh.exe", ROOT, project)
        print("v1.3.0 两次强制重装后的迁移", flush=True)
        print(output[output.index("汇总："):].strip(), flush=True)
        legacy = active.parent / "gongwen-backups/legacy"
        assert {p.name: manifest(p) for p in legacy.iterdir()} == old_backups
        assert sorted(p.name for p in active.iterdir()) == names and manifest(active) == expected
        assert f"移走旧备份 {len(old_backups)}" in output
        print(f"{len(old_backups)} 份旧备份 SHA-256 全部一致，skills 下 {len(names)} 个目录、0 个 .bak-", flush=True)
        print("skills 目录：" + "、".join(names))


if __name__ == "__main__":
    main()
