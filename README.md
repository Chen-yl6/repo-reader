# RepoReader

在自己的电脑上阅读陌生 GitHub 项目。先从入口、模块引用和测试找到值得读的文件，再按问题检索源码，核对行号后可选用 DeepSeek 解释。适用于学习开源库、接手代码或整理阅读笔记。

[三文件示例项目](examples/hello) · [实际生成的阅读报告](examples/guide.md)

## Windows 快速开始

需要 uv 和 Python 3.12。uv 可以管理解释器。如果当前终端找不到已安装的 uv，可先执行 `$env:Path = "$HOME\.local\bin;$env:Path"`。

```powershell
git clone https://github.com/Chen-yl6/repo-reader.git
Set-Location repo-reader
uv sync --locked
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uv run app.py
```

打开 [本机页面](http://127.0.0.1:5055)。按 Ctrl+C 停止。无需密钥即可导入、检索、查看静态分析和下载 Markdown。Flask 服务仅供个人本机使用，请勿改为公网监听。

1. 输入 `examples/hello` 或本地绝对路径。也可直接点首页的 MarkupSafe、ItsDangerous，或粘贴形如 `https://github.com/pallets/markupsafe` 的公开仓库地址。
2. 在示例中问“项目入口在哪里”，查看 main.py 第 10 行和调用线索。试搜 greeting、greeting.py 或具体文本。在 MarkupSafe 中可以问“escape 函数如何转义”。
3. 先点“本地定位”。如需模型说明，展开片段预览，再点发送按钮。请检查拟发片段，保密代码建议仅使用本地功能。
4. 下载阅读报告。重复导入相同字符串会复用进程内快照，文件变更后点“重新扫描”。当前只保留三个项目，刷新、淘汰或退出后旧下载地址失效。

## DeepSeek 配置

编辑项目根目录的 .env，密钥只填在本机。[配置模板](.env.example) 可公开分享。每次模型请求都重新读取配置，优先级为非空进程变量、项目 .env、[默认设置](reader/config.py)。不会读取被分析项目的环境变量文件。

| 变量 | 默认值 | 用途 |
| --- | --- | --- |
| DEEPSEEK_API_KEY | 空 | 缺失时仅本地功能可用 |
| DEEPSEEK_BASE_URL | https://api.deepseek.com | HTTPS 基础地址，自动追加 /chat/completions |
| DEEPSEEK_MODEL | deepseek-flash | 模型名 |
| DEEPSEEK_TIMEOUT | 35 | 每次请求各网络阶段的超时秒数，3–90 |
| DEEPSEEK_MAX_TOKENS | 1200 | 最大输出长度，128–3000 |
| DEEPSEEK_THINKING | disabled | enabled 或 disabled |
| DEEPSEEK_RETRIES | 2 | 网络错误、429 和部分 5xx 的重试次数，0–3 |
| DEEPSEEK_MIN_INTERVAL | 2 | 两次用户请求的最小间隔秒数，1–60 |

只使用自己信任的 DeepSeek 地址，配置的主机会收到认证信息和所选上下文。请求不跟随重定向。[官方调用说明](https://api-docs.deepseek.com/zh-cn/)可用于核对模型和账户设置。真实调用可能计费，超时后重试可能重复计费。

## 实现与边界

- [导入](reader/source.py) 用 HTTPX 下载 GitHub 默认分支的 ZIP，在内存读文本，跳过符号链接、隐藏目录、虚拟环境、常见敏感文件、二进制和非 UTF-8 内容。下载上限 30 MiB，单文件 384 KiB，扫描预算 10 MiB、1500 个文件。不会运行目标仓库代码、安装其依赖或执行 README 命令。
- [索引](reader/index.py) 用 Python AST 提取类、函数、导入和入口调用。解析失败后保留文本和简单定义匹配。支持 pyproject.toml、requirements 文本和 package.json 的部分依赖声明。其他语言以扩展名和文本检索为主。
- [问答](reader/answer.py) 对路径、定义、关键词及少量中英文术语加权，每个文件保留一个最佳位置。单次发送不超过 500 字的问题和 5 段证据，每段正文最多 1800 字符，另含路径和行号。仓库内容作为不可信数据，模型没有执行工具，回答按纯文本展示。脱敏规则可能漏掉自定义密钥，也可能误伤函数签名。模型引用需人工复核。
- [报告](reader/report.py) 按入口与模块结构组织中文 Markdown，保留 README 原文节选。调用点来自语法树，无法验证动态分派和运行顺序。当前不支持私有仓库、分支选择、持久索引和多用户隔离。后续可扩展增量解析、跨文件消歧和引用校验。

## 验证与许可

```powershell
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Windows、CPython 3.12 实测 27 项自动化测试通过，覆盖归档及路径过滤、检索、配置、模拟网络异常、Web 导入刷新和导出。自动化测试不消耗模型额度。另行通过真实 GitHub 导入验证 MarkupSafe 的 escape 与 ItsDangerous 的 Signer，下载中文报告，并对这两个公开项目实际调用 DeepSeek。上游 HEAD 更新后行号可能变化。可用快速开始中的问题复测。

本项目采用 [MIT](LICENSE)。运行时直接依赖 Flask、HTTPX 和 python-dotenv，锁定版本均采用 BSD-3-Clause。开发工具 pytest 和 Ruff 采用 MIT。未捆绑这些组件的源码或可执行文件，间接依赖版本及许可证见 uv.lock 和各发行包。导入仓库的权利归各原作者，发布报告前请检查引用授权。
