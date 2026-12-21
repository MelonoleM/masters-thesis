"""Shared Windows/macOS/Linux workspace entry point. No implicit commits or pushes."""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def git(root, *args):
    result = subprocess.run(["git", *args], cwd=root, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"git {args[0]} 失败")
    return result.stdout.rstrip("\n")


def state(root):
    for marker in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply"):
        if (root / git(root, "rev-parse", "--git-path", marker)).exists():
            raise ValueError("请先处理未完成的 Git 操作")
    branch = git(root, "symbolic-ref", "--short", "HEAD")
    upstream = git(root, "for-each-ref", "--format=%(upstream)", "refs/heads/" + branch)
    if upstream != "refs/remotes/origin/" + branch:
        raise ValueError("需要跟踪 origin 上的同名分支，请先确认分支及上游")
    return branch


def sync(root, start):
    branch = state(root)
    print(f"当前分支 {branch}", flush=True)
    if start and git(root, "status", "--porcelain", "-uall"):
        raise ValueError("本地有未提交内容，未拉取。请先查看 git status")
    git(root, "fetch", "--no-tags", "origin", "refs/heads/" + branch)
    remote = git(root, "rev-parse", "FETCH_HEAD")
    ahead, behind = map(int, git(root, "rev-list", "--left-right", "--count",
                                 "HEAD..." + remote).split())
    if ahead and behind:
        raise ValueError("本地和远端已分叉，请先核对两边的提交，未合并")
    if behind:
        if not start:
            raise ValueError("远端已有新提交，请先核对两边的进度，未推送")
        if git(root, "status", "--porcelain", "-uall") or state(root) != branch:
            raise ValueError("同步期间本地有变化，已停止")
        git(root, "merge", "--ff-only", "--no-overwrite-ignore", remote)
    if ahead:
        print(f"注意，本地有 {ahead} 个提交尚未推送")
    print("本地", git(root, "rev-parse", "--short", "HEAD"), "远端", remote[:7])


def doctor():
    if sys.version_info < (3, 11) or sys.prefix == sys.base_prefix:
        raise ValueError("需要 Python 3.11+ 项目虚拟环境")
    from importlib.metadata import PackageNotFoundError, version
    print("Python", sys.version.split()[0], git(ROOT, "--version"))
    errors = []
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, expected = line.split("==")
        try:
            actual = version(name)
        except PackageNotFoundError:
            actual = "缺失"
        if actual != expected:
            errors.append(f"{name} {actual}，需要 {expected}")
    if errors:
        raise ValueError("，".join(errors) + "。请运行 python work.py setup")
    subprocess.run([sys.executable, "-m", "pip", "check"], cwd=ROOT, check=True)


SENSITIVE = re.compile(
    rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|(?:gh[pousr]_|github_pat_)[\w]{25,}|"
    rb"(?:password|api[_-]?key|access[_-]?token|cookie|authorization)\s*['\"]?\s*[:=]\s*['\"]?\S{8,}",
    re.I)


def review(root):
    names = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    errors = []
    for name in filter(None, names.split("\0")):
        path = root / name
        if (path.is_symlink() or path.name.lower() in {"cookies.txt", "id_rsa", "id_ed25519"}
                or path.suffix.lower() in {".ovpn", ".p12", ".har", ".kdbx", ".caj"}):
            errors.append(name)
        elif path.is_file():
            if path.stat().st_size > 5 * 1024 * 1024 or SENSITIVE.search(path.read_bytes()):
                errors.append(name)
    # A previously staged secret might no longer be present in the working copy.
    diff = git(root, "diff", "--cached", "--no-ext-diff", "--no-textconv", "-U0")
    if any(SENSITIVE.search(line.encode()) for line in diff.splitlines() if line.startswith("+")):
        errors.append("暂存区新增内容")
    if errors:
        raise ValueError("请复核疑似敏感内容、链接或大文件：" + "、".join(errors))
    git(root, "diff", "--check")
    git(root, "diff", "--cached", "--check")
    changed = git(root, "status", "--porcelain", "-uall")
    print(changed or "工作区干净")
    if changed and "HANDOFF.md" not in changed:
        raise ValueError("有工作改动，请先更新 HANDOFF.md，写明结果、待核实处和下一步")


def run(action, setting=None):
    from tools import attachments
    if action == "attachments":
        if setting:
            attachments.configure(ROOT, setting)
        else:
            attachments.transfer(ROOT, "check")
        return 0
    if action == "send":
        attachments.transfer(ROOT, "send")
        return 0
    if action == "setup":
        if sys.version_info < (3, 11):
            raise ValueError("请先安装 Python 3.11 或更高版本")
        if not PY.exists():
            subprocess.run([sys.executable, "-m", "venv", str(PY.parents[1])], check=True)
        subprocess.run([PY, "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", "requirements.txt"], cwd=ROOT, check=True)
    reload_needed = action == "start"
    if reload_needed:
        sync(ROOT, True)
        # Reload code after the fast-forward, even when work.py itself changed.
        action = "receive"
    if not PY.is_file():
        raise ValueError("请先执行 python work.py setup")
    if reload_needed or Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        return subprocess.call([PY, "work.py", "resume" if action == "setup" else action], cwd=ROOT)
    doctor()
    if action == "doctor":
        return 0
    import research
    if research.check(ROOT):
        return 1
    print("首页", research.build(ROOT))
    if action == "finish":
        review(ROOT)
        sync(ROOT, False)
        attachments.transfer(ROOT, "send")
        print("收工检查通过。请复核变更，尚未自动提交或推送。")
    else:
        if action == "receive":
            attachments.transfer(ROOT, "receive")
        print(research.read(ROOT / "HANDOFF.md"))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="跨设备研究交接")
    parser.add_argument("action", choices=["setup", "start", "resume", "finish", "doctor", "receive", "send", "attachments"])
    parser.add_argument("--folder", help="本机附件目录绝对路径、onedrive 或 off")
    try:
        args = parser.parse_args()
        if args.folder and args.action != "attachments":
            parser.error("--folder 仅用于 attachments")
        sys.exit(run(args.action, args.folder))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"未完成：{exc}")
