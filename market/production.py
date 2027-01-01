from __future__ import annotations

from pathlib import Path

from .contract import digest, encode, require
from .files import check_path, project, write_new
from .registry import PRODUCTION_REGISTRY, Registry


def candidate_package(
    source: Path,
    destination: Path,
    registry: Registry | None = None,
) -> dict:
    raw = project(source)
    current = registry or Registry.load(PRODUCTION_REGISTRY, 'production')
    require(current.channel == 'production', 'CHANNEL', 'registry', '正式候选须使用生产账本')
    report = {
        **current.report(raw),
        'channel': 'production',
        'status': 'pending-review',
        'source': source.as_posix(),
        'artifact': 'artifact.json',
        'verification': '结构与兼容性预检不构成批准；审批须绑定此 SHA-256 和可审计证据。',
    }
    check_path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    write_new(destination / 'artifact.json', raw)
    write_new(destination / 'SHA256SUMS.txt', f'{digest(raw)}  artifact.json\n'.encode())
    write_new(destination / 'report.json', encode(report))
    return {**report, 'directory': str(destination)}


def build_production(registry: Registry, destination: Path) -> dict:
    require(registry.channel == 'production', 'CHANNEL', 'registry', '正式站点须使用生产账本')
    files = {
        'reviews.json': encode(registry.log_snapshot()),
        **registry.artifact_files(),
        **{f'sources/{sha256}.json': raw for sha256, raw in registry.sources.items()},
        'index.json': encode(registry.snapshot()),
    }
    check_path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    for name, raw in files.items():
        write_new(destination / name, raw)
    index = registry.verify_site(destination)
    return {
        'channel': 'production',
        'directory': str(destination),
        'files': len(files),
        'revision': index['revision'],
        'approved': sum(entry['status'] == 'approved' for entry in index['plugins']),
    }
