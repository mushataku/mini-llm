"""公開中の受け口を、作者の合言葉で読む・確かめる。
python board/remote.py list  <控えのファイル>   画面で公開した文と下書きを出す（story.html を直す前に必ず見る）
python board/remote.py check <控えのファイル>   書く・消す・下書き・断るを1回ずつ試して、試した跡を消す（見る人に出る文は変えない）"""
import datetime
import json
import pathlib
import re
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).parent.parent
API = re.search(r"API='([^']+)'", (ROOT / 'board.js').read_text(encoding='utf-8'))[1]
JST = datetime.timezone(datetime.timedelta(hours=9))


def call(**q):
    t = time.time()
    r = json.load(urllib.request.urlopen(API, json.dumps(q).encode() if q else None, timeout=40))
    print(q.get('a', '読む'), f'{time.time() - t:.1f}秒', r.get('error', ''))
    return r


def when(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, JST).strftime('%m-%d %H:%M')


def show(r):
    for i, h in enumerate(r['history']):
        print(f"版 {when(h['at'])} {'最初の文' if h['original'] else str(h['n']) + '字'}{'（公開中）' if not i else ''}")
    d = r['draft']
    for name, text in (('公開中の文', r['doc']), ('下書き', d and d['text'])):
        if text:
            print(f'\n----- {name} -----\n{text}')
    print(f"\n公開中: {'画面で直した文' if r['doc'] else 'story.html のまま'}・下書き: {'あり' if d else 'なし'}・書き込み {len(r['notes'])}件")


def main(what, key):
    if what == 'list':
        return show(call(a='list', key=key))
    before = call(a='list', key=key)
    assert 'owner' not in call() and 'draft' not in call()
    draft = dict(a='draft', id='livecheck', text='確認', base=before['v'], was=[''])
    assert call(**draft) == {'error': 'key'} == call(**draft, key='x' * 32)
    note = dict(a='note', id='livecheck', s='livecheck', k='m', n='動作確認', x='すぐ消します', c='livecheck', kill='livecheck-livecheck')
    try:
        assert any(n['id'] == 'livecheck' and not n['o'] for n in call(**note)['notes'])
        if before['draft']:
            print('下書きがあるので、下書きの確認は飛ばす')
        else:
            assert call(**draft, key=key)['draft']['text'] == '確認' and 'draft' not in call()
    finally:
        call(a='draft', id='livecheckend', text=None, was=['livecheck'], key=key)  # 消えるのは、試した下書きだけ
        left = call(a='del', id='livecheck', kill=note['kill'])
    after = call(a='list', key=key)
    assert all(n['id'] != 'livecheck' for n in left['notes']) and after['draft'] == before['draft'] and after['v'] == before['v']
    print('LIVE=0')


if __name__ == '__main__':
    main(sys.argv[1], pathlib.Path(sys.argv[2]).read_text(encoding='utf-8').strip().split('=', 1)[1])
