"""page を実ブラウザで押して確かめる。python press.py <html> <写真の置き場>"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

url, out = pathlib.Path(sys.argv[1]).resolve().as_uri(), pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, dark in ((320, 0), (390, 1), (390, 0), (1280, 0)):
        c = b.new_context(viewport=dict(width=w, height=844), color_scheme='dark' if dark else 'light')
        g = c.new_page()
        errs = []
        g.on('pageerror', lambda e: errs.append(str(e)))
        g.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        g.goto(url)
        assert not g.locator('#answer').is_visible(), '答えが先に見えている'
        assert g.locator('#open').is_disabled(), '選ぶ前に開ける'
        g.locator('#choices button').nth(1).click()
        g.locator('#choices button').nth(3).click()
        assert g.locator('#choices button[aria-pressed=true]').count() == 1
        g.locator('#memo').fill('<b>まるっぽい</b>')
        g.locator('#open').click()
        assert '<b>まるっぽい</b>' in g.locator('#yours').inner_text(), '書いた文がそのまま出ない'
        g.evaluate('''() => { const f = requestAnimationFrame; let first = 1;
            window.requestAnimationFrame = k => f(t => { const u = first ? t - 60 : t; first = 0; k(u) }) }''')  # 最初の1コマの時刻が過去でも壊れない
        g.locator('#play').click()
        g.wait_for_function("!document.querySelector('#now').textContent.startsWith('0回')", timeout=15000)
        g.locator('#play').click(); a = g.locator('#now').inner_text(); g.wait_for_timeout(300)
        assert a == g.locator('#now').inner_text() and not a.startswith('0回'), '再生か停止が効かない: ' + a
        last = g.locator('#t').get_attribute('max')
        g.locator('#t').fill(last)
        assert g.locator('#now').inner_text().startswith('10,000回') and g.locator('#play').inner_text() == 'もう一度'
        g.locator('#play').click()
        g.wait_for_function("!document.querySelector('#now').textContent.startsWith('10,000回')", timeout=15000)
        assert not g.locator('#now').inner_text().startswith('10,000回'), 'もう一度で頭に戻らない'
        g.locator('#t').fill(last)
        g.locator('#c1').scroll_into_view_if_needed(); bx = g.locator('#c1').bounding_box()
        g.mouse.move(bx['x'] + bx['width'] * .7, bx['y'] + 100)
        assert '初めて見る問題' in g.locator('#c1 .tip').inner_text()
        g.mouse.move(1, 1)
        over = g.evaluate('document.documentElement.scrollWidth-innerWidth')
        assert over <= 0, f'{w}px で横はみ出し {over}'
        g.reload()
        assert g.locator('#answer').is_visible() and g.locator('#open').is_disabled(), '読み直すと予想が消える'
        g.locator('#t').fill(last)
        g.screenshot(path=out / f'{w}{"_dark" if dark else ""}.png', full_page=True)
        g.locator('#t').fill('0')
        g.locator('#rings').screenshot(path=out / f'rings0_{w}{"_dark" if dark else ""}.png')
        assert not errs, errs
        print(w, 'dark' if dark else 'light', 'OK')
        c.close()
    b.close()
