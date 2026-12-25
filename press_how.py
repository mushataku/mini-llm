"""解説ページを実ブラウザで押して確かめる。python press_how.py <html> <写真の置き場>

幅と配色ごとに別のプロセスで同時に走らせる。写真は章ごとに分け、長い章は縦2,400pxずつに切る。
"""
import concurrent.futures
import pathlib
import sys

from playwright.sync_api import sync_playwright

SIZES = ((320, 0), (390, 1), (390, 0), (1280, 0))


def text(g, s):
    return g.locator(s).inner_text()


def slide(g, s, v):
    g.locator(s).fill(str(v))


def toy(g):
    go = g.locator('#toygo')
    for want in ('つまみ 1.000、答え 2.000、誤差 16.000', 'つまみ 1.800、答え 3.600、誤差 5.760', 'つまみ 2.280', 'つまみ 2.568'):
        assert want in text(g, '#toyout'), text(g, '#toyout')
        go.click()
    for _ in range(40):  # 連打しても行きすぎない
        if go.is_disabled():
            break
        go.click()
    assert go.is_disabled() and '誤差 0.000' in text(g, '#toyout')
    g.locator('#toyreset').focus()
    g.keyboard.press('Enter')
    assert go.is_enabled() and '誤差 16.000' in text(g, '#toyout')


def dials(g):
    assert '17時' in text(g, '#o113')
    for a, b, want in ((0, 0, '0時'), (112, 112, '111時'), (112, 1, '0時'), (56, 56, '112時'), (56, 57, '0時')):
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


def switch(g, box, out, wants):
    """切り替えボタン: 往復しても、押した物だけが選ばれ、文も変わる。"""
    seg = g.locator(box + ' button')
    for i in (2, 0, 1, 2, 2, 0):
        seg.nth(i).focus()
        g.keyboard.press('Enter')
        assert wants[i] in text(g, out) and seg.nth(i).get_attribute('aria-pressed') == 'true', text(g, out)
        assert g.locator(box + ' button[aria-pressed=true]').count() == 1


def play(g):
    g.locator('#play').click()
    g.wait_for_function("!document.querySelector('#now').textContent.startsWith('0回')", timeout=15000)
    g.locator('#play').click()
    a = text(g, '#now')
    g.wait_for_timeout(300)
    assert a == text(g, '#now') and text(g, '#play') == '再生', '再生か停止が利かない'
    slide(g, '#t', g.locator('#t').get_attribute('max'))
    assert text(g, '#now').startswith('10,000回') and text(g, '#play') == 'もう一度'


def layout(g, w):
    """横はみ出し・式の変換・図の字の切れと重なり。"""
    body = text(g, 'body')
    assert '\\' not in body and '{{' not in body, '変換されていない式がある'
    wide = g.evaluate('''[...document.querySelectorAll('main *')].filter(e=>e.getBoundingClientRect().right>innerWidth+.5&&!e.closest('.scroll,.eq,.calc,.pair')).map(e=>e.tagName+'#'+e.id)''')
    over = g.evaluate('document.documentElement.scrollWidth-innerWidth')
    assert over <= 0 and not wide, f'{w}px で横はみ出し {over} {wide}'
    bad = g.evaluate('''[...document.querySelectorAll('.calc,.pair')].filter(e=>(e.scrollWidth>e.clientWidth+1)!==e.hasAttribute('tabindex')).length''')
    assert not bad, '横に動かせる式と、その印が合わない'
    assert not g.evaluate("[...document.querySelectorAll('math')].filter(m=>m.checkVisibility()&&!m.getBoundingClientRect().width).length"), '幅0の式がある'
    faults = g.evaluate('''[...document.querySelectorAll('svg')].flatMap(s=>{const name=(s.parentElement.closest('[id]')||{}).id,r=s.getBoundingClientRect();if(!r.width)return[];
        const t=[...s.querySelectorAll('text')].filter(e=>e.textContent).map(e=>[e.textContent,e.getBoundingClientRect()]),out=[];
        t.forEach(([a,p],i)=>{if(p.left<r.left-1||p.right>r.right+1||p.top<r.top-2||p.bottom>r.bottom+2)out.push(name+' 切れ: '+a);
          t.slice(i+1).forEach(([b,q])=>{const x=Math.min(p.right,q.right)-Math.max(p.left,q.left),y=Math.min(p.bottom,q.bottom)-Math.max(p.top,q.top);if(x>2&&y>5)out.push(name+' 重なり: '+a+' / '+b)})});return out})''')
    assert not faults, f'{w}px: ' + '\n'.join(faults)
    off = g.evaluate('''[...document.querySelectorAll('.pg')].flatMap(p=>{const mid=r=>(r.left+r.right)/2,le=[...p.querySelectorAll('.le')];return[...p.querySelectorAll('.up,.dn')].flatMap(e=>{
        const r=e.getBoundingClientRect(),m=e.querySelector('math'),x=e.className==='up'?r.right:r.left,c=le.find(k=>k.textContent===m.textContent);return c&&Math.abs(x-mid(c.getBoundingClientRect()))<4?[]:[e.textContent]})})''')
    assert not off, f'{w}px で、式から出る線が文字の中央から外れている: {off}'
    hit = g.evaluate('''[...document.querySelectorAll('.pg')].flatMap(p=>['.nu','.le'].flatMap(k=>{const c=[...p.querySelectorAll(k+' math')].map(e=>[e.textContent,e.getBoundingClientRect()]);return c.slice(1).flatMap(([t,r],i)=>r.width&&r.left<c[i][1].right-.5?[c[i][0]+' / '+t]:[])}))''')
    assert not hit, f'{w}px で、上下の式の字が重なっている: {hit}'
    turn = g.evaluate('D.ks.map((_,i)=>{const q=D.frames[D.frames.length-1][i];return Math.abs(q[0][1])<.01&&q[0][0]>0&&q[1][1]<0})')
    assert all(turn), '輪の図が、0が右・左回りになっていない'
    wide = g.locator(':is(.calc,.pair)[tabindex]')
    n = sum(wide.nth(i).is_visible() for i in range(wide.count()))
    if n:
        e = g.locator(':is(.calc,.pair)[tabindex]:visible').first
        e.focus()
        g.keyboard.press('ArrowRight')
        g.wait_for_timeout(200)
        assert e.evaluate('e=>e.scrollLeft') > 0, '矢印キーで式が動かない'
        e.evaluate('e=>e.scrollLeft=0')
    return n


def shots(g, out, name):
    g.evaluate("document.activeElement.blur();document.querySelector('.bar').style.position='static';scrollTo(0,0)")
    tops = g.evaluate("[0,...[...document.querySelectorAll('main>h2')].map(h=>h.getBoundingClientRect().top-8),document.documentElement.scrollHeight]")
    width = g.viewport_size['width']
    for i, (a, b) in enumerate(zip(tops, tops[1:])):
        for j in range(int((b - a) // 2400) + 1):
            y = a + 2400 * j
            g.screenshot(path=out / f'{name}_ch{i:02}_{j}.png', full_page=True, clip=dict(x=0, y=y, width=width, height=max(1, min(2400, b - y))))


def press(job):
    url, out, w, dark = job
    with sync_playwright() as p:
        b = p.chromium.launch()
        c = b.new_context(viewport=dict(width=w, height=844), color_scheme='dark' if dark else 'light')
        g = c.new_page()
        errs, req = [], []
        g.on('pageerror', lambda e: errs.append(str(e)))
        g.on('console', lambda m: errs.append(m.text) if m.type in ('error', 'warning') else None)
        g.on('request', lambda r: req.append(r.url) if not r.url.startswith(('file:', 'data:')) else None)
        g.goto(url)
        assert not errs, errs
        toy(g), dials(g), grid(g), play(g)
        switch(g, '#wseg', '#wout', ('0.998', '0.938', '0.761'))
        switch(g, '#fseg', '#foldout', ('0.250', '0.063', '0.016'))
        for s, word in (('#cn', '忘れる力あり'), ('#c1', '隠した問題'), ('#u1', '正解率'), ('#u2', '輪の割合')):
            plot(g, s, word)
        for i in range(g.locator('details').count()):  # 折りたたみは、全部開いた状態でも調べる
            g.locator('summary').nth(i).focus()
            g.keyboard.press('Enter')
        assert g.locator('details[open]').count() == g.locator('details').count() and g.locator('#tbl tr').count() == 7
        for a in ('nav a[href="#nuku"]', '#okita + .map a[href="#kasaneru"]'):  # 目次と地図から飛ぶ
            g.locator(a).click()
            to = g.locator(a).get_attribute('href')
            assert abs(g.locator(to).evaluate('e=>e.getBoundingClientRect().top')) < 200, a
        g.wait_for_timeout(200)
        g.locator('#sacos').evaluate('e=>e.scrollIntoView()')
        g.wait_for_timeout(200)
        assert '歩' in text(g, '#now-ho') and 'つも要る' in text(g, '#sec'), '上の帯に、いまの場所が出ない'
        g.set_viewport_size(dict(width=w + 40, height=844))  # 幅が変わっても描き直す
        g.set_viewport_size(dict(width=w, height=844))
        g.wait_for_timeout(200)
        n = layout(g, w)
        name = f'how_{w}{"_dark" if dark else ""}'
        shots(g, out, name)
        g.locator('a[href="clock-1.html#guess"]').click()  # 実験ページへ行って戻る
        g.wait_for_url('**/clock-1.html#guess')
        g.go_back()
        g.wait_for_selector('#toy svg')
        assert not errs and not req, (errs, req)
        done = f'{w} {"dark" if dark else "light"} OK 図{g.locator("figure").count()} 手計算{g.locator(".calc").count()} 上下の式{g.locator(".pair").count()}（横に動かす式 {n}）'
        b.close()
    return done


def cover(url):
    """表紙から解説へ。解説が先、実験ページが後。"""
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page()
        g.goto(url.rsplit('/', 1)[0] + '/index.html')
        links = g.locator('article a.open')
        assert [links.nth(i).get_attribute('href') for i in range(links.count())] == ['how-it-works.html', 'clock-1.html']
        links.first.focus()
        g.keyboard.press('Enter')
        g.wait_for_url('**/how-it-works.html')
        b.close()
    return '表紙 OK'


if __name__ == '__main__':
    url, out = pathlib.Path(sys.argv[1]).resolve().as_uri(), pathlib.Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob('how_*.png'):
        old.unlink()
    with concurrent.futures.ProcessPoolExecutor() as pool:
        jobs = [pool.submit(press, (url, out, *s)) for s in SIZES] + [pool.submit(cover, url)]
        fail = 0
        for j in jobs:
            try:
                print(j.result())
            except Exception as e:
                fail = 1
                print('NG', type(e).__name__, str(e)[:1500])
    sys.exit(fail)
