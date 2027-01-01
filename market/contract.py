from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any
from urllib.parse import urlsplit

PLUGIN_LIMIT = 64 * 1024
INDEX_LIMIT = 4 * 1024 * 1024
PLATFORMS = ('android', 'ios', 'windows', 'macos', 'linux')
LICENSES = ('MIT', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'GPL-3.0-only')
ARTICLE_FIELDS = ('title', 'author', 'url')
PERMISSIONS = ('theme.apply', *(f'article.{field}' for field in ARTICLE_FIELDS))
ID_PATTERN = re.compile(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*(?:\.[a-z][a-z0-9]*(?:-[a-z0-9]+)*)+')
VERSION_PATTERN = re.compile(r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}')
TOKEN = re.compile(r'\{(title|author|url)\}')
CONTROL = re.compile(r'[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069\ud800-\udfff]')
DIGEST = re.compile(r'[0-9a-f]{64}')


class MarketError(ValueError):
    def __init__(self, code: str, field: str, detail: str):
        self.code = code
        self.field = field
        self.detail = detail
        super().__init__(f'{code} · {field} · {detail}')


def require(condition: bool, code: str, field: str, detail: str) -> None:
    if not condition:
        raise MarketError(code, field, detail)


def unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        require(key not in result, 'JSON', '$', 'JSON 对象包含重复字段')
        result[key] = value
    return result


def finite_number(value: str) -> float:
    number = float(value)
    require(math.isfinite(number), 'JSON', '$', '数值必须有限')
    return number


def parse(raw: bytes, limit: int = PLUGIN_LIMIT) -> dict:
    require(0 < len(raw) <= limit, 'SIZE', '$', f'文件须为 1–{limit} 字节')
    try:
        value = json.loads(
            raw.decode('utf-8'), object_pairs_hook=unique_object,
            parse_float=finite_number, parse_constant=finite_number,
        )
    except MarketError:
        raise
    except (ValueError, RecursionError) as error:
        raise MarketError('JSON', '$', '需要有效 UTF-8 JSON 对象') from error
    require(isinstance(value, dict), 'JSON', '$', '顶层必须为对象')
    return value


def encode(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode('utf-8')


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fields(value: Any, path: str, required: set[str], optional: tuple[str, ...] = ()) -> None:
    require(isinstance(value, dict), 'SHAPE', path, '需要对象')
    missing = required.difference(value)
    require(not missing, 'SHAPE', path, f'缺少字段 {", ".join(sorted(missing))}')
    require(set(value).issubset(required.union(optional)), 'SHAPE', path, '包含未开放字段')


def label(value: Any, path: str, maximum: int) -> None:
    require(
        isinstance(value, str) and 0 < len(value) <= maximum and value == value.strip()
        and not CONTROL.search(value),
        'TEXT', path, f'需要 1–{maximum} 字的单行文本，移除首尾空白和控制字符',
    )


def integer(value: Any, path: str, minimum: int = 1, maximum: int = 1) -> None:
    require(type(value) is int and minimum <= value <= maximum, 'RANGE', path,
            f'需要 {minimum}–{maximum} 的整数')


def choices(values: Any, path: str, allowed: tuple[str, ...]) -> None:
    require(
        isinstance(values, list) and 0 < len(values) <= len(allowed)
        and all(value in allowed for value in values) and len(values) == len(set(values)),
        'CHOICE', path, f'请从 {", ".join(allowed)} 选择，不能为空或重复',
    )


def version(value: str, path: str = 'version') -> tuple[int, ...]:
    require(isinstance(value, str) and bool(VERSION_PATTERN.fullmatch(value)), 'VERSION', path,
            '需要三段数字版本，例如 1.0.0')
    return tuple(int(part) for part in value.split('.'))


def plugin_id(value: str) -> str:
    label(value, 'manifest.id', 80)
    reserved = re.fullmatch(r'con|prn|aux|nul|com[0-9]|lpt[0-9]', value.split('.')[0])
    require(bool(ID_PATTERN.fullmatch(value)) and not reserved, 'ID', 'manifest.id',
            '使用可移植的点分小写标识，例如 demo.byline')
    return value


def validate_market_id(identifier: str, channel: str) -> None:
    require(channel != 'production' or not identifier.startswith('demo.'),
            'ID', 'manifest.id', 'demo.* 命名空间仅供测试市场使用')


def validate_manifest(manifest: dict) -> None:
    fields(manifest, 'manifest', {
        'id', 'version', 'name', 'description', 'author', 'license', 'kind', 'sdkVersion',
        'minHostVersion', 'maxHostVersion', 'platforms', 'permissions', 'changes',
    })
    plugin_id(manifest['id'])
    version(manifest['version'], 'manifest.version')
    for key, maximum in (('name', 50), ('description', 200), ('author', 80), ('changes', 300)):
        label(manifest[key], f'manifest.{key}', maximum)
    require(manifest['license'] in LICENSES, 'LICENSE', 'manifest.license', '需要支持的开放许可 SPDX 标识')
    integer(manifest['sdkVersion'], 'manifest.sdkVersion')
    minimum = version(manifest['minHostVersion'], 'manifest.minHostVersion')
    maximum = version(manifest['maxHostVersion'], 'manifest.maxHostVersion')
    require(minimum < maximum, 'VERSION', 'manifest.maxHostVersion', '兼容区间上界须大于下界')
    choices(manifest['platforms'], 'manifest.platforms', PLATFORMS)
    kind = manifest['kind']
    require(kind in ('theme', 'share'), 'KIND', 'manifest.kind', '仅支持 theme 和 share')
    permissions = manifest['permissions']
    choices(permissions, 'manifest.permissions', PERMISSIONS)
    expected = {'theme.apply'} if kind == 'theme' else {'article.title', 'article.url'}
    if kind == 'share' and 'article.author' in permissions:
        expected.add('article.author')
    require(set(permissions) == expected, 'PERMISSION', 'manifest.permissions', '权限与类型不符')


def luminance(color: str) -> float:
    channels = [int(color[offset:offset + 2], 16) / 255 for offset in (1, 3, 5)]
    linear = [channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
              for channel in channels]
    return sum(weight * channel for weight, channel in zip((0.2126, 0.7152, 0.0722), linear))


def validate_theme(theme: dict) -> None:
    fields(theme, 'theme', {'seed'}, ('background', 'text', 'fontSize', 'lineHeight'))
    for key in ('seed', 'background', 'text'):
        if key in theme:
            require(isinstance(theme[key], str) and bool(re.fullmatch(r'#[0-9a-fA-F]{6}', theme[key])),
                    'COLOR', f'theme.{key}', '使用 #RRGGBB 颜色值')
    for key, minimum, maximum in (('fontSize', 12, 32), ('lineHeight', 1.2, 2.4)):
        if key in theme:
            value = theme[key]
            require(type(value) in (int, float) and minimum <= value <= maximum,
                    'RANGE', f'theme.{key}', f'取值范围为 {minimum}–{maximum}')
    light = luminance(theme.get('background', '#FFFFFF'))
    dark = luminance(theme.get('text', '#202124'))
    ratio = (max(light, dark) + 0.05) / (min(light, dark) + 0.05)
    require(ratio >= 4.5, 'CONTRAST', 'theme.text', '正文与背景的对比度须至少 4.5:1')


def validate_share(share: dict, permissions: list[str]) -> None:
    fields(share, 'share', {'template'})
    template = share['template']
    require(isinstance(template, str) and 0 < len(template) <= 500,
            'TEMPLATE', 'share.template', '模板长度须为 1–500 字')
    literals = TOKEN.sub('', template)
    require(not CONTROL.search(literals.replace('\n', ''))
            and not re.search(r'[{}<>]|://|(?:javascript|data|file|mailto):', literals, re.IGNORECASE)
            and not re.search(r'\$\{', template),
            'TEMPLATE', 'share.template', '只接受纯文本和 {title}、{author}、{url}')
    expected = {f'article.{token}' for token in TOKEN.findall(template)}
    require(expected == set(permissions), 'PERMISSION', 'share.template', '占位符与声明的文章字段须一一对应')


def read_plugin(raw: bytes) -> dict:
    plugin = parse(raw)
    fields(plugin, '$', {'schemaVersion', 'manifest'}, ('theme', 'share'))
    integer(plugin['schemaVersion'], 'schemaVersion')
    manifest = plugin['manifest']
    validate_manifest(manifest)
    kind = manifest['kind']
    fields(plugin, '$', {'schemaVersion', 'manifest', kind})
    if kind == 'theme':
        validate_theme(plugin['theme'])
    else:
        validate_share(plugin['share'], manifest['permissions'])
    return plugin


def artifact_path(manifest: dict) -> str:
    return f"artifacts/{manifest['id']}/{manifest['version']}.json"


def compatible(manifest: dict, platform: str, host: str, sdk: int) -> bool:
    current = version(host, 'host')
    return (platform in manifest['platforms'] and type(sdk) is int and manifest['sdkVersion'] == sdk
            and version(manifest['minHostVersion']) <= current < version(manifest['maxHostVersion']))


def validate_evidence(value: Any, path: str = 'review.evidence') -> None:
    label(value, path, 500)
    require(not re.search(r'[\x00-\x20\\]', value), 'EVIDENCE', path, '审核证据不能包含空白或反斜杠')
    try:
        address = urlsplit(value)
        valid = (address.scheme == 'https' and bool(address.hostname)
                 and address.username is None and address.password is None
                 and not address.fragment and not address.query and address.port != 0)
    except ValueError:
        valid = False
    require(bool(valid), 'EVIDENCE', path, '审核证据须为无凭据、查询或片段的 HTTPS 地址')


def read_index(raw: bytes, channel: str = 'test') -> dict:
    require(channel in ('test', 'production'), 'CHANNEL', 'channel', '未知市场频道')
    index = parse(raw, INDEX_LIMIT)
    fields(index, '$', {'schemaVersion', 'channel', 'revision', 'plugins'})
    integer(index['schemaVersion'], 'schemaVersion')
    require(index['channel'] == channel, 'CHANNEL', 'channel', f'只接受 {channel} 频道')
    integer(index['revision'], 'revision', maximum=2**53 - 1)
    require(isinstance(index['plugins'], list), 'SHAPE', 'plugins', '版本列表须为数组')
    entries = set()
    kinds = {}
    reviews = set()
    for position, entry in enumerate(index['plugins']):
        path = f'plugins[{position}]'
        fields(entry, path, {'manifest', 'status', 'sha256', 'size', 'reason'}, ('artifact', 'review'))
        manifest = entry['manifest']
        validate_manifest(manifest)
        identifier = manifest['id']
        validate_market_id(identifier, channel)
        key = identifier, manifest['version']
        require(key not in entries, 'DUPLICATE', path, '版本重复')
        entries.add(key)
        require(kinds.setdefault(identifier, manifest['kind']) == manifest['kind'],
                'KIND', path, '同一 ID 不可改变插件类型')
        require(isinstance(entry['sha256'], str) and bool(DIGEST.fullmatch(entry['sha256'])),
                'DIGEST', path, 'SHA-256 应为 64 位小写十六进制')
        integer(entry['size'], path + '.size', maximum=PLUGIN_LIMIT)
        label(entry['reason'], path + '.reason', 300)
        require(entry['status'] in ('approved', 'withdrawn'), 'STATUS', path, '需要批准或撤回状态')
        if entry['status'] == 'approved':
            require(entry.get('artifact') == artifact_path(manifest), 'PATH', path, '路径与版本不符')
        else:
            require('artifact' not in entry, 'PATH', path, '撤回条目禁止携带制品路径')
        if channel == 'test':
            require('review' not in entry, 'REVIEW', path, '测试频道不携带正式审核记录')
            continue
        review = entry.get('review')
        fields(review, path + '.review', {'revision', 'action', 'actor', 'evidence', 'sha256', 'reason'})
        integer(review['revision'], path + '.review.revision', maximum=index['revision'])
        require(review['revision'] not in reviews, 'REVIEW', path + '.review.revision', '审核修订不可重复使用')
        reviews.add(review['revision'])
        require(review['action'] == entry['status'], 'REVIEW', path + '.review.action', '审核动作与版本状态不符')
        label(review['actor'], path + '.review.actor', 80)
        validate_evidence(review['evidence'], path + '.review.evidence')
        require(review['sha256'] == entry['sha256'] and review['reason'] == entry['reason'],
                'REVIEW', path + '.review', '审核记录须绑定当前制品摘要与公开原因')
    return index


def verify_artifact(entry: dict, raw: bytes) -> dict:
    require(entry['status'] == 'approved', 'WITHDRAWN', 'status', '该版本已撤回')
    require(len(raw) == entry['size'] and digest(raw) == entry['sha256'],
            'DIGEST', 'sha256', '制品长度或 SHA-256 不符')
    plugin = read_plugin(raw)
    require(entry['manifest'] == plugin['manifest'], 'SWAP', 'manifest', '制品清单与审核版本不符')
    return plugin
