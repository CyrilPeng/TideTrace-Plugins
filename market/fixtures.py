from __future__ import annotations

from pathlib import Path

from .contract import (
    PLATFORMS,
    MarketError,
    digest,
    encode,
    read_plugin,
    require,
    verify_artifact,
)
from .files import check_path, write_new
from .registry import Registry
from .session import SAMPLE, Host, TestMarket

IDENTIFIER = 'demo.byline'
BASIC = ['article.title', 'article.url']
AUTHOR = ['article.author']


def sample_history(registry: Registry) -> dict[int, dict]:
    replay = Registry(registry.directory)
    history = {}
    for event in registry.events[:9]:
        replay.apply(event)
        revision = len(replay.events)
        if revision in (2, 4, 5, 6, 8, 9):
            history[revision] = replay.snapshot()
    require(len(history) == 6, 'FIXTURE', 'reviews', '缺少演练所需的审核历史')
    return history


def check_replay(history: dict[int, dict], sources: dict[str, bytes], platform: str) -> dict:
    host = TestMarket(Host(platform))
    host.refresh(encode(history[2]))
    require(not host.candidates(IDENTIFIER), 'FIXTURE', 'return', '退修稿件进入索引')
    host.refresh(encode(history[4]))
    host.install(IDENTIFIER, '1.0.0', sources['1.0.0'], allow=BASIC)
    host.refresh(encode(history[5]))
    require(not host.candidates(IDENTIFIER), 'FIXTURE', 'pending', '待审版本进入索引')
    host.refresh(encode(history[6]))
    try:
        host.install(IDENTIFIER, '1.1.0', sources['1.1.0'], allow=[])
    except MarketError as error:
        if error.code != 'CONSENT':
            raise
    else:
        raise MarketError('FIXTURE', 'consent', '扩权未重新确认')
    rejected = host.active_version(IDENTIFIER)
    require(rejected == '1.0.0' and host.grants(IDENTIFIER) == BASIC,
            'FIXTURE', 'consent', '拒绝扩权后旧授权发生变化')
    host.install(IDENTIFIER, '1.1.0', sources['1.1.0'], allow=AUTHOR)
    text = host.run(IDENTIFIER, SAMPLE)['text']
    without_author = host.run(IDENTIFIER, {**SAMPLE, 'author': None})['text']
    host.refresh(encode(history[8]))
    host.install(IDENTIFIER, '1.2.0', sources['1.2.0'], allow=[])
    host.refresh(encode(history[9]))
    require(host.active_version(IDENTIFIER) is None, 'FIXTURE', 'withdraw', '撤回未停用风险版')
    rollback = host.candidates(IDENTIFIER, rollback=True)
    require(rollback == ['1.1.0', '1.0.0'], 'FIXTURE', 'rollback', '回退候选错误')
    host.install(IDENTIFIER, rollback[0], sources[rollback[0]], allow=[*BASIC, *AUTHOR], rollback=True)
    return {
        'platform': platform, 'host': '1.0.0', 'sdkVersion': 1, 'afterDeniedUpdate': rejected,
        'withAuthor': text, 'withoutAuthor': without_author, 'disabledAtRevision': 9,
        'rollbackCandidates': rollback, 'afterRollback': host.active_version(IDENTIFIER),
    }


def invalid_examples(entry: dict, raw: bytes) -> dict[str, tuple[bytes, str]]:
    extra_permission = read_plugin(raw)
    extra_permission['manifest']['permissions'].append('subscriptions.read')
    script = read_plugin(raw)
    script['script'] = 'unsupported'
    source = read_plugin(raw)
    source['manifest']['kind'] = 'source'
    unknown_field = read_plugin(raw)
    unknown_field['share']['template'] += '{body}'
    swapped = raw[:-1] + b' '
    cases = {
        'permission': (encode(extra_permission), 'CHOICE'),
        'script': (encode(script), 'SHAPE'),
        'source': (encode(source), 'KIND'),
        'field': (encode(unknown_field), 'TEMPLATE'),
        'swapped': (swapped, 'DIGEST'),
        'duplicate': (b'{"schemaVersion":1,' + raw[1:], 'JSON'),
    }
    for name, (sample, code) in cases.items():
        try:
            if name == 'swapped':
                verify_artifact(entry, sample)
            else:
                read_plugin(sample)
        except MarketError as error:
            require(error.code == code, 'FIXTURE', name, '错误类别与约定不符')
        else:
            raise MarketError('FIXTURE', name, '异常样例应当拒绝')
    return cases


def export_fixtures(destination: Path) -> dict:
    registry = Registry.load()
    registry.verify_site()
    history = sample_history(registry)
    entries = {entry['manifest']['version']: entry for entry in history[8]['plugins']}
    sources = {number: registry.sources[entry['sha256']] for number, entry in entries.items()}
    checks = [check_replay(history, sources, platform) for platform in PLATFORMS]
    files = {f'snapshots/r{number}.json': encode(snapshot) for number, snapshot in history.items()}
    for number, entry in entries.items():
        files[entry['artifact']] = sources[number]
    invalid = invalid_examples(entries['1.1.0'], sources['1.1.0'])
    failures = []
    for name, (raw, code) in invalid.items():
        path = f'invalid/{name}.json'
        files[path] = raw
        failures.append({'file': path, 'operation': 'verify' if name == 'swapped' else 'parse', 'expected': code})
    report = {
        'schemaVersion': 1, 'channel': 'test', 'id': IDENTIFIER, 'sample': SAMPLE,
        'indexSha256': digest(encode(registry.snapshot())),
        'revisionSequence': list(history), 'rejectedHosts': [
            {'host': '0.9.9', 'sdkVersion': 1}, {'host': '2.0.0', 'sdkVersion': 1}, {'host': '1.0.0', 'sdkVersion': 2},
        ],
        'checks': checks, 'failures': failures,
        'sha256': {name: digest(raw) for name, raw in files.items()},
    }
    check_path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    for name, raw in files.items():
        write_new(destination / name, raw)
    write_new(destination / 'cases.json', encode(report))
    return {'channel': 'test', 'report': str(destination / 'cases.json'), 'platforms': list(PLATFORMS),
            'snapshots': len(history), 'invalid': len(failures), 'sha256': digest(encode(report))}
