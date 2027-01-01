# 原文签 · 生产候选

状态：**待维护者审批**。这不是演示市场条目，也尚未出现在生产索引中。功能是在用户主动分享时，将获准的标题、署名和原文地址整理为三行纯文本；缺少署名时宿主会省略该行，不访问网络、剪贴板、订阅或同步数据。

- `plugin.json` 是源码和确定性制品，审核与后续批准必须绑定它的原始 SHA-256。
- 权限为 `article.title`、`article.author`、`article.url`，支持 Plugin SDK 1 和宿主 `>=1.0.0 <2.0.0`。
- 许可为 [MIT](LICENSE.txt)。提交生产审批前，维护者仍需确认作者身份、许可、功能、权限与五端行为。

在仓库根目录运行：

```powershell
python -m market candidate candidates/tidetrace.citation/plugin.json --out build/citation-candidate
python -m market preview candidates/tidetrace.citation/plugin.json --test-only --allow article.title --allow article.author --allow article.url
```

`candidate` 仅生成待审材料，不会写入账本或授予“官方审核”标识。
