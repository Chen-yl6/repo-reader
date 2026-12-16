"""Bounded text snapshots. Remote archives never touch disk."""

import io
import os
import re
import stat
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import httpx

LANG = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".go": "Go",
    ".java": "Java",
    ".rs": "Rust",
    ".c": "C",
    ".cpp": "C++",
    ".rb": "Ruby",
    ".vue": "Vue",
    ".html": "HTML",
    ".css": "CSS",
    ".sh": "Shell",
}
EXTRA = {".md", ".rst", ".toml", ".yaml", ".yml", ".txt"}
SKIP = {
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    "vendor",
    "dist",
    "build",
    "target",
    "coverage",
    "site-packages",
    "cache",
    "secrets",
    "credentials",
}
PRIVATE = re.compile(
    r"(?i)secret|credential|password|token|private[_-]?key|id_rsa|\.env|passwd|auth\.json|^config\.local"
)
RISK = re.compile(r"""(?ix)
    (?:api[_-]?key|auth(?:orization)?|access[_-]?key|password|passwd|secret|token|pwd|密钥|密码)
    [\w.-]*["']?\s*[:=] | bearer\s+\S+ | (?:sk-|gh[pousr]_|github_pat_|AKIA)[\w-]{8,}
    | \w+://[^\s/]+:[^\s/]+@ | [\w.+-]+@[\w.-]+\.\w+ | [A-Za-z0-9+/=_-]{40,}
""")
MAX_FILE = 384 * 1024
MAX_TOTAL = 10 * 1024 * 1024
MAX_DOWNLOAD = 30 * 1024 * 1024


@dataclass
class Snapshot:
    name: str
    files: dict[str, str]
    skipped: int = 0
    limited: bool = False


def redact(text):
    return "\n".join(
        "# [内容已过滤]" if len(line) > 3000 or RISK.search(line) else line
        for line in text.split("\n")
    )


def allowed(path):
    return (
        not path.is_absolute()
        and all(
            not p.startswith(".")
            and p.lower() not in SKIP
            and ":" not in p
            and "\\" not in p
            and not PRIVATE.search(p)
            and not RISK.search(p)
            for p in path.parts
        )
        and (
            path.suffix.lower() in LANG.keys() | EXTRA
            or path.name.lower() in {"package.json", "dockerfile", "makefile", "go.mod", "readme"}
        )
    )


def local(root):
    for base, dirs, files in os.walk(root):
        parent = Path(base)
        dirs[:] = sorted(
            d
            for d in dirs
            if not d.startswith(".")
            and d.lower() not in SKIP
            and not PRIVATE.search(d)
            and not (parent / d).is_symlink()
            and not (parent / d).is_junction()
        )
        for f in sorted(files):
            path = parent / f
            rel = PurePosixPath(path.relative_to(root).as_posix())
            try:
                if (
                    allowed(rel)
                    and not path.is_symlink()
                    and path.is_file()
                    and path.resolve().is_relative_to(root)
                ):
                    yield rel.as_posix(), path.stat().st_size, path.read_bytes
            except OSError:
                continue


def archive(owner, name):
    data = io.BytesIO()
    try:
        with httpx.stream(
            "GET",
            f"https://codeload.github.com/{owner}/{name}/zip/HEAD",
            timeout=25,
            follow_redirects=False,
        ) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes(65536):
                if data.tell() + len(chunk) > MAX_DOWNLOAD:
                    raise ValueError("远程压缩包超过 30 MiB，请改用本地目录")
                data.write(chunk)
        with zipfile.ZipFile(data) as z:
            for member in z.infolist():
                rel = PurePosixPath(member.filename.partition("/")[2])
                if member.is_dir() or stat.S_ISLNK(member.external_attr >> 16) or not allowed(rel):
                    continue
                yield rel.as_posix(), member.file_size, lambda m=member: z.read(m)
    except httpx.HTTPError:
        raise ValueError("GitHub 下载失败，请确认仓库公开、地址及网络正常") from None
    except (OSError, zipfile.BadZipFile):
        raise ValueError("无法读取 GitHub 压缩包") from None


def load(source):
    source = source.strip()
    match = re.fullmatch(
        r"https://github\.com/([A-Za-z0-9][\w-]*)/([A-Za-z0-9_.-]+)/?", source, re.ASCII
    )
    if match:
        owner, name = match.groups()
        name = name.removesuffix(".git")
        if not name.strip("."):
            raise ValueError("仓库名无效")
        entries = archive(owner, name)
        label = f"{owner}/{name}"
    else:
        if not source or "://" in source or source.startswith(("\\", "//")):
            raise ValueError("请输入公开 GitHub HTTPS 仓库地址或本地目录")
        root = Path(source).expanduser().resolve()
        if not root.is_dir() or root == root.parent:
            raise ValueError("请选择存在的项目目录，不能使用磁盘根目录")
        label = root.name
        entries = local(root)
    result = Snapshot(label, {})
    total = 0
    for path, size, read in entries:
        if size > MAX_FILE:
            result.skipped += 1
            continue
        if len(result.files) >= 1500 or total + size > MAX_TOTAL:
            result.limited = True
            break
        total += size
        try:
            raw = read()
            if b"\0" in raw or b"PRIVATE KEY-----" in raw or b"BEGIN OPENSSH" in raw:
                result.skipped += 1
                continue
            text = raw.decode("utf-8-sig").replace("\r\n", "\n")
            result.files[path] = redact(text)
        except (UnicodeError, OSError, zipfile.BadZipFile, RuntimeError, zlib.error):
            result.skipped += 1
    if not result.files:
        raise ValueError("没有可读的受支持文本文件")
    return result
