import app
from reader.source import Snapshot


def test_workspace(tmp_path, monkeypatch):
    client = app.app.test_client()
    assert client.get("/").status_code == 200
    assert client.get("/", headers={"Host": "example.invalid"}).status_code == 400
    assert client.post("/").status_code == 403

    def post(**data):
        res = client.post("/", data={"csrf": app.TOKEN, **data})
        assert res.status_code == 200
        return res.get_data(as_text=True)

    path = tmp_path / "app.py"
    path.write_text("def run():\n    print('<script>')\n")
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "utils.py").write_text("pass")
    (tmp_path / "z.py").write_text("pass")
    data = {"source": str(tmp_path), "action": "open"}
    page = post(**data)
    assert "app.py" in page and "项目目录" in page
    assert page.count('class="folder">./') == 1
    assert 'class="folder">lib/' in page
    uid = next(reversed(app.projects))
    sidebar = post(uid=uid, q="app.py")
    assert "app.py:1" in sidebar and "1 | def run()" in sidebar
    path.write_text("def new_func(): pass")
    post(**data)
    assert uid == next(reversed(app.projects))
    answer = post(uid=uid, q="run", action="search")
    assert "app.py:1" in answer and "<script>" not in answer
    monkeypatch.setattr(app, "ask", lambda q, h: f"mock `{h[0].ref}` <script>")
    rendered = post(uid=uid, q="run", action="deepseek")
    assert "mock <code>app.py:1</code> &lt;script&gt;" in rendered
    assert "引用检查" not in rendered
    monkeypatch.setattr(app, "ask", lambda q, h: "`app.py:3` 与 `<bad>.py:1`")
    page = post(uid=uid, q="run", action="deepseek")
    assert "引用检查" in page and "文件共 2 行" in page
    assert "&lt;bad&gt;.py:1" in page and "<bad>" not in page
    assert "引用检查" not in answer
    res = client.get("/report/" + uid)
    assert res.mimetype == "text/markdown" and "阅读建议" in res.get_data(as_text=True)
    assert "new_func" in post(source=str(tmp_path), action="refresh")
    assert client.get("/report/" + uid).status_code == 404


def test_cache(monkeypatch):
    monkeypatch.setattr(app, "load", lambda s: Snapshot(s, {"main.py": "pass"}))
    for i in range(5):
        app.open_project(str(i), False)
    assert len(app.projects) == 3
    assert [s for s, _ in app.projects.values()] == ["2", "3", "4"]
