r"""式を書くための小さな記法を MathML に変える（外部の読み込みなしで式を出すため）。

本文の \( ... \) は文中の式、\[ ... \] は箱に入れた式になる。TeX に似せてあるが、使えるのは下の表にある物だけ。
複数行の式は \\ で改行し、& でそろえる。行列は \mat{1 & 2 \\ 3 & 4}。知らない命令は黙って通さず、止まる。
"""
import html
import re

LETTERS = dict(alpha='α', theta='θ', eta='η', lambda_='λ', omega='ω', pi='π', phi='φ', psi='ψ', partial='∂', Delta='Δ', ell='ℓ', R='ℝ')
SIGNS = dict(cdot='·', times='×', in_='∈', le='≤', ge='≥', ne='≠', approx='≈', gets='←', to='→', then='⇒', dots='…', top='⊤', quad=' ')
WORDS = {'cos', 'sin', 'ln', 'softmax', 'ReLU', 'mod', 'max', 'argmax'}
TOKEN = re.compile(r'\\\\|\\[A-Za-z]+|\\[{}]|\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?|[぀-ヿ㐀-鿿々]+|\s+|.', re.S)


class Parser:
    def __init__(self, src):
        self.t = [t for t in TOKEN.findall(src) if not t.isspace()]
        self.i = 0
        self.after = False  # 直前に数か文字が来ていれば True。マイナスが引き算か、負の数の印かを分ける

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def next(self):
        self.i += 1
        return self.t[self.i - 1]

    def group(self):
        """{ ... } の中身、または次の1つ。"""
        if self.peek() != '{':
            return self.atom()
        self.next()
        r = self.row({'}'})
        self.next()
        return f'<mrow>{r}</mrow>'

    def raw(self):
        """\\text{ ... } の中身をそのまま返す。"""
        assert self.next() == '{'
        out = ''
        while self.peek() != '}':
            out += self.next()
        self.next()
        return html.escape(out)

    def cells(self, stop):
        rows = [[]]
        while True:
            rows[-1].append(self.row(stop | {'&', '\\\\'}))
            t = self.peek()
            if t not in ('&', '\\\\'):
                return rows
            self.next()
            if t == '\\\\':
                rows.append([])

    def atom(self):
        was, t = self.after, self.next()
        self.after = t[0].isalnum() or t in ')°}' or t[1:] in LETTERS
        if t == '-' and not was:
            return '<mo form="prefix" lspace="0" rspace="0">−</mo>'
        if t[0].isdigit():
            return f'<mn>{t}</mn>'
        if t == '‖':
            return '<mo stretchy="false" lspace="0" rspace="0">‖</mo>'
        if t[0] != '\\':
            if t.isalpha():
                return f'<mi>{t}</mi>' if t.isascii() else f'<mtext>{t}</mtext>'
            return f"<mo>{ {'-': '−', "'": '′', '<': '&lt;', '>': '&gt;'}.get(t, t)}</mo>"
        n = t[1:]
        if n in '{}':
            return f'<mo>{n}</mo>'
        if n in WORDS:
            return f'<mi>{n}</mi><mo>&#8289;</mo>' if n not in ('mod',) else '<mspace width=".3em"></mspace><mi>mod</mi><mspace width=".3em"></mspace>'
        if n == 'sum':
            return '<mo movablelimits="false">∑</mo>'
        if n == 'text':
            return f'<mtext>{self.raw()}</mtext>'
        if n == 'frac':
            return f'<mfrac>{self.group()}{self.group()}</mfrac>'
        if n == 'sqrt':
            return f'<msqrt>{self.group()}</msqrt>'
        if n in ('hat', 'bar'):
            return f'<mover accent="true">{self.group()}<mo stretchy="false">{"^" if n == "hat" else "¯"}</mo></mover>'
        if n == 'mat':
            assert self.next() == '{'
            rows = self.cells({'}'})
            self.next()
            return '<mrow><mo>(</mo><mtable class="mat">' + ''.join('<mtr>' + ''.join(f'<mtd>{c}</mtd>' for c in r) + '</mtr>' for r in rows) + '</mtable><mo>)</mo></mrow>'
        for table, tag in ((LETTERS, 'mi'), (SIGNS, 'mo')):
            for key in (n, n + '_'):
                if key in table:
                    return '<mspace width="1.2em"></mspace>' if n == 'quad' else f'<{tag}>{table[key]}</{tag}>'
        raise ValueError(f'知らない命令: {t}')

    def row(self, stop):
        out = []
        while self.peek() is not None and self.peek() not in stop:
            base, sub, sup = self.atom(), None, None
            while self.peek() in ('_', '^'):
                if self.next() == '_':
                    sub = self.group()
                else:
                    sup = self.group()
            if sub or sup:
                big = '∑' in base
                tag = ('munderover' if big else 'msubsup') if sub and sup else ('munder' if big else 'msub') if sub else ('mover' if big else 'msup')
                if base.count('</') > 1:
                    base = f'<mrow>{base}</mrow>'
                base = f'<{tag}>{base}{sub or ""}{sup or ""}</{tag}>'
            out.append(base)
        return ''.join(out)


def inline(src):
    p = Parser(src)
    r = p.row(set())
    return f'<math><mrow>{r}</mrow></math>'


def block(src):
    p = Parser(src)
    rows = p.cells(set())
    if len(rows) == 1 and len(rows[0]) == 1:
        body = f'<mrow>{rows[0][0]}</mrow>'
    else:
        body = '<mtable class="al">' + ''.join('<mtr>' + ''.join(f'<mtd>{c}</mtd>' for c in r) + '</mtr>' for r in rows) + '</mtable>'
    return f'<div class="eq"><math display="block" displaystyle="true">{body}</math></div>'


def convert(page):
    page = re.sub(r'\\\[(.+?)\\\]', lambda m: block(html.unescape(m[1])), page, flags=re.S)
    return re.sub(r'\\\((.+?)\\\)', lambda m: inline(html.unescape(m[1])), page, flags=re.S)
