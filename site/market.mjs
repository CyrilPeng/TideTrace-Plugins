import {
  compareVersions, indexLimit, locationId, permissionLabels, platforms, readIndex, reconcile,
  selectedVersion, shareExample, supports, validVersion, verifyArtifact,
} from './contract.mjs';

const element = id => document.getElementById(id);
const dialog = element('detail');
const platform = element('platform');
const host = element('host');
const search = element('search');
const onlyCompatible = element('compatible');
const version = element('version');
const categoryButtons = document.querySelectorAll('[data-kind]');
const kinds = { theme: '阅读主题', share: '分享工具' };
const covers = new Map([
  ['demo.dune', ['dune', 'Aa']], ['demo.harbor', ['harbor', '夜']], ['demo.brief', ['brief', '↗']],
]);
const active = new Map();
let groups = new Map();
let snapshot = null;
let checking = false;
let category = 'all';
let chosen = null;
let verified = null;
let request = null;
let previousFocus = null;
let ready = false;

function node(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

function message(id, text, warning = false) {
  const target = element(id);
  target.textContent = text;
  target.classList.toggle('warning', warning);
}

async function loadBytes(path, limit, signal) {
  const timeout = AbortSignal.timeout(10000);
  const response = await fetch(path, {
    mode: 'same-origin', redirect: 'error', credentials: 'omit', cache: 'no-store',
    signal: signal ? AbortSignal.any([timeout, signal]) : timeout,
  });
  if (!response.ok || !response.body) throw new Error('文件暂时不可用，请核对静态目录。');
  const reader = response.body.getReader();
  const bytes = new Uint8Array(limit);
  let offset = 0;
  while (true) {
    const chunk = await reader.read();
    if (chunk.done) break;
    if (offset + chunk.value.length > limit) {
      await reader.cancel();
      throw new Error('文件超过大小限制。');
    }
    bytes.set(chunk.value, offset);
    offset += chunk.value.length;
  }
  return bytes.subarray(0, offset);
}

function canUse(entry) {
  return entry.status === 'approved' && supports(entry.manifest, platform.value, host.value);
}

function card(entry) {
  const manifest = entry.manifest;
  const link = node('a', undefined, 'card');
  link.href = '?id=' + manifest.id;
  link.dataset.id = manifest.id;
  const [variant, symbol] = covers.get(manifest.id) ?? ['', manifest.kind === 'theme' ? 'Aa' : '“'];
  const cover = node('div', undefined, 'cover ' + manifest.kind + ' ' + variant);
  cover.setAttribute('aria-hidden', 'true');
  cover.append(node('span', symbol, 'glyph'));
  const content = node('div', undefined, 'card-content');
  const top = node('div', undefined, 'card-top');
  top.append(node('span', kinds[manifest.kind]), node('span', 'v' + manifest.version));
  const foot = node('div', undefined, 'card-foot');
  const status = node('span', manifest.license + ' · ' + manifest.permissions.length + ' 项权限');
  if (!canUse(entry)) {
    status.textContent = entry.status === 'withdrawn' ? '已撤回' : '当前宿主不兼容';
    status.className = 'warning';
  } else if (active.has(manifest.id)) {
    status.textContent = '试用中 · v' + active.get(manifest.id).manifest.version;
    status.className = 'active';
  }
  const arrow = node('span', '→');
  arrow.setAttribute('aria-hidden', 'true');
  foot.append(status, arrow);
  content.append(top, node('h3', manifest.name), node('p', manifest.description), foot);
  link.append(cover, content);
  link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    history.pushState({ fromMarket: true }, '', link.href);
    showDetail(manifest.id);
  });
  return link;
}

function notice(text, label, callback) {
  element('notice').hidden = false;
  message('notice-text', text);
  element('reset').textContent = label;
  element('reset').onclick = callback;
}

function clearFilters() {
  search.value = '';
  onlyCompatible.checked = false;
  category = 'all';
  if (!validVersion(host.value)) host.value = '1.0.0';
  history.replaceState(null, '', location.pathname);
  render();
  search.focus();
}

function render() {
  if (!ready) return;
  const valid = validVersion(host.value);
  element('host-error').hidden = valid;
  message('host-error', valid ? '' : '请输入三段数字版本，例如 1.0.0。');
  host.setAttribute('aria-invalid', String(!valid));
  for (const button of categoryButtons) {
    button.setAttribute('aria-pressed', String(category === button.dataset.kind));
  }
  const query = search.value.trim().toLowerCase();
  const matches = [];
  for (const entries of groups.values()) {
    const entry = selectedVersion(entries, platform.value, host.value);
    const manifest = entry.manifest;
    if (category !== 'all' && category !== manifest.kind) continue;
    if (onlyCompatible.checked && !canUse(entry)) continue;
    const text = [manifest.id, manifest.name, manifest.author, manifest.description].join(' ').toLowerCase();
    if (text.includes(query)) matches.push(card(entry));
  }
  element('cards').replaceChildren(...matches);
  message('summary', '共 ' + matches.length + ' 个插件');
  element('notice').hidden = true;
  if (!groups.size) notice('本次索引还没有可展示的版本。', '重新加载', initialize);
  else if (!matches.length) notice('没有匹配的插件。试试其他关键词或宿主版本。', '清空筛选', clearFilters);
}

function renderRunning() {
  const plugin = active.get(chosen.manifest.id);
  element('running').hidden = !plugin;
  const sample = element('sample');
  sample.replaceChildren();
  sample.removeAttribute('style');
  if (!plugin) return;
  message('running-title', '试用中 · v' + plugin.manifest.version);
  element('author-option').hidden = !plugin.manifest.permissions.includes('article.author');
  if (plugin.theme) {
    const theme = plugin.theme;
    sample.style.backgroundColor = theme.background ?? '#FFFFFF';
    sample.style.color = theme.text ?? '#202124';
    sample.style.fontSize = (theme.fontSize ?? 16) / 16 + 'rem';
    sample.style.lineHeight = String(theme.lineHeight ?? 1.65);
    sample.style.borderInlineStart = '5px solid ' + theme.seed;
    sample.append(node('strong', '潮汐间的灯塔'), node('p', '风从海面吹来。退潮之后，沿岸的石阶一级级显露，灯塔的光落在浅滩上。'));
  } else {
    sample.textContent = shareExample(plugin.share.template, element('no-author').checked);
  }
}

function updateGrantButton() {
  const unchecked = element('permissions').querySelector('input:not(:checked)');
  element('apply').disabled = checking || !verified || !canUse(chosen) || !element('agreement').checked || Boolean(unchecked);
}

function renderPermissions() {
  const manifest = chosen.manifest;
  const running = active.get(manifest.id)?.manifest;
  const granted = running?.permissions ?? [];
  const sameVersion = running?.version === manifest.version;
  const available = canUse(chosen);
  const permissions = element('permissions');
  permissions.replaceChildren();
  for (const permission of manifest.permissions) {
    const description = permissionLabels.get(permission);
    const existing = granted.includes(permission);
    const item = node(existing || !available ? 'div' : 'label');
    if (!existing && available) {
      item.className = 'check';
      const input = node('input');
      input.type = 'checkbox';
      input.value = permission;
      item.append(input);
    }
    const prefix = existing ? '已同意 · ' : running ? '新增 · ' : '';
    const text = node('span', prefix + description);
    text.append(node('code', permission));
    item.append(text);
    permissions.append(item);
  }
  for (const permission of granted.filter(field => !manifest.permissions.includes(field))) {
    permissions.append(node('p', '切换后移除 · ' + permissionLabels.get(permission), 'muted'));
  }
  element('agreement').checked = false;
  element('request').hidden = !available || sameVersion;
  let description = '仅在你确认后，使用本页提供的合成样例。';
  let action = '授权并试用';
  if (chosen.status === 'withdrawn') {
    description = '该版本已撤回，无法试用。可从版本列表查看较早的兼容版本。';
  } else if (!available) {
    description = '当前平台或宿主版本不兼容，请核对兼容范围。';
  } else if (sameVersion) {
    description = '已在当前页面授权。';
  } else if (running) {
    action = compareVersions(manifest.version, running.version) > 0 ? '确认更新' : '确认回退';
    description = '当前试用 v' + running.version + '，取消后继续使用原版本。';
  }
  message('availability', description, !available);
  message('apply', action);
  updateGrantButton();
}

async function showVersion() {
  request?.abort();
  request = new AbortController();
  const signal = request.signal;
  verified = null;
  chosen = groups.get(chosen.manifest.id).find(entry => entry.manifest.version === version.value);
  const entry = chosen;
  const manifest = entry.manifest;
  message('plugin-name', manifest.name);
  message('description', manifest.description);
  message('identity', kinds[manifest.kind] + ' · ' + manifest.id);
  message('hash', 'SHA-256 · ' + entry.size + ' 字节\n' + entry.sha256);
  message('code', '');
  message('decision', '');
  message('copy-status', '');
  element('code').hidden = true;
  const state = entry.status === 'approved' ? '模拟通过' : '已撤回';
  const metadata = element('metadata');
  metadata.replaceChildren();
  for (const [key, text] of [
    ['作者', manifest.author], ['开源许可', manifest.license + ' · 无外部依赖'],
    ['适用平台', manifest.platforms.map(name => platforms.get(name)).join('、')],
    ['兼容范围', 'SDK ' + manifest.sdkVersion + ' · ' + manifest.minHostVersion + ' ≤ 宿主 < ' + manifest.maxHostVersion],
    ['版本变更', manifest.changes], ['审核记录', state + ' · ' + entry.reason],
  ]) {
    metadata.append(node('dt', key), node('dd', text));
  }
  renderPermissions();
  renderRunning();
  if (entry.status === 'withdrawn') {
    message('integrity', '已撤回，保留摘要供核查。', true);
    return;
  }
  message('integrity', '正在校验本地文件…');
  try {
    const bytes = await loadBytes(entry.artifact, entry.size, signal);
    const plugin = await verifyArtifact(entry, bytes);
    if (signal.aborted) return;
    verified = plugin;
    message('integrity', '已核对字节数、SHA-256 和完整清单。');
    message('code', new TextDecoder().decode(bytes));
    element('code').hidden = false;
    updateGrantButton();
  } catch (error) {
    if (signal.aborted) return;
    element('request').hidden = true;
    element('source').open = true;
    message('integrity', '校验失败。' + error.message, true);
    message('availability', '请重新核对制品，当前版本无法试用。', true);
  }
}

function showDetail(identifier, target) {
  const entries = groups.get(identifier);
  if (!entries) {
    notice('索引中找不到这个插件。', '返回市场', clearFilters);
    return;
  }
  previousFocus = document.activeElement;
  chosen = entries.find(entry => entry.manifest.version === target)
    ?? selectedVersion(entries, platform.value, host.value);
  version.replaceChildren();
  for (const entry of entries) {
    const value = entry.manifest.version;
    const suffix = entry.status === 'withdrawn' ? ' · 已撤回' : !canUse(entry) ? ' · 不兼容' : '';
    version.add(new Option('v' + value + suffix, value));
  }
  version.value = chosen.manifest.version;
  element('source').open = false;
  element('no-author').checked = false;
  dialog.showModal();
  dialog.scrollTop = 0;
  showVersion();
}

function closeDetail() {
  if (history.state?.fromMarket) history.back();
  else {
    history.replaceState(null, '', location.pathname);
    dialog.close();
  }
}

function navigate() {
  if (!ready) return;
  if (dialog.open) dialog.close();
  try {
    const identifier = locationId(location.search);
    if (identifier) showDetail(identifier);
  } catch (error) {
    notice(error.message, '返回市场', clearFilters);
  }
}

async function refreshIndex(signal) {
  const next = readIndex(await loadBytes('index.json', indexLimit, signal));
  if (signal?.aborted) return;
  if (snapshot) reconcile(snapshot, next);
  snapshot = next;
  groups = next.groups;
  const disabled = [];
  for (const [identifier, plugin] of active) {
    const entry = groups.get(identifier).find(item => item.manifest.version === plugin.manifest.version);
    if (!canUse(entry)) {
      active.delete(identifier);
      disabled.push(plugin.manifest.name + ' · ' + entry.reason);
    }
  }
  message('refresh-status', disabled.length ? '已停用 ' + disabled.join('，') : '');
  message('revision', '测试索引 r' + next.revision + ' · Plugin SDK 1');
}

async function initialize() {
  if (checking) return;
  checking = true;
  element('refresh').disabled = true;
  element('notice').hidden = true;
  message('summary', '正在校验市场索引…');
  try {
    await refreshIndex();
    ready = true;
    render();
    navigate();
  } catch (error) {
    if (ready) message('refresh-status', '复核失败，保留已验证的试用版本。' + error.message, true);
    else {
      message('summary', '索引不可用', true);
      notice('请使用本地静态服务打开页面，并检查索引。' + error.message, '重新加载', initialize);
    }
  } finally {
    checking = false;
    element('refresh').disabled = false;
    if (dialog.open) updateGrantButton();
  }
}

for (const button of categoryButtons) {
  button.addEventListener('click', () => {
    category = button.dataset.kind;
    render();
  });
}
search.addEventListener('input', render);
onlyCompatible.addEventListener('change', render);
function changeHost() {
  if (validVersion(host.value)) {
    for (const [identifier, plugin] of active) {
      if (!supports(plugin.manifest, platform.value, host.value)) active.delete(identifier);
    }
  }
  render();
}
host.addEventListener('input', changeHost);
platform.addEventListener('change', changeHost);
version.addEventListener('change', showVersion);
element('refresh').addEventListener('click', initialize);
element('no-author').addEventListener('change', renderRunning);
element('agreement').addEventListener('change', updateGrantButton);
element('permissions').addEventListener('change', updateGrantButton);
element('apply').addEventListener('click', async () => {
  updateGrantButton();
  if (element('apply').disabled) return;
  const signal = request.signal;
  const revision = snapshot.revision;
  checking = true;
  updateGrantButton();
  message('decision', '正在复核索引与撤回状态…');
  try {
    await refreshIndex(signal);
    if (signal.aborted || !dialog.open) return;
    if (snapshot.revision !== revision) {
      const identifier = chosen.manifest.id;
      const target = chosen.manifest.version;
      const opener = previousFocus;
      dialog.close();
      showDetail(identifier, target);
      previousFocus = opener;
      message('decision', '索引已更新，请确认新的审核记录和权限。');
      return;
    }
    checking = false;
    updateGrantButton();
    if (element('apply').disabled) return;
    active.set(chosen.manifest.id, verified);
    renderPermissions();
    renderRunning();
    message('decision', '已在本页启用 v' + chosen.manifest.version + '。');
    element('remove').focus();
  } catch (error) {
    if (!signal.aborted) message('decision', '复核失败，暂停启用。' + error.message, true);
  } finally {
    checking = false;
    if (dialog.open) updateGrantButton();
  }
});
element('decline').addEventListener('click', () => {
  renderPermissions();
  const running = active.get(chosen.manifest.id);
  message('decision', running ? '已拒绝，仍试用 v' + running.manifest.version + '。' : '已拒绝授权，插件未启用。');
});
element('remove').addEventListener('click', () => {
  active.delete(chosen.manifest.id);
  renderRunning();
  renderPermissions();
  message('decision', '已停用并清除本页授权。');
  version.focus();
});
element('copy-link').addEventListener('click', async () => {
  const url = new URL(location.pathname, location.origin);
  url.searchParams.set('id', chosen.manifest.id);
  try {
    await navigator.clipboard.writeText(url.href);
    message('copy-status', '已复制仅含插件 ID 的链接。');
  } catch {
    message('copy-status', '请手动复制 ' + url.href);
  }
});
element('close').addEventListener('click', closeDetail);
dialog.addEventListener('cancel', event => {
  event.preventDefault();
  closeDetail();
});
dialog.addEventListener('close', () => {
  if (dialog.open) return;
  request?.abort();
  verified = null;
  const identifier = previousFocus?.dataset.id;
  render();
  const opener = Array.from(element('cards').children).find(link => link.dataset.id === identifier);
  (opener ?? search).focus({ preventScroll: true });
});
window.addEventListener('popstate', navigate);
initialize();
