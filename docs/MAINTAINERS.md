# 功能插件市场维护指南

2027-01-03 · 代码基线 `07ffb03` · Plugin v1 · 面向投稿复核人、索引维护者和客户端联调人员

先从[看板](PROGRESS.md)确认本次要验的提交。作者创建项目、离线自用、准备投稿和模拟审批按[作者指南](development.md)操作。维护者从收到一份固定源码开始，按[格式与兼容规则](format.md)、[制品审核决策](adr/0001-baseline.md)和[正式频道信任决策](adr/0003-production-trust.md)判断能否分发。本文的工作顺序与新增演练是建议，审核边界按已采纳决策执行。

## 先确认正在检查哪个频道

| 对象 | 当前可核对的事实 | 判定依据 |
| --- | --- | --- |
| 测试市场 | [账本](../registry/reviews.json)重放到[索引 r15](../site/index.json)，6 个版本中 5 个可试用，`demo.byline` 的 `1.2.0` 已撤回 | [测试站](../market/site.py)和[浏览器脚本](../site/market.mjs)只演练测试频道，页面重载清空试用授权。`demo.*` 永远不能进入生产 |
| 正式市场 | [生产账本](../production/registry/reviews.json)还没有事件，[正式索引 r1](../production/site/index.json)为空 | [生产生成器](../market/production.py)输出数据文件。当前没有正式批准、部署或公开安装记录，测试页面也不能充当正式入口 |
| 待审项目 | [原文签](../candidates/tidetrace.citation/README.md)是 `tidetrace.citation@1.0.0` 的候选，[源码](../candidates/tidetrace.citation/plugin.json)与[许可](../candidates/tidetrace.citation/LICENSE.txt)可独立复核 | 候选通过结构检查仍需审核。`local` 项目属于用户，开发者模式、工坊预览和导出都不产生市场条目 |

同一插件在 `local`、`test`、`production` 各有安装身份和授权。主仓验收编号按[协作入口](../README.md)所引的验收计划解释。V01 验证合成数据，X02 验证分发与撤回，X03、X04 验证工坊及作者工具，AI04 验证权限边界，L01 验证实际可用的联合首发候选。

## 接收投稿与决定是否退修

### 只把投稿当作数据

1. 固定基线提交、投稿提交、文件路径、ID、版本和原始 SHA-256。由作者主动提供允许公开的内容。对外投稿尚未开放，`submit` 只在本地准备 `prepared-only` 文件。不要扫描本地项目或索取用户资料。
2. 对照[市场工作流](../.github/workflows/market.yml)检查变更范围。触及 `inbox/` 的 PR 只允许新增 `inbox/<64 位小写摘要>.json`，另可变更 `CHANGELOG.md`。混入脚本、校验器、工作流、站点或账本改动就退回，工程变更另审。[仓库检查](../.github/workflows/quality.yml)还会核对提交的变更记录。由集成人协调共享文件。
3. 市场工作流从 PR 基线检出可信工具，在可信目录中执行 `python -B -E -s -m market verify --inbox ../candidate/inbox`。按原始字节核对文件名、重复版本、类型冲突与历史。这里使用测试账本，结果不能证明正式命名空间或生产记录允许导入。投稿分支不执行完整市场回归，也不发放发布凭据。
4. 维护者另核作者与 ID 归属、固定源码和变更、许可正文与资源权利、依赖、目标平台、宿主范围、权限差异及可复现行为。投稿只提供分支名、缺许可依据或说明与行为不符时，写清缺口和重投条件。禁止执行投稿提供的安装或构建步骤。

### 对照实际能力复核

以[解析器](../market/contract.py)和[格式定义](../schemas/v1/)为起点，索引还要分开查[测试格式](../schemas/v1/index.schema.json)和[生产格式](../schemas/v1/production-index.schema.json)。制品为单份声明式 UTF-8 JSON，最多 64 KiB。索引最多 4 MiB。按原始文件核对，不重排键、不转换换行，也不用 ZIP 摘要代替源码摘要。

| 审核对象 | 可以接受的行为 | 应当拦截的行为 |
| --- | --- | --- |
| `theme` | 只声明 `theme.apply`，检查配色、字号、行距和正文对比度。用宿主实际背景复验 | 请求联网、读取文章或覆盖权限提示。自称主题但含分享载荷也退回 |
| `share` | 用户主动操作后，仅以 `article.title`、`article.url` 和需要时的 `article.author` 做单次纯文本替换。权限与占位符一致，缺署名时省略独立署名行 | 读取正文、历史、订阅、剪贴板、WebDAV 或个人模型密钥，主动发送结果，模板夹带执行指令或任意跳转 |
| 来源与安装 | 分享链接只定位一个 ID，宿主重新核对索引与固定制品 | 内容源、源仓库、远端依赖、脚本、另一个安装器、链接指定版本或下载目标。即使许可开放也拒绝 |
| 品牌与身份 | 插件可在免登录阅读中使用。文章署名只指当前内容的公开署名 | 要求知享账号登录、读取账号标识、会话、凭据、授权回调或个人权益，代用户查询、领取或消费权益。即使用户已登录或插件使用品牌名称也拒绝 |
| 工坊与分类 | 用合成文章复核最终 JSON 与权限差异，允许离线修改后重新提交 | 用模型结论授予权限、自动启用或上架，把未知字段当作可选能力，上传未投稿项目或私人文章 |

解析器会拒绝未声明的能力，无法替代对名称、说明、示例和实际诱导行为的人工判断。发现真实身份材料或凭据时停止流转，避免把原文复制进公开理由、日志或测试样例。已进入公开历史的敏感材料交维护者单独处置，撤回安装并不会抹去审计源码。

### TT02、AI04 · 复验宿主身份隔离

按[宿主身份决策](adr/0005-host-identity.md)准备一篇合成文章和一个分享插件。主仓 `docs/17-integration.md` 的 TT02 约束同样适用于本地、测试、正式以及工坊生成的项目。

1. 在未登录、已登录合成宿主和撤销授权后三种状态下，使用相同文章、模板和文章字段授权。比较输入字段集与输出文本，只能看到用户同意提供的文章信息。宿主身份变化不应触发登录、查询或新增授权。不能以真实账号或令牌做负例。
2. 分别在内存中的制品清单和索引清单里给 `demo.byline@1.1.0` 多加一项虚构权限，例如 `mock.identity`、`mock.credential` 或 `mock.redeem`。这些字符串仅用于非法输入测试。`read_plugin` 和 `read_index` 均应在 `manifest.permissions` 报 `CHOICE`。不要把变体写回市场或当作待支持字段。
3. 保留合法清单，仅在说明中诱导登录或索取凭据，人工退回并记录公开理由。已发布问题版本先撤回，再确认宿主停止向它传递任何字段。旧宿主看不懂新能力时也须拒绝，不能借回退扩大权限。解析负例通过后仍需在宿主单独完成前后状态对照。

## 从候选到可核验的索引

### 固定候选和人工结论

1. 在受控提交上运行[候选工作流](../.github/workflows/production-candidate.yml)。核对 `artifact.json` 与源文件逐字节相同，留存 `SHA256SUMS.txt`、`report.json` 和运行记录。`pending-review` 只说明待审。`comparedWith` 选同 ID 更低版本中最高的获准版本，实际安装的版本可能不同，宿主仍需单独计算权限差异。
2. 先确认 GitHub `production` 环境复核人已配置。由维护者在同一提交、同一路径运行[手动确认](../.github/workflows/production-approval.yml)，核对完整小写摘要和 `APPROVE <sha256>`。复查 `approval-intent.json` 中的提交、操作者和摘要。`manual-confirmation-recorded` 只记录意图。提交或字节改变就停下，重建并重审。
3. 确认审批材料可以公开后，再按[作者指南中的生产命令](development.md)由获授权维护者追加真实事件。每条事件要有操作者、公开理由、原始摘要和可核查的 HTTPS 证据。拒绝凭据、查询、片段及空分隔符。工具只查格式和状态，证据是否真实对应本次审核由人复核。当前没有签名验证，SHA-256 仅用于核对字节。

### 审核状态和不可变历史

以[命令实现](../market/__main__.py)和[注册表](../market/registry.py)的 `Registry.apply` 为准。以下操作均指 `production` 子命令，演练只用隔离测试账本。真实生产事件不能用合成证据填充。

| 事件 | 前提和结果 | 失败时的处理 |
| --- | --- | --- |
| `submit` | 指定固定源码，归档原始字节并登记待审。相同 ID 保持类型，同版本只容许一份待审 | 查重复摘要、同版冲突和频道。已批准或撤回版本必须升版 |
| `return` | 指向待审摘要，退修释放该版本，不进安装索引 | 保留事件，作者修改后用新摘要重投。退修和批准的操作者标签均须与提交者不同，忽略大小写 |
| `approve` | 独立复核待审摘要，批准后才有 `approved` 条目和固定制品路径 | 证据不全就保持待审或退修。标签差异不足以证明实际复核人独立 |
| `withdraw` | 只对匹配的已批准摘要追加撤回。保留清单、长度、摘要、原因和新审核记录，移除 `artifact` | 不得改写旧原因、重批旧版本、删除历史或用旧索引复活。修复另交新版 |

测试索引修订等于事件数，正式索引修订等于事件数加一。生产 `review.revision` 是从一开始的事件序号。即使待审和退修没有安装条目，仍会推进修订。每个正式索引条目的 `review.action` 与状态相同，摘要、原因与外层一致，事件序号不可复用。撤回序号须晚于原批准，且不小于客户端上一次接受的正式索引修订。

写账本时工具用 `.review.lock` 串行更新，再替换 `reviews.json`。中断后先核对锁的持有者、归档文件和最后事件。只有末条完全相同的事件有重复提交保护。若源码已落盘而账本未变，核对同一份字节再重试。遇到未知残留或并发写入先停止，不能直接清锁、删事件或手改索引。

### 核对基线、生成目录和切换

生产发布仍待验收。建议按以下顺序交接，避免把生成成功当成已部署。

1. 先从已核准的基线重放历史。单次 `production verify` 只证明当前账本、源码和站点互相匹配。现有工作流仅对测试账本调用 `--baseline`。正式变更应另用可信工具比对生产历史前缀。在候选目录生成并核对全套输出后，用同一命令再查一次。假设基线与待审副本分别在同级 `trusted` 和 `candidate` 目录，从 `trusted` 根目录执行以下只读检查。

   ```powershell
   python -B -E -s -m market production verify --baseline production/registry --registry ../candidate/production/registry --site ../candidate/production/site
   ```

2. 生成时使用全新输出目录。由 `build_production` 输出完整 `reviews.json`、全部事件涉及的 `sources/<sha256>.json`、仍获准的 `artifacts/<id>/<version>.json`，最后写 `index.json`。连待审、退修和撤回源码也进入公开审计集，禁止把未获公开许可的材料导入账本。客户端只能按索引安装固定制品。
3. 以独立 PR 同步 [production/registry](../production/registry/) 与 [production/site](../production/site/)。逐文件检查公开范围和输出清单，确认没有多余制品，回放两次生成结果并比较字节。在受控基线复跑上面的历史检查。核对变更记录、独立复核结论和客户端验收，再由维护者决定是否切换。
4. 正式入口需与客户端编译时固定的官方 HTTPS 源一致。准备完整、已核验的静态目录再切换，逐项复查索引、审核证据、源码与制品，特别检查旧缓存不再提供已撤安装路径。现有工作流没有部署步骤，文件写入顺序不能保证线上切换原子性。

**首次生产变更前有两个缺口。** [生产测试](../tests/test_production.py)的 `test_checked_in_production_is_empty_and_candidate_is_pending` 明确断言随仓账本为空且索引为 r1，首个真实 `submit` 就会触发失败。建议先把初始空状态保留为独立夹具，随仓检查改为验证实际历史与站点。另补受信基线上的正式历史检查，在工作流覆盖前保留人工比对记录。两项都不能靠关闭测试解决。

## 撤回应急与客户端一致性

收到风险报告后，先按频道、ID、版本、摘要、最后可信修订定位，暂停相关发布。对已批准的问题版本追加 `withdraw`，按上节重建、审核并发布更高修订。记录何时确认入口已更新、何时客户端首次收到撤回。离线设备只能执行已知撤回，不能承诺即时传达。

| 故障或操作 | 维护者与客户端共同核对的结果 |
| --- | --- |
| 下载中断、错误长度、摘要不符、清单不同 | 先限长并校验原始字节，再解析和比对完整清单。放弃此次替换，保留已核验且仍安全的安装。不要改摘要迁就下载结果 |
| 索引不可用、修订倒退、同修订异内容、遗漏历史、同状态改审核记录 | 拒绝异常快照，暂停受影响频道的新装与更新。保留安全副本和已知撤回，其他频道及阅读可用。由可信历史重建，发布新决定必须前进修订 |
| 已安装版本撤回，用户还停在旧确认页 | 刷新成功即停用并使旧计划失效。重启和重放旧索引都不能恢复。默认分享回到内置方式，失效插件不再收到字段 |
| 用户选择回退 | 只列更早、仍批准、平台和 SDK 匹配且满足宿主版本下界含、上界不含的版本。重新验包并确认权限，移除多余授权。取消或没有安全目标就保持停用 |
| 部署中断或旧缓存持续命中 | 切换前保留最近完整站点。已发布撤回后禁止回滚索引到旧修订，即使回退页面程序也须保留最新审核历史。无法保证时暂停分发，修复后从新装和已安装两端复验 |

[参考会话](../market/session.py)与[浏览器校验](../site/contract.mjs)可验证演练逻辑。真实持久化由客户端负责。联调在主仓 `apps/tidetrace` 下核对 `lib/extensions/` 下的 `market.dart`、`plugin_host.dart`、`extension_controller.dart`，以及 `lib/reading/plugins.dart`。构建设置 `TIDETRACE_MARKET` 要与 `PluginMarket.officialProductionOrigin` 精确匹配，当前仍是占位配置。不能靠分享链接或改偏好启用正式频道。

## 可重复的验证

在本仓根目录使用 Python 3.11+ 标准库和 Node.js 22+。先做只读检查，预览仅用合成字段。CLI 校验失败返回 2，按错误字段定位。对照[工作流](../.github/workflows/market.yml)分开记录测试与正式频道结果。

```powershell
python -B tools/check_repo.py
python -B -m market verify
python -B -m market production verify
python -B -m market production history
python -B -m market check candidates/tidetrace.citation/plugin.json --host 1.0.0 --platform linux --sdk 1
python -B -m market preview candidates/tidetrace.citation/plugin.json --test-only --allow article.title --allow article.author --allow article.url
```

在可信的隔离检出中做回归。测试会写临时文件，夹具和静态输出使用尚不存在的目录。以下仅生成合成数据和审核用静态目录，公开安装包由 GitHub Actions 基于提交构建。

```powershell
python -B -m unittest discover -s tests -v
node --check site/market.mjs
node --test tests/contract.test.mjs
python -B -m market fixtures --test-only --out build/host-review
python -B -m market production build --out build/production-review
python -B -m market production verify --site build/production-review
```

按[夹具生成逻辑](../market/fixtures.py)读取 `build/host-review/cases.json`，先核对文件摘要，再按 `revisionSequence` 重放。历史风险制品和非法样例只交给隔离测试。当前客户端 `b665d12` 的 `apps/tidetrace/assets/market/index.json` 与本仓 r15 原始摘要一致，5 个可用制品也逐个匹配。换提交后重新按索引比较路径集合、长度和 SHA-256，不能只比较修订号。

| 用例与依赖 | 操作及通过条件 | 现有证据入口 |
| --- | --- | --- |
| V01、X04，先固定 v1 | 在干净环境按作者指南创建、调试、导入、比较并修正错误。分别试 SDK 不匹配与宿主上下界，报告能定位到字段。独立内容源走其自身 SDK | [契约测试](../tests/test_contract.py)、[作者和账本测试](../tests/test_registry.py) |
| X02，依赖可信样例 | 回放 `demo.byline` 从 r2 退修、r4 批准、r5 待审到 r6 扩权。拒绝署名时仍用 `1.0.0`。同意后缺署名不留空行。r8 启用风险版，r9 撤回，重新授权才可回到 `1.1.0` | [站点测试](../tests/test_site.py)、[浏览器契约测试](../tests/contract.test.mjs)、[生产审核测试](../tests/test_production.py) |
| X03、AI04，可与 X02 并行 | 离线修改主题与分享工具，取消生成，导出再导入。保留上次有效项目，无自动投稿。追加身份字段、读取凭据的权限或伪装源都须失败，拒绝后无新增授权 | 现有越权负例见 `test_reject_privilege_and_type_confusion`。品牌身份与诱导登录另作专项复核，不能把通用字段校验记作专项通过 |
| X02、V01，依赖固定客户端 | 测试、正式、本地同名并存，关闭测试或开发者模式，损坏单一安装，断网重启，刷新旧索引与撤回。核对授权、修订、默认分享与安全回退均隔离 | 客户端依赖已锁定并就绪后，在 `apps/tidetrace` 运行 `flutter analyze --no-pub lib/extensions lib/reading/plugins.dart test/extensions` 和 `flutter test --no-pub test/extensions`。分别核对 `market_test.dart`、`plugin_listing_test.dart`、`workshop_test.dart` |
| L01，依赖以上全部 | 固定真实获准版本，在五端候选上从发现到使用，再验拒绝扩权、撤回、离线和恢复。记录每端实际安装与结果，区分合成标识、构建通过和真机通过 | 留存市场及客户端提交、两频道修订、目标版本、原始摘要、复核证据、设备、失败步骤和复验结论 |

**放行条件**　正式域名与证书、受保护环境与真实复核、非空可安装索引、完整站点切换及五端撤回恢复缺一项，均暂缓联合发布。测试市场、内置主题或原文签预览不能填补空正式索引。若需增加权限、类型或改变信任根，先按[声明式市场决策](adr/0002-declarative-test-market.md)新增决策和正反例，协调 Schema、Python、网页与宿主，消费者先兼容再切换生成端。保留 v1 回归和撤回历史。
