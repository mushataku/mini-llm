"""お話のページを実ブラウザで操作し、写真を撮る。python press_story.py <html> <写真のフォルダ>"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

url, out = pathlib.Path(sys.argv[1]).resolve().as_uri(), pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
WIDE = "document.documentElement.scrollWidth-innerWidth"
CUT = """[...document.querySelectorAll('svg text')].filter(t=>{const s=t.ownerSVGElement.getBoundingClientRect(),r=t.getBoundingClientRect();return r.width&&(r.left<s.left-1||r.right>s.right+1||r.top<s.top-1||r.bottom>s.bottom+1)}).map(t=>t.textContent)"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for w, scheme in ((320, 'light'), (390, 'light'), (390, 'dark'), (1280, 'light')):
        g = b.new_page(viewport=dict(width=w, height=844), color_scheme=scheme)
        errors = []
        g.on('pageerror', lambda e: errors.append(str(e)))
        g.goto(url)
        assert g.locator('#rest').is_hidden() and g.evaluate(WIDE) <= 0 and not g.evaluate(CUT), (w, g.evaluate(CUT))
        g.screenshot(path=out / f'story_{w}_{scheme}_a.png', full_page=True)
        g.locator('#quiz button').nth(0).click()
        assert g.locator('#rest').is_visible() and '違いました' in g.inner_text('#yours')
        g.locator('#quiz button').nth(2).click()  # 選び直し
        assert '当たり' in g.inner_text('#yours') and g.locator('#quiz [aria-pressed=true]').count() == 1
        assert '？' not in g.inner_text('#grow')
        g.locator('#t').focus()
        g.keyboard.press('End')
        assert '10,000回' in g.inner_text('#now') and '100%' in g.inner_text('#now') and g.inner_text('#play') == 'もう一度'
        g.click('#play')
        g.wait_for_timeout(500)
        g.click('#play')
        assert g.inner_text('#play') == '再生' and '10,000回' not in g.inner_text('#now')
        g.locator('#t').fill('50')
        assert g.evaluate(WIDE) <= 0 and not g.evaluate(CUT), (w, g.evaluate(CUT))
        assert g.evaluate("[...document.querySelectorAll('button,.links a')].every(e=>e.getBoundingClientRect().height>=44)")
        g.wait_for_timeout(600)
        g.screenshot(path=out / f'story_{w}_{scheme}_b.png', full_page=True)
        assert not errors, errors
        g.close()
    c = b.new_context(java_script_enabled=False)
    g = c.new_page()
    g.goto(url)
    assert g.locator('#answer').is_visible() and g.locator('#quiz').is_hidden()
    b.close()
print('STORY=0')
