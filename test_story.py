"""お話のページの検算。文に出ている数字を、runs/ の記録から数え直して突き合わせる。"""
import json
import pathlib
import re

PAGE = pathlib.Path('docs/story.html').read_text(encoding='utf-8')
TEXT = re.sub(r'<[^>]+>', '', PAGE[PAGE.index('<main>'):PAGE.index('</main>')])


def acc(name, i, step, key='test_acc'):
    log = json.loads(pathlib.Path(f'runs/{name}.json').read_text(encoding='utf-8'))['log']
    return next(r[key][i] for r in log if r['step'] == step)


def test_numbers_match_the_runs():
    assert '{{' not in PAGE and 'null,$=' not in PAGE
    assert acc('main', 2, 200, 'train_acc') == 1 and '200回くり返すと、練習問題は全問正解' in TEXT
    assert f"{acc('main', 2, 200):.1%}" == '1.5%' and '1.5%' in TEXT
    assert f"{acc('main', 2, 5000):.0%}" == '17%' and '5,000回でも17%' in TEXT
    assert acc('main', 2, 7200) == 1 and acc('main', 2, 7100) < 1 and '7,200回で、初めて見る問題も全問正解' in TEXT
    assert 7200 / 200 == 36 and '36倍' in TEXT
    assert f"{acc('pair', 0, 10000):.1%}" == '2.2%' and '1万回続けても2.2%' in TEXT
    assert acc('main', 1, 8400) > .99 and acc('late', 0, 13100) > .99 and '8,400回と13,100回' in TEXT


def test_public_copy_links_only_to_published_pages():
    for name in ('story', 'how'):
        links = re.findall(r'href="([^"#]+)', pathlib.Path(f'docs/{name}-public.html').read_text(encoding='utf-8'))
        assert links and all(x.startswith('https://') for x in links), links
