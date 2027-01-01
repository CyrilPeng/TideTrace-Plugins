import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import {
  compareVersions, indexLimit, locationId, platforms, readIndex, reconcile, selectedVersion,
  shareExample, supports, validVersion, verifyArtifact,
} from '../site/contract.mjs';

const load = path => readFileSync(new URL('../site/' + path, import.meta.url));
const index = load('index.json');
const encode = value => Buffer.from(JSON.stringify(value));
const versions = readIndex(index).groups.get('demo.byline');
const byline = versions.find(entry => entry.manifest.version === '1.1.0');
const dune = readIndex(index).groups.get('demo.dune')[0];

function override(entry, change) {
  const plugin = JSON.parse(load(entry.artifact));
  change(plugin);
  const bytes = encode(plugin);
  const sha256 = createHash('sha256').update(bytes).digest('hex');
  return verifyArtifact({ ...entry, size: bytes.length, sha256 }, bytes);
}

test('all active declarations verify and revoked releases have no artifact', async () => {
  const directory = readIndex(index);
  assert.equal(directory.revision, 15);
  assert.equal(directory.groups.size, 4);
  for (const entries of directory.groups.values()) {
    for (const entry of entries) {
      if (entry.status === 'withdrawn') {
        assert.equal(entry.artifact, undefined);
        await assert.rejects(verifyArtifact(entry, Buffer.alloc(1)), /撤回/);
      } else {
        const result = await verifyArtifact(entry, load(entry.artifact));
        assert.deepEqual(result.manifest, entry.manifest);
        for (const platform of platforms.keys()) assert.ok(supports(result.manifest, platform, '1.0.0'));
      }
    }
  }
});

test('version selection compares numbers, excludes revoked and incompatible releases', () => {
  assert.deepEqual(versions.map(entry => entry.manifest.version), ['1.2.0', '1.1.0', '1.0.0']);
  assert.ok(compareVersions('1.10.0', '1.9.1') > 0);
  for (const invalid of ['1', '1.01.1', '1.0.0\n', '1.0.0-alpha', '1.0.10000', 1]) {
    assert.equal(validVersion(invalid), false);
  }
  assert.equal(selectedVersion(versions, 'ios', '1.0.0'), byline);
  const changed = structuredClone(versions);
  changed[1].manifest.platforms = ['linux'];
  assert.equal(selectedVersion(changed, 'ios', '1.0.0').manifest.version, '1.0.0');
  assert.equal(supports(byline.manifest, 'windows', '2.0.0'), false);
  assert.equal(supports(byline.manifest, 'windows', '1.0.0', 2), false);
  assert.equal(supports(byline.manifest, 'web', '1.0.0'), false);
});

test('reject stale channels, malformed inputs, duplicates and unauthorized paths', () => {
  const changes = [
    snapshot => { snapshot.channel = 'production'; },
    snapshot => { snapshot.revision = 0; },
    snapshot => { snapshot.schemaVersion = 2; },
    snapshot => { snapshot.plugins.push(snapshot.plugins[0]); },
    snapshot => { snapshot.plugins[0].status = 'pending'; },
    snapshot => { snapshot.plugins[0].size = 65537; },
    snapshot => { snapshot.plugins[0].manifest.permissions.push('model.key'); },
    snapshot => { snapshot.plugins[0].manifest.script = 'run()'; },
    snapshot => { snapshot.plugins[0].manifest.kind = 'source'; },
    snapshot => { snapshot.plugins[0].manifest.name = 'bad\u202e'; },
    snapshot => { snapshot.plugins[0].manifest.sdkVersion = 2; },
    snapshot => { snapshot.plugins[0].artifact = 'https://example.org/evil'; },
    snapshot => { snapshot.plugins[2].artifact = 'artifacts/demo.byline/1.2.0.json'; },
  ];
  for (const change of changes) {
    const snapshot = JSON.parse(index);
    change(snapshot);
    assert.throws(() => readIndex(encode(snapshot)));
  }
  assert.throws(() => readIndex(Buffer.alloc(indexLimit + 1)));
  assert.throws(() => readIndex(Buffer.from('{"schemaVersion":1,' + index.toString().slice(1))), /重复/);
  assert.throws(() => readIndex(Buffer.from(index.toString().replace('"name":', '"n\\u0061me":"x","name":'))), /重复/);
  assert.throws(() => readIndex(Buffer.concat([Buffer.from([239, 187, 191]), index])));
});

test('verify raw bytes before accepting narrowly scoped declarations', async () => {
  const changed = load(byline.artifact);
  changed[0] = 0;
  await assert.rejects(verifyArtifact(byline, changed), /SHA-256/);
  await assert.rejects(verifyArtifact(byline, changed.subarray(1)), /大小/);
  await assert.rejects(override(byline, plugin => { plugin.manifest.name = '不同名称'; }), /清单/);
  await assert.rejects(override(byline, plugin => { plugin.source = {}; }));
  await assert.rejects(override(byline, plugin => { plugin.share.template = '{title}{url}'; }));
  for (const suffix of ['{secret}', '<b>', '{article.body}', 'https://example.org', '\r', 'javascript:']) {
    await assert.rejects(override(byline, plugin => { plugin.share.template += suffix; }));
  }
  for (const theme of [{ fontSize: 33 }, { text: '#FFFFFE' }, { lineHeight: null },
    { seed: 'red' }, { css: 'display:none' }]) {
    await assert.rejects(override(dune, plugin => { Object.assign(plugin.theme, theme); }));
  }
});

test('share text is restricted to the synthetic sample and omits missing credit', async () => {
  const plugin = await verifyArtifact(byline, load(byline.artifact));
  assert.equal(shareExample(plugin.share.template, false), '《潮汐间的灯塔》\n作者：林舟\nhttps://example.org/reading/tides');
  assert.equal(shareExample(plugin.share.template, true), '《潮汐间的灯塔》\nhttps://example.org/reading/tides');
});

test('share links only resolve one ID', () => {
  assert.equal(locationId(''), null);
  assert.equal(locationId('?id=demo.byline'), 'demo.byline');
  for (const query of ['?id=../../file', '?id=test', '?id=demo.dune&url=x', '?id=a.b&id=b.c', '?version=1']) {
    assert.throws(() => locationId(query));
  }
});

test('refresh rejects rollback, same-version replacement and revoked restoration', () => {
  const original = readIndex(index);
  const same = readIndex(index);
  reconcile(original, same);
  same.groups.get('demo.byline')[1].reason = '同批次修改';
  assert.throws(() => reconcile(original, same));
  const replacement = readIndex(index);
  replacement.revision += 1;
  replacement.groups.get('demo.byline')[1].sha256 = '0'.repeat(64);
  assert.throws(() => reconcile(original, replacement), /换包/);
  const snapshot = JSON.parse(index);
  snapshot.revision += 1;
  snapshot.plugins[1].status = 'withdrawn';
  delete snapshot.plugins[1].artifact;
  const withdrawn = readIndex(encode(snapshot));
  reconcile(original, withdrawn);
  assert.throws(() => reconcile(withdrawn, original), /倒退/);
  const revived = readIndex(index);
  revived.revision += 2;
  assert.throws(() => reconcile(withdrawn, revived), /撤回/);
});
