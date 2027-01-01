export const platforms = new Map([
  ['android', 'Android'], ['ios', 'iOS'], ['windows', 'Windows'], ['macos', 'macOS'], ['linux', 'Linux'],
]);

export const permissionLabels = new Map([
  ['theme.apply', '调整合成阅读区的颜色与排版'],
  ['article.title', '读取样例标题'],
  ['article.author', '读取样例署名'],
  ['article.url', '读取样例原文链接'],
]);

export const indexLimit = 4 * 1024 * 1024;
export const pluginLimit = 64 * 1024;
const licenses = ['MIT', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'GPL-3.0-only'];
const controls = /[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069\ud800-\udfff]/u;
const tokens = /\{(title|author|url)\}/g;
const idPattern = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*(?:\.[a-z][a-z0-9]*(?:-[a-z0-9]+)*)+$/;
const versionPattern = /^(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}$/;
const sample = Object.freeze({
  title: '潮汐间的灯塔', author: '林舟', url: 'https://example.org/reading/tides',
});

function ensure(condition, message = '数据格式不符合插件契约。') {
  if (!condition) throw new Error(message);
}

function objectFields(value, required, optional = []) {
  ensure(value && typeof value === 'object' && !Array.isArray(value));
  ensure(required.every(field => Object.hasOwn(value, field)));
  ensure(Object.keys(value).every(field => required.includes(field) || optional.includes(field)));
}

function label(value, maximum) {
  ensure(typeof value === 'string' && value.length && [...value].length <= maximum);
  ensure(!controls.test(value) && value.trim() === value);
}

function choices(values, allowed) {
  ensure(Array.isArray(values) && values.length && new Set(values).size === values.length);
  ensure(values.every(value => allowed.has(value)));
}

export function validVersion(value) {
  return typeof value === 'string' && versionPattern.test(value);
}

export function compareVersions(first, second) {
  const left = first.split('.').map(Number);
  const right = second.split('.').map(Number);
  return left[0] - right[0] || left[1] - right[1] || left[2] - right[2];
}

export function supports(manifest, platform, version, sdk = 1) {
  return manifest.sdkVersion === sdk && manifest.platforms.includes(platform) && validVersion(version)
    && compareVersions(version, manifest.minHostVersion) >= 0
    && compareVersions(version, manifest.maxHostVersion) < 0;
}

export function selectedVersion(entries, platform, version) {
  return entries.find(entry => entry.status === 'approved' && supports(entry.manifest, platform, version))
    ?? entries.find(entry => entry.status === 'approved') ?? entries[0];
}

function readJson(bytes, limit) {
  ensure(bytes.length > 0 && bytes.length <= limit, '数据长度超出限制。');
  const source = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
  const value = JSON.parse(source);
  const stack = [];
  for (const match of source.matchAll(/"(?:[^"\\]|\\.)*"|[{}]/gu)) {
    const token = match[0];
    if (token === '{') {
      stack.push(new Set());
    } else if (token === '}') {
      stack.pop();
    } else {
      let offset = match.index + token.length;
      while (/\s/.test(source[offset])) offset += 1;
      if (source[offset] !== ':') continue;
      const key = JSON.parse(token);
      ensure(!stack.at(-1).has(key), 'JSON 出现重复字段。');
      stack.at(-1).add(key);
    }
  }
  return value;
}

function validateManifest(manifest) {
  objectFields(manifest, [
    'id', 'version', 'name', 'author', 'description', 'changes', 'license', 'kind', 'sdkVersion',
    'minHostVersion', 'maxHostVersion', 'platforms', 'permissions',
  ]);
  label(manifest.id, 80);
  ensure(idPattern.test(manifest.id) && !/^(?:con|prn|aux|nul|com[0-9]|lpt[0-9])\./.test(manifest.id));
  label(manifest.name, 50);
  label(manifest.description, 200);
  label(manifest.changes, 300);
  label(manifest.author, 80);
  ensure(licenses.includes(manifest.license) && manifest.sdkVersion === 1);
  ensure([manifest.version, manifest.minHostVersion, manifest.maxHostVersion].every(validVersion));
  ensure(compareVersions(manifest.minHostVersion, manifest.maxHostVersion) < 0);
  choices(manifest.platforms, platforms);
  choices(manifest.permissions, permissionLabels);
  const permissions = manifest.permissions;
  if (manifest.kind === 'theme') {
    ensure(permissions.length === 1 && permissions[0] === 'theme.apply');
  } else {
    ensure(manifest.kind === 'share' && permissions.includes('article.title') && permissions.includes('article.url'));
    ensure(!permissions.includes('theme.apply'));
  }
}

export function readIndex(bytes) {
  const index = readJson(bytes, indexLimit);
  objectFields(index, ['schemaVersion', 'channel', 'revision', 'plugins']);
  ensure(index.channel === 'test' && index.schemaVersion === 1, '仅支持 v1 测试频道。');
  ensure(Number.isSafeInteger(index.revision) && index.revision > 0 && Array.isArray(index.plugins));
  const seen = new Set();
  const groups = new Map();
  for (const entry of index.plugins) {
    objectFields(entry, ['manifest', 'sha256', 'size', 'status', 'reason'], ['artifact']);
    const manifest = entry.manifest;
    validateManifest(manifest);
    ensure(typeof entry.sha256 === 'string' && /^[0-9a-f]{64}$/.test(entry.sha256));
    ensure(Number.isSafeInteger(entry.size) && entry.size > 0 && entry.size <= pluginLimit);
    label(entry.reason, 300);
    const path = 'artifacts/' + manifest.id + '/' + manifest.version + '.json';
    ensure(!seen.has(path), '索引含重复版本。');
    seen.add(path);
    if (entry.status === 'approved') {
      ensure(entry.artifact === path, '制品路径与版本不符。');
    } else {
      ensure(entry.status === 'withdrawn' && !Object.hasOwn(entry, 'artifact'));
    }
    if (!groups.has(manifest.id)) groups.set(manifest.id, []);
    const versions = groups.get(manifest.id);
    ensure(!versions.length || versions[0].manifest.kind === manifest.kind);
    versions.push(entry);
  }
  for (const entries of groups.values()) {
    entries.sort((first, second) => compareVersions(second.manifest.version, first.manifest.version));
  }
  return { revision: index.revision, groups };
}

function sameManifest(first, second) {
  return Object.keys(first).every(key => JSON.stringify(first[key]) === JSON.stringify(second[key]));
}

export function reconcile(previous, incoming) {
  ensure(incoming.revision >= previous.revision, '索引修订倒退。');
  const sameRevision = previous.revision === incoming.revision;
  if (sameRevision) ensure(previous.groups.size === incoming.groups.size, '同修订索引发生变化。');
  for (const [identifier, entries] of previous.groups) {
    const next = incoming.groups.get(identifier);
    ensure(next && (!sameRevision || next.length === entries.length), '索引遗漏历史版本或同修订有变更。');
    const byVersion = new Map(next.map(entry => [entry.manifest.version, entry]));
    for (const entry of entries) {
      const successor = byVersion.get(entry.manifest.version);
      ensure(successor, '索引遗漏历史版本。');
      ensure(entry.sha256 === successor.sha256 && entry.size === successor.size
        && sameManifest(entry.manifest, successor.manifest), '同一版本换包，已拒绝更新。');
      if (sameRevision || entry.status === 'withdrawn') {
        ensure(entry.status === successor.status && entry.reason === successor.reason, '撤回记录或同修订内容已改变。');
      }
    }
  }
}

function luminance(color) {
  const weights = [0.2126, 0.7152, 0.0722];
  return weights.reduce((sum, weight, position) => {
    const offset = 1 + position * 2;
    const channel = Number.parseInt(color.slice(offset, offset + 2), 16) / 255;
    const linear = channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
    return sum + weight * linear;
  }, 0);
}

function validateTheme(theme) {
  objectFields(theme, ['seed'], ['background', 'text', 'fontSize', 'lineHeight']);
  for (const key of ['seed', 'background', 'text']) {
    if (Object.hasOwn(theme, key)) ensure(typeof theme[key] === 'string' && /^#[a-fA-F0-9]{6}$/.test(theme[key]));
  }
  for (const [key, minimum, maximum] of [['fontSize', 12, 32], ['lineHeight', 1.2, 2.4]]) {
    if (Object.hasOwn(theme, key)) ensure(Number.isFinite(theme[key]) && theme[key] >= minimum && theme[key] <= maximum);
  }
  const foreground = luminance(theme.text ?? '#202124');
  const background = luminance(theme.background ?? '#FFFFFF');
  ensure((Math.max(foreground, background) + 0.05) / (Math.min(foreground, background) + 0.05) >= 4.5,
    '正文对比度不足。');
}

function validateShare(share, permissions) {
  objectFields(share, ['template']);
  const template = share.template;
  ensure(typeof template === 'string' && template.length && [...template].length <= 500);
  const literals = template.replace(tokens, '');
  ensure(!controls.test(literals.replaceAll('\n', '')) && !/\$\{/.test(template));
  ensure(!/[{}<>]|:\/\/|(?:javascript|data|file|mailto):/i.test(literals));
  const expected = new Set(Array.from(template.matchAll(tokens), match => 'article.' + match[1]));
  ensure(expected.size === permissions.length && permissions.every(field => expected.has(field)), '权限与字段不符。');
}

export async function verifyArtifact(entry, bytes) {
  ensure(entry.status === 'approved', '已撤回的版本无法试用。');
  ensure(entry.size === bytes.length && bytes.length <= pluginLimit, '制品大小不符。');
  ensure(globalThis.crypto?.subtle, '需要 localhost 或 HTTPS 环境校验摘要。');
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  const actual = Array.from(hash, octet => octet.toString(16).padStart(2, '0')).join('');
  ensure(actual === entry.sha256, '制品 SHA-256 与索引不符。');
  const plugin = readJson(bytes, pluginLimit);
  const manifest = entry.manifest;
  objectFields(plugin, ['schemaVersion', 'manifest', manifest.kind]);
  ensure(plugin.schemaVersion === 1);
  validateManifest(plugin.manifest);
  ensure(sameManifest(manifest, plugin.manifest), '源码清单与审核版本不符。');
  if (manifest.kind === 'theme') validateTheme(plugin.theme);
  else validateShare(plugin.share, manifest.permissions);
  return plugin;
}

export function shareExample(template, withoutAuthor) {
  const lines = template.split('\n').filter(line => {
    const fields = new Set(Array.from(line.matchAll(tokens), match => match[1]));
    return !(withoutAuthor && fields.size === 1 && fields.has('author'));
  });
  return lines.join('\n').replace(tokens, (match, field) => {
    if (field === 'author' && withoutAuthor) return '';
    return sample[field];
  });
}

export function locationId(search) {
  const query = new URLSearchParams(search);
  if (!query.size) return null;
  const identifier = query.get('id');
  ensure(query.size === 1 && identifier && identifier.length <= 80 && idPattern.test(identifier),
    '分享链接只接受一个插件 ID。');
  return identifier;
}
