"""note/ の原稿の式を MathML にして docs/ に同じ名前で置く。python note/build.py
式の書き方は mathml.py。《 》で囲んだ所は、パラメータとして青くする。"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import mathml  # noqa: E402

css = (ROOT / 'parts.css').read_text(encoding='utf-8')
for src in sorted((ROOT / 'note').glob('*.html')):
    page = mathml.convert(src.read_text(encoding='utf-8'))
    page = page.replace('<mo>《</mo>', '<mrow class="k">').replace('<mo>》</mo>', '</mrow>')
    (ROOT / 'docs' / src.name).write_text(page.replace('/*CSS*/', css), encoding='utf-8', newline='\n')
