import pytest

from reader.answer import citation_warnings
from reader.index import Index
from reader.source import Snapshot


@pytest.fixture
def index():
    return Index(Snapshot("demo", {"main.py": "a\nb\n", "lib/a b.py": "pass"}))


def test_valid_citations(index):
    reply = "`main()` 在 main.py:2，见 `./main.py:1-2` 和 `lib/a b.py:1`。另见 main.py#L1-L2"
    assert citation_warnings(index, reply) == []


@pytest.mark.parametrize("ref", ["main.py:0", "main.py:3", "main.py:2-1", "main.py#L1-L3"])
def test_line_bounds(index, ref):
    warnings = citation_warnings(index, f"main.py:1 和 `{ref}`，再次引用 `{ref}`")
    assert len(warnings) == 1 and ref in warnings[0] and "共 2 行" in warnings[0]


def test_missing_citations(index):
    warnings = citation_warnings(index, "`../main.py:1` 和 other.py:1")
    assert len(warnings) == 2 and all("未找到" in warning for warning in warnings)
    assert "未识别" in citation_warnings(index, "耗时：3 秒")[0]
