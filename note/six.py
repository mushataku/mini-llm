"""note/six.html の式を MathML にして docs/six.html を作る。python note/six.py
式の書き方は mathml.py。《 》で囲んだ所は、つまみとして青くする。"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import mathml  # noqa: E402

page = mathml.convert((ROOT / 'note/six.html').read_text(encoding='utf-8'))
page = page.replace('<mo>《</mo>', '<mrow class="k">').replace('<mo>》</mo>', '</mrow>')
page = page.replace('/*CSS*/', (ROOT / 'parts.css').read_text(encoding='utf-8'))
(ROOT / 'docs/six.html').write_text(page, encoding='utf-8', newline='\n')
