"""Markdown reading guide assembled only from the local snapshot."""

import re
from collections import Counter
from pathlib import PurePosixPath

from .index import auxiliary


def quote(s):
    return chr(96) + re.sub(r"[\r\n\x60]", " ", str(s)) + chr(96)


def guide(index):
    snap = index.snapshot
    entries = [m for m in index.core if m.entry and not auxiliary(m.path)]
    modules = [m for m in index.core if not auxiliary(m.path)] or index.core
    langs = "、".join(f"{lang} {n} 个文件" for lang, n in index.languages.most_common())
    counts = Counter(
        path.split("/")[0] + "/" if "/" in path else "根目录文件" for path in index.modules
    )
    lines = [
        f"# {quote(snap.name)} 项目阅读报告",
        "## 项目介绍",
        f"本次静态分析覆盖 {len(index.modules)} 个文本文件。"
        + ("发现可执行入口线索。" if entries else "未确认独立启动入口，可先查看公开接口。"),
    ]
    if index.intro:
        lines.append("README 摘要原文 " + quote(index.intro))
    lines.extend(
        [
            "## 技术栈",
            langs or "未识别编程语言",
            "框架与工具线索（含测试依赖） " + ("、".join(index.frameworks) or "未识别"),
            "依赖声明 " + ("、".join(map(quote, sorted(index.deps)[:35])) or "未提取到直接依赖"),
            "## 目录结构",
        ]
    )
    for name, count in counts.most_common(24):
        lines.append(f"- {quote(name)} · {count} 个文件")
    lines.append("## 核心模块与接口")
    for m in modules[:12]:
        symbols = "、".join(f"{k} (L{v})" for k, v in list(m.symbols.items())[:6])
        local = list(
            dict.fromkeys(
                v
                for v in m.imports
                if v.startswith(".")
                or v.split(".")[0] in {PurePosixPath(a.path).stem for a in modules}
            )
        )
        details = []
        if m.description:
            details.append("说明 " + quote(m.description))
        if symbols:
            details.append("定义 " + quote(symbols))
        if local:
            details.append("引用 " + quote(", ".join(local[:6])))
        if not details:
            details.append("包接口" if m.path.endswith("__init__.py") else "请按路径检索正文")
        lines.append(f"- {quote(m.path)} · " + " · ".join(details))
    if not modules:
        lines.append("未识别受支持的源码文件。")
    lines.append("## 核心源码与执行流程")
    for m in entries[:8]:
        flow = "、".join(m.flow[:8])
        lines.append(
            f"- 入口候选 {quote(f'{m.path}:{m.entry}')}"
            + ("，相关调用按源码位置列出 " + quote(flow) if flow else "，需核对实际调用方。")
        )
    if not entries:
        lines.append("没有明确的程序入口。请从包导出、README 示例或测试调用反向定位实现。")
        for m in modules[:2]:
            if m.imports:
                lines.append(
                    f"- {quote(m.path)} 导入 " + quote(", ".join(dict.fromkeys(m.imports))[:200])
                )
    lines.extend(["## 安装、启动与使用", "以下内容来自仓库，未经执行，请先审查。"])
    lines.extend("- " + quote(cmd) for cmd in index.commands[:12])
    if not index.commands:
        if "pyproject.toml" in index.modules:
            lines.append(
                "检测到 pyproject.toml。请核对其中的 Python 版本、构建后端与 scripts 配置，未提取到明确启动命令。"
            )
        else:
            lines.append("未提取到明确命令，请核对仓库文档。")
    lines.append("## 阅读建议")
    for i, m in enumerate(modules[:3], 1):
        symbol = next((s for s in m.symbols if not s.startswith("_")), None)
        lines.append(
            f"{i}. 阅读 {quote(m.path)}"
            + (f"，检索 {quote(symbol)} 并对照调用处。" if symbol else "，核对导入和导出关系。")
        )
    tests = [p for p in index.modules if "test" in p.lower()]
    if tests:
        lines.append("对照测试示例 " + quote(tests[0]))
    lines.append(
        "静态线索不代表运行时顺序。"
        + f"大小、编码或内容异常跳过 {snap.skipped} 个文件。"
        + ("已触及扫描上限。" if snap.limited else "")
    )
    if index.warnings:
        lines.append(
            "以下文件未完整解析，仅提供文本或定义线索 " + "、".join(map(quote, index.warnings[:12]))
        )
    return "\n".join(line + ("\n" if line.startswith("#") else "") for line in lines) + "\n"
