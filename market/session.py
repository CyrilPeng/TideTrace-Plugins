from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from .contract import (
    PLATFORMS,
    TOKEN,
    MarketError,
    compatible,
    label,
    read_index,
    read_plugin,
    require,
    verify_artifact,
    version,
)

SAMPLE = {
    'title': '潮汐间的灯塔',
    'author': '林舟',
    'url': 'https://example.org/reading/tides',
}


def permission_delta(before: list[str], after: list[str]) -> dict:
    return {
        'added': sorted(set(after) - set(before)),
        'removed': sorted(set(before) - set(after)),
    }


def preview(raw: bytes, grants: list[str], article: dict) -> dict:
    plugin = read_plugin(raw)
    permissions = plugin['manifest']['permissions']
    require(set(grants) == set(permissions), 'CONSENT', 'permissions', '需要明确同意本版本的准确权限')
    if 'theme' in plugin:
        return {'theme': plugin['theme']}
    title = article.get('title')
    url = article.get('url')
    label(title, 'article.title', 500)
    label(url, 'article.url', 2048)
    try:
        parts = urlsplit(url)
        valid_url = (parts.scheme in ('http', 'https') and parts.hostname and parts.username is None
                     and parts.port != 0 and not any(symbol.isspace() or symbol == '\\' for symbol in url))
    except ValueError:
        valid_url = False
    require(bool(valid_url), 'URL', 'article.url', '需要无凭据的 HTTP(S) 原文地址')
    values = {'title': title, 'url': url, 'author': ''}
    if 'article.author' in permissions:
        author = article.get('author')
        if author is not None and author != '':
            label(author, 'article.author', 200)
            values['author'] = author
    lines = []
    for line in plugin['share']['template'].split('\n'):
        if not values['author'] and set(TOKEN.findall(line)) == {'author'}:
            continue
        lines.append(TOKEN.sub(lambda match: values[match.group(1)], line))
    return {'text': '\n'.join(lines)}


def reconcile(previous: dict, current: dict) -> None:
    require(current['channel'] == previous['channel'], 'CHANNEL', 'channel', '市场频道不匹配')
    require(current['revision'] >= previous['revision'], 'STALE', 'revision', '索引修订倒退')
    same_revision = current['revision'] == previous['revision']
    records = {(entry['manifest']['id'], entry['manifest']['version']): entry for entry in current['plugins']}
    if same_revision:
        require(len(records) == len(previous['plugins']), 'STALE', 'revision', '同修订索引发生变化')
    for entry in previous['plugins']:
        key = entry['manifest']['id'], entry['manifest']['version']
        require(key in records, 'MISSING', 'plugins', '索引遗漏历史版本')
        successor = records[key]
        if same_revision:
            require(successor == entry, 'STALE', 'revision', '同修订索引发生变化')
        require(all(entry[field] == successor[field] for field in ('manifest', 'size', 'sha256')),
                'SWAP', 'plugins', '同一版本的清单或制品已改变')
        if entry['status'] == 'withdrawn':
            require(successor == entry, 'WITHDRAWN', 'plugins', '撤回记录不得修改或恢复')
        if entry['status'] == successor['status']:
            require(entry.get('review') == successor.get('review') and entry['reason'] == successor['reason'],
                    'REVIEW', 'plugins', '同状态版本的审核记录与原因不可改写')
        elif current['channel'] == 'production':
            withdrawal = successor['review']['revision']
            require(withdrawal > entry['review']['revision'] and withdrawal >= previous['revision'],
                    'REVIEW', 'plugins', '撤回事件须晚于原批准事件和上一索引的全部历史')


@dataclass(frozen=True)
class Host:
    platform: str = 'windows'
    version: str = '1.0.0'
    sdk: int = 1

    def __post_init__(self) -> None:
        require(self.platform in PLATFORMS, 'PLATFORM', 'platform', '未知平台')
        version(self.version, 'host')
        require(type(self.sdk) is int and self.sdk > 0, 'SDK', 'sdk', '需要正整数 SDK 版本')

    def supports(self, manifest: dict) -> bool:
        return compatible(manifest, self.platform, self.version, self.sdk)


class TestMarket:
    def __init__(self, host: Host):
        self.host = host
        self._index: dict | None = None
        self._active: dict[str, bytes] = {}
        self._installed: dict[str, str] = {}
        self._available = False

    def refresh(self, raw: bytes) -> None:
        self._available = False
        current = read_index(raw)
        if self._index:
            reconcile(self._index, current)
        self._index = current
        for entry in current['plugins']:
            manifest = entry['manifest']
            identifier = manifest['id']
            if self._installed.get(identifier) != manifest['version']:
                continue
            if entry['status'] == 'withdrawn' or not self.host.supports(manifest):
                self._active.pop(identifier, None)
        self._available = True

    def active_version(self, identifier: str) -> str | None:
        return self._installed.get(identifier) if identifier in self._active else None

    def grants(self, identifier: str) -> list[str]:
        if identifier not in self._active:
            return []
        return read_plugin(self._active[identifier])['manifest']['permissions']

    def remove(self, identifier: str) -> None:
        self._active.pop(identifier, None)
        self._installed.pop(identifier, None)

    def candidates(self, identifier: str, *, rollback: bool = False) -> list[str]:
        require(self._available, 'OFFLINE', 'index', '索引不可用，暂停安装和更新')
        current = self._installed.get(identifier)
        result = []
        for entry in self._index['plugins']:
            manifest = entry['manifest']
            if identifier != manifest['id'] or entry['status'] != 'approved' or not self.host.supports(manifest):
                continue
            candidate = manifest['version']
            if rollback:
                if current and version(candidate) < version(current):
                    result.append(candidate)
            elif not current or version(candidate) > version(current):
                result.append(candidate)
        return sorted(result, key=version, reverse=True)

    def install(self, identifier: str, target: str, raw: bytes, *, allow: list[str], rollback: bool = False) -> None:
        require(target in self.candidates(identifier, rollback=rollback),
                'UNAVAILABLE', 'version', '版本未获准、不兼容或更新方向有误')
        entry = next(item for item in self._index['plugins']
                     if item['manifest']['id'] == identifier and item['manifest']['version'] == target)
        plugin = verify_artifact(entry, raw)
        delta = permission_delta(self.grants(identifier), plugin['manifest']['permissions'])
        require(set(allow) == set(delta['added']), 'CONSENT', 'permissions', '须明确确认新增权限')
        self._active[identifier] = bytes(raw)
        self._installed[identifier] = target

    def run(self, identifier: str, article: dict) -> dict:
        if identifier not in self._active:
            raise MarketError('DISABLED', 'id', '此插件处于停用状态')
        return preview(self._active[identifier], self.grants(identifier), article)
