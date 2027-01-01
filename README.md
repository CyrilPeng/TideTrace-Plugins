# 潮迹 · TideTrace Plugins

[潮迹主仓库](https://github.com/CyrilPeng/TideTrace)的功能插件市场注册中心，负责投稿、审核记录与通过审核的版本索引。当前只确认了设计，尚未开放安装和投稿。

## 市场边界

- 只接受许可清晰、源码可审查的功能插件。主题、阅读辅助和分享工具属于候选类型。
- 该市场不收录新闻内容源、第三方源仓库或绕过审核的在线安装器。内容源与插件使用独立清单和权限模型。
- 计划通过 GitHub PR 提交具体版本。核对源码、许可、平台兼容性、权限差异与制品后，客户端才可安装已批准版本。新增权限须由用户确认。
- 本地开发和长期自用无需投稿，使用客户端开发者模式。加载本地项目不授予官方审核标识。

## 市场入口

官方市场与版本索引使用 `plugins` 子域名，开发者文档使用 `docs` 子域名。主域名待购，[公开地址表](https://github.com/CyrilPeng/TideTrace/blob/main/docs/15-distribution.md)仅使用示例地址。市场分享链接用于定位插件，安装仍需核对已批准的版本与制品，不能通过链接指定任意下载地址。

## 协作入口

主仓库统一维护[插件市场与开发者体验](https://github.com/CyrilPeng/TideTrace/blob/main/docs/07-plugin-ecosystem.md)、[安装与分发契约](https://github.com/CyrilPeng/TideTrace/blob/main/docs/04-protocol.md)和[验收场景](https://github.com/CyrilPeng/TideTrace/blob/main/docs/06-delivery.md)。

[变更记录](CHANGELOG.md)
