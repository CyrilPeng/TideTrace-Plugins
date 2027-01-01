from __future__ import annotations

import json
import re
import unittest
from copy import deepcopy
from pathlib import Path

from market.contract import (
    INDEX_LIMIT,
    PLATFORMS,
    PLUGIN_LIMIT,
    MarketError,
    digest,
    encode,
    read_index,
    read_plugin,
    verify_artifact,
    version,
)
from market.session import SAMPLE, Host, TestMarket, preview

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
INDEX = (SITE / 'index.json').read_bytes()
BYLINE = 'demo.byline'
FIRST = (SITE / 'artifacts/demo.byline/1.0.0.json').read_bytes()
SECOND = (SITE / 'artifacts/demo.byline/1.1.0.json').read_bytes()
DUNE = (SITE / 'artifacts/demo.dune/1.0.0.json').read_bytes()
BASIC = ['article.title', 'article.url']
CREDIT = [*BASIC, 'article.author']


class ContractTests(unittest.TestCase):
    def test_document_example_matches_bytes(self):
        document = (ROOT / 'docs/format.md').read_text(encoding='utf-8')
        samples = re.findall(r'\x60{3}json\n(.*?)\x60{3}', document, re.DOTALL)
        entry = read_index(samples[0].encode())['plugins'][0]
        self.assertEqual(SECOND, samples[1].encode())
        self.assertEqual(verify_artifact(entry, SECOND), read_plugin(SECOND))
        self.assertEqual(json.loads(samples[2])['theme'], read_plugin(DUNE)['theme'])

    def test_golden_index_and_schema_fields(self):
        def schema(name):
            return json.loads((ROOT / f'schemas/v1/{name}.schema.json').read_bytes())['properties']

        index = read_index(INDEX)
        self.assertEqual(set(index), set(schema('index')))
        self.assertEqual(set(PLATFORMS), set(schema('manifest')['platforms']['items']['enum']))
        for entry in index['plugins']:
            self.assertEqual(set(entry['manifest']), set(schema('manifest')))
            if entry['status'] == 'withdrawn':
                self.assertNotIn('artifact', entry)
                continue
            raw = (SITE / entry['artifact']).read_bytes()
            plugin = verify_artifact(entry, raw)
            self.assertTrue(set(plugin).issubset(schema('plugin')))
            self.assertTrue(all(Host(platform).supports(plugin['manifest']) for platform in PLATFORMS))

    def test_strict_json_and_limits(self):
        for raw in (b'', b'[]', b'\xff', b'\xef\xbb\xbf' + FIRST, b'{"schemaVersion":1,' + FIRST[1:],
                    b'{"nested":{"title":"x","tit\\u006ce":"y"}}', b'{"x":1e400}', b'{"x":NaN}',
                    b'[' * 2000 + b']' * 2000, FIRST + b' ' * PLUGIN_LIMIT):
            with self.subTest(length=len(raw)), self.assertRaises(MarketError):
                read_plugin(raw)
        with self.assertRaisesRegex(MarketError, 'SIZE'):
            read_index(INDEX + b' ' * INDEX_LIMIT)

    def test_reject_privilege_and_type_confusion(self):
        for key, value in (
            ('kind', 'source'), ('kind', 'script'), ('sdkVersion', True), ('sdkVersion', 2),
            ('permissions', ['article.title', 'article.url', 'subscriptions.read']),
            ('permissions', [*CREDIT, 'model.key']), ('permissions', ['theme.apply']),
            ('permissions', BASIC), ('permissions', [*CREDIT, 'article.title']),
            ('platforms', ['ios', 'ios']), ('platforms', ['web']), ('license', 'Proprietary'),
            ('id', 'nul.test'), ('id', '../bad'), ('id', 'abc'), ('id', 'a..b'),
            ('version', '1.01.0'), ('version', '1.0.0-rc'), ('maxHostVersion', '1.0.0'),
            ('dependencies', ['remote']), ('author', 'A\u202eB'), ('name', '  '),
        ):
            plugin = read_plugin(SECOND)
            plugin['manifest'][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(MarketError):
                read_plugin(encode(plugin))
        for extra in ({'script': 'alert(1)'}, {'theme': {'seed': '#123456'}}, {'source': {}},
                      {'installUrl': 'https://example.org/'}, {'schemaVersion': 2}):
            with self.assertRaises(MarketError):
                read_plugin(encode({**read_plugin(FIRST), **extra}))

    def test_only_plain_templates(self):
        for suffix in ('{body}', '{model.apiKey}', '<script>', 'https://example.org/',
                       '{subscriptions}', '{author}', '$' + '{title}', '\r', 'javascript:'):
            plugin = read_plugin(FIRST)
            plugin['share']['template'] += suffix
            with self.subTest(suffix=suffix), self.assertRaises(MarketError):
                read_plugin(encode(plugin))

    def test_theme_boundaries(self):
        for key, value in (('seed', 'red'), ('text', '#ffffff'), ('lineHeight', 0.5),
                           ('fontSize', True), ('fontSize', 100), ('css', 'body{}')):
            plugin = read_plugin(DUNE)
            plugin['theme'][key] = value
            with self.subTest(key=key), self.assertRaises(MarketError):
                read_plugin(encode(plugin))
        self.assertEqual(preview(DUNE, ['theme.apply'], {})['theme']['seed'], '#885032')

    def test_only_consented_article_fields_and_single_substitution(self):
        class GuardedArticle(dict):
            def get(self, key, default=None):
                if key not in ('title', 'url'):
                    raise AssertionError(key)
                return super().get(key, default)

        article = GuardedArticle(SAMPLE, title='{author}')
        self.assertEqual(preview(FIRST, BASIC, article)['text'], '《{author}》\n' + SAMPLE['url'])
        self.assertNotIn('作者', preview(SECOND, CREDIT, {**SAMPLE, 'author': ''})['text'])
        self.assertIn('作者：林舟', preview(SECOND, CREDIT, SAMPLE)['text'])
        with self.assertRaisesRegex(MarketError, 'CONSENT'):
            preview(SECOND, BASIC, article)
        for url in ('file:///test', 'https://user@example.org', 'https://[', 'https://example.org:bad'):
            with self.assertRaises(MarketError):
                preview(FIRST, BASIC, {**SAMPLE, 'url': url})

    def test_reject_unapproved_paths_and_duplicate_versions(self):
        for change in ({'artifact': '../file.json'}, {'artifact': 'https://example.org/file.json'},
                       {'status': 'pending'}, {'status': 'withdrawn'}, {'size': True}, {'sha256': 'invalid'}):
            index = read_index(INDEX)
            index['plugins'][0].update(change)
            with self.subTest(change=change), self.assertRaises(MarketError):
                read_index(encode(index))
        index = read_index(INDEX)
        index['plugins'].append(index['plugins'][0])
        with self.assertRaisesRegex(MarketError, 'DUPLICATE'):
            read_index(encode(index))

    def test_host_compatibility(self):
        manifest = read_plugin(SECOND)['manifest']
        self.assertLess(version('1.2.0'), version('1.10.0'))
        self.assertTrue(Host(version='1.99.9').supports(manifest))
        self.assertFalse(Host(version='2.0.0').supports(manifest))
        self.assertFalse(Host(version='0.9.0').supports(manifest))
        self.assertFalse(Host(sdk=2).supports(manifest))
        self.assertFalse(Host().supports({**manifest, 'platforms': ['ios']}))


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.market = TestMarket(Host())
        self.market.refresh(INDEX)
        self.market.install(BYLINE, '1.0.0', FIRST, allow=BASIC)

    def test_consent_and_integrity_are_atomic(self):
        self.assertEqual(self.market.candidates(BYLINE), ['1.1.0'])
        for raw, allow, code in ((SECOND, [], 'CONSENT'), (FIRST, ['article.author'], 'DIGEST'),
                                 (SECOND[:-1] + b' ', ['article.author'], 'DIGEST')):
            with self.subTest(code=code), self.assertRaisesRegex(MarketError, code):
                self.market.install(BYLINE, '1.1.0', raw, allow=allow)
            self.assertEqual(self.market.active_version(BYLINE), '1.0.0')
            self.assertEqual(self.market.grants(BYLINE), BASIC)
        self.market.install(BYLINE, '1.1.0', SECOND, allow=['article.author'])
        self.assertIn('林舟', self.market.run(BYLINE, SAMPLE)['text'])
        self.market.install(BYLINE, '1.0.0', FIRST, allow=[], rollback=True)
        self.assertEqual(self.market.grants(BYLINE), BASIC)
        with self.assertRaisesRegex(MarketError, 'CONSENT'):
            self.market.install(BYLINE, '1.1.0', SECOND, allow=[])
        self.market.remove(BYLINE)
        with self.assertRaisesRegex(MarketError, 'DISABLED'):
            self.market.run(BYLINE, SAMPLE)

    def test_withdrawal_rollback_and_no_safe_target(self):
        self.market.install(BYLINE, '1.1.0', SECOND, allow=['article.author'])
        index = read_index(INDEX)
        for position in (1, 0):
            entry = index['plugins'][position]
            entry.pop('artifact')
            entry.update(status='withdrawn', reason='演练撤回')
            index['revision'] += 1
            self.market.refresh(encode(index))
            self.assertIsNone(self.market.active_version(BYLINE))
            self.assertEqual(self.market.grants(BYLINE), [])
            if position == 1:
                self.assertEqual(self.market.candidates(BYLINE, rollback=True), ['1.0.0'])
                self.market.install(BYLINE, '1.0.0', FIRST, allow=BASIC, rollback=True)
        self.assertEqual(self.market.candidates(BYLINE, rollback=True), [])
        self.assertEqual(self.market.candidates(BYLINE), [])
        with self.assertRaisesRegex(MarketError, 'STALE'):
            self.market.refresh(INDEX)
        revived = read_index(INDEX)
        revived['revision'] = index['revision'] + 1
        with self.assertRaisesRegex(MarketError, 'WITHDRAWN'):
            self.market.refresh(encode(revived))
        self.assertIsNone(self.market.active_version(BYLINE))

    def test_incomplete_stale_and_swapped_snapshots_keep_verified_copy(self):
        earlier = read_index(INDEX)
        for change in ('omit', 'swap', 'channel', 'stale', 'revision'):
            index = deepcopy(earlier)
            index['revision'] += 1
            if change == 'omit':
                index['plugins'].pop()
            elif change == 'swap':
                index['plugins'][0]['sha256'] = digest(SECOND)
            elif change == 'channel':
                index['channel'] = 'local'
            elif change == 'stale':
                index['revision'] = 1
            else:
                index['revision'] -= 1
                index['plugins'][0]['reason'] = '不一致'
            with self.subTest(change=change), self.assertRaises(MarketError):
                self.market.refresh(encode(index))
            self.assertIn(SAMPLE['title'], self.market.run(BYLINE, SAMPLE)['text'])
            with self.assertRaisesRegex(MarketError, 'OFFLINE'):
                self.market.candidates(BYLINE)
        self.market.refresh(INDEX)
        self.assertEqual(self.market.candidates(BYLINE), ['1.1.0'])

    def test_never_install_withdrawn_or_incompatible(self):
        with self.assertRaisesRegex(MarketError, 'UNAVAILABLE'):
            self.market.install(BYLINE, '1.2.0', SECOND, allow=CREDIT)
        market = TestMarket(Host(version='2.0.0'))
        market.refresh(INDEX)
        self.assertEqual(market.candidates(BYLINE), [])
        with self.assertRaisesRegex(MarketError, 'UNAVAILABLE'):
            market.install(BYLINE, '1.1.0', SECOND, allow=CREDIT)
