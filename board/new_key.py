"""作者用の合言葉を作り直す。python board/new_key.py <控えのファイル>
合言葉は控えのファイルにだけ書き、Code.gs にはハッシュだけを入れる。このあと README の手順で受け口を公開し直すと、古い専用リンクは使えなくなる。"""
import hashlib
import pathlib
import re
import secrets
import sys

key = secrets.token_urlsafe(24)
gs = pathlib.Path(__file__).parent / 'src' / 'Code.gs'
code, n = re.subn(r"const OWNER_HASH = '[^']*'", f"const OWNER_HASH = '{hashlib.sha256(key.encode()).hexdigest()}'", gs.read_text(encoding='utf-8'))
assert n == 1
pathlib.Path(sys.argv[1]).write_text(f'MINI_LLM_BOARD_KEY={key}\n', encoding='utf-8', newline='\n')
gs.write_text(code, encoding='utf-8', newline='\n')
print('作り直しました')
