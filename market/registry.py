from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .contract import (
    DIGEST,
    INDEX_LIMIT,
    artifact_path,
    digest,
    encode,
    fields,
    integer,
    label,
    parse,
    read_index,
    read_plugin,
    require,
    verify_artifact,
    version,
)
from .files import check_path, read_file, write_new
from .session import permission_delta

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'registry'
SITE = ROOT / 'site'
ACTIONS = ('submit', 'return', 'approve', 'withdraw')


def log_data(raw: bytes) -> dict:
    log = parse(raw, INDEX_LIMIT)
    fields(log, 'reviews', {'schemaVersion', 'channel', 'events'})
    integer(log['schemaVersion'], 'schemaVersion')
    require(log['channel'] == 'test', 'CHANNEL', 'reviews', '审核仅限本地模拟')
    require(isinstance(log['events'], list), 'SHAPE', 'events', '审核记录须为数组')
    return log


def validate_event(event: dict) -> None:
    fields(event, 'event', {'action', 'actor', 'sha256', 'reason'})
    require(event['action'] in ACTIONS, 'ACTION', 'event.action', '未知审核操作')
    label(event['actor'], 'event.actor', 80)
    label(event['reason'], 'event.reason', 300)
    require(isinstance(event['sha256'], str) and bool(DIGEST.fullmatch(event['sha256'])),
            'DIGEST', 'event.sha256', '需要明确的 SHA-256')


class Registry:
    def __init__(self, directory: Path):
        self.directory = directory
        self.events: list[dict] = []
        self.entries: dict[tuple[str, str], dict] = {}
        self.pending: dict[tuple[str, str], tuple[str, str]] = {}
        self.sources: dict[str, bytes] = {}
        self.kinds: dict[str, str] = {}

    @classmethod
    def load(cls, directory: Path = REGISTRY) -> Registry:
        registry = cls(directory)
        log = log_data(read_file(directory / 'reviews.json', INDEX_LIMIT))
        for event in log['events']:
            registry.apply(event)
        return registry

    def check_submission(self, manifest: dict) -> None:
        identifier = manifest['id']
        key = identifier, manifest['version']
        require(self.kinds.get(identifier, manifest['kind']) == manifest['kind'],
                'KIND', 'manifest.kind', '同一 ID 不可变更类型')
        require(key not in self.entries, 'SWAP', 'manifest.version', '获准或撤回的版本不可换包，请递增版本')
        require(key not in self.pending, 'PENDING', 'manifest.version', '先审核当前投稿')

    def apply(self, event: dict, submitted: bytes | None = None) -> None:
        validate_event(event)
        action = event['action']
        sha256 = event['sha256']
        actor = event['actor']
        if action == 'submit':
            require(sha256 not in self.sources, 'DUPLICATE', 'sha256', '请提供修订后的新制品')
            raw = submitted if submitted is not None else read_file(self.directory / 'sources' / f'{sha256}.json')
            require(digest(raw) == sha256, 'DIGEST', 'sha256', '源码或制品与提交摘要不符')
        else:
            require(submitted is None and sha256 in self.sources, 'REVIEW', 'sha256', '找不到对应投稿')
            raw = self.sources[sha256]
        manifest = read_plugin(raw)['manifest']
        identifier = manifest['id']
        key = identifier, manifest['version']
        if action == 'submit':
            self.check_submission(manifest)
            self.pending[key] = sha256, actor
            self.sources[sha256] = raw
            self.kinds[identifier] = manifest['kind']
        elif action == 'withdraw':
            current = self.entries.get(key)
            require(current is not None and current['status'] == 'approved' and current['sha256'] == sha256,
                    'REVIEW', 'sha256', '只能撤回匹配的已批准版本')
            current.pop('artifact')
            current.update(status='withdrawn', reason=event['reason'])
        else:
            pending = self.pending.get(key)
            require(pending is not None and pending[0] == sha256, 'REVIEW', 'sha256', '缺少匹配的待审制品')
            require(actor.casefold() != pending[1].casefold(), 'REVIEW', 'actor', '投稿人与复核人需分别记录')
            if action == 'approve':
                self.entries[key] = {
                    'manifest': manifest, 'status': 'approved', 'artifact': artifact_path(manifest),
                    'sha256': sha256, 'size': len(raw), 'reason': event['reason'],
                }
            del self.pending[key]
        self.events.append(event.copy())

    def snapshot(self) -> dict:
        index = {
            'schemaVersion': 1, 'channel': 'test', 'revision': len(self.events),
            'plugins': list(self.entries.values()),
        }
        return read_index(encode(index))

    def audit_sources(self) -> None:
        folder = self.directory / 'sources'
        check_path(folder)
        actual = {path.name for path in folder.iterdir()} if folder.exists() else set()
        require(actual == {f'{sha256}.json' for sha256 in self.sources},
                'SOURCE', 'sources', '源码目录与审核记录不匹配')

    def report(self, raw: bytes) -> dict:
        manifest = read_plugin(raw)['manifest']
        identifier = manifest['id']
        previous = [entry['manifest'] for entry in self.entries.values()
                    if entry['manifest']['id'] == identifier and entry['status'] == 'approved'
                    and version(entry['manifest']['version']) < version(manifest['version'])]
        baseline = max(previous, key=lambda item: version(item['version']), default=None)
        delta = permission_delta(baseline['permissions'] if baseline else [], manifest['permissions'])
        return {
            'id': identifier, 'version': manifest['version'], 'sha256': digest(raw), 'size': len(raw),
            'comparedWith': baseline['version'] if baseline else None, 'permissions': delta,
            'license': manifest['license'], 'kind': manifest['kind'], 'platforms': manifest['platforms'],
            'minHostVersion': manifest['minHostVersion'], 'maxHostVersion': manifest['maxHostVersion'],
        }

    def artifact_files(self) -> dict[str, bytes]:
        return {entry['artifact']: self.sources[entry['sha256']]
                for entry in self.entries.values() if entry['status'] == 'approved'}

    def verify_site(self, site: Path = SITE) -> dict:
        self.audit_sources()
        index = read_index(read_file(site / 'index.json', INDEX_LIMIT))
        require(index == self.snapshot(), 'INDEX', 'index.json', '索引与审核记录不一致')
        for entry in index['plugins']:
            if entry['status'] == 'approved':
                verify_artifact(entry, read_file(site / entry['artifact']))
        actual = set()
        folder = site / 'artifacts'
        check_path(folder)
        if folder.exists():
            for group in folder.iterdir():
                check_path(group)
                require(group.is_dir(), 'PATH', 'artifacts', '制品目录结构错误')
                for child in group.iterdir():
                    check_path(child)
                    actual.add(child.relative_to(site).as_posix())
        require(actual == set(self.artifact_files()), 'EXTRA', 'artifacts', '存在未批准或已撤回文件')
        return index

    def verify_inbox(self, inbox: Path) -> list[dict]:
        check_path(inbox)
        reports = []
        if not inbox.exists():
            return reports
        candidates = set()
        kinds = {}
        for path in sorted(inbox.iterdir()):
            raw = read_file(path)
            sha256 = digest(raw)
            require(path.name == f'{sha256}.json', 'DIGEST', 'inbox', '投稿文件名应为原始字节摘要')
            if sha256 in self.sources:
                require(self.sources[sha256] == raw, 'DIGEST', 'inbox', '历史稿件与归档内容不符')
                continue
            manifest = read_plugin(raw)['manifest']
            key = manifest['id'], manifest['version']
            require(kinds.setdefault(manifest['id'], manifest['kind']) == manifest['kind'],
                    'KIND', 'inbox', '同一批次的插件 ID 不能混用类型')
            require(key not in candidates, 'PENDING', 'inbox', '同一版本有多个候选制品')
            candidates.add(key)
            self.check_submission(manifest)
            reports.append(self.report(raw))
        return reports


def init_lab(directory: Path) -> None:
    check_path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    write_new(directory / 'reviews.json', encode({'schemaVersion': 1, 'channel': 'test', 'events': []}))


@contextmanager
def exclusive_update(directory: Path):
    check_path(directory)
    lock = directory / '.review.lock'
    with lock.open('xb'):
        pass
    try:
        yield
    finally:
        lock.unlink()


def append_review(directory: Path, event: dict, submitted: bytes | None) -> dict:
    check_path(directory)
    require(directory.resolve() != REGISTRY.resolve(), 'LAB', 'directory', '模拟审核请使用独立演练目录')
    with exclusive_update(directory):
        registry = Registry.load(directory)
        if registry.events and registry.events[-1] == event:
            if submitted is not None:
                require(digest(submitted) == event['sha256'], 'DIGEST', 'sha256', '重复投稿内容已改变')
            return registry.snapshot()
        registry.apply(event, submitted)
        index = registry.snapshot()
        raw = encode({'schemaVersion': 1, 'channel': 'test', 'events': registry.events})
        log_data(raw)
        if submitted is not None:
            path = directory / 'sources' / f"{event['sha256']}.json"
            if path.exists():
                require(read_file(path) == submitted, 'SWAP', 'source', '已存在不同内容的源码文件')
            else:
                write_new(path, submitted)
        descriptor, name = tempfile.mkstemp(dir=directory, prefix='.reviews-', suffix='.tmp')
        temporary = Path(name)
        try:
            with os.fdopen(descriptor, 'wb') as target:
                target.write(raw)
                target.flush()
                os.fsync(target.fileno())
            os.replace(temporary, directory / 'reviews.json')
        finally:
            temporary.unlink(missing_ok=True)
        return index
