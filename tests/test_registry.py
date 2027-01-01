from __future__ import annotations

import io
import json
import stat
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import mkdtemp
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from market.contract import MarketError, digest, encode, read_plugin
from market.files import ARCHIVE_LIMIT, pack, project, unpack, write_new
from market.registry import (
    REGISTRY,
    ROOT,
    SITE,
    Registry,
    append_review,
    exclusive_update,
    init_lab,
)

FIRST = (SITE / 'artifacts/demo.byline/1.0.0.json').read_bytes()
SECOND = (SITE / 'artifacts/demo.byline/1.1.0.json').read_bytes()


def review(action, raw, actor='reviewer'):
    return {'action': action, 'actor': actor, 'reason': '合成演练', 'sha256': digest(raw)}


def cli(*arguments, success=True):
    result = subprocess.run(
        [sys.executable, '-B', '-m', 'market', *map(str, arguments)],
        cwd=ROOT, capture_output=True, encoding='utf-8', timeout=10, check=False,
    )
    if result.returncode != (0 if success else 2):
        raise AssertionError((result.stdout, result.stderr))
    return json.loads(result.stdout) if success else result.stderr


class ProjectTests(unittest.TestCase):
    def test_archive_roundtrip_and_determinism(self):
        raw = pack(SECOND)
        self.assertEqual(raw, pack(SECOND))
        self.assertEqual(unpack(raw), SECOND)
        for corrupt in (raw[:-1], b'junk' + raw, raw + b'junk', b'x' * (ARCHIVE_LIMIT + 1),
                        raw.replace(b'demo.byline', b'demo.bylinE', 1)):
            with self.assertRaises(MarketError):
                unpack(corrupt)

    def test_archive_paths_links_compression_and_extra_entries(self):
        for name in ('../plugin.json', 'folder/plugin.json', 'C:\\plugin.json', '/plugin.json',
                     'PLUGIN.JSON', 'symlink', 'compressed', 'extra'):
            buffer = io.BytesIO()
            with ZipFile(buffer, 'w') as archive:
                info = ZipInfo('plugin.json' if name in ('symlink', 'compressed', 'extra') else name)
                info.external_attr = (stat.S_IFLNK if name == 'symlink' else stat.S_IFREG) << 16
                if name == 'compressed':
                    info.compress_type = ZIP_DEFLATED
                archive.writestr(info, FIRST)
                if name == 'extra':
                    archive.writestr('index.js', 'test')
            with self.subTest(name=name), self.assertRaises(MarketError):
                unpack(buffer.getvalue())

    def test_project_directory_excludes_unexpected_files(self):
        path = Path(mkdtemp(prefix='tidetrace-project-'))
        write_new(path / 'plugin.json', FIRST)
        self.assertEqual(project(path), FIRST)
        with self.assertRaises(FileExistsError):
            write_new(path / 'plugin.json', SECOND)
        write_new(path / 'extra.json', SECOND)
        with self.assertRaisesRegex(MarketError, 'PATH'):
            project(path)

    def test_symlinks_rejected(self):
        path = Path(mkdtemp(prefix='tidetrace-links-'))
        link = path / 'plugin.json'
        write_new(path / 'plain.json', FIRST)
        try:
            link.symlink_to(path / 'plain.json')
        except OSError as error:
            if getattr(error, 'winerror', None) == 1314:
                self.skipTest('Windows 当前用户缺少创建符号链接的权限')
            raise
        self.addCleanup(link.unlink)
        with self.assertRaisesRegex(MarketError, 'PATH'):
            project(link)
        parent = path / 'alias'
        directory = path / 'folder'
        write_new(directory / 'index.json', FIRST)
        parent.symlink_to(directory, target_is_directory=True)
        self.addCleanup(parent.unlink)
        with self.assertRaisesRegex(MarketError, 'PATH'):
            project(parent / 'index.json')


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.lab = Path(mkdtemp(prefix='tidetrace-review-')) / 'lab'
        init_lab(self.lab)

    def submit(self, raw):
        return append_review(self.lab, review('submit', raw, 'author'), raw)

    def decide(self, action, raw):
        return append_review(self.lab, review(action, raw), None)

    def test_replay_reference(self):
        registry = Registry.load()
        self.assertEqual(registry.verify_site()['revision'], 15)
        self.assertEqual(registry.pending, {})
        self.assertEqual(registry.report(SECOND)['permissions'], {'added': ['article.author'], 'removed': []})
        self.assertTrue(any(event['action'] == 'return' for event in registry.events))
        self.assertEqual(len(registry.artifact_files()), 5)
        with self.assertRaisesRegex(MarketError, 'LAB'):
            append_review(REGISTRY, review('withdraw', FIRST), None)

    def test_roundtrip_return_approve_update_withdraw(self):
        original = FIRST + b' '
        self.assertFalse(self.submit(original)['plugins'])
        with self.assertRaisesRegex(MarketError, 'PENDING'):
            self.submit(FIRST)
        with self.assertRaisesRegex(MarketError, 'REVIEW'):
            append_review(self.lab, review('approve', original, 'AUTHOR'), None)
        self.assertFalse(self.decide('return', original)['plugins'])
        self.submit(FIRST)
        with self.assertRaisesRegex(MarketError, 'REVIEW'):
            self.decide('approve', original)
        accepted = self.decide('approve', FIRST)
        self.assertEqual(self.decide('approve', FIRST), accepted)
        self.assertEqual(len(self.submit(SECOND)['plugins']), 1)
        self.assertEqual(len(self.decide('approve', SECOND)['plugins']), 2)
        with self.assertRaisesRegex(MarketError, 'SWAP'):
            self.submit(SECOND + b' ')
        index = self.decide('withdraw', SECOND)
        self.assertEqual(index['plugins'][1]['status'], 'withdrawn')
        self.assertNotIn('artifact', index['plugins'][1])
        with self.assertRaisesRegex(MarketError, 'REVIEW'):
            self.decide('approve', SECOND)
        with self.assertRaisesRegex(MarketError, 'SWAP'):
            self.submit(SECOND + b'  ')
        self.assertEqual(Registry.load(self.lab).snapshot(), index)

    def test_interrupted_commit_retries_same_content_and_serializes_writers(self):
        with exclusive_update(self.lab), self.assertRaises(FileExistsError):
            self.submit(FIRST)
        with patch('market.registry.os.replace', side_effect=OSError('interrupted')), self.assertRaises(OSError):
            self.submit(FIRST)
        self.assertEqual(Registry.load(self.lab).events, [])
        self.assertEqual(self.submit(FIRST)['revision'], 1)
        self.assertEqual(self.submit(FIRST)['revision'], 1)
        self.assertEqual(self.decide('approve', FIRST)['revision'], 2)
        Registry.load(self.lab).audit_sources()

    def test_untracked_source_and_modified_review_source(self):
        self.submit(FIRST)
        self.decide('approve', FIRST)
        folder = self.lab / 'sources'
        write_new(folder / 'extra.json', FIRST)
        with self.assertRaisesRegex(MarketError, 'SOURCE'):
            Registry.load(self.lab).audit_sources()
        (folder / f'{digest(FIRST)}.json').write_bytes(SECOND)
        with self.assertRaisesRegex(MarketError, 'DIGEST'):
            Registry.load(self.lab)

    def test_inbox_never_approves(self):
        registry = Registry.load()
        inbox = self.lab / 'inbox'
        plugin = read_plugin(FIRST)
        plugin['manifest']['id'] = 'artist.fresh'
        raw = encode(plugin)
        write_new(inbox / f'{digest(raw)}.json', raw)
        report = registry.verify_inbox(inbox)
        self.assertEqual(report[0]['id'], 'artist.fresh')
        self.assertNotIn(('artist.fresh', '1.0.0'), registry.entries)
        self.assertNotIn(('artist.fresh', '1.0.0'), registry.pending)
        self.assertEqual(registry.verify_inbox(inbox), report)
        write_new(inbox / 'untrusted.py', b'raise Exception()')
        with self.assertRaisesRegex(MarketError, 'DIGEST'):
            Registry.load().verify_inbox(inbox)

    def test_archived_inbox_allows_revisions_but_cannot_replace_approved_content(self):
        inbox = self.lab / 'inbox'
        draft = FIRST + b' '
        self.submit(draft)
        self.decide('return', draft)
        write_new(inbox / f'{digest(draft)}.json', draft)
        write_new(inbox / f'{digest(FIRST)}.json', FIRST)
        self.assertEqual(Registry.load(self.lab).verify_inbox(inbox)[0]['sha256'], digest(FIRST))
        self.submit(FIRST)
        self.decide('approve', FIRST)
        self.assertEqual(Registry.load(self.lab).verify_inbox(inbox), [])
        replacement = FIRST + b'  '
        write_new(inbox / f'{digest(replacement)}.json', replacement)
        with self.assertRaisesRegex(MarketError, 'SWAP'):
            Registry.load(self.lab).verify_inbox(inbox)

    def test_inbox_rejects_type_change_across_versions(self):
        inbox = self.lab / 'inbox'
        theme = read_plugin((SITE / 'artifacts/demo.dune/1.0.0.json').read_bytes())
        theme['manifest']['id'] = 'demo.byline'
        for raw in (encode(theme), SECOND):
            write_new(inbox / f'{digest(raw)}.json', raw)
        with self.assertRaisesRegex(MarketError, 'KIND'):
            Registry.load(self.lab).verify_inbox(inbox)

    def test_cli_author_path_and_lab(self):
        workspace = self.lab.parent
        path = workspace / 'my plugin'
        created = cli('create', 'share', path, '--id', 'artist.sample', '--name', '海滨摘记',
                      '--author', '合成作者', '--license', 'MIT')
        self.assertEqual(created['status'], 'local-unreviewed')
        self.assertIn('CONSENT', cli('preview', path, success=False))
        self.assertIn('CONSENT', cli('preview', path, '--test-only', success=False))
        result = cli('preview', path, '--test-only', '--allow', 'article.title', '--allow', 'article.url')
        self.assertIn('潮汐间的灯塔', result['result']['text'])
        self.assertTrue(cli('check', path, '--platform', 'linux')['compatible'])
        self.assertIn('INCOMPATIBLE', cli('check', path, '--sdk', 2, success=False))
        archive = workspace / 'backup.zip'
        restored = workspace / 'copy.json'
        cli('pack', path, '--out', archive)
        cli('unpack', archive, '--out', restored)
        self.assertEqual(cli('diff', path, restored)['manifest'], {})
        inbox = workspace / 'inbox'
        self.assertIn('CONSENT', cli('submit', path, '--out', inbox, success=False))
        report = cli('submit', path, '--out', inbox, '--confirm-source')
        self.assertEqual(report['status'], 'prepared-only')
        self.assertEqual(cli('verify', '--inbox', inbox)['submissions'][0]['sha256'], report['sha256'])
        cli('review', self.lab, 'submit', report['file'], '--actor', 'writer', '--reason', '演练')
        cli('review', self.lab, 'approve', report['sha256'], '--actor', 'reader', '--reason', '复核')
        self.assertEqual(cli('list', '--registry', self.lab)['plugins'][0]['name'], '海滨摘记')
        self.assertIn('HISTORY', cli('verify', '--registry', self.lab, '--baseline', REGISTRY, success=False))
        self.assertEqual(len(cli('history', '--registry', self.lab)['events']), 2)
