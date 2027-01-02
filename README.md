# 潮迹 · TideTrace Plugins

[潮迹主仓库](https://github.com/KnowAndShare-Dev/TideTrace)的功能插件市场注册中心，负责投稿、审核记录与通过审核的版本索引。当前提供可运行的测试市场，以及带独立信任状态的生产协议、候选工具和空正式索引；尚未发生真实生产审批或公开分发。

[市场维护指南](docs/MAINTAINERS.md) · [当前进度](docs/PROGRESS.md) · [ADR 0005](docs/adr/0005-host-identity.md) · [插件作者指南](docs/development.md)

## 运行测试市场

Python 3.11+ 下在仓库根目录运行 `python -m market verify`，再执行 `python -m market serve --port 8765`，用浏览器打开 `http://127.0.0.1:8765/`。无需登录或联网。页面仅演练安装和权限选择，不会写入本机阅读器。

运行 `python -m market production verify` 可重放生产账本并核对空索引；`python -m market candidate candidates/tidetrace.citation/plugin.json --out build/citation-candidate` 只生成待审候选。[原文签](candidates/tidetrace.citation/README.md)尚未获批，`demo.*` 永远只属于测试频道。

[本地创作、投稿与生产审批指南](docs/development.md) · [v1 宿主契约](docs/format.md) · [生产信任决策](docs/adr/0003-production-trust.md)

## 市场边界

- 只接受许可清晰、源码可审查的功能插件。主题、阅读辅助和分享工具属于候选类型。
- 该市场不收录新闻内容源、第三方源仓库或绕过审核的在线安装器。内容源与插件使用独立清单和权限模型。
- 计划通过 GitHub PR 提交具体版本。核对源码、许可、平台兼容性、权限差异与制品后，客户端才可安装已批准版本。新增权限须由用户确认。
- 生产入口只接受构建时固定的官方 HTTPS origin，测试频道仍须明确开启。客户端分别保存两频道修订、安装身份和权限，拒绝换包、历史遗漏、修订倒退和撤回复活。
- 当前采用 HTTPS、制品摘要与公开审核账本，不提供签名验证。手动确认工作流只记录确认意图，不能代替维护者审批。
- 本地开发和长期自用无需投稿，使用客户端开发者模式。加载本地项目不授予官方审核标识。

## 14.1 · 完整市场随 v1.0 首发

第 14.1 项确认首个公开版本交付完整生态。插件市场要有可发现、可核验、可安装的开源功能插件，不能用空目录或内置主题代替。通过 [X02–X04 与 L01](https://github.com/KnowAndShare-Dev/TideTrace/blob/main/docs/06-delivery.md) 后参与联合首发。

| 验证任务 | 通过条件 |
| --- | --- |
| 作者创作 | 使用 Plugin SDK 或潮迹工坊创建分享工具，能独立调试、导出和本地自用。作者主动投稿才进入市场流程，AI 生成不免审 |
| 投稿与安装 | 同一项目经过退修、重审和批准后，读者可以找到对应版本，核对源码、许可、权限和平台兼容性，安装并实际使用 |
| 更新与撤回 | 同版本换包必须重审。权限扩大须重新确认。风险版本下架后不能再安装，只能回退至仍获准且兼容的版本，否则保持停用 |
| 渠道隔离 | 官方市场不能装内容源，第三方源仓库不能装功能插件。拒绝权限或市场暂不可用时，核心阅读仍可使用 |

## 14.2 · 分阶段并行

按主仓库的 [M0–M5 计划](https://github.com/KnowAndShare-Dev/TideTrace/blob/main/docs/06-delivery.md)推进。插件市场无需等到客户端全部完成才验证契约，也不因样例可用就开放安装。

| 阶段 | 本仓任务与核验结果 |
| --- | --- |
| M0 技术验证 | 用合成插件清单和索引核对版本、授权与制品标识。验证不兼容、权限扩大、换包和撤回的处理结果，与宿主对照 |
| M1 基础架构 | 确认清单与 SDK 对应版本，验证可独立重放的投稿检查样例，不依赖实际市场服务 |
| M2 核心业务 | 用分享工具样例核对阅读器扩展点和最小权限，确保拒绝授权不阻断阅读 |
| M3 完整阅读体验 | 验证插件不能读取未授权的私人订阅、同步配置或个人模型密钥 |
| M4 完整扩展生态 | 联调 SDK、工坊、投稿与审核、索引、发现安装、更新和回退，完成 X02–X04 |
| M5 联合验收 | 用真实候选客户端按 L01 复验可用插件、版本兼容性与问题停用，等待正式发布确认 |

## 市场入口

官方市场与版本索引使用 `plugins` 子域名，开发者文档使用 `docs` 子域名。主域名待购，[公开地址表](https://github.com/KnowAndShare-Dev/TideTrace/blob/main/docs/15-distribution.md)仅使用示例地址。市场分享链接用于定位插件，安装仍需核对已批准的版本与制品，不能通过链接指定任意下载地址。

## 协作入口

主仓库统一维护[插件市场与开发者体验](https://github.com/KnowAndShare-Dev/TideTrace/blob/main/docs/07-plugin-ecosystem.md)、[安装与分发契约](https://github.com/KnowAndShare-Dev/TideTrace/blob/main/docs/04-protocol.md)和[验收场景](https://github.com/KnowAndShare-Dev/TideTrace/blob/main/docs/06-delivery.md)。

[开发进度](docs/PROGRESS.md) · [协作约定](AGENTS.md) · [架构决策](docs/adr/0001-baseline.md) · [变更记录](CHANGELOG.md)
