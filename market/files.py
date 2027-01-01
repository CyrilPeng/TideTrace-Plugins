from __future__ import annotations

import io
import os
import stat
import zipfile
from pathlib import Path

from .contract import PLUGIN_LIMIT, MarketError, read_plugin, require

ARCHIVE_LIMIT = PLUGIN_LIMIT + 1024


def check_path(path: Path) -> None:
    absolute = path.absolute()
    for component in (*reversed(absolute.parents), absolute):
        try:
            metadata = component.lstat()
        except FileNotFoundError:
            continue
        attributes = getattr(metadata, 'st_file_attributes', 0)
        require(not stat.S_ISLNK(metadata.st_mode) and not attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                'PATH', path.name, '拒绝符号链接、目录联接和重解析点')


def read_file(path: Path, limit: int = PLUGIN_LIMIT) -> bytes:
    check_path(path)
    metadata = path.stat()
    require(stat.S_ISREG(metadata.st_mode), 'PATH', path.name, '只接受普通文件')
    require(0 < metadata.st_size <= limit, 'SIZE', path.name, f'文件须为 1–{limit} 字节')
    with path.open('rb') as source:
        require(os.path.samestat(metadata, os.fstat(source.fileno())), 'PATH', path.name, '文件已改变')
        raw = source.read(limit + 1)
    require(len(raw) == metadata.st_size, 'SIZE', path.name, '读取时长度已改变')
    return raw


def write_new(path: Path, raw: bytes) -> None:
    check_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as target:
        try:
            target.write(raw)
            target.flush()
        except OSError:
            target.close()
            path.unlink()
            raise


def pack(raw: bytes) -> bytes:
    read_plugin(raw)
    output = io.BytesIO()
    info = zipfile.ZipInfo('plugin.json', (1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o644) << 16
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(info, raw)
    return output.getvalue()


def unpack(raw: bytes) -> bytes:
    require(len(raw) <= ARCHIVE_LIMIT, 'SIZE', 'zip', '归档超过大小上限')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            require(len(entries) == 1, 'ARCHIVE', 'zip', '归档只允许一个 plugin.json')
            info = entries[0]
            require(info.orig_filename == 'plugin.json' and info.flag_bits == 0
                    and stat.S_ISREG(info.external_attr >> 16),
                    'ARCHIVE', 'zip', '文件名、类型或加密标志异常')
            require(info.compress_type == zipfile.ZIP_STORED
                    and 0 < info.file_size == info.compress_size <= PLUGIN_LIMIT,
                    'ARCHIVE', 'zip', '只接受限长的无压缩项目副本')
            plugin = archive.read(info)
    except (zipfile.BadZipFile, UnicodeError, NotImplementedError, EOFError, OSError) as error:
        raise MarketError('ARCHIVE', 'zip', '归档损坏或格式不支持') from error
    require(pack(plugin) == raw, 'ARCHIVE', 'zip', '存在附加数据或元信息，使用 pack 重新生成')
    return plugin


def project(path: Path) -> bytes:
    check_path(path)
    if path.is_dir():
        require([child.name for child in path.iterdir()] == ['plugin.json'],
                'PATH', path.name, '项目目录仅允许 plugin.json')
        path = path / 'plugin.json'
    if path.suffix == '.zip':
        return unpack(read_file(path, ARCHIVE_LIMIT))
    require(path.suffix == '.json', 'PATH', path.name, '需要 JSON、项目目录或市场 ZIP')
    raw = read_file(path)
    read_plugin(raw)
    return raw
