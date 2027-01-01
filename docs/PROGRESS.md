# TideTrace-Plugins · 开发进度

[协作规范](../AGENTS.md) · [路线图](https://github.com/CyrilPeng/TideTrace/blob/main/docs/06-delivery.md) · [ADR 0001](adr/0001-baseline.md)

## 当前交接

- 当前：已交付独立运行的 v1 测试市场，采用四个合成插件。审批和撤回仅为演练，不代表对外授权。
- 负责人：市场集成人。范围：审核、静态索引与授权演练。跨仓契约：[Plugin v1](format.md)。
- 下一步：对照测试快照，在实际客户端验证导出、自用、市场授权、更新拒绝和风险停用。
- 验证入口：`python tools/check_repo.py`；[持续检查](../.github/workflows/quality.yml)。检查通过不等于完成产品验收。

## 阶段记录

| 阶段 | 状态 | 证据与待办 |
| --- | --- | --- |
| M0 技术验证 | 本地通过 | `python -m market verify`：修订 15，6 版含 1 版撤回；三份 Schema 与原始字节摘要 |
| M1 基础架构 | 本地通过 | `python -m unittest discover -s tests` 30 项，`node --test tests/contract.test.mjs` 7 项；[工作流](../.github/workflows/market.yml) |
| M2 核心业务 | 模拟通过 | 分享插件仅接收已允许的标题、作者与链接；浏览器权限拒绝不阻断其他插件 |
| M3 完整阅读体验 | 模拟通过 | 严格字段集、兼容范围与数据边界测试见 [开发验证](development.md) |
| M4 完整扩展生态 | 联调中 | CLI 与浏览器跑通投稿演练、授权、审批、撤回和回退。待客户端交叉验证 |
| M5 联合验收 | 待开始 | L01 测试与候选提交核对，维护者另行确认发布 |

更新阶段时写明已交付行为、可重复的命令或运行记录、失败与下一步。不得用“完成开发”代替真机验证、生产验收或正式发布。
