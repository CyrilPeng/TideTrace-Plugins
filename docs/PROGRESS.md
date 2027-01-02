# TideTrace-Plugins · 开发进度

[协作规范](../AGENTS.md) · [路线图](https://github.com/KnowAndShare-Dev/TideTrace/blob/main/docs/06-delivery.md) · [ADR 0001](adr/0001-baseline.md)

## 当前交接

- 2027-01-03 文档基线已整理。[市场维护指南](MAINTAINERS.md) 覆盖候选审查、正式索引、撤回与宿主身份隔离。参见 [ADR 0005](adr/0005-host-identity.md)。仅更新规划与协作材料，未改变代码、契约或发布状态。下一步先用合成候选验证权限边界与撤回。真实审批和非空正式索引单独验收。

- 在首次真实投稿写入生产账本前，先把初始空索引断言移至独立样例，补正式历史前缀校验。通过后重放首项提交、拒绝篡改、撤回和已安装客户端离线重开。当前已验证测试与生产索引，并用合成分享插件完成创建、预览和打包回读。
- 本次文档校验执行 `python tools/check_repo.py` 通过。正式市场实际发布与 L01 未验收。

- 2027-01-02 已核对迁移前后的仓库 ID、可见性与主分支提交。[ADR 0004](adr/0004-organization.md) 记录组织归属。仓库检查通过。测试与正式索引校验通过，39 项单测通过。下方旧版本的构建与验收记录保留原提交范围。

- 当前交付代码为 `c9ffe9e`，[仓库检查](https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/53240690479) 与[市场校验](https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/53240690453) 通过。客户端 `2d1feb8` 的测试索引与 5 份可安装测试制品逐一核对一致；已回放单条损坏、失效分享回退及生产撤回证据校验。无真实生产发布。

- 复审修复：X02/V01 的审核证据在写入和重放时均拒绝空查询、空片段及空凭据。有效记录仍允许路径内的编码字符。39 项 Python 与 7 项 Node 测试通过，测试市场修订 15、生产频道修订 1 均通过离线核验；未批准或发布任何新版本。

- 当前：测试市场保持原格式；生产频道已实现固定 HTTPS origin、独立索引与安装身份、审核摘要绑定、撤回和持久化防倒退。随仓生产索引为空，原文签仅为待审候选。
- 负责人：市场集成人。范围：审核、静态索引、生产信任策略与授权演练。跨仓契约：[Plugin v1](format.md)与 [ADR 0003](adr/0003-production-trust.md)。
- 下一步：维护者购买并配置正式域名、设置 GitHub `production` 环境复核人，真实审核候选后以追加 PR 和部署完成发布；随后在移动端与桌面端真机复验安装、更新拒绝、风险停用和恢复。
- 验证入口：`python tools/check_repo.py`；[持续检查](../.github/workflows/quality.yml)。检查通过不等于完成产品验收。

## 阶段记录

| 阶段 | 状态 | 证据与待办 |
| --- | --- | --- |
| M0 技术验证 | 本地通过 | `python -m market verify`：修订 15，6 版含 1 版撤回；三份 Schema 与原始字节摘要 |
| M1 基础架构 | 本地通过 | `python -m unittest discover -s tests` 30 项，`node --test tests/contract.test.mjs` 7 项；[工作流](../.github/workflows/market.yml) |
| M2 核心业务 | 模拟通过 | 分享插件仅接收已允许的标题、作者与链接；浏览器权限拒绝不阻断其他插件 |
| M3 完整阅读体验 | 模拟通过 | 严格字段集、兼容范围与数据边界测试见 [开发验证](development.md) |
| M4 完整扩展生态 | 本地联调通过 | CLI 与浏览器跑通投稿演练、授权、审批、撤回和回退；客户端 115 项测试覆盖市场与工坊交叉场景 |
| M5 联合验收 | 原型通过，开放待验收 | 五端候选、市场工作流和跨仓提交已核对；真机安装、正式投稿及公开分发由维护者另行确认 |

## 生产候选通道 · 本轮实现

- 修复提交 `d6bc728` 的[市场校验](https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/53161269304)与[仓库检查](https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/53161269333) 已通过。客户端 `9cc31e2` 已回放撤回后选择兼容旧版、显示授权与取消的界面路径。

- 复审后 38 项 Python、7 项 Node 测试和两份市场索引核验通过。客户端定向验证已覆盖撤回重放、命名空间、已安装版本回退时的权限确认，以及关闭和恢复后的频道隔离。

- [仓库检查](https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/53157394422) 与[市场回放](https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/53157394353) 已验证首轮生产频道提交 `c5676ab`。复审增加测试命名空间隔离和撤回事件序号校验，客户端同时覆盖测试频道加载失败与已撤回版本回退。

- 客户端 test、production、local 三类身份分别授权；生产在线入口没有 UI 地址配置，测试市场旧状态和默认接口继续可用。
- 生产审核记录与具体 SHA-256、公开原因和 HTTPS 证据绑定，同状态不可改写；撤回不能复活，安全回退重新验包并确认权限。
- 候选构建与手动确认工作流不会伪造审批或自动部署。正式批准、域名与 HTTPS、环境复核人及静态站点发布均未发生。
- 验证以本文件后续记录的实际命令为准；没有签名验证，不能把摘要或工作流确认意图描述为数字签名或正式上架。
- 本地验证：`python -m unittest discover -s tests -v` 35 项通过；`node --test tests/contract.test.mjs` 7 项通过；`python tools/check_repo.py`、测试市场 r15 和生产空索引 r1 核验通过。
- 客户端验证：相关 Dart 格式检查、`flutter analyze --no-pub lib/extensions lib/reading/plugins.dart test/extensions` 零问题；`flutter test --no-pub test/extensions` 17 项通过，覆盖旧测试回归与生产合成正反例；`flutter test --no-pub test/app_test.dart` 2 项通过。
- 候选合成预览能生成三行引用并在无署名时省略该行；四份工作流均通过 YAML 语法解析。首次运行 `app_test` 曾遇 Flutter 工具复制 `sqlite3.dll` 的文件冲突，单独重试通过，没有代码断言失败。

更新阶段时写明已交付行为、可重复的命令或运行记录、失败与下一步。不得用“完成开发”代替真机验证、生产验收或正式发布。
