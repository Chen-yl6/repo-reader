# RepoReader

## 项目简介

接手一个 Python 项目时，先看程序从哪里启动、模块如何引用，再带着问题读源码。RepoReader 在本机浏览器里提供项目目录、带行号的检索结果和中文阅读报告。需要解释某段代码时，可以检查片段后再发给 DeepSeek。

## 功能展示

**从入口跟到实现。** 下图用[自带示例](examples/hello)询问 `main` 如何调用 `greeting`。对照回答下方的两个源码片段，就能核实参数和输出。

![DeepSeek 回答及 main.py 和 greeting.py 的行号依据](docs/images/answer.jpg)

<details>
<summary>查看 GitHub 导入、代码检索与阅读报告</summary>

导入公开的 [DevWeekly](https://github.com/Chen-yl6/dev-weekly-skill)，展开项目目录，查看技术栈和模块关系。

![导入公开仓库后查看项目目录和报告](docs/images/import.jpg)

搜索 `period`，优先定位函数定义，再检查其他匹配文件。

![定位日期范围函数及其源码](docs/images/search.jpg)

在本地示例中查看模块、调用位置与运行命令。可直接打开[导出的 Markdown](examples/guide.md)。

![本地示例的项目阅读报告](docs/images/report.jpg)

</details>

## 核心功能

- 从公开 GitHub 仓库的默认分支或本地目录读取文本，重复导入复用快照，支持重新扫描。
- 提取依赖、入口、Python 符号和可解析的导入关系。按路径、类名、函数名、关键词或简短问题查找代码。
- 本地生成阅读报告并下载 Markdown。可选的模型问答会同时保留检索依据。

## 快速开始

Windows PowerShell，需安装 Git 和 uv。项目通过 `.python-version` 选择 Python 3.12。

```powershell
git clone https://github.com/Chen-yl6/repo-reader.git
Set-Location repo-reader
uv sync --locked
uv run app.py
```

访问 [127.0.0.1:5055](http://127.0.0.1:5055)，输入 `examples/hello`，点“导入项目”。不配置密钥也能完成本地定位和报告导出。按 Ctrl+C 停止服务。

## 使用示例

1. 问“项目入口在哪里”，在 `main.py` 中查看启动条件。点击侧栏的 `greeting.py` 可定位该文件。
2. 输入“main 如何调用 greeting，输出什么？”，点“本地定位”。如已配置密钥，先展开待发片段，再决定是否发送。对照 `main.py:7` 与 `greeting.py:4-5` 核实回答。
3. 点击“下载 Markdown”保存报告。源码更新后点“重新扫描”。也可以从首页试读 MarkupSafe 或 ItsDangerous。

## 技术架构

```mermaid
flowchart TD
    A[本地浏览器] --> B[Flask 表单]
    B --> C{快照可复用且未要求刷新}
    C -->|否| D[本地文件或 GitHub ZIP]
    D --> E[过滤与脱敏]
    E --> F[Python AST 与依赖解析]
    F --> G[内存索引]
    C -->|是| G
    G --> H[目录和中文报告]
    H --> I[Markdown 下载]
    G --> J[路径、符号与关键词排序]
    J --> K[本地定位与片段预览]
    K -->|用户主动发送| L[HTTPX 调用 DeepSeek]
    L --> M[按当前快照核对引用路径和行号]
    M --> N[回答、引用提示与源码依据]
```

仓库 ZIP 在内存读取，不执行目标项目代码或文档命令。每个文件保留一个最佳匹配位置。模型只接收问题和筛选出的证据，不能调用本机工具。界面使用服务端模板和 CSS。

## 配置说明

仅模型问答需要 `.env`。在项目根目录运行以下命令，再用编辑器填写本地文件。

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

| 变量 | 默认值 | 作用 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 空 | 仅在本机填写 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | HTTPS 基础地址，自动追加 `/chat/completions` |
| `DEEPSEEK_MODEL` | `deepseek-flash` | 模型名称 |
| `DEEPSEEK_TIMEOUT` | 35 | 网络阶段超时，3–90 秒 |
| `DEEPSEEK_MAX_TOKENS` | 1200 | 输出上限，128–3000 |
| `DEEPSEEK_THINKING` | `disabled` | 可选 `enabled` |
| `DEEPSEEK_RETRIES` | 2 | 网络错误、429 或部分 5xx 的重试次数，0–3 |
| `DEEPSEEK_MIN_INTERVAL` | 2 | 请求间隔，1–60 秒 |

每次请求按非空进程变量、项目根目录 `.env`、默认值的顺序读取。请只使用可信的 [DeepSeek 服务地址](https://api-docs.deepseek.com/zh-cn/)，该地址会收到认证信息和选中内容。请求不跟随重定向，重试可能额外计费。

## 项目目录

| 路径 | 职责 |
| --- | --- |
| [app.py](app.py) | 本机服务、表单、快照和下载 |
| [reader/source.py](reader/source.py) · [index.py](reader/index.py) | 导入、过滤、静态分析和检索 |
| [reader/answer.py](reader/answer.py) · [config.py](reader/config.py) | 本地定位、模型请求和参数校验 |
| [reader/report.py](reader/report.py) | 组织中文 Markdown |
| [templates](templates) · [static](static) | 页面和样式 |
| [examples](examples) · [tests](tests) | 演示项目、导出结果和回归测试 |

## 测试说明

```powershell
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

- **自动化测试**覆盖临时目录、模拟 ZIP、解析与检索、配置、Web 表单及下载。模型请求使用模拟响应，不消耗额度。
- **真实验收**在 Windows、Python 3.12 下用全新环境按锁文件安装。通过浏览器导入公开仓库和本地示例，检索 `period`，下载报告，并用 DeepSeek 解释示例输出。截图对应验收时的源码，远程默认分支更新后行号可能变化。

## 已知限制

- 只供本机个人使用。最多保留三个内存快照，刷新、淘汰或退出会使旧下载链接失效。未提供私有仓库认证或指定分支功能。
- 压缩包上限 30 MiB，单文件上限 384 KiB，扫描预算 10 MiB、1500 个文件。隐藏项、链接、常见敏感文件和非 UTF-8 文件等会跳过。
- Python 分析失败时回退到文本和简单定义匹配，其他语言主要依靠扩展名与文本。静态调用点不能证明执行顺序。
- 每次最多提交 500 字符的问题和 5 段源码，每段正文最多 1800 字符，另含路径和行号。脱敏可能误判或遗漏，涉密项目请仅使用本地功能。
- 引用检查只核对当前快照中的相对路径和行号范围，如 `main.py:7`、`greeting.py:4-5`。文件缺失、行号越界或整段回答没有可识别引用时会提示。其他写法可能漏检，行号有效也不能证明结论正确。

## 开源协议

[MIT](LICENSE)。运行依赖 Flask、HTTPX、python-dotenv 均采用 BSD-3-Clause，开发工具 pytest、Ruff 采用 MIT。间接依赖版本见 [uv.lock](uv.lock)，许可见各发行包。分享报告前请核对所引用项目的许可。
