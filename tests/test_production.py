from __future__ import annotations

import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import mkdtemp
from unittest.mock import patch

from market.contract import MarketError, digest, encode, read_index
from market.production import build_production, candidate_package
from market.registry import (
    PRODUCTION_REGISTRY,
    PRODUCTION_SITE,
    ROOT,
    Registry,
    append_review,
    init_lab,
)
from market.session import reconcile

CANDIDATE = ROOT / 'candidates/tidetrace.citation/plugin.json'
DEMO = ROOT / 'site/artifacts/demo.brief/1.0.0.json'
RAW = CANDIDATE.read_bytes()
SHA256 = digest(RAW)
EVIDENCE = 'https://github.com/KnowAndShare-Dev/TideTrace-Plugins/actions/runs/12345'


def event(action, actor, sha256=SHA256):
    return {
        'action': action,
        'actor': actor,
        'reason': '合成生产协议测试，不构成真实审批。',
        'sha256': sha256,
        'evidence': EVIDENCE,
    }


def cli(*arguments, success=True):
    result = subprocess.run(
        [sys.executable, '-B', '-m', 'market', *map(str, arguments)],
        cwd=ROOT, capture_output=True, encoding='utf-8', timeout=10, check=False,
    )
    if result.returncode != (0 if success else 2):
        raise AssertionError((result.stdout, result.stderr))
    return json.loads(result.stdout) if success else result.stderr


class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.workspace = Path(mkdtemp(prefix='tidetrace-production-'))
        self.registry_path = self.workspace / 'registry'
        self.site_path = self.workspace / 'site'
        init_lab(self.registry_path, 'production')

    def submit(self):
        return append_review(self.registry_path, event('submit', 'candidate-import'), RAW, 'production')

    def approve(self):
        self.submit()
        return append_review(self.registry_path, event('approve', 'maintainer'), None, 'production')

    def test_checked_in_production_is_empty_and_candidate_is_pending(self):
        registry = Registry.load(PRODUCTION_REGISTRY, 'production')
        index = registry.verify_site(PRODUCTION_SITE)
        self.assertEqual(index, {'schemaVersion': 1, 'channel': 'production', 'revision': 1, 'plugins': []})
        self.assertEqual(registry.events, [])
        output = candidate_package(CANDIDATE, self.workspace / 'candidate')
        self.assertEqual(output['status'], 'pending-review')
        self.assertEqual(output['sha256'], SHA256)
        self.assertEqual((self.workspace / 'candidate/artifact.json').read_bytes(), RAW)
        self.assertEqual((self.workspace / 'candidate/SHA256SUMS.txt').read_text().split()[0], SHA256)
        self.assertNotIn('demo.', json.dumps(output))
        self.assertEqual(Registry.load(PRODUCTION_REGISTRY, 'production').events, [])

    def test_approval_binds_review_digest_and_withdrawal_is_permanent(self):
        index = self.approve()
        entry = index['plugins'][0]
        self.assertEqual(index['revision'], 3)
        self.assertEqual(entry['review']['revision'], 2)
        self.assertEqual(entry['review']['action'], 'approved')
        self.assertEqual(entry['review']['sha256'], SHA256)
        self.assertEqual(entry['review']['evidence'], EVIDENCE)
        registry = Registry.load(self.registry_path, 'production')
        result = build_production(registry, self.site_path)
        self.assertEqual(result['approved'], 1)
        registry.verify_site(self.site_path)
        withdrawn = append_review(
            self.registry_path, event('withdraw', 'maintainer'), None, 'production',
        )
        entry = withdrawn['plugins'][0]
        self.assertEqual(entry['status'], 'withdrawn')
        self.assertNotIn('artifact', entry)
        self.assertEqual(entry['review']['action'], 'withdrawn')
        with self.assertRaisesRegex(MarketError, 'REVIEW'):
            append_review(self.registry_path, event('approve', 'maintainer'), None, 'production')
        with self.assertRaisesRegex(MarketError, 'SWAP'):
            append_review(self.registry_path, event('submit', 'candidate-import', digest(RAW + b' ')),
                          RAW + b' ', 'production')

    def test_review_evidence_rejects_empty_url_components_before_withdrawal(self):
        approved = self.approve()
        base = 'https://example.invalid/reviews/synthetic'
        withdrawal = event('withdraw', 'maintainer')
        for evidence in (base + '?', base + '#', base + '?#', base + '?ref=1', base + '#note',
                         'https://@example.invalid/reviews/synthetic'):
            with self.subTest(evidence=evidence):
                changed = deepcopy(approved)
                changed['plugins'][0]['review']['evidence'] = evidence
                with self.assertRaisesRegex(MarketError, 'EVIDENCE'):
                    read_index(encode(changed), 'production')
                with self.assertRaisesRegex(MarketError, 'EVIDENCE'):
                    append_review(self.registry_path, {**withdrawal, 'evidence': evidence}, None, 'production')
        self.assertEqual(Registry.load(self.registry_path, 'production').snapshot(), approved)
        withdrawal['evidence'] = base + '/note@2%3F%23'
        withdrawn = append_review(self.registry_path, withdrawal, None, 'production')
        reconcile(approved, withdrawn)
        self.assertEqual(withdrawn['plugins'][0]['status'], 'withdrawn')

    def test_withdrawal_must_follow_approval_and_known_history(self):
        approved = self.approve()
        withdrawn = append_review(
            self.registry_path, event('withdraw', 'maintainer'), None, 'production',
        )
        reconcile(approved, withdrawn)
        for revision in (1, 2):
            changed = deepcopy(withdrawn)
            changed['plugins'][0]['review']['revision'] = revision
            with self.subTest(revision=revision), self.assertRaisesRegex(MarketError, 'REVIEW'):
                reconcile(approved, read_index(encode(changed), 'production'))

        later = {**approved, 'revision': 5}
        skipped = deepcopy(withdrawn)
        skipped['revision'] = 7
        reconcile(approved, skipped)
        skipped['plugins'][0]['review']['revision'] = 4
        with self.assertRaisesRegex(MarketError, 'REVIEW'):
            reconcile(later, skipped)
        skipped['plugins'][0]['review']['revision'] = 5
        reconcile(later, skipped)

    def test_demo_is_rejected_before_production_submission_or_candidate_output(self):
        raw = DEMO.read_bytes()
        with self.assertRaisesRegex(MarketError, 'ID'):
            append_review(self.registry_path, event('submit', 'author', digest(raw)), raw, 'production')
        self.assertEqual(Registry.load(self.registry_path, 'production').events, [])
        self.assertFalse((self.registry_path / 'sources' / f'{digest(raw)}.json').exists())
        with self.assertRaisesRegex(MarketError, 'ID'):
            candidate_package(DEMO, self.workspace / 'candidate')
        self.assertFalse((self.workspace / 'candidate').exists())

    def test_demo_is_test_only_even_in_a_production_snapshot(self):
        self.approve()
        registry = Registry.load(self.registry_path, 'production')
        entry = next(iter(registry.entries.values()))
        entry['manifest']['id'] = 'demo.brief'
        entry['artifact'] = 'artifacts/demo.brief/1.0.0.json'
        with self.assertRaisesRegex(MarketError, 'ID'):
            build_production(registry, self.site_path)
        self.assertFalse(self.site_path.exists())
        entry.pop('artifact')
        entry['status'] = entry['review']['action'] = 'withdrawn'
        with self.assertRaisesRegex(MarketError, 'ID'):
            registry.snapshot()
        self.assertEqual(Registry.load().report(DEMO.read_bytes())['id'], 'demo.brief')

    def test_review_is_required_and_cannot_be_rewritten(self):
        index = self.approve()
        malformed = read_index(encode(index), 'production')
        for key, value in (
            ('sha256', '0' * 64), ('action', 'withdrawn'), ('evidence', 'http://example.org/review'),
            ('reason', '另一个原因'), ('revision', 99),
            ('evidence', 'https://example.org/review bad'),
        ):
            changed = read_index(encode(index), 'production')
            changed['plugins'][0]['review'][key] = value
            with self.subTest(key=key), self.assertRaises(MarketError):
                read_index(encode(changed), 'production')
        del malformed['plugins'][0]['review']
        with self.assertRaisesRegex(MarketError, 'SHAPE'):
            read_index(encode(malformed), 'production')
        with self.assertRaisesRegex(MarketError, 'CHANNEL'):
            read_index(encode(index))
        test_copy = read_index(encode(index), 'production')
        test_copy['channel'] = 'test'
        with self.assertRaisesRegex(MarketError, 'REVIEW'):
            read_index(encode(test_copy))
        changed = read_index(encode(index), 'production')
        changed['revision'] += 1
        changed['plugins'][0]['review']['actor'] = 'someone-else'
        with self.assertRaisesRegex(MarketError, 'REVIEW'):
            reconcile(index, changed)
        duplicate = read_index(encode(index), 'production')
        duplicate['plugins'].append(deepcopy(duplicate['plugins'][0]))
        duplicate['plugins'][1]['manifest']['version'] = '1.0.1'
        duplicate['plugins'][1]['artifact'] = 'artifacts/tidetrace.citation/1.0.1.json'
        with self.assertRaisesRegex(MarketError, 'REVIEW'):
            read_index(encode(duplicate), 'production')

    def test_interrupted_build_does_not_expose_partial_index(self):
        self.approve()
        registry = Registry.load(self.registry_path, 'production')
        from market.files import write_new

        def interrupted(path, raw):
            if path.name == '1.0.0.json':
                raise OSError('simulated interruption')
            write_new(path, raw)

        with patch('market.production.write_new', side_effect=interrupted), self.assertRaises(OSError):
            build_production(registry, self.site_path)
        self.assertFalse((self.site_path / 'index.json').exists())
        self.assertTrue((self.site_path / 'reviews.json').exists())

    def test_cli_candidate_review_build_and_verify(self):
        candidate = self.workspace / 'candidate'
        report = cli('candidate', CANDIDATE, '--out', candidate)
        self.assertEqual(report['status'], 'pending-review')
        for action, actor, target in (
            ('submit', 'candidate-import', CANDIDATE),
            ('approve', 'maintainer', SHA256),
        ):
            cli('production', action, target, '--registry', self.registry_path,
                '--actor', actor, '--reason', '合成流程测试', '--evidence', EVIDENCE)
        built = cli('production', 'build', '--registry', self.registry_path, '--out', self.site_path)
        self.assertEqual(built['approved'], 1)
        verified = cli('production', 'verify', '--registry', self.registry_path, '--site', self.site_path)
        self.assertEqual(verified['versions'], 1)
        history = cli('production', 'history', '--registry', self.registry_path)
        self.assertEqual([entry['action'] for entry in history['events']], ['submit', 'approve'])
        self.assertIn('EVIDENCE', cli('production', 'approve', SHA256, '--registry', self.registry_path,
                                    '--actor', 'maintainer', '--reason', '无效证据',
                                    '--evidence', 'http://example.org/review', success=False))


if __name__ == '__main__':
    unittest.main()
