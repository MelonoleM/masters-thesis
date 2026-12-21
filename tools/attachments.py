"""Separate, opt-in PDF exchange. No account access or deletion propagation."""
import csv
import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path

MANIFEST = "literature/catalog/attachments.csv"
CONFIG = "private/attachments-dir.txt"


def file_hash(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"不是普通文件 {path.name}")
    with path.open("rb") as stream:
        if stream.read(5) != b"%PDF-":
            raise ValueError(f"不是 PDF {path.name}")
        stream.seek(0)
        return hashlib.file_digest(stream, "sha256").hexdigest()


def entries(root):
    seen = set()
    with (root / MANIFEST).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            name, sha = row["filename"], row["sha256"]
            if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*\.pdf", name or "")
                    or name.lower() in seen or not re.fullmatch("[0-9a-f]{64}", sha or "")):
                raise ValueError("附件清单文件名重复或格式有误")
            seen.add(name.lower())
            yield name, sha


def folder(root, setting):
    if setting == "onedrive":
        home = os.environ.get("OneDriveConsumer")
        if not home:
            raise ValueError("未找到个人 OneDrive，请确认已登录")
        setting = Path(home) / "MastersThesis-PDF"
    path = Path(setting).expanduser()
    if not path.is_absolute() or not path.parent.is_dir():
        raise ValueError("请指定已挂载设备上的绝对目录")
    path = path.resolve()
    if path.is_relative_to(root.resolve()) or root.resolve().is_relative_to(path):
        raise ValueError("附件通道须与仓库分开")
    return path


def configure(root, setting):
    config = root / CONFIG
    if setting == "off":
        config.unlink(missing_ok=True)
        return
    path = folder(root, setting)
    path.mkdir(exist_ok=True)
    config.parent.mkdir(exist_ok=True)
    config.write_text(str(path), encoding="utf8")
    print("附件通道已启用，仅在本机生效。")


def copy_verified(src, dst, sha):
    # Reserve the destination without replacing a concurrent writer's file.
    with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        shutil.copyfile(src, tmp)
        if file_hash(tmp) != sha:
            raise ValueError("来源指纹不一致")
        if os.name == "nt":
            tmp.rename(dst)  # On Windows rename fails if destination exists.
        else:
            os.link(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def transfer(root, mode):
    config = root / CONFIG
    if not config.exists():
        print("附件通道未启用。首次接收见 HANDOFF.md 和 SYNC.md。")
        return
    remote = folder(root, config.read_text(encoding="utf-8-sig").strip())
    if not remote.is_dir():
        raise ValueError("附件通道离线，请确认同步目录已就绪")
    local = root / "literature/fulltext"
    if local.resolve() != root.resolve() / "literature/fulltext":
        raise ValueError("全文目录不可重定向")
    local.mkdir(exist_ok=True)
    todo = list(entries(root))
    errors = []
    copied = 0
    for name, sha in todo:
        here, there = local / name, remote / (sha + ".pdf")
        try:
            for path in (here, there):
                if path.is_symlink() or (path.exists() and file_hash(path) != sha):
                    raise ValueError("版本冲突或文件损坏，原样保留")
            if mode == "check":
                if not here.exists() or not there.exists():
                    raise ValueError("一端缺件")
                continue
            src, dst = (here, there) if mode == "send" else (there, here)
            if not src.exists():
                raise ValueError("来源缺件，请等待另一端同步")
            if not dst.exists():
                copy_verified(src, dst, sha)
                copied += 1
        except (OSError, ValueError) as exc:
            errors.append(f"{name} ({exc})")
    print(f"附件 {mode} 共 {len(todo)}，复制 {copied}，异常 {len(errors)}。仅核本机目录，云端状态由同步客户端确认。")
    if errors:
        raise ValueError("附件未完全同步\n" + "\n".join(errors))
