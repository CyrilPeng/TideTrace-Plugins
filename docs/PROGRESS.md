# TideTrace-Plugins · 开发进度

[协作规范](../AGENTS.md) · [路线图](https://github.com/CyrilPeng/TideTrace/blob/main/docs/06-delivery.md) · [ADR 0001](adr/0001-baseline.md)

## 当前交接

- 当前：v1 测试市场已与本地候选客户端完成交叉验证，采用四个合成插件。审批和撤回仅为演练，不代表对外授权。
- 负责人：市场集成人。范围：审核、静态索引与授权演练。跨仓契约：[Plugin v1](format.md)。
- 下一步：在移动端与桌面端真机复验实际安装、更新拒绝、风险停用和本地开发模式，再决定是否开放正式投稿。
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

更新阶段时写明已交付行为、可重复的命令或运行记录、失败与下一步。不得用“完成开发”代替真机验证、生产验收或正式发布。
