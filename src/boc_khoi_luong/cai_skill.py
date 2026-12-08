"""Cài các skill bóc khối lượng cho Claude Code: `boc-khoi-luong cai-skill`.

Chép từng thư mục skill vào ~/.claude/skills/<ten-skill>. Bản đã có mà khác nội dung được
chuyển vào Documents/boc-khoi-luong/_backup trước, không bao giờ bị xóa.
"""

from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from datetime import datetime
from importlib import resources
from pathlib import Path

_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


def thu_muc_skill() -> Path:
    """Skill nằm trong gói khi cài bằng uv tool / uvx; nằm ở <repo>/skills khi chạy từ mã nguồn."""
    goi = Path(str(resources.files("boc_khoi_luong") / "skills"))
    if goi.is_dir():
        return goi
    repo = Path(__file__).resolve().parents[2] / "skills"
    if repo.is_dir():
        return repo
    raise FileNotFoundError("Không thấy thư mục skills trong gói boc-khoi-luong.")


def danh_sach_skill(nguon: Path | None = None) -> list[Path]:
    nguon = nguon or thu_muc_skill()
    return sorted(p for p in nguon.iterdir() if (p / "SKILL.md").is_file())


def claude_dir() -> Path:
    return Path.home() / ".claude" / "skills"


def backup_root() -> Path:
    return Path.home() / "Documents" / "boc-khoi-luong" / "_backup"


def _giong_nhau(a: Path, b: Path) -> bool:
    cmp = filecmp.dircmp(a, b, ignore=["__pycache__"])
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return False
    return all(_giong_nhau(a / sub, b / sub) for sub in cmp.common_dirs)


def cai_mot(src: Path, dest: Path, backups: Path | None = None) -> str:
    if dest.exists():
        if dest.is_dir() and _giong_nhau(src, dest):
            return f"Đã có bản mới nhất: {dest}"
        backups = backups or backup_root()
        backups.mkdir(parents=True, exist_ok=True)
        moved = backups / f"{dest.name}_{datetime.now().strftime('%y%m%d-%H%M%S')}"
        shutil.move(str(dest), str(moved))
        note = f" (bản cũ chuyển vào {moved})"
    else:
        note = ""
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest, ignore=_IGNORE)
    return f"Đã cài: {dest}{note}"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="boc-khoi-luong cai-skill",
                                     description="Cài các skill bóc khối lượng tiếng Việt cho Claude Code.")
    parser.add_argument("--chi", nargs="*", help="Chỉ cài các skill có tên này")
    parser.add_argument("--dich", help="Thư mục skills đích (mặc định ~/.claude/skills)")
    parser.add_argument("--liet-ke", action="store_true", help="Chỉ liệt kê skill có trong gói")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        skills = danh_sach_skill()
        if args.liet_ke:
            for s in skills:
                print(s.name)
            return 0
        if args.chi:
            thieu = set(args.chi) - {s.name for s in skills}
            if thieu:
                print(f"Lỗi: không có skill {', '.join(sorted(thieu))}", file=sys.stderr)
                return 1
            skills = [s for s in skills if s.name in args.chi]
        dich = Path(args.dich).expanduser() if args.dich else claude_dir()
        if not dich.is_absolute():
            print("Lỗi: --dich phải là đường dẫn tuyệt đối.", file=sys.stderr)
            return 1
        for s in skills:
            print(cai_mot(s, dich / s.name))
    except (OSError, ValueError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    print("Khởi động lại Claude Code để nạp skill.")
    return 0
