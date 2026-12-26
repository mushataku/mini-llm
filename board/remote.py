"""公開中の受け口を、作者の合言葉で読む・確かめる。
python board/remote.py list  <控えのファイル>   拓也が直した文を、直す前の文と並べて出す（story.html を直す前に必ず見る）
python board/remote.py check <控えのファイル>   書く・直す・断る・消すを1回ずつ試し、試した書き込みと直しを消す（作者だけに見える「1つ前の文」に、確認用の1件が残る）"""
import json
import pathlib
import re
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).parent.parent
API = re.search(r"API='([^']+)'", (ROOT / 'board.js').read_text(encoding='utf-8'))[1]


def call(**q):
    t = time.time()
    r = json.load(urllib.request.urlopen(API, json.dumps(q).encode() if q else None, timeout=40))
    print(q.get('a', '読む'), f'{time.time() - t:.1f}秒', r.get('error', ''))
    return r


def main(what, key):
    if what == 'list':
        r = call(a='list', key=key)
        for i, t in r['edits'].items():
            print(f"\n[{i}]\n  前: {r['orig'].get(i)}\n  後: {t or '（消した）'}")
        return print(f"\n直した文 {len(r['edits'])}件・書き込み {len(r['notes'])}件")
    assert 'owner' not in call()
    assert call(a='edit', id='livecheck', t='x', orig='y') == {'error': 'key'} == call(a='edit', id='livecheck', t='x', orig='y', key='x' * 32)
    note = dict(a='note', id='livecheck', s='livecheck', k='m', n='動作確認', x='すぐ消します', c='livecheck', kill='livecheck-livecheck')
    try:
        assert any(n['id'] == 'livecheck' and not n['o'] for n in call(**note)['notes'])
        assert call(a='edit', id='livecheck', t='直し', orig='元', key=key)['edits']['livecheck'] == '直し'
    finally:
        call(a='reset', id='livecheck', key=key)
        left = call(a='del', id='livecheck', kill=note['kill'])
    assert 'livecheck' not in left['edits'] and all(n['id'] != 'livecheck' for n in left['notes'])
    print('LIVE=0')


if __name__ == '__main__':
    main(sys.argv[1], pathlib.Path(sys.argv[2]).read_text(encoding='utf-8').strip().split('=', 1)[1])
