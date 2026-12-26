"""直接編集と、質問・独り言の操作試験。受け口は、本物の Code.gs を手元で動かした物（board/fake.js）につなぐ。
python press_board.py <html> <写真のフォルダ>"""
import json
import pathlib
import subprocess
import sys
import urllib.request

from playwright.sync_api import sync_playwright

URL, OUT = pathlib.Path(sys.argv[1]).resolve().as_uri(), pathlib.Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
KEY = 'test-owner-key-0123456789'
WIDE = 'document.documentElement.scrollWidth-innerWidth'
SMALL = "[...document.querySelectorAll('.talk button,.own button,.tools button,.pen label,.pen .name')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<44).map(e=>e.textContent)"
srv = subprocess.Popen(['node', 'board/fake.js', KEY], stdout=subprocess.PIPE, text=True)
API = f'http://127.0.0.1:{int(srv.stdout.readline())}/'


def api(**q):
    return json.load(urllib.request.urlopen(API, json.dumps(q).encode()))


def note(i, **q):
    return api(**dict(a='note', id=f'aaaaaa{i}', s='section1', k='q', n='匿名', x='x', c=f'c{i}', kill='k' * 16) | q)


def rules():
    """受け口だけの決まり: 作者でなければ直せない・名のれない・書きすぎは止まる。"""
    assert api(a='edit', id='abcdef', t='x', orig='y') == {'error': 'key'} == api(a='open', v=False) == api(a='reset', id='abcdef')
    assert api(a='edit', id='abcdef', t='x', orig='y', key='wrong') == {'error': 'key'}
    for n in ('拓也', '武者野', 'Ｃｌａｕｄｅ', 'T a k u y a', '作 者'):
        assert note(0, n=n) == {'error': 'name'}, n
    assert note(0, x='  ') == {'error': 'empty'} and note(0, x='あ' * 501) == {'error': 'long'} and note(0, to='zzzzzz') == {'error': 'gone'}
    assert api(a='edit', id='abcdef', t='あ' * 2000, orig='い' * 2000, key=KEY)['edits']['abcdef'] == 'あ' * 2000  # 1件の上限 9KB に収まる
    a = api(a='edit', id='abcdef', t='2回目', orig='y', key=KEY)
    assert a['prev']['abcdef'] == 'あ' * 2000 and 'prev' not in api(a='list') and 'orig' not in api(a='list')
    assert api(a='reset', id='abcdef', key=KEY)['edits'] == {}
    r = note(1)
    assert len(r['notes']) == 1 and 'kill' not in r['notes'][0] and not r['notes'][0]['o'] and len(note(1)['notes']) == 1  # 送り直しても1つ
    assert api(a='del', id='aaaaaa1', kill='z' * 16) == {'error': 'key'}
    note(2, to='aaaaaa1')
    assert [n.get('gone') for n in api(a='del', id='aaaaaa1', kill='k' * 16)['notes']] == [True, None]  # 返事があるので場所は残る
    assert api(a='del', id='aaaaaa2', kill='k' * 16)['notes'] == []  # 最後の返事が消えたら、場所も消える
    assert api(a='open', v=False, key=KEY)['closed'] and note(3) == {'error': 'closed'} and len(note(3, key=KEY, n='拓也')['notes']) == 1
    api(a='open', v=True, key=KEY), api(a='del', id='aaaaaa3', key=KEY)
    urllib.request.urlopen(API + 'forget')
    got = [note(10 + i, c='same').get('error') for i in range(6)]
    assert got == [None] * 5 + ['fast'], got  # 1つの端末は10分に5つ
    got = [note(30 + i).get('error') for i in range(16)]
    assert got == [None] * 15 + ['fast'], got  # 全部で10分に20
    assert 'error' not in note(60, key=KEY)
    for i in range(140):
        last = note(100 + i, key=KEY)
    assert note(300, key=KEY) == {'error': 'full'} or len(last['notes']) < 200
    for i in range(300, 340):
        last = note(i, key=KEY)
    assert last == {'error': 'full'}
    for n in api(a='list')['notes']:
        api(a='del', id=n['id'], key=KEY)
    assert api(a='list')['notes'] == []
    urllib.request.urlopen(API + 'forget')


def page(b, w, scheme='light', h=844, store=None):
    ctx = b.new_context(viewport=dict(width=w, height=h), color_scheme=scheme, storage_state=store)
    g = ctx.new_page()
    g.errors, g.ask, g.down = [], [], False
    g.on('pageerror', lambda e: g.errors.append(str(e)))
    g.yes = True

    def dialog(d):
        g.ask.append(d.message)
        d.accept() if g.yes else d.dismiss()
    g.on('dialog', dialog)

    def pipe(r):
        if g.down:
            return r.abort()
        r.fulfill(response=r.fetch(url=API))
    g.route('https://script.google.com/**', pipe)
    return g


def write(g, box, text, name=None):
    box.locator('.add', has_text='＋').click()
    f = box.locator('.pen')
    if name is not None:
        f.get_by_label('名前を入れる').check()
        f.locator('.name').fill(name)
    f.locator('textarea').fill(text)
    f.get_by_role('button', name='送る').click()
    return f


def visitor(b):
    g = page(b, 390)
    g.goto(URL)
    g.wait_for_function("document.querySelector('.talk .add')")
    assert g.locator('.own').is_hidden() and g.locator('.talk').first.is_visible()
    g.click('main p >> nth=0')
    assert g.locator('[contenteditable]').count() == 0
    box = g.locator('.talk').first
    box.locator('.add').click()
    box.locator('.add').click()  # 2度押しても欄は1つ
    f = box.locator('.pen')
    assert f.count() == 1 and f.get_by_label('拓也').count() == 0
    f.get_by_role('button', name='送る').click()
    assert '文を入れて' in f.inner_text()
    f.locator('textarea').fill('<img src=x onerror=alert(1)> **太字** https://example.com\n2行目')
    f.get_by_label('名前を入れる').check()
    f.get_by_role('button', name='送る').click()
    assert '名前を入れて' in f.inner_text()
    f.locator('.name').fill('武者野')
    f.get_by_role('button', name='送る').click()
    f.get_by_text('その名前は使えません').wait_for()
    f.locator('.name').fill('とおりすがり')
    g.down = True
    f.get_by_role('button', name='送る').click()
    f.get_by_text('送れませんでした').wait_for()
    assert '2行目' in f.locator('textarea').input_value() and not g.evaluate(SMALL), g.evaluate(SMALL)
    g.screenshot(path=OUT / 'board_pen_390.png')
    g.down = False
    f.get_by_role('button', name='送る').dblclick()
    box.locator('.note').wait_for()
    assert box.locator('.note').count() == 1 and box.locator('.note img,.note a').count() == 0 and '<img' in box.locator('.note').inner_text()
    n = box.locator('.note').first
    n.get_by_role('button', name='返事する').click()
    n.locator('textarea').fill('自分に返事')
    n.get_by_role('button', name='送る').click()
    box.locator('.kids .note').wait_for()
    g.yes = False
    n.get_by_role('button', name='消す').last.click()
    assert box.locator('.kids .note').count() == 1
    g.yes = True
    box.locator('.add').click()
    box.locator('.pen textarea').fill('書きかけ')
    box.locator('.kids').get_by_role('button', name='消す').click()
    box.locator('.kids').wait_for(state='detached')
    assert box.locator('.pen textarea').input_value() == '書きかけ'
    box.get_by_role('button', name='やめる').click()
    assert box.locator('.pen').count() == 0 and g.evaluate(WIDE) <= 0
    assert g.locator('.talk').count() == g.locator('main h1,main h2').count() - 1  # 予想の節だけは無い
    assert not g.errors, g.errors
    other = page(b, 390)  # ほかの人には、消すボタンが出ない
    other.goto(URL)
    other.locator('.note').wait_for()
    assert other.locator('.note').get_by_role('button', name='消す').count() == 0
    other.context.close(), g.context.close()


def author(b):
    g = page(b, 1280)
    g.goto(URL + '#k=' + KEY)
    g.locator('.own').wait_for()
    assert 'k=' not in g.url and not g.ask
    g.reload()  # 1回開けば、あとは普通の URL で出る
    g.locator('.own').wait_for()
    p = g.locator('main > p').nth(1)
    before = p.inner_text()
    p.click()
    assert g.locator('[contenteditable]').count() == 0  # 「本文を直す」を押すまでは直せない
    g.click('text=本文を直す')
    p.click()
    g.keyboard.press('Control+End')
    g.keyboard.type('足した文。')
    g.keyboard.press('Enter')
    g.evaluate("""()=>{const d=new DataTransfer();d.setData('text/plain','貼った文');d.setData('text/html','<h1 style="color:red">貼った文</h1>');document.activeElement.dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true}))}""")
    assert g.locator('main > p h1').count() == 0
    g.screenshot(path=OUT / 'board_edit_1280.png')
    g.yes = False
    g.locator('main > p').nth(0).click()  # 保存しないで別の文へ
    assert '保存していない' in g.ask[-1] and '足した文' in p.inner_text()
    g.yes = True
    g.down = True
    g.click('.tools >> text=保存')
    g.get_by_text('送れませんでした').wait_for()
    g.down = False
    g.click('.tools >> text=保存')
    g.locator('.tools').wait_for(state='detached')
    assert p.inner_text().endswith('足した文。\n貼った文') and p.locator('br').count() == 1, (p.inner_text(), p.inner_html())
    link = g.locator('main p', has=g.locator('a[href="https://arxiv.org/abs/2301.05217"]')).first
    link.click()  # リンクと太字のある文は、触らず保存しても壊れない
    g.keyboard.press('Control+End')
    g.keyboard.type('追記')
    g.click('.tools >> text=保存')
    g.locator('.tools').wait_for(state='detached')
    assert link.locator('a').get_attribute('href') == 'https://arxiv.org/abs/2301.05217' and link.inner_text().endswith('追記')
    li = g.locator('.why li').first
    was = li.inner_text()
    li.click()
    g.keyboard.press('Control+End')
    g.keyboard.type('！')
    g.click('.tools >> text=保存')
    g.locator('.tools').wait_for(state='detached')
    assert li.inner_text() == was + '！' and li.locator('b').count() == 1
    q = g.locator('main > p').nth(2)
    q.click()  # 全部消す
    g.keyboard.press('Control+A')
    g.keyboard.press('Delete')
    g.click('.tools >> text=保存')
    g.locator('.tools').wait_for(state='detached')
    assert '消しますか' in g.ask[-1]
    g.screenshot(path=OUT / 'board_mode_1280.png')
    v = page(b, 390, 'dark')  # 見る人にも同じ文が出る
    v.goto(URL)
    v.wait_for_function("document.querySelector('main').textContent.includes('貼った文')")
    assert v.locator('main > p').nth(2).is_hidden() and v.locator('.own').is_hidden() and v.evaluate(WIDE) <= 0
    v.reload()
    assert '貼った文' in v.locator('main').inner_text()
    p.click()
    g.click('.tools >> text=元の文に戻す')
    g.locator('.tools').wait_for(state='detached')
    assert p.inner_text() == before
    q.click()
    g.click('.tools >> text=元の文に戻す')
    g.locator('.tools').wait_for(state='detached')
    g.click('text=編集を終わる')
    box = g.locator('.talk').nth(1)
    f = write(g, box, 'ここ、まだ腑に落ちてない')
    box.locator('.note').wait_for()
    assert '拓也' in box.locator('.note').inner_text() and '作者' in box.locator('.note').inner_text()
    box.locator('.note').get_by_role('button', name='返事する').click()
    f = box.locator('.pen')
    f.get_by_label('Claude').check()
    f.locator('textarea').fill('どこで止まったか教えてください')
    f.get_by_role('button', name='送る').click()
    box.locator('.kids .note').wait_for()
    assert 'Claude' in box.locator('.kids').inner_text() and '作者' not in box.locator('.kids').inner_text()
    api(a='edit', id='lostlost', t='迷子の直し', orig='もう無い文', key=KEY)
    g.reload()
    g.get_by_text('外れた直し 1件').click()
    g.click('text=この直しを捨てる')
    g.get_by_text('外れた直し').wait_for(state='detached')
    g.click('text=書き込みを止める')
    g.get_by_text('書き込みを再開').wait_for()
    v.reload()
    v.locator('.note').first.wait_for()
    assert v.locator('.talk .add:visible').count() == 0 and v.get_by_role('button', name='返事する').count() == 0
    g.click('text=書き込みを再開')
    g.get_by_text('書き込みを止める').wait_for()
    assert not g.errors and not v.errors, (g.errors, v.errors)
    v.context.close()
    store = g.context.storage_state()
    for w, scheme in ((320, 'light'), (390, 'dark')):
        s = page(b, w, scheme, store=store)
        s.goto(URL + '#k=' + KEY)
        s.locator('.own').wait_for()
        s.locator('#quiz button').nth(2).click()
        assert s.evaluate(WIDE) <= 0 and not s.evaluate(SMALL), (w, s.evaluate(SMALL))
        s.locator('.talk').nth(1).scroll_into_view_if_needed()
        s.screenshot(path=OUT / f'board_owner_{w}_{scheme}.png')
        s.click('text=本文を直す')
        s.locator('main > p').nth(1).click()
        assert s.evaluate(WIDE) <= 0
        s.screenshot(path=OUT / f'board_edit_{w}_{scheme}.png')
        assert not s.errors, s.errors
        s.context.close()
    g.click('text=この端末の編集をやめる')
    assert g.locator('.own').is_hidden()
    g.reload()
    g.locator('.note').first.wait_for()
    assert g.locator('.own').is_hidden()
    g.context.close()
    bad = page(b, 390)
    bad.goto(URL + '#k=' + 'x' * 24)
    bad.locator('.note').first.wait_for()
    assert '合いません' in bad.ask[0] and bad.locator('.own').is_hidden()
    bad.context.close()
    off = page(b, 390)  # 受け口が落ちていても、お話は読める
    off.down = True
    off.goto(URL)
    off.get_by_text('読み込めませんでした').first.wait_for()
    assert off.locator('main > p').first.is_visible() and not off.errors
    off.context.close()


try:
    rules()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        visitor(br)
        author(br)
        br.close()
finally:
    srv.kill()
print('BOARD=0')
