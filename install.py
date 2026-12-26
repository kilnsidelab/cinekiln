"""Install a self-contained CineKiln Skill from a checkout or an installed copy."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
HOSTS = {"codex": ".agents", "claude": ".claude", "dsh": ".dsh", "workbuddy": ".workbuddy"}
CONFIG = {"claude": "CLAUDE_CONFIG_DIR", "dsh": "DSH_HOME"}
MARKER = ".cinekiln-install.json"

# Deliberately enumerate files. Never distribute a user's other scripts, drafts or caches.
FILES = (
    "SKILL.md", "install.py", "LICENSE", "NOTICE", "LICENSING.md", "BRAND.md",
    "cinekiln/__init__.py", "cinekiln/__main__.py", "cinekiln/continuity.py",
    "cinekiln/direct.py", "cinekiln/final.py", "cinekiln/handoff.py", "cinekiln/methods.py",
    "cinekiln/report.py", "cinekiln/source.py", "cinekiln/timing.py",
    "templates/director-report.md", "templates/scene.schema.json",
    "examples/argument/scene.txt", "examples/farewell/scene.txt",
    "examples/laundry/Director.md", "examples/laundry/Receipt.txt",
    "examples/laundry/boundary.json", "examples/laundry/fixed.json",
    "examples/laundry/leak.json", "examples/laundry/rehearsal.txt",
    "examples/laundry/scene.txt", "examples/laundry/source.txt",
)
DIRECTORIES = {p.as_posix() for name in FILES for p in Path(name).parents if p != Path(".")}


class Refused(Exception):
    """An unsafe or incomplete installation request."""


def is_link(path):
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def reject_links(path):
    for part in (*reversed(path.parents), path):
        if is_link(part):
            # macOS temporary homes commonly start with /var or /tmp.
            if (sys.platform == "darwin" and str(part) in ("/var", "/tmp")
                    and part.resolve() == Path("/private") / part.name):
                continue
            raise Refused(f"拒绝使用链接路径 {part}")


def destination(host, override):
    if override is not None:
        root = Path(override)
    else:
        configured = os.environ.get(CONFIG[host]) if host in CONFIG else None
        base = Path(configured) if configured else Path.home() / HOSTS[host]
        root = base / "skills"
    target = root.expanduser().absolute() / "cinekiln"
    reject_links(target)
    target = Path(os.path.abspath(target))
    for parent in target.parents:
        if parent.exists() and not parent.is_dir():
            raise Refused(f"技能根路径不是目录 {parent}")
        if os.path.lexists(parent / MARKER):
            raise Refused(f"不能在已安装的 Skill 内再安装一份 {parent}")
    return target


def manifest(files):
    hashes = {name: sha256(data).hexdigest() for name, data in files.items()}
    record = {"installer": "cinekiln/1", "files": hashes}
    return (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()


def installed(target):
    """Verify ownership and every entry before executing, replacing or deleting anything."""
    reject_links(target)
    if not target.exists():
        return None
    marker = target / MARKER
    if not target.is_dir() or marker.is_symlink() or not marker.is_file():
        raise Refused(f"{target} 缺少安装标记，保留原目录。")
    for directory in ("", *sorted(DIRECTORIES)):
        folder = target / directory
        if not folder.is_dir():
            raise Refused(f"安装目录缺失 {folder}")
        for item in folder.iterdir():
            name = item.relative_to(target).as_posix()
            if is_link(item):
                raise Refused(f"安装内有链接 {item}")
            if name in DIRECTORIES and item.is_dir():
                continue
            if (name in FILES or name == MARKER) and item.is_file():
                continue
            raise Refused(f"发现额外文件或目录 {item}，请先移出并保留。")
    for name in FILES:
        if not (target / name).is_file():
            raise Refused(f"安装文件缺失 {target / name}")
    actual = manifest({name: (target / name).read_bytes() for name in FILES})
    if marker.read_bytes() != actual:
        raise Refused(f"{target} 的文件或清单已变更，请备份修改并恢复原版后重试。")
    return actual


def payload():
    checkout = ROOT / "skills/cinekiln/SKILL.md"
    if (ROOT / MARKER).exists():
        installed(ROOT)
        checkout = ROOT / "SKILL.md"
    files = {}
    for name in FILES:
        source = checkout if name == "SKILL.md" else ROOT / name
        reject_links(source)
        if not source.is_file():
            raise Refused(f"安装源缺少文件 {source}，请使用完整的 CineKiln 目录。")
        files[name] = source.read_bytes()
    return files


def version(target):
    # Use the installed package even if PYTHONPATH points at another checkout.
    run = subprocess.run(
        [sys.executable, "-E", "-S", "-B", "-m", "cinekiln", "--version"],
        cwd=target, capture_output=True, text=True, timeout=30, check=False,
    )
    if run.returncode or not run.stdout.startswith("CineKiln "):
        raise Refused(f"{target} 无法执行版本检查。{run.stderr.strip()}")
    return run.stdout.strip()


def change(target, expected, files):
    """Stage on the destination filesystem. Preserve the original if a swap fails."""
    target.parent.mkdir(parents=True, exist_ok=True)
    reject_links(target)
    work = Path(tempfile.mkdtemp(prefix=".cinekiln-", dir=target.parent))
    new, old = work / "new", work / "old"
    try:
        if files is not None:
            for name, data in files.items():
                path = new / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            (new / MARKER).write_bytes(manifest(files))
            installed(new)
            version(new)  # A broken upgrade must not replace a working copy.
        if installed(target) != expected:
            raise Refused(f"检查后目标发生变化，已停止操作 {target}")
        if expected is not None:
            target.rename(old)
        try:
            if expected is not None and installed(old) != expected:
                raise Refused(f"原目录已改变 {target}")
            if files is not None:
                if os.path.lexists(target):
                    raise Refused(f"目标已被占用 {target}")
                new.rename(target)
        except BaseException:
            if old.exists() and not os.path.lexists(target):
                old.rename(target)
            raise
        if expected is not None:
            shutil.rmtree(old)
    finally:
        if new.exists():
            shutil.rmtree(new)
        if old.exists():
            print(f"原目录保留在 {old}，请检查。", file=sys.stderr)
        else:
            work.rmdir()


def main():
    parser = argparse.ArgumentParser(description="CineKiln 离线 Skill 安装与维护")
    parser.add_argument("action", choices=("install", "check", "update", "uninstall"))
    parser.add_argument("--host", required=True, action="append", choices=HOSTS, help="可重复指定宿主")
    parser.add_argument("--skills-dir", action="append", help="单个宿主的自定义 skills 根目录")
    parser.add_argument("--dry-run", action="store_true", help="检查路径与清单，不写文件")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("需要 Python 3.11 或更高版本。")
    if args.skills_dir and (
        len(args.host) != 1 or len(args.skills_dir) != 1 or not args.skills_dir[0].strip()
    ):
        parser.error("--skills-dir 需要一个非空目录和一个 --host。")
    override = args.skills_dir[0] if args.skills_dir else None

    try:
        files = payload() if args.action in ("install", "update") else None
        desired = manifest(files) if files else None
        plans = {}
        for host in dict.fromkeys(args.host):
            target = destination(host, override)
            if any(target == p or target in p.parents or p in target.parents for p in plans):
                raise Refused(f"多个宿主的目标路径重叠 {target}")
            current = installed(target)
            if current is None and args.action in ("check", "update"):
                raise Refused(f"{host} 尚未安装 {target}，请先执行 install。")
            if args.action == "install" and current not in (None, desired):
                raise Refused(f"{target} 已有不同版本，请使用 update。")
            plans[target] = host, current

        for target, (host, current) in plans.items():
            label = f"{host} · {target}"
            if args.action == "check":
                print(f"{label} · {version(target)}")
            elif current == desired:
                print(f"{label} · 无需变更")
            elif args.dry_run:
                print(f"[dry-run] {args.action} · {label}")
            else:
                change(target, current, files)
                print(f"{args.action} · {label}")
        return 0
    except (Refused, OSError, subprocess.TimeoutExpired, RuntimeError, ValueError) as error:
        print(f"CineKiln · {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
