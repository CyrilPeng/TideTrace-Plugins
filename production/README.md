# 生产频道

此目录只保存真实维护者审批后的生产账本和静态分发文件。当前 `revision` 为 1，正式索引为空；`candidates/` 中的候选和测试频道的 `demo.*` 均未获得生产批准。

客户端只从构建时固定的官方 HTTPS origin 读取此频道。SHA-256、不可变审核记录和单调修订用于核对服务端提供的数据；当前没有制品签名验证，不能替代 HTTPS、GitHub 环境审批和维护者身份核验。

候选构建、人工确认和撤回步骤见[开发指南](../docs/development.md)，长期信任边界见 [ADR 0003](../docs/adr/0003-production-trust.md)。
