from reader.index import Index
from reader.report import connections, guide
from reader.source import Snapshot


def test_module_links():
    idx = Index(
        Snapshot(
            "mini",
            {
                "src/demo/__init__.py": "from .core import render",
                "src/demo/core.py": "from .text import clean\ndef render(s):\n    return clean(s)",
                "src/demo/text.py": "def clean(s): return s.strip()",
                "main.py": "from demo.core import render\nimport sys",
            },
        )
    )
    assert set(connections(idx.core)) == {
        ("src/demo/__init__.py", "src/demo/core.py"),
        ("main.py", "src/demo/core.py"),
        ("src/demo/core.py", "src/demo/text.py"),
    }
    assert "render (L2) → clean (L3)" in guide(idx)
