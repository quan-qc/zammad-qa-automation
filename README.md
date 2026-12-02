# Zammad 软件测试自动化项目

## 1. 项目目标

以真实 Zammad 工单系统为被测对象，重点验证“客户报障—坐席处理—客户查看结果”的业务闭环，而不是只演示 pytest、requests 或 Playwright 的语法。

技术范围：Python、pytest、requests、Playwright、YAML、Allure、Docker Compose、GitHub Actions。没有引入 Kubernetes、云平台或复杂测试平台。

## 2. 完成内容大纲

- [x] 使用 Docker Compose 启动真实 Zammad 7.3.0 环境
- [x] 使用 API Token 与 Basic Auth 完成不同角色的接口认证
- [x] 使用 YAML 保存正向、反向测试数据
- [x] 使用通用 HTTP 层与 TicketApi、UserApi 业务接口层隔离请求细节
- [x] 使用 pytest fixture 管理坐席、客户和工单数据
- [x] 覆盖建单、回复、内部备注、关单、附件、搜索、权限隔离
- [x] 使用 Playwright 完成客户建单和坐席处理两条核心 UI 链路
- [x] 在 Allure 中保存请求、响应、业务步骤和 UI 截图
- [x] 配置 GitHub Actions：自动启动环境、执行测试、生成并归档 Allure HTML 报告
- [x] 保存真实测试结果与当前限制

## 3. 目录说明

```text
zammad-qa-automation/
├── config/
│   ├── auto_wizard.json       # Zammad 初始化数据
│   └── test_data.yaml         # 正向、反向用例数据
├── support/
│   ├── zammad_client.py       # 通用 HTTP、认证、Allure 附件、敏感字段脱敏
│   ├── ticket_api.py          # 工单、回复、附件、搜索业务接口
│   └── user_api.py            # 当前用户业务接口
├── tests/
│   ├── conftest.py            # 角色、工单等公共 fixture
│   ├── api/                   # 接口与业务流程用例
│   └── ui/                    # 少量高价值 UI 用例
├── scripts/
│   └── prepare_environment.ps1
├── .github/workflows/qa.yml   # 独立仓库的 CI 配置
├── docker-compose.yml
└── pytest.ini
```

## 4. 本地复现步骤（Windows）

### 4.1 准备工具

安装 Docker Desktop、Python 3.13、PowerShell 7。只有生成 Allure HTML 报告时才需要 Node.js 和 Java。

### 4.2 启动并初始化被测环境

在本目录执行：

```powershell
pwsh -NoProfile -File ./scripts/prepare_environment.ps1
```

脚本会启动容器、等待服务就绪、执行 AutoWizard、创建带管理员和坐席权限的测试 Token，并写入已被 `.gitignore` 排除的 `.env`。

访问地址：`http://localhost:18080`。本地初始管理员为 `info@zammad.org / Zammad`，仅用于练习。

### 4.3 安装依赖并执行测试

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pytest
```

只跑接口或 UI：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/api
.\.venv\Scripts\python.exe -m pytest tests/ui -m ui
```

### 4.4 查看报告

```powershell
npx --yes allure-commandline generate artifacts/allure-results --clean -o artifacts/allure-report
npx --yes allure-commandline open artifacts/allure-report
```

JUnit 结果位于 `artifacts/junit.xml`。运行产物均被 `.gitignore` 排除，不应把临时报告或 `.env` 上传到仓库。

## 5. 重点设计（复盘时重点看）

### 5.1 用例围绕业务闭环，而非接口清单

`test_ticket_workflow.py` 验证一条完整流程：

1. 客户创建“订单查询失败”工单，初始状态为新建。
2. 坐席读取工单并添加公开处理回复。
3. 坐席添加内部排查备注。
4. 坐席将工单状态改为已关闭。
5. 客户能查看关单结果和公开回复，但看不到内部备注。

这条用例同时验证了工单状态流转、文章生成、角色可见性和处理结果，能对应真实客服工作。

### 5.2 权限测试验证数据隔离

`test_permissions.py` 创建客户甲的工单，再使用客户乙的凭证读取工单及其文章，两处都断言 HTTP 403。这里不是简单检查“是否登录”，而是检查客户之间是否越权。

### 5.3 参数化和反向校验

`config/test_data.yaml` 保存普通文本、中文与特殊字符、空标题、空正文数据。反向用例不仅断言 HTTP 422，还检查响应中的关键错误信息，避免接口仅因其他原因失败也让用例通过。

### 5.4 附件与异步搜索

- 附件用例将错误日志编码为 Base64，随工单上传，再下载并逐字比较内容。
- 搜索可能受 Elasticsearch 建索引延迟影响，因此最多轮询 20 秒；每次请求仍检查 HTTP 状态，找到本批次唯一工单 ID 后立即结束。
- 不使用“固定等待几秒，然后希望数据出现”的写法。

### 5.5 UI 只覆盖关键链路

两条 UI 用例分别覆盖：

1. 客户登录、填写标题和正文、提交工单、进入详情页。
2. 坐席登录、关闭首次登录引导、切换公开回复、选择已关闭、提交更新，再从客户视角 API 验证最终状态和回复可见性。

定位器使用 `name`、`data-name` 和表单结构，避免依赖 Zammad 动态生成的数字 ID。坐席更新时等待真实 PUT 响应完成，避免把“编辑器已显示文字”误判为“服务器已保存”。

客户建单用例在登录后直接访问 `#customer_ticket_new`，再等待标题输入框可见。第三次远端运行曾出现点击新建链接后仍停留在 My Tickets、等待表单 20 秒超时（1 failed、11 passed）；失败截图确认没有进入新建路由。由于该用例目标是建单与详情展示，不是菜单导航，因此移除非核心菜单点击，而不是增加固定等待、重试或跳过用例。

### 5.6 测试数据与敏感信息

- 每轮测试生成唯一 `run_id`，避免账号、标题和搜索结果相互污染。
- 工单在 fixture 收尾阶段删除。
- Zammad 对仍被业务记录引用的用户返回 422，无法物理删除；此时改为停用并在 Allure 中记录，不掩盖该限制。
- `.env` 不上传；写入 Allure 的请求体会递归隐藏 password、token、authorization 字段。

### 5.7 通用请求层与业务接口层

接口代码分为三层，各层只负责一类问题：

```text
tests/api/                 测试场景、测试数据、状态码与业务字段断言
        │
        ▼
TicketApi / UserApi        工单与用户业务动作，集中维护 URL 和请求体
        │
        ▼
ZammadClient               Session、认证、超时、通用 HTTP、日志与脱敏
        │
        ▼
Zammad /api/v1             真实被测接口
```

例如用例调用 `agent_api.reply(ticket_id, body, internal=True)`，不再重复拼接 `/ticket_articles` 和坐席回复请求体；反向用例仍直接接收 `Response` 并断言 HTTP 422 和错误关键字。业务层没有吞掉异常或隐藏响应，因此不会削弱测试判断。

这次改造覆盖认证、正向与反向建单、附件下载、搜索、权限隔离和完整工单流程共 10 条接口用例。URL 或请求结构变化时优先修改业务层，测试场景和断言不需要跟着重复修改。

## 6. 本地真实执行记录

执行日期：2026-12-02（业务接口层改造后的完整回归）。

```text
平台：Windows / Python 3.13.1 / pytest 8.4.2
被测版本：Zammad 7.3.0-0011（Docker Compose）
收集用例：12 条
接口与业务：10 条
UI：2 条
最终结果：12 passed in 60.71s
```

本轮重新执行 `prepare_environment.ps1`，确认环境初始化和 Token 写入成功，再运行全部用例；10 条接口用例均已通过新的业务接口层执行。`docker compose config --quiet` 校验通过，GitHub Actions 工作流也已通过 actionlint 静态检查。

调试过程中发现并已修正：空状态页重复新建链接、首次登录引导遮挡、坐席回复异步保存等待条件。最终报告通过 `--clean-alluredir` 清理旧结果后重新生成，不包含历史失败记录。

客户建单路由稳定性修正后，又连续执行三轮两条 UI 用例均通过，随后完整回归结果为 **12 passed in 34.27s**。

### 6.2 扩展用例与真实缺陷发现

在初始 12 条用例基础上补充了业务缺口场景，总用例增至 19 条（17 passed + 2 xfailed）。

新增用例：

| 模块 | 新增场景 | 状态 |
|------|---------|------|
| `test_internal_visibility.py` | 坐席写内部备注后自己能看到，客户看不到 | PASSED |
| `test_internal_visibility.py` | 非工单客户通过工单详情也看不到内部备注 | PASSED |
| `test_ticket_reopen.py` | 坐席关闭工单后可以 reopen，状态变回 open | PASSED |
| `test_state_permission.py` | 非工单客户不能下载别人工单的附件 | PASSED |
| `test_state_permission.py` | 客户不能通过 API 修改自己工单的状态 | **XFAIL**（已知缺陷） |
| `test_tickets.py` YAML 扩展 | 正文纯换行通过空校验 | PASSED |
| `test_tickets.py` YAML 扩展 | 标题纯空格被后端接受 | **XFAIL**（已知缺陷） |

**发现的真实缺陷（Zammad 7.3.0-0011）：**

1. **Customer 角色可以通过 API 关闭自己的工单**
   - 复现：Customer 凭证发 `PUT /tickets/{id}` body `{"state_id": 4}`
   - 实际：返回 HTTP 200，`state_id` 变为 4，工单被成功关闭
   - 预期：403（无权限修改）或 422（角色限制）
   - 业务风险：客户自己可以把报障工单标记为已关闭，坐席可能遗漏未处理的工单

2. **纯空格字符串通过标题必填校验**
   - 复现：`title: "   "`（三个空格）建单
   - 实际：返回 HTTP 201，工单成功创建
   - 预期：422 + 错误提示
   - 根因：后端只用 `present?` 检查非空，没有 trim 空白字符就判定合法
   - 业务风险：产生标题无意义的脏数据工单

这两条缺陷通过 `pytest.xfail(reason=...)` 标记为已知，CI 中显示为 XFAIL 而非 FAIL。没有 mock 或跳过其他用例来掩盖问题。

扩展后本地完整回归：**17 passed, 2 xfailed in 51.78s**（2026-12-02）。

### 6.1 CI/CD 与 Allure 报告链路

CI 配置在 `.github/workflows/qa.yml`，共 9 个步骤：

1. 检出代码
2. 安装 Python 3.13 并缓存 pip
3. 安装测试依赖和 Chromium
4. 安装 Allure CLI
5. 用 `prepare_environment.ps1` 启动并初始化 Zammad
6. 执行 `python -m pytest`
7. 用 `allure generate` 生成 HTML 报告
8. 归档原始 `allure-results` 与 JUnit
9. 归档可浏览的 `allure-report` HTML

Allure 有两个出口：本地生成用于自己查看，CI 中生成并作为 artifact 供下载。第 7 到 9 步都保留 `always()` 语义，测试失败时同样处理报告；第 7、9 步额外检查结果目录是否存在，避免前置安装失败时产生无意义的次级报错。

远端实测日期：2026-12-02。

- 成功运行：[zammad-qa #46821421536](https://github.com/quan-qc/zammad-qa-automation/actions/runs/46821421536)，提交 `f1bc757`，总耗时 6 分 15 秒。
- 扩展用例后的完整运行：[zammad-qa #46832172340](https://github.com/quan-qc/zammad-qa-automation/actions/runs/46832172340)，提交 `6af2ad3`，总耗时 3 分 33 秒，结果 **17 passed, 2 xfailed in 19.28s**。
- Runner 固定为 Ubuntu 24.04；Linux 下执行 pwsh 初始化脚本成功，日志确认“环境就绪，API Token 已写入 .env”。
- GitHub Actions 收集 12 条用例，结果为 **12 passed in 17.13s**。
- Allure 日志确认 `Report successfully generated to artifacts/allure-report`。
- `allure-report` 和 `zammad-qa-raw-results` 两个 artifact 均上传成功，已通过 GitHub API 核对工件存在且未过期。

首次远端运行使用 `ubuntu-latest` 时，实际进入 Ubuntu 26.04，Playwright 1.55 因不支持该系统而退出。修正方式是固定 `ubuntu-24.04`，没有通过删除 UI 用例或跳过测试来伪造成功；随后完整流水线复验通过。

日常更新代码后使用：

```powershell
git add <具体文件>
git commit -m "说明本次修改"
git push
```

推送后在 GitHub 仓库的 **Actions** 页签找到 `zammad-qa`，可查看每次运行或手动触发；执行结束后下载 `allure-report` 工件，解压打开 `index.html` 即可查看报告。

如果希望报告在线可看，可以开启 GitHub Pages 并在 workflow 末尾增加发布 job。这一步依赖仓库设置，默认不开启，避免因仓库未配置而误报失败。

AutoWizard 会出现一条 `Content is not a resizable image` 的产品 Logo 日志；随后 `system_init_done` 已写入，管理员认证和全部业务用例通过。该现象保留为已知日志，不包装成已修复缺陷。

## 7. 当前边界

- 未测试真实邮件收发、SSO、支付或第三方平台集成。
- 未做性能、安全渗透、兼容性矩阵和大规模并发测试。
- UI 使用 Chromium，未声称覆盖所有浏览器和移动端。
- 测试数据清理受 Zammad 引用约束，有引用的账号只能停用。
- 本地默认密码仅用于可丢弃的练习环境。

## 8. 熟悉项目后可使用的简历表述

**Zammad 工单系统自动化测试 | Python / pytest / requests / Playwright / Allure / Docker Compose / GitHub Actions**

**项目介绍：** 基于 Docker Compose 部署真实 Zammad 工单系统，围绕“客户报障—坐席处理—客户查看结果”建立接口与 UI 自动化测试工程，覆盖测试数据管理、权限隔离、异步搜索、报告归档和持续集成配置。

**主要工作与成果：**

- 设计通用请求层、`TicketApi` / `UserApi` 业务接口层和测试用例层，统一处理认证、请求日志与敏感字段脱敏，减少接口路径和请求体在用例中的重复；本地 10 条接口用例、2 条 UI 用例全部通过。
- 围绕建单、公开回复、内部备注、关单、附件和搜索设计业务场景，使用 YAML 参数化覆盖中文、特殊字符及必填字段异常，并验证不同客户之间的数据越权访问。
- 使用 pytest fixture 和唯一 `run_id` 管理多角色与工单数据，结合工单删除、受限账号停用策略降低数据污染；针对 Elasticsearch 索引延迟采用带状态检查和超时上限的轮询，避免固定等待。
- 使用 Playwright 完成客户建单与坐席处理核心 UI 链路，通过稳定定位器、URL 校验及真实 PUT 响应等待降低异步操作造成的误报。
- 搭建 GitHub Actions 工作流，串联环境初始化、测试执行、Allure HTML 生成和 artifact 归档，并配置失败时仍保留报告；针对 Ubuntu 26.04 与 Playwright 1.55 不兼容问题固定 runner 至 24.04，远端复验 12 条用例全部通过，两个报告工件上传成功。

**优化点怎么讲：** 这个项目不是只说“用了 pytest”。可重点讲三项改进：用业务接口层减少重复请求代码；用唯一批次数据和 fixture 清理降低用例相互影响；用轮询和服务端响应等待替代固定等待，提升异步场景稳定性。

简历数字应与实际运行一致：本地及 GitHub Actions 均为 12 条用例全部通过；不要虚构缺陷数量、覆盖率或生产环境经验。

### 8.1 技能栏怎么写才不亏

原则：**项目里真实用过的，就写上去，但每个都要能在面试里说出用途。** 写全不等于堆砌，堆砌是指写了却讲不清。

按“语言 → 测试类型 → 工程化”分组，读起来比一串工具名更专业：

```text
语言与框架：Python、pytest、requests、PyYAML
测试类型：接口自动化、UI 自动化（Playwright）、业务流程测试、权限与数据隔离测试
测试工程化：Allure 报告、JUnit 结果、Docker Compose 环境管理、GitHub Actions 持续集成
```

如果简历只有一行位置，可以压缩成：

```text
Python / pytest / requests / Playwright / Allure / Docker Compose / GitHub Actions
```

暂时不要写进技能栏的：SQL、JSON Schema、pytest-xdist。这三项是下一步可补的能力，等真正落地后再写，否则面试一追问就会露馅。

## 9. 照着文档复盘项目的顺序

不要一开始就背 12 条用例。按下面顺序操作和阅读，每一步都能对应一次面试追问。

| 顺序 | 要做什么 | 对应文件 | 必须讲清楚的问题 |
|---|---|---|---|
| 1 | 启动环境并确认 Token 写入 `.env` | `scripts/prepare_environment.ps1`、`docker-compose.yml` | 被测系统怎样启动，认证信息从哪里来 |
| 2 | 看懂配置和公共数据准备 | `tests/conftest.py`、`config/test_data.yaml` | 三种角色怎样创建，`run_id` 为什么能防污染 |
| 3 | 跟踪一次 HTTP 请求 | `support/zammad_client.py` | Session 认证、超时、Allure 附件和脱敏在哪里完成 |
| 4 | 跟踪一次业务接口调用 | `support/ticket_api.py`、`support/user_api.py` | 为什么业务层返回 Response，而不是把断言也藏起来 |
| 5 | 跑通完整业务闭环 | `tests/api/test_ticket_workflow.py` | 客户和坐席分别做什么，内部备注如何验证不泄露 |
| 6 | 看反向、附件、搜索和权限用例 | `tests/api/test_tickets.py`、`test_permissions.py` | 为什么不能只断言“请求失败”，搜索为什么要轮询 |
| 7 | 跑两条 UI 链路 | `tests/ui/test_ticket_ui.py` | 怎样等待页面和服务端保存，为什么 UI 用例少 |
| 8 | 查看 Allure 与 JUnit | `pytest.ini`、`artifacts/` | 失败时能看到哪些请求、响应和截图 |
| 9 | 阅读 CI 的九个步骤 | `.github/workflows/qa.yml` | 哪些已本地验证，哪些必须看 GitHub 实际运行结果 |

口头复盘时按“环境怎么来 → 数据怎么准备 → 请求怎么发 → 场景怎么断言 → 数据怎么清理 → 报告和 CI 怎么接”讲述，比逐个背工具名称更清楚。

## 10. 面试复盘问题

1. **为什么接口用例多、UI 用例少？** 接口覆盖更稳定、执行更快；UI 保留两条最关键的用户链路。
2. **如何证明内部备注没有泄露？** 坐席创建内部备注后，以客户凭证读取文章列表，断言不存在该正文且所有返回文章均为非内部。
3. **搜索为什么要轮询？** Elasticsearch 索引存在延迟，轮询同时检查 HTTP 状态并设置超时，兼顾稳定性和真实性。
4. **如何防止数据污染？** 唯一 `run_id`、独立角色、fixture 收尾清理；受引用限制的用户明确记录并停用。
5. **UI 异步如何处理？** 等待 URL、具体元素和真实 PUT 响应，不依赖长时间固定等待。
6. **CI 做了什么？** 在 Ubuntu 安装依赖和浏览器、启动 Compose 环境、执行 pytest、无论成败都上传 Allure 与 JUnit 结果。
7. **为什么要加业务接口层？** 通用 HTTP 层解决认证和日志，业务层解决接口路径与请求体复用，用例层只关注测试场景和断言；三层职责不同。
8. **业务层为什么不直接断言成功？** 正向和反向用例对同一接口的预期不同，保留原始 Response 才能分别判断 201、403 或 422，避免封装把失败场景吃掉。
