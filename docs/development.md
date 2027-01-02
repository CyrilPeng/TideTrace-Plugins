# 从本地项目到模拟市场

在 TideTrace-Plugins 根目录用 PowerShell 运行。CLI 只需 Python 3.11+ 标准库，命令 `python -m market --help` 可列出入口。浏览器契约测试另需 Node.js 22+。测试市场示例均为合成数据；生产工具只处理固定候选和真实审核证据，不会因结构预检而自动批准。所有写入命令使用新路径，重跑时更换输出名。`build/` 已忽略。

## 打开市场

```powershell
python -m market verify
python -m market serve --port 8765
```

浏览器打开 `http://127.0.0.1:8765/`。服务绑定环回地址，在启动时校验并装入站点快照，按 `Ctrl+C` 停止。替换静态目录后重启服务，已打开页面可点“复核索引”。也可由本地 HTTP 服务提供整个 `site/`，需保留相对路径并正确返回 `.mjs` 类型。摘要校验需要 localhost、环回地址或安全上下文。

- [测试索引](../site/index.json)收录四个独立项目。沙丘暮色、深港夜读是两套外置阅读主题，出处笺、一行速递是两个分享工具。查看[示例 MIT 许可及范围](../site/license.txt)。本仓工具和其他投稿的许可由各自权利人另行确定。
- 按名称、作者、ID、类别、平台和宿主版本浏览。详情可选具体版本，查看源码、兼容性、摘要、变更、权限及撤回原因。分享只复制 `?id=…`。同源请求不携带凭据，拒绝重定向。详情里的源码在摘要与清单都通过后才显示。
- 选择“出处笺”1.0.0，逐项勾选权限并确认本页测试。切到 1.1.0，先拒绝新增署名权限，核对 1.0.0 仍可用。再同意并切换缺少作者的样例。选择已撤回的 1.2.0 只能查看原因和摘要。切到 1.0.0 可验证回退移除署名权限。刷新页面会清除演练授权与内存状态。
- 另用 `2.0.0`、`0.9.9` 或不完整版本查看不可用原因。切换平台或宿主导致不兼容时停用试用版本。复核更高修订时清理新撤回版本，异常重试保留安全副本。真实宿主还须跨重启保存受信修订、撤回和最小授权。

## 作者演练

先选自有 ID、署名和适用的开放许可。命令中的姓名与标识仅供测试。`create` 生成独立的 `plugin.json`，单个文件、只含此文件的项目目录或本 CLI 的 ZIP 都可作为输入。禁止在项目里放密钥或私人文章。

```powershell
python -m market create share build/note --id workshop.note --name 摘记 --author 示例作者 --license MIT
python -m market check build/note --host 1.0.0 --platform linux --sdk 1
python -m market preview build/note --test-only --allow article.title --allow article.url
python -m market pack build/note --out build/note.zip
python -m market unpack build/note.zip --out build/copy.json
python -m market diff build/copy.json build/note
```

`pack` 导出声明式本地项目副本。ZIP 固定为无压缩、唯一普通文件 `plugin.json`、固定元信息，严格限制大小，拒绝多余条目、路径穿越、链接、压缩、加密、尾随数据和重复键。`unpack` 从内存取回已验证字节，输出路径由用户指定。市场按内部 JSON 的字节计算 SHA-256。请保留原文件换行和编码，Git 对索引、投稿与源码关闭文本换行转换。

修改 `build/note/plugin.json`。将 `version` 升到 `1.1.0`，`changes` 写明追加署名，`permissions` 增加 `article.author`，`template` 改为 `"{title}\n作者：{author}\n{url}"`。用下列命令检查差异、两个合成样例和本地重新导入的行为。

```powershell
python -m market diff build/copy.json build/note
python -m market preview build/note --test-only --allow article.title --allow article.author --allow article.url
python -m market create theme build/paper --id workshop.paper --name 暖纸 --author 示例作者 --license MIT
python -m market preview build/paper --test-only --allow theme.apply
```

主题可修改 `theme` 下的色值、字号和行距。分享只返回纯文本，不访问剪贴板或调用发送服务。每项授权仅对当次命令生效。项目来自工坊或其他生成工具时也须经过相同的结构与授权检查。详细边界见[插件格式](format.md)。

## 准备投稿

```powershell
python -m market submit build/note --confirm-source --out build/inbox
python -m market verify --inbox build/inbox
```

`submit` 输出 `prepared-only` 和 `<sha256>.json`，由作者自行保管。对外投稿尚未开放。演练 PR 约定将这份 JSON 放在 `inbox/`，在说明中给出功能、明确署名、开放许可正文与权利依据、源码出处及固定版本、资源来源、变更、平台、SDK、权限差异、数据去向、依赖和可复现实测。依赖为空的声明也写明。集成人按协作约定维护变更记录。请勿附带任何真实个人资料或后台配置。

审核人应当独立检查项目身份与 ID 归属、原始内容、许可兼容性、资源来源、功能是否越界、权限最小化、兼容范围和两类样例。分类建议与工具预检只作参考。退修后可用修订内容重投同一未获准版本，已批准或撤回的版本永久绑定原摘要。只消费平台与 SDK 相符的可用记录，新版未通过时仍使用可用旧版。

[市场工作流](../.github/workflows/market.yml)对新增投稿 PR 限制改动范围，用目标分支的校验器读取候选 JSON。审核历史有基线时，工程 PR 同步核对历史前缀和制品。工作流只读、无部署步骤，工程检查运行离线单测、宿主演练和静态构建。审核和正式发布分别由维护者决定。

## 审核人离线演练

先执行作者演练。下列命令对独立目录模拟投稿、退修、重审、批准、下架，不接触随仓账本。`--actor` 是合成身份标签。决策必须提供明确摘要和理由。每一步输出修订号，重复最后一步不会出现重复事件。

```powershell
python -m market init-lab build/lab
$draft = python -m market review build/lab submit build/copy.json --actor writer --reason 初稿 | ConvertFrom-Json
python -m market review build/lab return $draft.sha256 --actor reviewer --reason 增加署名样例
$revision = python -m market review build/lab submit build/note --actor writer --reason 已补充署名 | ConvertFrom-Json
python -m market review build/lab approve $revision.sha256 --actor reviewer --reason 仅演练核验通过
python -m market list --registry build/lab --platform android --host 1.0.0
python -m market build --registry build/lab --out build/approved
python -m market verify --registry build/lab --site build/approved
python -m market review build/lab withdraw $revision.sha256 --actor reviewer --reason 模拟风险下架
python -m market build --registry build/lab --out build/withdrawn
python -m market verify --registry build/lab --site build/withdrawn
python -m market history --registry build/lab
```

用 `python -m market serve --site build/approved` 试用，停服后改用 `build/withdrawn` 在相同端口启动。原页复核索引会停用这个版本。当只有撤回版本时，无回退候选。服务只提供白名单页面、当前索引和获准 JSON。

审核写入使用独占文件锁，先存摘要绑定的源码，再原子替换记录。提交中断后用相同摘要重试。发现 `.review.lock` 时先检查是否仍有其他写入者。异常退出遗留的锁由目录所有者确认后单独处理。索引或静态站输出失败时使用新目录重建，避免覆盖最后一次成功结果。

## 宿主交接与复验

```powershell
python tools/check_repo.py
python -m unittest discover -s tests -v
node --check site/market.mjs
node --test tests/contract.test.mjs
python -m market verify
python -m market fixtures --test-only --out build/host
python -m market build --out build/market
python -m market verify --site build/market
```

`build/host/cases.json` 提供 SHA-256 清单、模拟文章、五端标识的预期输出、授权差异结果与异常用例。按 `revisionSequence` 依次读取 `snapshots/rN.json`，制品路径相对演练目录根解析。r2 退修、r4 首次批准、r5 新版待审、r6 扩权、r8 模拟安装风险版、r9 撤回并回退。回放过程中需显式确认合成授权。该目录含历史问题版本和非法测试输入，仅作隔离测试。对外页面使用独立的 `site/` 或 `build/market/`。

可选浏览器回归使用本机 Playwright Python 1.66.1 和 Chromium 系浏览器，读取 DOM、键盘焦点、布局尺寸及合成结果。预装浏览器时可省略 `--browser`。该检查独立于无依赖单测。

```powershell
python -m tests.browser_smoke --browser 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
```

V01 联调时记录所选提交、索引与用例摘要、宿主版本、SDK、设备及实际结果。X02–X04、AI04 验证后，L01 仍需候选客户端、经维护者核实并获批的插件、真实五端安装及权限撤回记录。演练结果仅覆盖本仓逻辑。

## 故障定位

CLI 成功输出 JSON，失败返回退出码 2 并指出字段。`SHAPE`、`KIND`、`CHOICE` 或 `TEMPLATE` 先删去未知能力并核对占位符。`CONTRAST` 调整正文与背景。`INCOMPATIBLE` 核对平台、SDK 与半开版本区间。`CONSENT` 要求逐项明确同意。`DIGEST`、`SWAP`、`STALE`、`HISTORY` 或 `WITHDRAWN` 须停止替换并复核原始记录。`ARCHIVE` 请从已验证的单一 JSON 重新生成本地副本。

## 生产候选与真实审批

随仓的[原文签](../candidates/tidetrace.citation/README.md)是可供维护者复核的非演示分享工具候选，不是正式插件。下列命令重建字节完全相同的 `artifact.json`、摘要文件和 `pending-review` 报告，不写入生产账本。

```powershell
python -m market candidate candidates/tidetrace.citation/plugin.json --out build/citation-candidate
python -m market production verify
python -m market production build --out build/production-empty
python -m market production verify --site build/production-empty
```

[候选构建工作流](../.github/workflows/production-candidate.yml)由维护者手动选择仓库内候选路径并上传待审材料。[手动确认工作流](../.github/workflows/production-approval.yml)还要求 GitHub `production` 环境、完整小写摘要以及精确输入 `APPROVE <sha256>`。它输出 `manual-confirmation-recorded` 意图和实际运行地址，**不会批准插件、修改账本或部署索引**。使用工作流前，仓库维护者应为该环境配置所需复核人；环境未配置时，精确摘要输入仍只是一项操作确认，不代表独立复核。

维护者完成作者身份、许可、源码、功能、最小权限、平台兼容和候选字节复核后，才可使用真实标签与证据显式追加事件。下列占位命令说明接口，不能直接当作审批记录执行：

```powershell
$evidence = 'https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/<run-id>'
python -m market production submit candidates/tidetrace.citation/plugin.json --actor candidate-import --reason '导入固定提交的候选，不代表批准。' --evidence $evidence
python -m market production approve '<sha256>' --actor 'github:<login>' --reason '<实际复核结论>' --evidence $evidence
python -m market production build --out build/production-approved
python -m market production verify --site build/production-approved
```

提交人使用 `candidate-import` 自动化标签，批准人使用实际操作者，二者不可相同。审批证据应能公开核验具体候选、提交和维护者结论。批准后，在独立 PR 中同步 `production/registry/` 与干净的 `production/site/` 生成结果；部署正式 origin 前再验证索引、账本、制品和源码。撤回只能针对匹配的已批准摘要：

```powershell
python -m market production withdraw '<sha256>' --actor 'github:<login>' --reason '<实际风险与处置>' --evidence $evidence
```

生产信任根为固定官方 HTTPS origin、维护者审批和公开追加账本。**当前没有签名验证**，SHA-256 不能被描述为制品签名。候选、测试 `demo.*` 和确认意图都不能标为“官方已审核”；当前随仓生产索引为空。
