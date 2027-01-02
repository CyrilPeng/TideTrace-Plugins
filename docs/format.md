# 功能插件市场 v1 · 宿主对接

本仓独立维护的 v1 接口，关联 V01、X02–X04、AI04。先用合成输入复现三条结果：首次拒绝时只返回授权需求，拒绝扩权时保留安全的旧版，收到撤回时立即停用问题版。换包、跨渠道、错误摘要或不兼容版本均阻断安装。测试联调使用 `channel: "test"`，需用户明确选择测试及逐项同意权限，其中批准、退修和撤回均为本地模拟。生产频道使用下文的独立审核绑定；当前没有真实生产批准或公开分发。

## index.json

静态根目录 `site/` 下的 `index.json` 与制品同源。分享链接仅用 `?id=demo.byline` 定位条目。按固定入口读取完整索引，禁止通过链接指定市场、版本、文件或重定向。下例是仅含一个版本的独立快照。

```json
{
  "schemaVersion": 1,
  "channel": "test",
  "revision": 1,
  "plugins": [
    {
      "manifest": {
        "id": "demo.byline",
        "version": "1.1.0",
        "name": "出处笺",
        "description": "将标题、作者与原文链接排成一张纯文本摘记。",
        "author": "TideTrace 示例作者",
        "license": "MIT",
        "kind": "share",
        "sdkVersion": 1,
        "minHostVersion": "1.0.0",
        "maxHostVersion": "2.0.0",
        "platforms": [
          "android",
          "ios",
          "windows",
          "macos",
          "linux"
        ],
        "permissions": [
          "article.title",
          "article.author",
          "article.url"
        ],
        "changes": "增加署名行，缺少作者时省略。"
      },
      "status": "approved",
      "artifact": "artifacts/demo.byline/1.1.0.json",
      "sha256": "5a1be1bf67816526a5f6dae697b2cdec62e35a536a7c3c4f73dcef1332fbf0c7",
      "size": 705,
      "reason": "本地模拟通过，供授权联调。"
    }
  ]
}
```

- `schemaVersion` 与 `sdkVersion` 均为整数 `1`。`revision` 为单调递增的正整数，每个 `(manifest.id, manifest.version)` 唯一。`plugins` 为逐版本列表，按三段数值比版本，不依赖顺序。只接受当前测试频道。宿主须从可信配置选择入口，校验摘要只证明字节一致。
- `status` 为 `approved` 时，`artifact` 必须精确等于 `artifacts/<id>/<version>.json`。`size` 为原始字节数，`sha256` 是文件原始字节的 SHA-256 小写十六进制。先限长、核摘要，再解析并核对完整 `manifest`。声明式制品自身就是可审查源码，无外部依赖。`reason` 为公开审核或撤回说明。
- `withdrawn` 保留清单、摘要、大小和原因，省略 `artifact`。撤回永久生效，拒绝从旧缓存、同版复审或旧快照复活。待审、退修和被拒稿件不进索引。拒绝遗漏历史条目、同版本换包、同修订异内容或修订倒退。索引不可用时保留已验证的安全版本，暂停安装和更新。

## 制品与 manifest

```json
{
  "schemaVersion": 1,
  "manifest": {
    "id": "demo.byline",
    "version": "1.1.0",
    "name": "出处笺",
    "description": "将标题、作者与原文链接排成一张纯文本摘记。",
    "author": "TideTrace 示例作者",
    "license": "MIT",
    "kind": "share",
    "sdkVersion": 1,
    "minHostVersion": "1.0.0",
    "maxHostVersion": "2.0.0",
    "platforms": [
      "android",
      "ios",
      "windows",
      "macos",
      "linux"
    ],
    "permissions": [
      "article.title",
      "article.author",
      "article.url"
    ],
    "changes": "增加署名行，缺少作者时省略。"
  },
  "share": {
    "template": "《{title}》\n作者：{author}\n{url}"
  }
}
```

制品为 UTF-8 JSON 对象，最多 64 KiB，索引最多 4 MiB。拒绝 BOM、重复键、非有限数、未知字段、脚本、内容源和安装器。示例摘要按两空格缩进、LF、末尾一个换行计算。消费者校验原始字节，无需重编码。结构定义在 `schemas/v1/`。

- 清单字段均必填。`id` 为至少两段的点分小写标识，每段以英文字母开头，可含数字和段内连字符，总长至多 80。`version`、`minHostVersion`、`maxHostVersion` 为 `主.次.修订` 三段十进制整数，每段 0–9999，无多余前导零。宿主版本下界含、上界不含。`platforms` 是五端标识的非空、无重复子集。名称、描述、作者、开放许可 SPDX 标识、变更说明随版本绑定。
- `kind` 与唯一同名载荷一致。`share.template` 为纯文本，必须含 `{title}` 与 `{url}`，可选 `{author}`。权限集合必须精确匹配所用占位符，分别对应 `article.title`、`article.url`、`article.author`。仅用户主动预览或分享时由宿主提供获准字段，单次替换，缺作者时省略独立署名行。结果只作纯文本，由宿主控制发送。拒绝其他表达式、链接指令及越权读取。
- `theme` 仅申请 `["theme.apply"]`。以下为另一制品的载荷示例。`seed` 必填，颜色均为 `#RRGGBB`。可选 `background`、`text`、`fontSize`（12–32）、`lineHeight`（1.2–2.4）。正文对比度须至少 4.5:1，缺省色按白底深字 `#202124` 预览，宿主应用时再按实际色对核验。宿主保留权限和安全提示样式。

```json
{"theme":{"seed":"#885032","background":"#FFF5E5","text":"#392B24","fontSize":18,"lineHeight":1.8}}
```

## 消费与迁移

1. 测试模式按本节前半部分核对索引、平台、SDK 和宿主版本，选择最高兼容的模拟批准版本。生产模式还必须满足下文的审核字段和固定 origin。首次应用确认制品及权限，授权绑定频道、ID 和实际能力，禁止继承同名本地或另一频道插件的权限。
2. 例如 `demo.byline@1.0.0` 只用标题和链接，升级至 `1.1.0` 先列出新增的 `article.author`。拒绝时旧版继续可用。退回或撤销授权时缩减授权集合。摘要错误、未知能力或用户取消不得覆盖当前版本。
3. 撤回优先。仅允许回退到更早、仍获准且兼容的版本，重新校验制品并确认授权。无安全目标时保持停用并保留原因，核心阅读独立可用。
4. v1 对执行边界采用封闭字段集。新增展示信息先协调旧端可忽略的范围，能力、必填项或语义变更另升版本，先升级消费者再切生产者。未知版本保留上次可用记录并提示升级。正式频道及信任配置见下文和 [ADR 0003](adr/0003-production-trust.md)。

## 离线文件和负例

- [市场索引 Schema](../schemas/v1/index.schema.json)、[制品 Schema](../schemas/v1/plugin.schema.json) 和 [清单 Schema](../schemas/v1/manifest.schema.json) 使用 JSON Schema Draft 2020-12。离线解析时以三个文件名注册资源，保留相对引用。结构校验之后还需核对精确路径、唯一性、版本边界、摘要、权限占位符、对比度和审核历史。
- [测试频道索引 r15](../site/index.json) 的原始 SHA-256 为 `bcc6bc89a118807fe637ef1e2fe52d1b47e5f8a97b7ff212cf9ef5b4eb658f63`。同步方可按提交和摘要固定样例。当前清单允许 `MIT`、`Apache-2.0`、`BSD-2-Clause`、`BSD-3-Clause`、`GPL-3.0-only`，许可材料仍需人工核对。可移植 ID 须避开 Windows 保留设备名前缀段。
- [审核历史](../registry/reviews.json) 以数组顺序从 1 编号，每条事件指向 `registry/sources/<sha256>.json`。投稿不进入可用集，退修释放待审版本，批准锁定版本与字节，撤回只保留审核痕迹。完整演练见[工程指南](development.md)。
- 以 `python -m market fixtures --test-only --out build/host` 导出合成快照。`cases.json` 中 `operation=parse` 直接验证非法声明，`operation=verify` 使用 r6 索引中 `demo.byline@1.1.0` 的大小和摘要验证同长度换包。`expected` 是参考实现错误类别。拒绝用例只影响该扩展。

## production 频道与审核绑定

生产频道沿用相同的声明式制品和 manifest，不沿用测试频道的模拟批准。独立空索引如下，初始修订为 1；每次真实账本事件后由工具递增索引修订。

```json
{
  "schemaVersion": 1,
  "channel": "production",
  "revision": 1,
  "plugins": []
}
```

生产版本除测试索引的字段外必须有 `review`。`review.revision` 是账本事件序号，`action` 必须与版本的 `approved` 或 `withdrawn` 状态一致，`actor` 是实际操作者或明确的自动化标签，`evidence` 是无凭据、查询和片段的 HTTPS 地址。`sha256`、`reason` 必须与外层版本完全一致。

```json
{
  "revision": 2,
  "action": "approved",
  "actor": "github:maintainer",
  "evidence": "https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/12345",
  "sha256": "0485ab516bf216e704cea2e82375e29f2ee69fd5d64726bbef1cb18c5934ada9",
  "reason": "示例字段形状，不是真实审批记录。"
}
```

- 生产静态输出包含 `index.json`、完整 `reviews.json`、获准版本的固定 `artifacts/<id>/<version>.json`，以及所有账本事件对应的 `sources/<sha256>.json`。源码目录用于审计，不是可在线安装的源仓库；客户端只消费索引内的固定制品路径。
- 宿主分别持久化测试和生产索引及修订。任何频道切换都不能把另一个频道的记录当作可信基线。状态未变时，审核记录和原因也不可借更高修订静默改写。
- 审核证据使用不带查询或片段的公开 HTTPS 地址。例如 `https://example.invalid/review/3` 作为合成地址可通过；在末尾附加空的 `?` 或 `#` 同样无效。生成端须在发布索引前拦截，避免宿主无法读取新的撤回事件。
- [生产索引 Schema](../schemas/v1/production-index.schema.json)与[测试索引 Schema](../schemas/v1/index.schema.json)分开维护。Python 使用 `read_index(raw, channel="production")`，客户端在解析时固定期望频道。
- 客户端只接受编译配置精确匹配的固定官方 HTTPS origin。当前示例域名尚未部署；生产信任策略、无签名边界和审批步骤见 [ADR 0003](adr/0003-production-trust.md) 与[开发指南](development.md)。
