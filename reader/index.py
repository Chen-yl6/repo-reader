"""Static evidence for navigation, reporting and retrieval."""

import ast
import json
import re
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from .source import LANG, Snapshot

FRAMEWORKS = {
    "flask",
    "django",
    "fastapi",
    "starlette",
    "react",
    "vue",
    "next",
    "express",
    "click",
    "typer",
    "streamlit",
    "pytest",
    "torch",
    "pydantic",
}
ALIASES = {
    "入口": "main cli __main__",
    "启动": "main run serve start",
    "安装": "install pip uv",
    "依赖": "dependencies requires",
    "路由": "route router",
    "请求": "request",
    "签名": "sign signer",
    "转义": "escape markup",
    "序列化": "serializer dumps loads",
    "验证": "verify validate",
    "配置": "config settings",
    "测试": "test pytest",
    "缓存": "cache",
    "导入": "import load",
    "解析": "parse parser",
    "导出": "export render",
}


@dataclass
class Module:
    path: str
    lines: list[str]
    symbols: dict[str, int] = field(default_factory=dict)
    imports: list[str] = field(default_factory=list)
    flow: list[str] = field(default_factory=list)
    entry: int = 0
    description: str = ""
    calls: list[str] = field(default_factory=list)


@dataclass
class Hit:
    path: str
    line: int
    excerpt: str
    score: int

    @property
    def ref(self):
        return f"{self.path}:{self.line}"


def analyze(mod):
    tree = ast.parse("\n".join(mod.lines))
    mod.description = (ast.get_docstring(tree) or "").strip().partition("\n")[0][:120]
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            mod.symbols.setdefault(node.name, node.lineno)
        elif isinstance(node, ast.Import):
            mod.imports.extend(item.name for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            mod.imports.append("." * node.level + (node.module or node.names[0].name))
    for node in tree.body:
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and not node.name.startswith("_")
            and len(mod.calls) < 4
        ):
            names = []
            for call in ast.walk(node):
                if isinstance(call, ast.Call) and isinstance(call.func, (ast.Name, ast.Attribute)):
                    name = call.func.id if isinstance(call.func, ast.Name) else call.func.attr
                    names.append(f"{name} (L{call.lineno})")
            if names:
                mod.calls.append(f"{node.name} (L{node.lineno}) → " + ", ".join(names[:5]))
        if (
            isinstance(node, ast.If)
            and "__name__" in ast.unparse(node.test)
            and "__main__" in ast.unparse(node.test)
        ):
            mod.entry = node.lineno
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in {
            "main",
            "cli",
            "run",
        }:
            mod.entry = mod.entry or node.lineno
        else:
            continue
        calls = sorted(
            (n for n in ast.walk(node) if isinstance(n, ast.Call)), key=lambda n: n.lineno
        )
        mod.flow.extend(f"{ast.unparse(n.func)[:55]} (L{n.lineno})" for n in calls[:6])


def dependencies(path, text):
    name = PurePosixPath(path).name.lower()
    if name == "pyproject.toml":
        doc = tomllib.loads(text)
        project = doc.get("project", {})
        deps = project.get("dependencies", [])
        scripts = project.get("scripts", {})
        return [*deps, *doc.get("tool", {}).get("poetry", {}).get("dependencies", {})], [
            f"{k} → {v}" for k, v in scripts.items()
        ]
    if name == "package.json":
        doc = json.loads(text)
        return list(doc.get("dependencies", {})), [
            f"npm run {k}" for k in doc.get("scripts", {}) if k in ("start", "dev", "build", "test")
        ]
    if name.startswith("requirements") and name.endswith(".txt"):
        return [s.strip() for s in text.splitlines() if re.match(r"^[a-zA-Z]", s)], []
    return [], []


def auxiliary(path):
    return bool(
        re.search(
            r"(^|/)(tests?|test_\w+\.py|docs?|examples?|bench\w*\.py|setup.py)(/|$)", path.lower()
        )
    )


class Index:
    def __init__(self, snapshot: Snapshot):
        self.snapshot = snapshot
        self.modules = {}
        self.languages = Counter()
        self.deps = set()
        self.commands = []
        self.warnings = []
        self.intro = ""
        imports = set()
        for path, text in sorted(snapshot.files.items(), key=lambda kv: (kv[0].count("/"), kv[0])):
            file = PurePosixPath(path)
            mod = Module(path, text.splitlines())
            self.modules[path] = mod
            suffix = file.suffix.lower()
            if suffix in LANG:
                self.languages[LANG[suffix]] += 1
            if file.name.lower() in (
                "main.py",
                "app.py",
                "manage.py",
                "__main__.py",
                "main.go",
                "main.rs",
                "index.js",
                "index.ts",
            ):
                mod.entry = 1
            if file.name.lower().startswith("readme"):
                self.intro = self.intro or next(
                    (
                        " ".join(s.split())[:220]
                        for s in re.split(r"\n\s*\n", text.strip())
                        if len(s) > 18 and s[0].isalnum()
                    ),
                    "",
                )
                for i, line in enumerate(mod.lines, 1):
                    if re.match(
                        r"^\s*(?:[$>]\s*)?(?:pip3? |uv |npm |python3? |poetry |yarn |>>> )", line
                    ):
                        self.commands.append(f"{line.strip()[:140]}  ({path}:{i})")
            try:
                if suffix == ".py":
                    analyze(mod)
                    imports.update(p.split(".")[0] for p in mod.imports if not p.startswith("."))
                deps, cmds = dependencies(path, text)
                self.deps.update(str(s)[:90] for s in deps)
                self.commands.extend(f"{s[:120]}  ({path})" for s in cmds)
            except (
                SyntaxError,
                ValueError,
                TypeError,
                AttributeError,
                RecursionError,
                OverflowError,
            ):
                self.warnings.append(path)
                if suffix == ".py":
                    for line_no, line in enumerate(mod.lines, 1):
                        symbol = re.match(r"^\s*(?:async\s+)?(?:class|def)\s+(\w+)", line)
                        if symbol:
                            mod.symbols.setdefault(symbol[1], line_no)
        names = {re.split(r"[^\w-]", item.lower())[0] for item in self.deps | imports}
        self.frameworks = sorted(FRAMEWORKS & names)
        self.core = sorted(
            (m for m in self.modules.values() if PurePosixPath(m.path).suffix in LANG),
            key=lambda m: (
                auxiliary(m.path),
                not m.entry,
                not m.path.endswith("__init__.py"),
                -len(m.symbols),
                m.path,
            ),
        )

    def search(self, query, limit=10):
        query = query.strip().casefold()
        if not query:
            return []
        terms = set(re.findall(r"[a-z0-9_]{2,}|[\u4e00-\u9fff]+", query))
        for word, synonyms in ALIASES.items():
            if word in query:
                terms.update(synonyms.split())
        hits = []
        for path, mod in self.modules.items():
            lower = path.casefold()
            score = 90 if query in lower else 0
            line = 1
            if mod.entry and any(t in query for t in ("入口", "启动")) and score < 70:
                score, line = 120, mod.entry
            for sym, num in mod.symbols.items():
                word = sym.casefold()
                points = (
                    150 if word == query else 100 if word in terms else 65 if query in word else 0
                )
                if points > score:
                    score, line = points, num
            for i, s in enumerate(mod.lines, 1):
                value = s.casefold()
                points = 45 if query in value else 0
                points += sum(9 for t in terms if t in value)
                if points > score:
                    score, line = points, i
            if score:
                excerpt = "\n".join(
                    f"{i + 1} | {mod.lines[i][:250]}"
                    for i in range(max(0, line - 3), min(len(mod.lines), line + 22))
                )
                hits.append(Hit(path, line, excerpt, score - (12 if auxiliary(path) else 0)))
        return sorted(hits, key=lambda h: -h.score)[:limit]
