"""編集の画面（左が Markdown・右が表示）と、質問・独り言の操作試験。受け口は、本物の Code.gs を手元で動かした物（board/fake.js）につなぐ。
python press_board.py <html> <写真のフォルダ>"""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

from playwright.sync_api import sync_playwright

HTML, OUT = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)


def staged():
    """公開先と同じ並びに置く（ページの隣に、ページが読みに行く名前のエディタ）。"""
    d = pathlib.Path(tempfile.mkdtemp())
    name = re.search(r"s\.src='([\w.-]+\.js)\?v=", HTML.read_text(encoding='utf-8')).group(1)
    shutil.copy(HTML.parent / 'editor.js', d / name)
    return pathlib.Path(shutil.copy(HTML, d)).as_uri()


URL = staged()
KEY = 'test-owner-key-0123456789'
WIDE = 'document.documentElement.scrollWidth-innerWidth'
SMALL = "[...document.querySelectorAll('.talk button,.own button,.ed button,.pen label,.pen .name')].filter(e=>e.offsetParent&&getComputedStyle(e).visibility!=='hidden'&&e.getBoundingClientRect().height<43.5).map(e=>e.textContent||e.className)"
CM = "document.querySelector('.ed .CodeMirror').CodeMirror"
# 本文の文だけ（書き込みの欄と、予想の答え合わせは除く）
PLAIN = "(()=>{const m=document.querySelector('main').cloneNode(true);m.querySelectorAll('.talk,#yours').forEach(e=>e.remove());return m.textContent.replace(/\\s/g,'')})()"
ORDER = "[...document.querySelectorAll('main :is(h1,h2,h3,p,li,figure,[data-fig])')].filter(e=>!e.closest('.talk,figure p,figure li')).map(e=>e.dataset.fig||e.tagName)"
srv = subprocess.Popen(['node', 'board/fake.js', KEY], stdout=subprocess.PIPE, text=True)
API = f'http://127.0.0.1:{int(srv.stdout.readline())}/'


def hit(path):
    return json.load(urllib.request.urlopen(API + path))


def api(**q):
    return json.load(urllib.request.urlopen(API, json.dumps(q).encode()))


def note(i, **q):
    return api(**dict(a='note', id=f'aaaaaa{i}', s='section1', k='q', n='匿名', x='x', c=f'c{i}', kill='k' * 16) | q)


def pub(i, text, base, **q):
    return api(**dict(a='publish', id=f'pubver{i:02}', text=text, keys=['aaaaaa'], base=base, key=KEY) | q)


def wipe():
    """受け口の下書きと版を空にする。"""
    api(a='draft', id='wipewipe', text=None, was=[], force=True, key=KEY)
    for h in api(a='list', key=KEY)['history']:
        api(a='drop', id='wipewipe', v=h['id'], key=KEY)
    left = [k for k in hit('keys') if k.startswith(('d:', 'draft'))]
    assert not left, left


def rules():
    """受け口だけの決まり: 作者でなければ書けない・読めない・名のれない・書きすぎは止まる。版は半分だけ見えない。"""
    for a in ('draft', 'publish', 'restore', 'drop', 'open'):
        assert api(a=a, id='abcdefgh', text='x', keys=[], base='', was=[''], v='') == {'error': 'key'}, a
    assert api(a='publish', id='abcdefgh', text='x', keys=[], base='', key='wrong') == {'error': 'key'}
    long = 'あ' * 9000 + '😀' * 1500 + 'い' * 4000  # 1値 9KB に収まるように分けて持つ
    assert len(long.encode('utf-16-le')) // 2 == 16000 and pub(1, long, '')['doc'] == long
    assert pub(2, long + 'う', 'pubver01') == {'error': 'long'} and pub(2, '  ', 'pubver01') == {'error': 'empty'}
    assert pub(2, 'x', 'pubver01', keys=['<b>']) == {'error': 'bad'}
    r = api(a='list')
    assert r['doc'] == long and r['v'] == 'pubver01' and 'draft' not in r and 'history' not in r and 'owner' not in r
    assert pub(2, '二', '') == {'error': 'moved'} and api(a='list')['doc'] == long  # 別の端末が先に公開していた
    assert pub(2, '二', 'pubver01')['v'] == 'pubver02' and len(pub(2, '二', 'pubver01')['history']) == 2  # 送り直しは1つ
    hit('break')
    assert pub(3, long, 'pubver02') == {'error': 'disk'} and api(a='list')['doc'] == '二'  # 途中で失敗しても、前の版のまま
    hit('break')
    d = api(a='draft', id='draft001', text='下書き', base='pubver02', was=[''], key=KEY)
    assert d['draft']['text'] == '下書き' and d['doc'] == '二' and 'draft' not in api(a='list')
    assert api(a='draft', id='draft002', text='別の端末', base='', was=[''], key=KEY) == {'error': 'draft'}
    assert api(a='draft', id='draft003', text='続き', base='', was=['draft001', 'lost0000'], key=KEY)['draft']['text'] == '続き'
    assert api(a='restore', id='restore1', v='pubver01', base='', key=KEY) == {'error': 'moved'}
    r = api(a='restore', id='restore1', v='pubver01', base='pubver02', was=[''], key=KEY)
    assert r['doc'] == long and r['draft']['text'] == '続き'  # この端末が知らない下書きは、版を進めても残る
    r = api(a='restore', id='restore2', v='', base='restore1', was=['draft003'], key=KEY)
    assert r['doc'] == '' and r['history'][0]['original'] and r['draft'] is None
    base = 'restore2'
    for i in range(10, 18):
        base = pub(i, f'版{i}', base)['v']
    assert len(api(a='list', key=KEY)['history']) == 6 and len([k for k in hit('keys') if k.startswith('d:')]) == 6  # 古い版の本文は残らない
    wipe()

    for n in ('拓也', '武者野', 'Ｃｌａｕｄｅ', 'T a k u y a', '作 者'):
        assert note(0, n=n) == {'error': 'name'}, n
    assert note(0, x='  ') == {'error': 'empty'} and note(0, x='あ' * 501) == {'error': 'long'} and note(0, to='zzzzzz') == {'error': 'gone'}
    r = note(1)
    assert len(r['notes']) == 1 and 'kill' not in r['notes'][0] and not r['notes'][0]['o'] and len(note(1)['notes']) == 1  # 送り直しても1つ
    assert api(a='del', id='aaaaaa1', kill='z' * 16) == {'error': 'key'}
    note(2, to='aaaaaa1')
    assert [n.get('gone') for n in api(a='del', id='aaaaaa1', kill='k' * 16)['notes']] == [True, None]  # 返事があるので場所は残る
    assert api(a='del', id='aaaaaa2', kill='k' * 16)['notes'] == []  # 最後の返事が消えたら、場所も消える
    assert api(a='open', v=False, key=KEY)['closed'] and note(3) == {'error': 'closed'} and len(note(3, key=KEY, n='拓也')['notes']) == 1
    api(a='open', v=True, key=KEY), api(a='del', id='aaaaaa3', key=KEY)
    hit('forget')
    got = [note(10 + i, c='same').get('error') for i in range(6)]
    assert got == [None] * 5 + ['fast'], got  # 1つの端末は10分に5つ
    got = [note(30 + i).get('error') for i in range(16)]
    assert got == [None] * 15 + ['fast'], got  # 全部で10分に20
    assert 'error' not in note(60, key=KEY)
    for i in range(100, 340):
        last = note(i, key=KEY)
    assert last == {'error': 'full'}
    for n in api(a='list')['notes']:
        api(a='del', id=n['id'], key=KEY)
    assert api(a='list')['notes'] == []
    hit('forget')


def page(b, w, scheme='light', h=844, store=None):
    ctx = b.new_context(viewport=dict(width=w, height=h), color_scheme=scheme, storage_state=store)
    g = ctx.new_page()
    g.errors, g.ask, g.outside, g.down, g.lose, g.yes = [], [], [], False, False, True
    g.on('pageerror', lambda e: g.errors.append(str(e)))
    g.on('request', lambda r: r.url.startswith(('file:', 'data:', 'https://script.google.com/')) or g.outside.append(r.url))

    def dialog(d):
        g.ask.append(d.message)
        if not g.yes:
            return d.dismiss()
        d.accept('https://example.com/x') if d.type == 'prompt' else d.accept()
    g.on('dialog', dialog)

    def pipe(r):
        if g.down:
            return r.abort()
        got = r.fetch(url=API)
        r.abort() if g.lose else r.fulfill(response=got)  # lose: 届いたのに返事が来ない
    g.route('https://script.google.com/**', pipe)
    return g


def quiet(*pages):
    for g in pages:
        assert not g.errors and not g.outside, (g.errors, g.outside)


def visit(b, w=390, scheme='light'):
    """作者でない人がページを開く。受け口の返事が画面に出るまで待つ。"""
    g = page(b, w, scheme)
    with g.expect_response('https://script.google.com/**'):
        g.goto(URL)
    g.wait_for_function("document.querySelector('.talk .add')")
    return g


def author(b, w=1280, scheme='light', h=800, store=None):
    g = page(b, w, scheme, h, store)
    g.goto(URL + '#k=' + KEY)
    g.locator('.own').wait_for()
    return g


def open_editor(g):
    g.get_by_role('button', name='編集する').click()
    g.locator('.ed .CodeMirror').wait_for()
    return g


def value(g):
    return g.evaluate(f'{CM}.getValue()')


def put(g, text):
    g.evaluate(f't=>{CM}.setValue(t)', text)


def said(g, text):
    g.locator('.ed-top .msg', has_text=text).wait_for()


def shows(g, text):
    g.wait_for_function("t=>document.querySelector('main').textContent.includes(t)", arg=text)


def publish(g):
    g.get_by_role('button', name='公開する').click()
    said(g, '公開しました')


def press(g, name):
    g.locator('.ed .editor-toolbar').get_by_role('button', name=name, exact=True).click()


def write(g, box, text, name=None):
    box.locator('.add', has_text='＋').click()
    f = box.locator('.pen')
    if name is not None:
        f.get_by_label('名前を入れる').check()
        f.locator('.name').fill(name)
    f.locator('textarea').fill(text)
    f.get_by_role('button', name='送る').click()
    return f


def notes(b):
    g = visit(b)
    assert g.locator('.own').is_hidden() and g.locator('.talk').first.is_visible()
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
    other = visit(b)  # ほかの人には、消すボタンが出ない
    other.locator('.note').wait_for()
    assert other.locator('.note').get_by_role('button', name='消す').count() == 0
    quiet(g, other)
    other.context.close(), g.context.close()


def editing(b):
    """帯の全ボタン・段落の追加と並べ替え・図・下書き・公開・目印の確認・危ない文。"""
    original = visit(b)
    original.evaluate("document.querySelector('#rest').hidden=false;force();ring()")  # 予想の後の図も、描いた形で比べる
    words, order = original.evaluate(PLAIN), original.evaluate(ORDER)
    original.context.close()

    g = author(b)
    assert 'k=' not in g.url and not g.ask
    g.reload()  # 1回開けば、あとは普通の URL で出る
    g.locator('.own').wait_for()
    assert not g.evaluate("!!window.EasyMDE")  # 編集を開くまで、エディタは読まない
    open_editor(g)
    first = value(g)
    # 開いた直後の右側は、見る人のページと同じ文・同じ並び
    got = g.evaluate(PLAIN)
    at_ = next((i for i, (x, y) in enumerate(zip(got, words)) if x != y), min(len(got), len(words)))
    assert got == words, (len(got), len(words), got[at_ - 60:at_ + 80], words[at_ - 60:at_ + 80])
    assert g.evaluate(ORDER) == order, (g.evaluate(ORDER), order)
    assert g.locator('.ed-view #dial svg').is_visible() and g.locator('.ed-view #ring').evaluate('c=>c.width') > 100 and g.locator('.ed-view #force svg').is_visible()
    assert g.locator('.ed-view #rest').is_visible() and g.locator('.ed-view .talk').first.is_hidden() and not g.evaluate(SMALL), g.evaluate(SMALL)
    g.screenshot(path=OUT / 'board_edit_1280.png')

    # 左右が同じ所を指す
    at = first.split('\n').index(next(x for x in first.split('\n') if x.startswith('## 中をのぞいたら')))
    g.locator('.ed-write').hover()
    g.evaluate(f'n=>{CM}.scrollTo(null,{CM}.heightAtLine(n,"local"))', at)
    g.wait_for_function("(()=>{const v=document.querySelector('.ed-view'),h=[...v.querySelectorAll('h2')].find(h=>h.textContent.startsWith('中をのぞいたら'));return Math.abs(h.getBoundingClientRect().top-v.getBoundingClientRect().top)<60})()")
    g.screenshot(path=OUT / 'board_sync_1280.png')
    g.locator('.ed-view').hover()
    g.locator('.ed-view').evaluate('v=>v.scrollTop=0')
    g.wait_for_function(f'{CM}.getScrollInfo().top<20')

    # 帯の全ボタン
    for name, want, tag in (('見出し1', '# あ', 'h1'), ('見出し2', '## あ', 'h2'), ('見出し3', '### あ', 'h3'), ('太字', '**あ**', 'b'), ('斜体', '*あ*', 'i'),
                            ('取り消し線', '~~あ~~', 's'), ('リンク', '[あ](https://example.com/x)', 'a'), ('箇条書き', '- あ', 'ul li'),
                            ('番号つきの箇条書き', '1. あ', 'ol li'), ('引用', '> あ', 'p.ask')):
        put(g, 'あ')
        g.evaluate(f"{CM}.setSelection({{line:0,ch:0}},{{line:0,ch:1}})")
        press(g, name)
        assert value(g) == want, (name, value(g))
        g.locator(f'.ed-view main {tag}').filter(has_text='あ').first.wait_for()
    put(g, 'あ')
    g.evaluate(f"{CM}.setCursor({{line:0,ch:1}})")
    press(g, '区切り線')
    assert value(g).startswith('あ\n\n---'), value(g)
    g.locator('.ed-view main hr').wait_for()
    press(g, '元に戻す')
    assert value(g) == 'あ'
    press(g, 'やり直す')
    assert '---' in value(g)
    put(g, 'あ')
    g.evaluate(f"{CM}.focus();{CM}.setSelection({{line:0,ch:0}},{{line:0,ch:1}})")
    g.keyboard.press('Control+b')
    assert value(g) == '**あ**'
    g.keyboard.press('Control+z')
    assert value(g) == 'あ'
    g.evaluate(f"{CM}.setSelection({{line:0,ch:0}},{{line:0,ch:1}})")
    g.keyboard.press('Control+k')
    assert value(g) == '[あ](https://example.com/x)'
    g.keyboard.press('Control+s')
    said(g, '下書きを保存しました')
    assert api(a='list', key=KEY)['draft']['text'] == '[あ](https://example.com/x)'

    # 日本語の変換中に帯を押しても、自動保存が走っても、文は壊れない
    put(g, '前の文。')
    g.evaluate(f"{CM}.focus();{CM}.setCursor({{line:0,ch:4}})")
    ime = g.context.new_cdp_session(g)
    ime.send('Input.imeSetComposition', dict(text='にほんご', selectionStart=4, selectionEnd=4))
    g.wait_for_timeout(2500)
    ime.send('Input.insertText', dict(text='日本語'))
    said(g, '下書きを保存しました')
    assert value(g) == '前の文。日本語' and api(a='list', key=KEY)['draft']['text'] == '前の文。日本語', value(g)
    ime.send('Input.imeSetComposition', dict(text='へんかん', selectionStart=4, selectionEnd=4))
    press(g, '見出し2')
    assert value(g) == '## 前の文。日本語へんかん', value(g)

    # 段落を足して、並べ替える（キーボードで）
    put(g, first)
    g.evaluate(f'{CM}.focus()')
    g.keyboard.press('Control+End')
    g.keyboard.press('Enter')
    g.keyboard.type('足した段落です。')
    shows(g, '足した段落です。')
    g.keyboard.press('Shift+Home')
    g.keyboard.press('Control+x')
    g.evaluate(f"{CM}.setCursor({{line:2,ch:0}})")
    g.keyboard.press('Control+v')
    g.keyboard.press('Enter')
    g.keyboard.press('Enter')
    g.wait_for_function("document.querySelector('.ed-view main p').textContent==='足した段落です。'")

    # 下書きは、見る人に出ない
    said(g, '下書きを保存しました')
    v = visit(b)
    assert '足した段落' not in v.locator('main').inner_text() and 'draft' not in api(a='list')
    g.get_by_role('button', name='閉じる').click()
    g.locator('.ed').wait_for(state='detached')
    assert g.evaluate(PLAIN) == words and g.locator('.own').is_visible() and g.locator('body > main').count() == 1
    open_editor(g)
    assert '足した段落です。' in value(g)
    said(g, '下書きの続き')

    # 公開すると、見る人に出る
    publish(g)
    v.reload()
    shows(v, '足した段落です。')
    assert v.locator('main > p').first.inner_text() == '足した段落です。' and v.locator('.own').is_hidden()
    assert v.locator('#rest').is_hidden()  # 予想を選ぶまで、続きは隠れる
    v.locator('#quiz button').nth(2).click()
    assert v.locator('#rest').is_visible() and '当たり' in v.inner_text('#yours') and v.locator('#ring').evaluate('c=>c.width') > 100
    assert v.evaluate(WIDE) <= 0
    v.screenshot(path=OUT / 'board_published_390.png', full_page=True)
    v.down = True  # 受け口につながらなくても、前に見た版が出る
    v.reload()
    shows(v, '足した段落です。')
    v.down = False

    # 目印が欠けた・二重・クイズより前に結果の図
    public = api(a='list')['v']
    g.yes = False
    for text, word in ((first.replace('【図: 輪を消す実験】', ''), '目印がありません：図: 輪を消す実験'),
                       (first + '\n【図: 時計の文字盤】\n', '目印が2つ以上あります：図: 時計の文字盤'),
                       (first + '\n【図: 知らない図】\n', 'この目印の図はありません：図: 知らない図')):
        put(g, text)
        g.get_by_role('button', name='公開する').click()
        said(g, '公開していません')
        assert word in g.ask[-1], g.ask[-1]
    g.locator('.ed-view .nofig').wait_for()
    quiz, ring = '【クイズ: このまま続けたら】', '【図: 数字が輪に並ぶ】'
    for text, word in ((first.replace(quiz, ''), '目印がありません：クイズ'), (first.replace(ring, '').replace(quiz, f'{ring}\n\n{quiz}'), '予想クイズより前に')):
        put(g, text)
        g.get_by_role('button', name='公開する').click()
        said(g, '公開していません')
        assert word in g.ask[-1] and 'このままでは公開できません' in g.ask[-1], g.ask[-1]
    assert api(a='list')['v'] == public
    g.yes = True

    # 危ない HTML とリンクは、ただの文字
    bad = '<img src=x onerror=alert(1)><script>alert(2)</script> [a](javascript:alert(3)) [b](http://example.com/) [c](data:text/html,x) [d](https://example.com/ok) [e](how-it-works.html)'  # 相対の名前は公開先で切れるので、リンクにしない
    put(g, first + '\n' + bad + '\n')
    publish(g)
    n = len(g.ask)
    v.reload()
    shows(v, '<img src=x')
    shows(v, '[e](how-it-works.html)')
    v.locator('#quiz button').nth(0).click()
    assert v.locator('main img,main script').count() == 0
    assert [a for a in v.locator('main a').evaluate_all('x=>x.map(a=>a.getAttribute("href"))') if 'example' in a or 'how' in a or ':' in a][-1:] == ['https://example.com/ok']
    assert not v.locator('main a[href^="javascript"],main a[href^="data"],main a[href^="http:"]').count() and len(g.ask) == n
    quiet(g, v)
    v.context.close(), g.context.close()


def trouble(b):
    """通信の失敗で文が残る・返事が来なくても二重にならない・前の版へ戻す。"""
    wipe()
    g = open_editor(author(b))
    first = value(g)
    put(g, first + '\n一つめの版。\n')
    publish(g)
    g.down = True
    put(g, first + '\n送れない文。\n')
    said(g, '下書きを保存できません')
    g.get_by_role('button', name='公開する').click()
    said(g, '公開できません')
    assert '送れない文。' in value(g)
    g.screenshot(path=OUT / 'board_offline_1280.png')
    g.get_by_role('button', name='閉じる').click()  # 閉じても、開き直しても、文は残る
    g.locator('.ed').wait_for(state='detached')
    assert '下書きを送れていません' in g.ask[-1]
    g.down = False
    g.reload()
    g.locator('.own').wait_for()
    open_editor(g)
    said(g, '送れていない文')
    assert '送れない文。' in value(g)

    g.lose = True  # 保存は届いたが、返事が来ない
    put(g, first + '\n返事の来ない文。\n')
    said(g, '下書きを保存できません')
    g.lose = False
    g.get_by_role('button', name='下書き保存').click()
    said(g, '下書きを保存しました')
    g.lose = True
    g.get_by_role('button', name='公開する').click()
    said(g, '公開できません')
    g.lose = False
    n, count = len(g.ask), len(api(a='list', key=KEY)['history'])
    publish(g)
    assert len(g.ask) == n and len(api(a='list', key=KEY)['history']) == count == 2

    v = visit(b)
    shows(v, '返事の来ない文。')
    g.get_by_role('button', name='前の版').click()
    g.locator('.ed-hist button', has_text='この版に戻す').first.wait_for()
    assert g.locator('.ed-hist').get_by_text('公開中').count() == 1 and not g.evaluate(SMALL)
    g.screenshot(path=OUT / 'board_history_1280.png')
    g.locator('.ed-hist button', has_text='この版に戻す').click()
    said(g, '前の版に戻しました')
    assert '一つめの版。' in value(g) and '返事の来ない文' not in value(g)
    v.reload()
    shows(v, '一つめの版。')
    g.get_by_role('button', name='前の版').click()
    g.get_by_role('button', name='ページの最初の文に戻す').click()
    said(g, '前の版に戻しました')
    assert value(g) == first and api(a='list')['doc'] == ''
    v.reload()
    v.wait_for_function("!document.querySelector('main').textContent.includes('一つめの版')")

    put(g, first + '\n捨てる下書き。\n')
    said(g, '下書きを保存しました')
    g.get_by_role('button', name='前の版').click()
    g.get_by_role('button', name='下書きを捨てる').click()
    said(g, '下書きを捨てました')
    assert value(g) == first and api(a='list', key=KEY)['draft'] is None
    quiet(g, v)
    v.context.close(), g.context.close()


def two_devices(b):
    wipe()
    a, c = open_editor(author(b)), open_editor(author(b))
    first = value(a)
    put(a, first + '\nAの下書き。\n')
    said(a, '下書きを保存しました')
    put(c, first + '\nCの下書き。\n')
    said(c, '別の端末の下書きがある')
    assert 'Aの下書き' in api(a='list', key=KEY)['draft']['text']
    c.yes = False
    c.get_by_role('button', name='下書き保存').click()
    said(c, '別の端末の下書きがある')
    assert 'Aの下書き' in api(a='list', key=KEY)['draft']['text']
    publish(a)
    c.get_by_role('button', name='公開する').click()
    said(c, '公開していません')
    assert '別の端末で先に公開' in c.ask[-1] and 'Aの下書き' in api(a='list')['doc']
    c.yes = True
    publish(c)
    assert 'Cの下書き' in api(a='list')['doc'] and len(api(a='list', key=KEY)['history']) == 2
    quiet(a, c)
    a.context.close(), c.context.close()

    # 下書きだけある端末の文は、別の端末が公開しても消えない
    wipe()
    a, c = open_editor(author(b)), open_editor(author(b))
    put(a, first + '\nAの書きかけ。\n')
    said(a, '下書きを保存しました')
    put(c, first + '\nCの公開文。\n')
    said(c, '別の端末の下書きがある')
    publish(c)
    said(c, '別の端末の下書きは、消さずに残しています')
    now = api(a='list', key=KEY)
    assert 'Cの公開文' in now['doc'] and 'Aの書きかけ' in now['draft']['text']

    # 「この版に戻す」の間に別の端末が公開していたら、一覧を取り直して、もう一度で戻る
    put(c, first + '\nCの二つめ。\n')
    said(c, '別の端末の下書きがある')
    publish(c)
    c.get_by_role('button', name='前の版').click()
    c.locator('.ed-hist button', has_text='この版に戻す').first.wait_for()
    api(a='publish', id='other001', text='よその公開。', keys=[], base=api(a='list')['v'], was=[''], key=KEY)
    c.locator('.ed-hist button', has_text='この版に戻す').first.click()
    said(c, '一覧を取り直した')
    assert api(a='list')['doc'] == 'よその公開。'
    c.locator('.ed-hist button', has_text='この版に戻す').first.click()
    said(c, '前の版に戻しました')
    assert 'Cの二つめ' in api(a='list')['doc'] and 'Aの書きかけ' in api(a='list', key=KEY)['draft']['text']

    # 公開した文をいちど戻してから、同じ文をもう一度公開しても、ちゃんと出る
    put(c, first + '\nもう一度出す文。\n')
    publish(c)
    c.get_by_role('button', name='前の版').click()
    c.get_by_role('button', name='ページの最初の文に戻す').click()
    said(c, '前の版に戻しました')
    put(c, first + '\nもう一度出す文。\n')
    publish(c)
    assert 'もう一度出す文' in api(a='list')['doc']

    # クイズのすぐ下に区切り線を置いても、予想の答え合わせは見出しの下のまま
    divided = re.sub('(【クイズ[^】]*】)', lambda m: m[1] + '\n\n---', first)
    assert divided != first
    put(c, divided)
    c.wait_for_function("document.querySelector('#rest hr')")
    assert c.evaluate("document.getElementById('yours').previousElementSibling.tagName") in ('H1', 'H2', 'H3')
    quiet(a, c)
    a.context.close(), c.context.close()


def keeping_notes(b):
    """見出しを直しても動かしても、書き込みは付いていく。行き先が無くなれば最後の節に出る。"""
    wipe()
    for n in api(a='list')['notes']:
        api(a='del', id=n['id'], key=KEY)
    v = visit(b)
    box = v.locator('h2:has-text("3割だけ見せて") ~ .talk').first
    title = v.locator('main h1').inner_html()
    assert '<wbr>' in title
    write(v, box, 'ここの節への質問')
    box.locator('.note').wait_for()

    def under():
        v.reload()
        v.wait_for_function("document.querySelector('.note')")
        if v.locator('#rest').is_hidden():
            v.locator('#quiz button').nth(2).click()
        return v.evaluate("(()=>{let e=document.querySelector('.note').closest('.talk');while(e&&e.tagName!=='H2'&&e.tagName!=='H1')e=e.previousElementSibling;return e.textContent})()")

    g = open_editor(author(b))
    first = value(g)
    renamed = first.replace('## 3割だけ見せて、7割は隠した', '## 見せるのは3割だけ')
    assert renamed != first
    put(g, renamed)
    publish(g)
    assert under() == '見せるのは3割だけ'
    assert v.locator('main h1').inner_html() == title  # 直していない見出しは、折り返し位置も同じ
    start = renamed.index('## 見せるのは3割だけ')
    end = renamed.index('## ', start + 3)
    section, rest = renamed[start:end], renamed[:start] + renamed[end:]
    cut = rest.index('## 選んだのは')
    put(g, rest[:cut] + section + rest[cut:])  # 節ごと前へ動かす
    publish(g)
    assert under() == '見せるのは3割だけ' and v.locator('main h2').first.inner_text() == '見せるのは3割だけ'
    put(g, rest)  # 節を消す
    publish(g)
    assert under() == v.locator('main h2').last.inner_text()
    g.get_by_role('button', name='前の版').click()
    g.get_by_role('button', name='ページの最初の文に戻す').click()
    said(g, '前の版に戻しました')
    assert under() == '3割だけ見せて、7割は隠した'
    quiet(g, v)
    v.context.close(), g.context.close()


def screens(b):
    """狭い画面と明暗。作者の帯・書き込みの止め再開・合言葉の扱い。"""
    wipe()
    for w, scheme in ((320, 'light'), (390, 'light'), (390, 'dark'), (1280, 'dark')):
        g = author(b, w, scheme)
        assert g.evaluate(WIDE) <= 0 and not g.evaluate(SMALL), (w, g.evaluate(SMALL))
        g.screenshot(path=OUT / f'board_owner_{w}_{scheme}.png')
        open_editor(g)
        assert g.evaluate(WIDE) <= 0 and not g.evaluate(SMALL), (w, g.evaluate(SMALL))
        g.screenshot(path=OUT / f'board_write_{w}_{scheme}.png')
        if w < 800:
            assert g.locator('.ed-view').is_hidden()
            put(g, value(g).replace('## 選んだのは', '## 狭い画面で直した'))
            g.get_by_role('button', name='表示', exact=True).click()
            assert g.locator('.ed-view').is_visible() and g.locator('.ed-write').is_hidden()
            shows(g, '狭い画面で直した')
            assert g.locator('.ed-view').evaluate('v=>v.scrollWidth-v.clientWidth') <= 0
            g.screenshot(path=OUT / f'board_view_{w}_{scheme}.png')
            g.locator('.ed-view').evaluate('v=>v.scrollTop=2600')
            g.wait_for_timeout(200)
            g.screenshot(path=OUT / f'board_view2_{w}_{scheme}.png')
            g.get_by_role('button', name='編集', exact=True).click()
            assert g.locator('.ed-write').is_visible()
        else:
            g.locator('.ed-view').evaluate('v=>v.scrollTop=2600')
            g.wait_for_timeout(200)
            g.screenshot(path=OUT / f'board_view2_{w}_{scheme}.png')
        quiet(g)
        g.context.close()
        wipe()
    g = author(b)
    v = visit(b)
    g.click('text=書き込みを止める')
    g.get_by_text('書き込みを再開').wait_for()
    v.reload()
    v.locator('.note').first.wait_for()
    assert v.locator('.talk .add:visible').count() == 0 and v.get_by_role('button', name='返事する').count() == 0
    g.click('text=書き込みを再開')
    g.get_by_text('書き込みを止める').wait_for()
    g.click('text=この端末の編集をやめる')
    assert g.locator('.own').is_hidden()
    g.reload()
    g.locator('.note').first.wait_for()
    assert g.locator('.own').is_hidden()
    quiet(g, v)
    g.context.close(), v.context.close()
    bad = page(b, 390)
    bad.goto(URL + '#k=' + 'x' * 24)
    bad.locator('.note').first.wait_for()
    assert '合いません' in bad.ask[0] and bad.locator('.own').is_hidden() and bad.get_by_role('button', name='編集する').count() == 0
    bad.context.close()
    off = page(b, 390)  # 受け口が落ちていても、お話は読める
    off.down = True
    off.goto(URL)
    off.get_by_text('読み込めませんでした').first.wait_for()
    assert off.locator('main > p').first.is_visible() and not off.errors
    off.context.close()
    nojs = b.new_context(java_script_enabled=False).new_page()
    nojs.goto(URL)
    assert nojs.locator('#answer').is_visible()
    nojs.context.close()


try:
    rules()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for step in (notes, editing, trouble, two_devices, keeping_notes, screens):
            step(br)
            print('済', step.__name__, flush=True)
        br.close()
finally:
    srv.kill()
print('BOARD=0')
