"""Loopback-only, single-user application."""

import secrets
from collections import OrderedDict
from threading import Lock

from flask import Flask, Response, abort, render_template, request

from reader.answer import ask, citation_warnings, evidence, local_answer
from reader.index import Index
from reader.report import guide
from reader.source import load

app = Flask(__name__)
app.config.update(TRUSTED_HOSTS=["localhost", "127.0.0.1"], MAX_CONTENT_LENGTH=16384)
TOKEN = secrets.token_urlsafe(32)
projects = OrderedDict()
lock = Lock()


@app.after_request
def protect(res):
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    )
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Cache-Control"] = "no-store"
    return res


def open_project(source, refresh):
    with lock:
        if not refresh:
            for uid, (old, index) in list(projects.items()):
                if source == old:
                    projects.move_to_end(uid)
                    return uid, index
    index = Index(load(source))
    uid = secrets.token_hex(12)
    with lock:
        for key, (old, _) in list(projects.items()):
            if old == source:
                del projects[key]
        projects[uid] = (source, index)
        if len(projects) > 3:
            projects.popitem(last=False)
    return uid, index


@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST" and request.form.get("csrf") != TOKEN:
        abort(403)
    uid = request.form.get("uid", "")
    query = request.form.get("q", "").strip()
    # Sidebar file buttons submit only the selected path as q.
    action = request.form.get("action", "search" if query else "")
    with lock:
        source, index = projects.get(uid, ("", None))
    hits = []
    error = ""
    reply = ""
    try:
        if action in {"open", "refresh"}:
            source = request.form.get("source", "").strip()
            uid, index = open_project(source, action == "refresh")
        elif action:
            if not index:
                raise ValueError("快照已更新或过期，请重新导入")
            if not 1 <= len(query) <= 500:
                raise ValueError("请输入 1 至 500 个字符")
            hits = index.search(query)
            if action == "deepseek":
                reply = ask(query, hits)
            else:
                reply = local_answer(index, query, hits)
    except ValueError as exc:
        error = str(exc)
    except (OSError, RuntimeError):
        error = "读取失败，请检查路径、访问权限和文件格式"
    with lock:
        recent = [(key, idx.snapshot.name) for key, (_, idx) in reversed(projects.items())]
    return render_template(
        "home.html",
        csrf=TOKEN,
        uid=uid,
        source=source,
        idx=index,
        recent=recent,
        q=query,
        hits=hits,
        preview=evidence(hits),
        reply=reply,
        warnings=citation_warnings(index, reply) if action == "deepseek" and reply else [],
        error=error,
        report=guide(index) if index else "",
        online=action == "deepseek",
    )


@app.get("/report/<uid>")
def download(uid):
    with lock:
        _, index = projects.get(uid, ("", None))
    if not index:
        abort(404)
    return Response(
        guide(index),
        mimetype="text/markdown",
        headers={"Content-Disposition": 'attachment; filename="reading-guide.md"'},
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5055, debug=False)
