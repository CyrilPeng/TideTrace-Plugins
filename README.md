# 潮迹 · TideTrace Plugins

[潮迹主仓库](https://github.com/CyrilPeng/TideTrace)的功能插件市场注册中心，负责投稿、审核记录与通过审核的版本索引。当前只确认了设计，尚未开放安装和投稿。

## 市场边界

- 只接受许可清晰、源码可审查的功能插件。主题、阅读辅助和分享工具属于候选类型。
- 该市场不收录新闻内容源、第三方源仓库或绕过审核的在线安装器。内容源与插件使用独立清单和权限模型。
- 计划通过 GitHub PR 提交具体版本。核对源码、许可、平台兼容性、权限差异与制品后，客户端才可安装已批准版本。新增权限须由用户确认。
- 本地开发和长期自用无需投稿，使用客户端开发者模式。加载本地项目不授予官方审核标识。

## 14.1 · 完整市场随 v1.0 首发

第 14.1 项确认首个公开版本交付完整生态。插件市场要有可发现、可核验、可安装的开源功能插件，不能用空目录或内置主题代替。通过 [X02–X04 与 L01](https://github.com/CyrilPeng/TideTrace/blob/main/docs/06-delivery.md) 后参与联合首发。

| 验证任务 | 通过条件 |
| --- | --- |
| 作者创作 | 使用 Plugin SDK 或潮迹工坊创建分享工具，能独立调试、导出和本地自用。作者主动投稿才进入市场流程，AI 生成不免审 |
| 投稿与安装 | 同一项目经过退修、重审和批准后，读者可以找到对应版本，核对源码、许可、权限和平台兼容性，安装并实际使用 |
| 更新与撤回 | 同版本换包必须重审。权限扩大须重新确认。风险版本下架后不能再安装，只能回退至仍获准且兼容的版本，否则保持停用 |
| 渠道隔离 | 官方市场不能装内容源，第三方源仓库不能装功能插件。拒绝权限或市场暂不可用时，核心阅读仍可使用 |

## 市场入口

官方市场与版本索引使用 `plugins` 子域名，开发者文档使用 `docs` 子域名。主域名待购，[公开地址表](https://github.com/CyrilPeng/TideTrace/blob/main/docs/15-distribution.md)仅使用示例地址。市场分享链接用于定位插件，安装仍需核对已批准的版本与制品，不能通过链接指定任意下载地址。

## 协作入口

主仓库统一维护[插件市场与开发者体验](https://github.com/CyrilPeng/TideTrace/blob/main/docs/07-plugin-ecosystem.md)、[安装与分发契约](https://github.com/CyrilPeng/TideTrace/blob/main/docs/04-protocol.md)和[验收场景](https://github.com/CyrilPeng/TideTrace/blob/main/docs/06-delivery.md)。

[变更记录](CHANGELOG.md)
