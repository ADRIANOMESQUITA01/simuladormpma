
import sys
import re
from pathlib import Path

def fix_file(path_in, path_out=None):
    p = Path(path_in)
    if not p.exists():
        print(f"[ERRO] Arquivo não encontrado: {p}")
        sys.exit(1)
    txt = p.read_text(encoding="utf-8", errors="ignore")

    # 1) Corrigir docstrings escapadas
    txt = txt.replace('\\"""', '"""').replace('\"\"\"', '"""')

    # 2) Corrigir strings com aspas escapadas
    txt = txt.replace('\\\"', '"')

    # 3) Correção comum: unidade=\"R$\" -> unidade="R$"
    txt = txt.replace('unidade=\\"R$\\"', 'unidade="R$"')

    # 4) Opcional: normalizar quebras de linha para \n
    txt = txt.replace('\r\n', '\n')

    # 5) Salvar
    out = Path(path_out) if path_out else p.with_name(p.stem + "_fix.py")
    out.write_text(txt, encoding="utf-8")
    print(f"[OK] Arquivo corrigido salvo em: {out}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python fix_escapes_simulador.py <caminho_do_arquivo.py> [saida.py]")
        sys.exit(0)
    path_in = sys.argv[1]
    path_out = sys.argv[2] if len(sys.argv) > 2 else None
    fix_file(path_in, path_out)
