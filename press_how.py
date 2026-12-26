"""解説ページを実ブラウザで押して確かめる。python press_how.py <html> <写真の置き場>

幅と配色ごと・確かめることごとに、別のプロセスで同時に走らせる。写真は、閉じた状態(how_幅_top)と、章を1つずつ開いた状態に分け、縦2,400pxずつに切る。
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


RATIO = '''[...document.querySelectorAll('button,a.open')].filter(e=>e.checkVisibility()).flatMap(e=>{const rgb=c=>c.match(/[\\d.]+/g).map(Number),lum=c=>rgb(c).slice(0,3).map(v=>v/255).map(v=>v<=.03928?v/12.92:((v+.055)/1.055)**2.4).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
    const s=getComputedStyle(e),a=lum(s.color),b=lum(s.backgroundColor),q=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);return[[+q.toFixed(2),e.textContent]]}).sort((x,y)=>x[0]-y[0])'''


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
        for _ in range(2):  # 20回に1回ほど、キーは式に届くのに最初の1押しだけ動かない（理由は未解明）。2押しで動けばよしとする
            g.keyboard.press('ArrowRight')
            moved = e.evaluate('''async e=>{const end=performance.now()+1500;while(!e.scrollLeft&&performance.now()<end)await new Promise(r=>setTimeout(r,50));return e.scrollLeft}''')
            if moved:
                break
            print(f'{w}px で、矢印キーの1押し目が動かなかった')
        assert moved > 0, '矢印キーで式が動かない'
        e.evaluate('e=>e.scrollLeft=0')
    return n


def closed(g):
    """はじめに見えるのは、5分コースと章の名前だけ。"""
    assert g.locator('details[open]').count() == 0, '初めから開いている章がある'
    assert g.locator('.ch').count() == 21 and g.locator('.ch>summary h2:visible').count() == 21
    assert g.locator('.gain:visible,.calc:visible,h3:has(.no):visible').count() == 0, '閉じた章の中身が見えている'
    empty = g.evaluate("[...document.querySelectorAll('.course figure')].filter(f=>!f.querySelector('svg *,canvas,.hb')).length")
    assert g.locator('.course figure').count() == 10 and not empty, '5分コースの図が描かれていない'


def folding(job):
    """章の開け閉め: リンク・キーボード・まとめて開く・読み直し・戻る・紙に刷る。"""
    url, w = job
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_context(viewport=dict(width=w, height=844)).new_page()
        g.goto(url)
        closed(g)
        near = 'e=>{const t=e.getBoundingClientRect().top;return t>=0&&t<innerHeight*.5}'
        links = g.locator('.course .to a')
        assert links.count() == 10
        for i in range(10):  # 1つずつ、閉じた所から飛ぶ
            g.reload() if i == 0 else None
            a = links.nth(i)
            to = a.get_attribute('href')
            a.click()
            g.wait_for_timeout(150)
            ch = g.locator('.ch', has=g.locator(to))
            assert ch.get_attribute('open') is not None and g.locator('.ch[open]').count() == 1, to
            seen = ch.locator('summary h2').first if g.locator(to).get_attribute('class') == 'here' else g.locator(to)
            assert seen.evaluate(near), f'{w}px: {to} の見出しが、飛んだ先の画面に無い'
            ch.locator('.shut').click()  # 章の終わりから閉じると、その章の名前へ戻る
            assert ch.get_attribute('open') is None and g.evaluate('document.activeElement.tagName') == 'SUMMARY'
            assert ch.locator('summary').first.evaluate('e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}')
        s = g.locator('.ch>summary').nth(1)
        for key, want in (('Enter', 1), ('Enter', 0), ('Space', 1), ('Space', 0)):
            s.press(key)
            assert g.locator('.ch[open]').count() == want, key + ' で開閉できない'
        s.press('Enter')
        g.wait_for_timeout(200)
        g.locator('.ch[open] .ends a.open').click()  # 次の章へ
        g.wait_for_timeout(200)
        assert g.locator('.ch[open]').count() == 2 and g.url.endswith('#fuyasu')
        y = g.evaluate('scrollY')
        g.reload()
        g.wait_for_timeout(300)
        assert g.locator('.ch[open]').count() == 2 and abs(g.evaluate('scrollY') - y) < 5, '読み直すと、開いた章か場所が変わる'
        g.locator('.ch[open] .shut').last.click()
        g.reload()
        assert g.locator('.ch[open]').count() == 1, '閉じた章が、読み直すと開く'
        g.goto(url.rsplit('/', 1)[0] + '/clock-1.html')
        g.go_back()
        assert g.locator('.ch[open]').count() == 1, '戻ると、開いた章が変わる'
        go = g.locator('#all')
        go.click()
        assert g.locator('.ch[open]').count() == 21 and go.inner_text() == '全部の章を閉じる'
        go.click()
        assert g.locator('.ch[open]').count() == 0 and go.inner_text() == '全部の章を開く'
        g.evaluate("dispatchEvent(new Event('beforeprint'))")
        assert g.locator('details:not([open])').count() == 0
        g.evaluate("dispatchEvent(new Event('afterprint'))")
        assert g.locator('details[open]').count() == 0
        n = b.new_context(viewport=dict(width=w, height=844)).new_page()  # ほかのページからのリンクで、章の途中へ来る
        n.goto(url + '#tate')
        n.wait_for_timeout(300)
        assert n.locator('.ch[open]').count() == 1 and n.locator('#tate').evaluate(near)
        q = b.new_context(java_script_enabled=False, viewport=dict(width=w, height=844)).new_page()  # JavaScript なし
        q.goto(url)
        assert q.locator('.ch[open]').count() == 0 and q.locator('noscript p').is_visible() and not q.locator('#all').is_visible()
        assert not q.locator('figure:has(.draw):visible').count(), '描けない図の空の枠が出ている'
        q.locator('.ch>summary').nth(2).press('Enter')
        assert q.locator('.ch[open]').count() == 1 and q.locator('#narabi').is_visible()
        links = q.locator('.course .to a')
        links.last.click()
        assert q.locator('.ch:has(#sodatu)').get_attribute('open') is not None, 'JavaScript なしで、飛んだ先が開かない'
        b.close()
    return f'章の開け閉め {w} OK（JavaScript なしも）'


def shots(job):
    """読む人と同じように、章を1つずつ開いて、はみ出しと字の重なりを調べ、写真を撮る。"""
    url, out, w, dark = job
    name = f'how_{w}{"_dark" if dark else ""}'
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_context(viewport=dict(width=w, height=844), color_scheme='dark' if dark else 'light').new_page()
        g.goto(url)
        closed(g)
        assert g.evaluate("(c=>new Set(c.getContext('2d').getImageData(0,0,c.width,c.height).data).size)(document.querySelector('#k3'))") > 4, 'マス目が空'
        layout(g, w)
        g.evaluate("document.querySelector('.bar').style.position='static'")

        def snap(part, box):
            for j in range(int(box['height'] // 2400) + 1):
                y = box['y'] + 2400 * j
                g.screenshot(path=out / f'{name}_{part}_{j}.png', full_page=True, clip=dict(x=0, y=y, width=w, height=max(1, min(2400, box['y'] + box['height'] - y))))

        g.evaluate('scrollTo(0,0)')
        snap('top', dict(y=0, height=g.evaluate('document.documentElement.scrollHeight')))
        for i in range(g.locator('.ch').count()):
            c = g.locator('.ch').nth(i)
            c.locator('summary').first.press('Enter')
            g.evaluate('document.activeElement.blur()')
            c.locator('.more').evaluate_all('a=>a.forEach(e=>e.open=true)')
            g.wait_for_timeout(120)
            layout(g, w)
            g.evaluate('scrollTo(0,0)')
            snap(f'ch{i + 1:02}', c.bounding_box())
            c.evaluate('e=>e.open=false')
        b.close()
    return f'{w} {"dark" if dark else "light"} 章を1つずつ開いて調べた。写真 OK'


def press(job):
    url, w, dark = job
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
        g.locator('#all').click()
        g.wait_for_timeout(200)
        toy(g), dials(g), grid(g), play(g)
        switch(g, '#wseg', '#wout', ('0.998', '0.938', '0.761'))
        switch(g, '#fseg', '#foldout', ('0.250', '0.063', '0.016'))
        for s, word in (('#cn', '忘れる力あり'), ('#c1', '隠した問題'), ('#u1', '正解率'), ('#u2', '輪の割合')):
            plot(g, s, word)
        more = g.locator('.more>summary')
        for i in range(more.count()):  # 折りたたみは、全部開いた状態でも調べる
            more.nth(i).focus()
            g.keyboard.press('Enter')
        assert g.locator('details[open]').count() == g.locator('details').count() and g.locator('#tbl tr').count() == 7
        for a in ('.course a[href="#nuku"]', '#okita + .map a[href="#kasaneru"]'):  # 5分コースと地図から飛ぶ
            g.locator(a).click()
            to = g.locator(a).get_attribute('href')
            assert abs(g.locator(to).evaluate('e=>e.getBoundingClientRect().top')) < 200, a
        g.wait_for_timeout(200)
        g.locator('#sacos').evaluate('e=>e.scrollIntoView()')
        g.wait_for_timeout(200)
        assert 'ステップ' in text(g, '#now-step') and 'つも要る' in text(g, '#sec'), '上の帯に、いまの場所が出ない'
        g.set_viewport_size(dict(width=w + 40, height=844))  # 幅が変わっても描き直す
        g.set_viewport_size(dict(width=w, height=844))
        g.wait_for_timeout(200)
        n = layout(g, w)
        low = g.evaluate(RATIO)[0]
        assert low[0] >= 7, f'ボタンの文字の比が足りない: {low}'
        assert not req, req  # 説明のページは、外に何も取りに行かない（お話のページは受け口を読むので、移る前に数える）
        g.locator('a[href="story.html"]').click()  # お話のページへ行って戻る
        g.wait_for_url('**/story.html')
        g.go_back()
        g.wait_for_selector('#toy svg')
        assert not errs, errs
        done = f'{w} {"dark" if dark else "light"} OK 図{g.locator("figure").count()} 手計算{g.locator(".calc").count()} 上下の式{g.locator(".pair").count()}（横に動かす式 {n}） ボタンの文字の比は最小 {low[0]}'
        b.close()
    return done


def cover(url):
    """表紙からお話へ。お話・数式・実験の順に並ぶ。"""
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = b.new_page()
        g.goto(url.rsplit('/', 1)[0] + '/index.html')
        links = g.locator('article a.open')
        assert [links.nth(i).get_attribute('href') for i in range(links.count())] == ['story.html', 'how-it-works.html', 'clock-1.html']
        links.first.focus()
        g.keyboard.press('Enter')
        g.wait_for_url('**/story.html')
        b.close()
    return '表紙 OK'


if __name__ == '__main__':
    url, out = pathlib.Path(sys.argv[1]).resolve().as_uri(), pathlib.Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob('how_*.png'):
        old.unlink()
    with concurrent.futures.ProcessPoolExecutor() as pool:
        jobs = [pool.submit(f, a) for s in SIZES for f, a in ((press, (url, *s)), (shots, (url, out, *s)))] + [pool.submit(folding, (url, w)) for w in (390, 1280)] + [pool.submit(cover, url)]
        fail = 0
        for j in jobs:
            try:
                print(j.result())
            except Exception as e:
                fail = 1
                print('NG', type(e).__name__, str(e)[:1500])
    sys.exit(fail)
