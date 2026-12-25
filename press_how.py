"""解説ページを実ブラウザで押して確かめる。python press_how.py <html> <写真の置き場>"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

url, out = pathlib.Path(sys.argv[1]).resolve().as_uri(), pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)


def text(g, s):
    return g.locator(s).inner_text()


def slide(g, s, v):
    g.locator(s).fill(str(v))


def before_the_gate(g):
    """答えを開く前: 後ろの章が見えず、目次からも答えに落ちない。"""
    assert not g.locator('#answer').is_visible(), '答えが先に見えている'
    seen = g.locator('body').inner_text()
    assert '輪' not in seen, '答えが先に書いてある: ' + seen[max(0, seen.find('輪') - 20):][:50]
    for n in (9, 12):
        g.locator(f'nav a[href="#c{n}h"]').click()
        assert not g.locator('#answer').is_visible() and '先に' in text(g, '#gatenote'), '目次で答えが開く'
    assert g.locator('#c13h').is_visible() and g.locator('#words').is_visible()


def toy(g):
    go = g.locator('#toygo')
    whole = 's=>[...s.querySelectorAll("text")].every(t=>{const b=t.getBBox();return b.x>=0&&b.x+b.width<=300&&b.y>=0})'
    for want in ('w ＝ 1.000、答え ＝ 2.000、誤差 ＝ 16.000', 'w ＝ 1.800、答え ＝ 3.600、誤差 ＝ 5.760', 'w ＝ 2.280', 'w ＝ 2.568'):
        assert want in text(g, '#toyout'), text(g, '#toyout')
        assert g.locator('#toy svg').evaluate(whole), '図の字が切れている'
        go.click()
    for _ in range(40):  # 連打しても行きすぎない
        if go.is_disabled():
            break
        go.click()
    assert go.is_disabled() and '誤差 ＝ 0.000' in text(g, '#toyout')
    g.locator('#toyreset').click()
    assert go.is_enabled() and '誤差 ＝ 16.000' in text(g, '#toyout')


def formulas(g):
    """式が全部 MathML になり、はみ出す式は箱の中だけで動く。"""
    body = g.locator('body').inner_text()
    assert '\\' not in body and '{{' not in body, '変換されていない式がある'
    n = g.locator('.eq').count()
    assert n > 40 and g.locator('.eq math').count() == n
    zero = g.evaluate("[...document.querySelectorAll('math')].filter(m=>m.checkVisibility()&&!m.getBoundingClientRect().width).length")
    assert not zero, '幅0の式がある'
    bad = g.evaluate("""[...document.querySelectorAll('.eq')].filter(e=>(e.scrollWidth>e.clientWidth+1)!==e.hasAttribute('tabindex')).length""")
    assert not bad, '動かせる式と印が合わない'
    wide = g.locator('.eq[tabindex]')
    if wide.count():
        wide.first.focus()
        g.keyboard.press('ArrowRight')
        g.wait_for_timeout(200)
        assert wide.first.evaluate('e=>e.scrollLeft') > 0, '矢印キーで式が動かない'
    return n, wide.count()


def dials(g):
    assert '17時' in text(g, '#o113')
    for a, b, want in ((0, 0, '0時'), (112, 112, '111時'), (112, 1, '0時'), (56, 56, '112時')):
        slide(g, '#a113', a), slide(g, '#b113', b)
        assert text(g, '#o113').endswith(want), (a, b, text(g, '#o113'))
        assert g.locator('#d113 svg').get_attribute('aria-label').endswith('と' + want[:-1])
    slide(g, '#a113', 112), slide(g, '#b113', 0)
    minus, plus = (g.locator('.step', has=g.locator('#a113')).locator('button').nth(i) for i in (0, 1))
    assert plus.is_disabled() and minus.is_enabled(), '端で止まらない'
    minus.click(click_count=3)
    assert g.locator('#a113').input_value() == '109'
    g.locator('#a113').press('ArrowRight')
    assert g.locator('#a113').input_value() == '110' and '110時' in text(g, '#o113')
    slide(g, '#a113', 0)
    assert minus.is_disabled() and plus.is_enabled()


def grid(g):
    c = g.locator('#grid')
    assert text(g, '#gridout') == '100時の30時間後：隠した問題'
    c.focus()
    for key in ['ArrowDown'] * 90 + ['ArrowRight'] * 20:  # 端を越えて押す
        c.press(key)
    assert text(g, '#gridout').startswith('112時の112時間後')
    c.click(position=dict(x=1, y=1))
    assert text(g, '#gridout').startswith('0時の0時間後')
    n = g.evaluate('Array.from({length:D.P**2},(_,i)=>seen(Math.floor(i/D.P),i%D.P)).reduce((a,b)=>a+b)')
    assert n == g.evaluate('D.n_train'), 'マス目の数が見せた問題の数と違う'


def plot(g, s, word):
    p = g.locator(s)
    p.scroll_into_view_if_needed()
    b = p.bounding_box()
    g.mouse.move(b['x'] + b['width'] * .7, b['y'] + 120)
    assert word in text(g, s + ' .tip')
    g.mouse.move(1, 1)
    p.focus()
    p.press('ArrowRight')
    first = text(g, s + ' .tip')
    p.press('ArrowRight')
    assert first != text(g, s + ' .tip'), s + ' が矢印キーで動かない'
    p.press('Tab')


def answer(g):
    """8章から先。"""
    for a, b, want in ((10, 5, '3時'), (0, 0, '0時'), (11, 11, '10時'), (6, 6, '0時')):
        slide(g, '#aA', a), slide(g, '#bA', b)
        assert text(g, '#oA').endswith(want), text(g, '#oA')
    slide(g, '#aA', 10), slide(g, '#bA', 5)
    seg = g.locator('#wseg button')
    for i, v in ((2, '0.761'), (0, '0.998'), (1, '0.938'), (2, '0.761')):  # 往復
        seg.nth(i).focus()
        g.keyboard.press('Enter')
        assert v in text(g, '#wout') and seg.nth(i).get_attribute('aria-pressed') == 'true', text(g, '#wout')
        assert g.locator('#wseg button[aria-pressed=true]').count() == 1
    g.locator('#play').click()
    g.wait_for_function("!document.querySelector('#now').textContent.startsWith('0回')", timeout=15000)
    g.locator('#play').click()
    a = text(g, '#now')
    g.wait_for_timeout(300)
    assert a == text(g, '#now') and g.locator('#play').inner_text() == '再生', '再生か停止が利かない'
    slide(g, '#t', g.locator('#t').get_attribute('max'))
    assert text(g, '#now').startswith('10,000回') and g.locator('#play').inner_text() == 'もう一度'
    plot(g, '#u1', '正解率')
    plot(g, '#u2', '輪の割合')
    g.locator('summary').click()
    assert g.locator('#tbl tr').count() == 7
    g.locator('summary').click()
    for n in (9, 12):
        g.locator(f'nav a[href="#c{n}h"]').click()
        assert g.locator(f'#c{n}h').evaluate('e=>e.getBoundingClientRect().top') < 200


with sync_playwright() as p:
    b = p.chromium.launch()
    for w, dark in ((320, 0), (390, 1), (390, 0), (1280, 0)):
        c = b.new_context(viewport=dict(width=w, height=844), color_scheme='dark' if dark else 'light', device_scale_factor=2 if w < 700 else 1)
        g = c.new_page()
        errs, req = [], []
        g.on('pageerror', lambda e: errs.append(str(e)))
        g.on('console', lambda m: errs.append(m.text) if m.type in ('error', 'warning') else None)
        g.on('request', lambda r: req.append(r.url) if not r.url.startswith(('file:', 'data:')) else None)
        g.goto(url)
        before_the_gate(g)
        toy(g)
        dials(g)
        grid(g)
        plot(g, '#cn', '忘れる力あり')
        plot(g, '#c1', '初めて見る問題')
        g.locator('#open').focus()
        g.keyboard.press('Enter')
        assert g.locator('#answer').is_visible() and not g.locator('#open').is_visible()
        answer(g)
        eq = formulas(g)
        g.reload()
        assert g.locator('#answer').is_visible(), '読み直すと閉じる'
        g.set_viewport_size(dict(width=w + 40, height=844))  # 幅が変わっても描き直す
        g.set_viewport_size(dict(width=w, height=844))
        g.locator('#wseg button').nth(2).click()
        slide(g, '#t', g.locator('#t').get_attribute('max'))
        g.wait_for_timeout(200)
        wide = g.evaluate('''[...document.querySelectorAll('main *')].filter(e=>e.getBoundingClientRect().right>innerWidth+.5&&!e.closest('.scroll,.eq')).map(e=>e.tagName+'#'+e.id)''')
        over = g.evaluate('document.documentElement.scrollWidth-innerWidth')
        assert over <= 0 and not wide, f'{w}px で横はみ出し {over} {wide}'
        name = f'how_{w}{"_dark" if dark else ""}'
        g.evaluate('scrollTo(0,0)')
        g.screenshot(path=out / f'{name}.png', full_page=True)
        figs = g.locator('figure')
        for i in range(figs.count()):
            figs.nth(i).screenshot(path=out / f'{name}_fig{i:02}.png')
        # 実験ページへ行って戻る
        g.locator('#gate a').click()
        g.wait_for_url('**/clock-1.html#guess')
        g.go_back()
        assert g.locator('#answer').is_visible()
        assert not errs and not req, (errs, req)
        print(w, 'dark' if dark else 'light', 'OK', f'図{figs.count()} 式{eq[0]}（うち横に動かす式 {eq[1]}）')
        c.close()
    # 表紙から解説へ、解説から実験ページへ
    g = b.new_page()
    g.goto(url.rsplit('/', 1)[0] + '/index.html')
    links = g.locator('article a.open')
    assert [links.nth(i).get_attribute('href') for i in range(links.count())] == ['how-it-works.html', 'clock-1.html'], '解説が先、実験ページが後'
    links.first.focus()
    g.keyboard.press('Enter')
    g.wait_for_url('**/how-it-works.html')
    print('表紙 OK')
    b.close()
