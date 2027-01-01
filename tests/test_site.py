from __future__ import annotations

import http.client
import json
import unittest
from pathlib import Path
from tempfile import mkdtemp
from threading import Thread
from unittest.mock import patch

from market.contract import MarketError, digest, encode, read_index
from market.files import write_new
from market.fixtures import export_fixtures
from market.registry import SITE, Registry
from market.site import PAGES, build, server


class SiteTests(unittest.TestCase):
    def test_host_fixture_report_has_verified_paths_and_historical_states(self):
        output = Path(mkdtemp(prefix='tidetrace-host-')) / 'fixtures'
        result = export_fixtures(output)
        raw = (output / 'cases.json').read_bytes()
        self.assertEqual(result['sha256'], digest(raw))
        report = json.loads(raw)
        self.assertEqual(report['revisionSequence'], [2, 4, 5, 6, 8, 9])
        self.assertEqual(report['indexSha256'], digest((SITE / 'index.json').read_bytes()))
        self.assertEqual(len(report['checks']), 5)
        for name, expected in report['sha256'].items():
            self.assertEqual(digest((output / name).read_bytes()), expected)
        for case in report['checks']:
            self.assertEqual(case['afterRollback'], '1.1.0')
            self.assertNotIn('作者', case['withoutAuthor'])

    def test_interruption_never_exposes_partial_index(self):
        output = Path(mkdtemp(prefix='tidetrace-interrupted-')) / 'public'

        def interrupted(path, raw):
            if path.name == '1.1.0.json':
                raise OSError('simulated write failure')
            write_new(path, raw)

        with patch('market.site.write_new', side_effect=interrupted), self.assertRaises(OSError):
            build(Registry.load(), output)
        self.assertFalse((output / 'index.json').exists())
        self.assertTrue((output / 'index.html').exists())

    def test_static_output_reproducible_and_verified(self):
        output = Path(mkdtemp(prefix='tidetrace-site-')) / 'public'
        registry = Registry.load()
        result = build(registry, output)
        self.assertEqual(result['files'], len(PAGES) + 6)
        self.assertEqual((output / 'index.json').read_bytes(), (SITE / 'index.json').read_bytes())
        for name in PAGES:
            self.assertEqual((output / name).read_bytes(), (SITE / name).read_bytes())
        with self.assertRaises(FileExistsError):
            build(registry, output)
        write_new(output / 'artifacts/demo.byline/1.2.0.json', b'{}')
        with self.assertRaisesRegex(MarketError, 'EXTRA'):
            registry.verify_site(output)

    def test_tamper_detected_with_index_or_artifact_replacement(self):
        output = Path(mkdtemp(prefix='tidetrace-site-')) / 'public'
        registry = Registry.load()
        build(registry, output)
        path = output / 'index.json'
        original = path.read_bytes()
        index = read_index(original)
        index['revision'] -= 1
        path.write_bytes(encode(index))
        with self.assertRaisesRegex(MarketError, 'INDEX'):
            registry.verify_site(output)
        path.write_bytes(original)
        artifact = output / index['plugins'][0]['artifact']
        artifact.write_bytes(artifact.read_bytes() + b' ')
        with self.assertRaisesRegex(MarketError, 'DIGEST'):
            registry.verify_site(output)
        with self.assertRaisesRegex(MarketError, 'DIGEST'):
            server(output, 0)

    def test_loopback_allowlist_and_response_headers(self):
        with server(SITE, 0) as listener:
            runner = Thread(target=listener.serve_forever, daemon=True)
            runner.start()
            try:
                for path, status in (
                    ('/', 200), ('/?id=demo.dune', 200), ('/index.json', 200), ('/market.mjs', 200),
                    ('/artifacts/demo.byline/1.0.0.json', 200), ('/artifacts/demo.byline/1.2.0.json', 404),
                    ('/registry/reviews.json', 404), ('/../AGENTS.md', 404), ('/.git/config', 404),
                ):
                    connection = http.client.HTTPConnection(*listener.server_address, timeout=3)
                    connection.request('GET', path)
                    response = connection.getresponse()
                    self.assertEqual(response.status, status, path)
                    if status == 200:
                        self.assertEqual(response.getheader('Cache-Control'), 'no-store')
                        self.assertEqual(response.getheader('X-Content-Type-Options'), 'nosniff')
                        self.assertTrue(response.read())
                    connection.close()
                connection = http.client.HTTPConnection(*listener.server_address, timeout=3)
                connection.request('GET', '/', headers={'Host': 'example.org'})
                self.assertEqual(connection.getresponse().status, 403)
                connection.close()
            finally:
                listener.shutdown()
                runner.join(timeout=3)
