from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from market.registry import SITE
from market.site import server


def check_width(page, width: int) -> None:
    page.set_viewport_size({'width': width, 'height': 740})
    overflow = page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
    assert overflow <= 1, (width, overflow)
    for target in page.locator('dialog[open], .card, .host-controls, .bar').all():
        assert target.evaluate('item => item.scrollWidth <= item.clientWidth + 1'), (width, target)


def allow(page) -> None:
    for box in page.locator('#permissions input').all():
        box.check()
    page.locator('#agreement').check()
    page.locator('#apply').click()


def exercise(page, origin: str) -> None:
    failures = []
    page.on('pageerror', lambda error: failures.append(str(error)))
    page.on('request', lambda request: failures.append(request.url) if not request.url.startswith(origin) else None)
    page.goto(origin)
    expect(page.locator('.card')).to_have_count(4)
    for width in (320, 360, 390, 768, 800, 1024, 1280, 1440):
        check_width(page, width)
    page.get_by_role('button', name='阅读主题').click()
    expect(page.locator('.card')).to_have_count(2)
    page.locator('#search').fill('深港')
    expect(page.locator('.card')).to_have_count(1)
    page.locator('.card').press('Enter')
    expect(page.locator('#close')).to_be_focused()
    expect(page.locator('#apply')).to_be_disabled()
    allow(page)
    sample = page.locator('#sample')
    expect(sample).to_contain_text('潮汐间的灯塔')
    expect(sample).to_have_css('background-color', 'rgb(16, 39, 56)')
    expect(sample).to_have_css('font-size', '17px')
    page.keyboard.press('Escape')
    expect(page.locator('.card')).to_be_focused()
    page.locator('#search').fill('没有匹配')
    page.locator('#reset').click()
    expect(page.locator('.card')).to_have_count(4)
    page.locator('#host').fill('1.0')
    expect(page.locator('#host-error')).to_be_visible()
    page.locator('#host').fill('2.0.0')
    page.locator('#compatible').check()
    expect(page.locator('.card')).to_have_count(0)
    page.locator('#host').fill('1.0.0')
    page.locator('#platform').select_option('android')
    page.locator('[data-id="demo.byline"]').click()
    expect(page.locator('#version')).to_have_value('1.1.0')
    page.locator('#source summary').click()
    expect(page.locator('#code')).to_contain_text('article.author')
    for width in (320, 360, 800, 1280):
        check_width(page, width)
    page.locator('#source summary').click()
    page.locator('#version').select_option('1.0.0')
    allow(page)
    expect(sample).not_to_contain_text('林舟')
    page.locator('#version').select_option('1.1.0')
    expect(page.locator('#permissions input')).to_have_count(1)
    page.locator('#decline').click()
    expect(page.locator('#running-title')).to_contain_text('1.0.0')
    allow(page)
    expect(sample).to_contain_text('作者：林舟')
    page.locator('#no-author').check()
    expect(sample).not_to_contain_text('作者')
    page.locator('#version').select_option('1.2.0')
    expect(page.locator('#availability')).to_contain_text('已撤回')
    expect(page.locator('#apply')).to_be_hidden()
    page.locator('#version').select_option('1.0.0')
    expect(page.locator('#apply')).to_have_text('确认回退')
    allow(page)
    expect(page.locator('#running-title')).to_contain_text('1.0.0')
    page.locator('#remove').click()
    expect(page.locator('#running')).to_be_hidden()
    page.go_back()
    expect(page.locator('dialog')).not_to_be_visible()
    page.go_forward()
    expect(page.locator('dialog')).to_be_visible()
    expect(page.locator('#running')).to_be_hidden()
    current = page.request.get(origin + 'index.json').json()
    current['revision'] += 1
    withdrawn = current['plugins'][1]
    withdrawn['status'] = 'withdrawn'
    withdrawn['reason'] = '动态撤回演练'
    withdrawn.pop('artifact')
    page.route('**/index.json', lambda route: route.fulfill(body=json.dumps(current)))
    allow(page)
    expect(page.locator('#availability')).to_contain_text('已撤回')
    expect(page.locator('#running')).to_be_hidden()
    page.locator('#version').select_option('1.0.0')
    allow(page)
    expect(page.locator('#running')).to_be_visible()
    page.locator('#close').click()
    expect(page.locator('dialog')).to_be_hidden()
    current['revision'] += 1
    current['plugins'][0]['status'] = 'withdrawn'
    current['plugins'][0].pop('artifact')
    page.locator('#refresh').click()
    expect(page.locator('#refresh-status')).to_contain_text('已停用')
    page.unroute('**/index.json')
    page.locator('#refresh').click()
    expect(page.locator('#refresh-status')).to_contain_text('倒退')
    page.goto(origin + '?id=demo.dune&url=https://example.org/')
    expect(page.locator('#notice')).to_contain_text('只接受一个插件 ID')
    expect(page.locator('dialog')).to_be_hidden()
    page.route('**/artifacts/demo.byline/1.1.0.json', lambda route: route.fulfill(body='{}'))
    page.goto(origin + '?id=demo.byline')
    expect(page.locator('#integrity')).to_contain_text('校验失败')
    expect(page.locator('#request')).to_be_hidden()
    page.route('**/index.json', lambda route: route.fulfill(body='{}'))
    page.goto(origin)
    expect(page.locator('#summary')).to_have_text('索引不可用')
    expect(page.locator('.card')).to_have_count(0)
    page.unroute('**/index.json')
    page.locator('#reset').click()
    expect(page.locator('.card')).to_have_count(4)
    page.get_by_role('link', name='开发与投稿').click()
    expect(page.locator('h1')).to_have_text('开发与投稿')
    check_width(page, 360)
    assert not failures, failures


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--browser', help='本机 Chromium 系浏览器路径')
    cli.add_argument('--site', type=Path, default=SITE)
    args = cli.parse_args()
    with server(args.site, 0) as listener, sync_playwright() as playwright:
        runner = Thread(target=listener.serve_forever, daemon=True)
        runner.start()
        try:
            browser = playwright.chromium.launch(executable_path=args.browser, headless=True)
            page = browser.new_page(reduced_motion='reduce')
            page.set_default_timeout(6000)
            exercise(page, f'http://127.0.0.1:{listener.server_port}/')
            print(f'Browser checks passed: Chromium {browser.version}, Python {sys.version.split()[0]}')
            browser.close()
        finally:
            listener.shutdown()
            runner.join(timeout=3)


if __name__ == '__main__':
    main()
