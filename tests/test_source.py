import io
import zipfile
from contextlib import contextmanager

import httpx
import pytest

from reader.source import MAX_FILE, load


def test_local(tmp_path):
    (tmp_path / "main.py").write_text('raise Exception("never run")\nAPI_KEY="hidden"\n')
    for name in ("node_modules", ".venv", "__pycache__", ".git", "secrets"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "a.py").write_text("no")
    for name in (".env", "credentials.txt", "secret.py", "photo.png"):
        (tmp_path / name).write_text("no")
    (tmp_path / "big.py").write_bytes(b"a" * (MAX_FILE + 1))
    (tmp_path / "raw.txt").write_bytes(b"\x00")
    snap = load(str(tmp_path))
    assert list(snap.files) == ["main.py"] and "hidden" not in snap.files["main.py"]
    assert snap.skipped == 2


@pytest.mark.parametrize(
    "path",
    [
        "https://github.com.evil/a/b",
        "http://github.com/a/b",
        "https://github.com/a/..",
        "https://github.com/a/b/tree/ref",
        "",
        "//server/share",
    ],
)
def test_invalid(path):
    with pytest.raises(ValueError):
        load(path)


def test_remote(monkeypatch):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("repo/main.py", "pass")
        z.writestr("repo/../escape.py", "pass")
        z.writestr("repo/.env", "ignored")

    @contextmanager
    def get(method, url, **kw):
        assert url == "https://codeload.github.com/a/b/zip/HEAD"
        yield httpx.Response(200, request=httpx.Request(method, url), content=buf.getvalue())

    monkeypatch.setattr(httpx, "stream", get)
    assert load("https://github.com/a/b.git").files == {"main.py": "pass"}

    def fail(*args, **kw):
        raise httpx.ConnectError("bad")

    monkeypatch.setattr(httpx, "stream", fail)
    with pytest.raises(ValueError, match="GitHub"):
        load("https://github.com/a/b")
