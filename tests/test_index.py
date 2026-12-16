from reader.index import Index
from reader.source import Snapshot


def test_python():
    idx = Index(
        Snapshot(
            "sample",
            {
                "README.md": "# Demo\n\npip install demo\n",
                "app.py": "import flask\nclass Shop: pass\ndef main():\n    serve()\nif __name__=='__main__': main()",
                "src/data.py": "def buy(): pass\n",
                "bad.py": "class Broken:\n    if :",
                "requirements.txt": "flask>=3\n",
                "pyproject.toml": '[project.scripts]\nshop = "app:main"',
            },
        )
    )
    assert idx.languages["Python"] == 3 and idx.frameworks == ["flask"]
    assert idx.warnings == ["bad.py"] and idx.core[0].path == "app.py"
    assert idx.core[0].flow == ["serve (L4)", "main (L5)"]
    assert "pip install" in idx.commands[0] and "app:main" in idx.commands[1]
    assert idx.search("Broken")[0].ref == "bad.py:1"
    assert idx.search("Shop")[0].ref == "app.py:2"
    assert idx.search("buy")[0].ref == "src/data.py:1"
    assert idx.search("项目入口在哪里")[0].ref == "app.py:5"
    assert idx.search("data.py")[0].path == "src/data.py"
    assert not idx.search("missing")


def test_js():
    idx = Index(
        Snapshot(
            "a",
            {
                "package.json": '{"dependencies":{"vue":"3"},"scripts":{"dev":"vite"}}',
                "index.ts": "const app = 1",
            },
        )
    )
    assert idx.frameworks == ["vue"] and "npm run dev" in idx.commands[0]
    assert idx.search("const")[0].line == 1
