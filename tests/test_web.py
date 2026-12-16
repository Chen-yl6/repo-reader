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
    data = {"source": str(tmp_path), "action": "open"}
    assert "app.py" in post(**data)
    uid = next(reversed(app.projects))
    path.write_text("def new_func(): pass")
    post(**data)
    assert uid == next(reversed(app.projects))
    answer = post(uid=uid, q="run", action="search")
    assert "app.py:1" in answer and "<script>" not in answer
    monkeypatch.setattr(app, "ask", lambda q, h: "mock " + h[0].ref)
    assert "mock app.py:1" in post(uid=uid, q="run", action="deepseek")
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
