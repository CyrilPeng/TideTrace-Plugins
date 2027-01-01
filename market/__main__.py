from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .contract import (
    LICENSES,
    PERMISSIONS,
    PLATFORMS,
    MarketError,
    digest,
    encode,
    plugin_id,
    read_plugin,
    require,
)
from .files import pack, project, write_new
from .fixtures import export_fixtures
from .production import build_production, candidate_package
from .registry import (
    PRODUCTION_REGISTRY,
    PRODUCTION_SITE,
    REGISTRY,
    ROOT,
    SITE,
    Registry,
    append_review,
    init_lab,
)
from .session import SAMPLE, Host, permission_delta, preview
from .site import build, server


def host_args(command: argparse.ArgumentParser) -> None:
    command.add_argument('--platform', choices=PLATFORMS, default='windows')
    command.add_argument('--host', default='1.0.0', help='宿主版本')
    command.add_argument('--sdk', type=int, default=1)


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog='python -m market', description='潮迹插件市场 · 测试与受控生产工具')
    commands = cli.add_subparsers(dest='command', required=True)
    create = commands.add_parser('create', help='在新目录创建本地测试项目')
    create.add_argument('kind', choices=('theme', 'share'))
    create.add_argument('directory', type=Path)
    create.add_argument('--id', required=True, type=plugin_id)
    create.add_argument('--author', required=True)
    create.add_argument('--license', required=True, choices=LICENSES)
    create.add_argument('--name', required=True)
    for name, help_text in (
        ('check', '核验结构、兼容性及与市场旧版的权限差异'),
        ('preview', '授权后用两篇合成文章演练，不发送数据'),
        ('pack', '导出确定性本地项目 ZIP'),
        ('unpack', '校验本地项目 ZIP 并导出 JSON'),
        ('submit', '准备一份本地 PR 投稿文件'),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument('project', type=Path)
        if name in ('check', 'preview'):
            host_args(command)
        if name in ('pack', 'unpack', 'submit'):
            command.add_argument('--out', type=Path, required=True)
        if name == 'preview':
            command.add_argument('--allow', action='append', default=[], choices=PERMISSIONS, help='逐项同意')
            command.add_argument('--test-only', action='store_true', help='确认仅在离线合成样例中使用')
        if name == 'submit':
            command.add_argument('--confirm-source', action='store_true', help='确认源码、许可和署名可供审阅')
    diff = commands.add_parser('diff', help='对比两个版本的权限和内容差异')
    diff.add_argument('before', type=Path)
    diff.add_argument('after', type=Path)
    candidate = commands.add_parser('candidate', help='生成可复现的生产候选包，不代表批准')
    candidate.add_argument('project', type=Path)
    candidate.add_argument('--out', type=Path, required=True)
    lab = commands.add_parser('init-lab', help='初始化独立模拟审核目录')
    lab.add_argument('directory', type=Path)
    review = commands.add_parser('review', help='追加本地审核事件')
    review.add_argument('directory', type=Path)
    review.add_argument('action', choices=('submit', 'return', 'approve', 'withdraw'))
    review.add_argument('target', help='submit 指定项目路径，其他操作指定完整摘要')
    review.add_argument('--actor', required=True)
    review.add_argument('--reason', required=True)
    history = commands.add_parser('history', help='重放审核记录，含退修与撤回')
    history.add_argument('--registry', type=Path, default=REGISTRY)
    history.add_argument('--id', type=plugin_id)
    verify = commands.add_parser('verify', help='审计索引、源码、撤回和可选投稿目录')
    verify.add_argument('--registry', type=Path, default=REGISTRY)
    verify.add_argument('--site', type=Path, default=SITE)
    verify.add_argument('--inbox', type=Path, default=ROOT / 'inbox')
    verify.add_argument('--baseline', type=Path, help='可信基线审核目录，拒绝改写历史')
    listing = commands.add_parser('list', help='按宿主能力发现兼容且模拟通过的版本')
    listing.add_argument('--registry', type=Path, default=REGISTRY)
    listing.add_argument('--kind', choices=('theme', 'share'))
    host_args(listing)
    website = commands.add_parser('build', help='向全新目录生成静态测试站')
    website.add_argument('--registry', type=Path, default=REGISTRY)
    website.add_argument('--out', type=Path, required=True)
    fixtures = commands.add_parser('fixtures', help='重放合成授权、撤回、回退并导出离线宿主用例')
    fixtures.add_argument('--out', type=Path, required=True)
    fixtures.add_argument('--test-only', action='store_true', required=True, help='确认在隔离环境演练合成授权')
    serve = commands.add_parser('serve', help='仅在本机提供静态测试站')
    serve.add_argument('--site', type=Path, default=SITE)
    serve.add_argument('--port', type=int, default=8765)
    production = commands.add_parser('production', help='需要真实审核证据的生产账本和静态索引工具')
    production_commands = production.add_subparsers(dest='production_command', required=True)
    for action in ('submit', 'return', 'approve', 'withdraw'):
        command = production_commands.add_parser(action, help=f'追加生产 {action} 事件')
        command.add_argument('target', help='submit 指定候选 JSON，其他操作指定完整摘要')
        command.add_argument('--actor', required=True, help='真实提交人或发布操作者标签')
        command.add_argument('--reason', required=True)
        command.add_argument('--evidence', required=True, help='可公开核验的 HTTPS 审核证据')
        command.add_argument('--registry', type=Path, default=PRODUCTION_REGISTRY)
    production_build = production_commands.add_parser('build', help='生成生产索引、公开账本和审计源码')
    production_build.add_argument('--registry', type=Path, default=PRODUCTION_REGISTRY)
    production_build.add_argument('--out', type=Path, required=True)
    production_verify = production_commands.add_parser('verify', help='重放生产账本并核验静态输出')
    production_verify.add_argument('--registry', type=Path, default=PRODUCTION_REGISTRY)
    production_verify.add_argument('--site', type=Path, default=PRODUCTION_SITE)
    production_verify.add_argument('--baseline', type=Path)
    production_history = production_commands.add_parser('history', help='列出生产审核事件')
    production_history.add_argument('--registry', type=Path, default=PRODUCTION_REGISTRY)
    return cli


def create_project(args: argparse.Namespace) -> dict:
    share = args.kind == 'share'
    manifest = {
        'id': args.id, 'version': '1.0.0', 'name': args.name,
        'description': '分享标题和原文链接。' if share else '杏色纸面与深色正文。',
        'author': args.author, 'license': args.license, 'kind': args.kind, 'sdkVersion': 1,
        'minHostVersion': '1.0.0', 'maxHostVersion': '2.0.0', 'platforms': list(PLATFORMS),
        'permissions': ['article.title', 'article.url'] if share else ['theme.apply'],
        'changes': '首个本地测试版本。',
    }
    payload = {'template': '{title}\n{url}'} if share else {
        'seed': '#885032', 'background': '#FFF5E5', 'text': '#392B24', 'fontSize': 18, 'lineHeight': 1.8,
    }
    raw = encode({'schemaVersion': 1, 'manifest': manifest, args.kind: payload})
    read_plugin(raw)
    require(not args.directory.exists(), 'PATH', 'directory', '目标目录已存在')
    path = args.directory / 'plugin.json'
    write_new(path, raw)
    return {'project': str(path), 'sha256': digest(raw), 'status': 'local-unreviewed'}


def diff_projects(before: Path, after: Path) -> dict:
    earlier = read_plugin(project(before))
    later = read_plugin(project(after))
    original, updated = earlier['manifest'], later['manifest']
    require(original['id'] == updated['id'] and original['kind'] == updated['kind'],
            'KIND', 'manifest', '请比较同一插件的两个版本')
    kind = original['kind']
    return {
        'id': original['id'], 'permissions': permission_delta(original['permissions'], updated['permissions']),
        'manifest': {key: [value, updated[key]] for key, value in original.items() if updated[key] != value},
        kind: [earlier[kind], later[kind]] if earlier[kind] != later[kind] else [],
    }


def author_command(args: argparse.Namespace) -> dict:
    raw = project(args.project)
    sha256 = digest(raw)
    if args.command in ('pack', 'unpack'):
        packing = args.command == 'pack'
        require(packing or args.project.suffix == '.zip', 'PATH', 'project', '请指定 ZIP')
        suffix = '.zip' if packing else '.json'
        require(args.out.suffix == suffix, 'PATH', 'out', f'输出文件应使用 {suffix} 后缀')
        write_new(args.out, pack(raw) if packing else raw)
        return {'file': str(args.out), 'sha256': sha256, 'status': 'local-unreviewed'}
    if args.command == 'submit':
        require(args.confirm_source, 'CONSENT', 'confirm-source', '请确认作者、源码及开放许可')
        registry = Registry.load()
        registry.apply({'action': 'submit', 'actor': 'pr-author', 'reason': '离线预检', 'sha256': sha256}, raw)
        path = args.out / f'{sha256}.json'
        write_new(path, raw)
        return {**registry.report(raw), 'file': str(path), 'status': 'prepared-only'}
    host = Host(args.platform, args.host, args.sdk)
    require(host.supports(read_plugin(raw)['manifest']), 'INCOMPATIBLE', 'host', '请核对平台、宿主版本和 SDK')
    if args.command == 'check':
        return {**Registry.load().report(raw), 'compatible': True}
    require(args.test_only, 'CONSENT', 'test-only', '请明确同意在本机演练')
    result = preview(raw, args.allow, SAMPLE)
    if 'text' in result:
        result['withoutAuthor'] = preview(raw, args.allow, {**SAMPLE, 'author': None})['text']
    return {'channel': 'test', 'result': result}


def registry_command(args: argparse.Namespace) -> dict:
    registry = Registry.load(args.registry)
    if args.command == 'build':
        return build(registry, args.out)
    if args.command == 'verify':
        if args.baseline:
            baseline = Registry.load(args.baseline)
            require(registry.events[:len(baseline.events)] == baseline.events,
                    'HISTORY', 'reviews', '禁止重写历史审核事件')
        index = registry.verify_site(args.site)
        return {'revision': index['revision'], 'versions': len(index['plugins']),
                'pending': len(registry.pending), 'submissions': registry.verify_inbox(args.inbox)}
    if args.command == 'history':
        events = []
        for number, event in enumerate(registry.events, start=1):
            manifest = read_plugin(registry.sources[event['sha256']])['manifest']
            if not args.id or manifest['id'] == args.id:
                events.append({'revision': number, 'id': manifest['id'], 'version': manifest['version'], **event})
        return {'channel': 'test', 'events': events}
    host = Host(args.platform, args.host, args.sdk)
    available = []
    for entry in registry.entries.values():
        manifest = entry['manifest']
        if args.kind and args.kind != manifest['kind']:
            continue
        if entry['status'] == 'approved' and host.supports(manifest):
            available.append(manifest)
    return {'channel': 'test', 'plugins': available}


def production_command(args: argparse.Namespace) -> dict:
    registry = Registry.load(args.registry, 'production')
    command = args.production_command
    if command == 'build':
        return build_production(registry, args.out)
    if command == 'verify':
        if args.baseline:
            baseline = Registry.load(args.baseline, 'production')
            require(registry.events[:len(baseline.events)] == baseline.events,
                    'HISTORY', 'reviews', '禁止重写生产审核历史')
        index = registry.verify_site(args.site)
        return {'channel': 'production', 'revision': index['revision'],
                'versions': len(index['plugins']), 'pending': len(registry.pending)}
    if command == 'history':
        return {'channel': 'production', 'events': [
            {'revision': number, **event} for number, event in enumerate(registry.events, start=1)
        ]}
    raw = project(Path(args.target)) if command == 'submit' else None
    event = {
        'action': command, 'sha256': digest(raw) if raw is not None else args.target,
        'actor': args.actor, 'reason': args.reason, 'evidence': args.evidence,
    }
    snapshot = append_review(args.registry, event, raw, channel='production')
    return {'channel': 'production', 'revision': snapshot['revision'], **event}


def execute(args: argparse.Namespace) -> dict:
    if args.command == 'fixtures':
        return export_fixtures(args.out)
    if args.command == 'create':
        return create_project(args)
    if args.command == 'diff':
        return diff_projects(args.before, args.after)
    if args.command == 'candidate':
        return candidate_package(args.project, args.out)
    if args.command == 'init-lab':
        init_lab(args.directory)
        return {'directory': str(args.directory), 'channel': 'test'}
    if args.command == 'review':
        raw = project(Path(args.target)) if args.action == 'submit' else None
        sha256 = digest(raw) if raw is not None else args.target
        event = {'action': args.action, 'sha256': sha256, 'actor': args.actor, 'reason': args.reason}
        snapshot = append_review(args.directory, event, raw)
        return {'revision': snapshot['revision'], 'channel': 'test', **event}
    if args.command == 'serve':
        if args.site.resolve() == SITE.resolve():
            Registry.load().verify_site(args.site)
        with server(args.site, args.port) as listener:
            print(f'测试市场 http://127.0.0.1:{listener.server_port}/', flush=True)
            listener.serve_forever()
    if args.command in ('check', 'preview', 'pack', 'unpack', 'submit'):
        return author_command(args)
    if args.command == 'production':
        return production_command(args)
    return registry_command(args)


def main() -> int:
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding='utf-8')
    if not sys.stderr.isatty():
        sys.stderr.reconfigure(encoding='utf-8')
    args = parser().parse_args()
    try:
        print(json.dumps(execute(args), indent=2, ensure_ascii=False))
    except MarketError as error:
        print(str(error), file=sys.stderr)
        return 2
    except OSError as error:
        print(f'IO · {error.strerror} · 请核对路径、权限或正在进行的操作', file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
