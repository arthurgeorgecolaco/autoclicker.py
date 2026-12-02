"""Testa o detector do peixe dourado (v39) nas fotos da caixa-preta do PC.

Uso:  python3 ferramentas/teste_dourado.py <pasta diagnostico>
As fotos da caixa-preta são salvas pela metade: aqui elas são ampliadas 2x de volta.
Mostra quantos pixels dourados há em volta do centro do anel e se conta como dourado
(OURO_MINIMO). Peixe dourado (inclusive com a tela de raridade) deve dar OURO; peixe branco não.
"""
import glob
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image  # noqa: E402
import visao  # noqa: E402
import tarefas.pescar_project_slayers as P  # noqa: E402


def carregar(caminho):
    im = Image.open(caminho).convert("RGBA")
    im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
    r, g, b, a = im.split()
    return visao.Imagem(im.width, im.height, Image.merge("RGBA", (b, g, r, a)).tobytes())


t = P.PescarProjectSlayers()
t.esc = 1.0
pasta = sys.argv[1]
fotos = sorted(glob.glob(os.path.join(pasta, "fuga_*", "*.png")))
fotos += sorted(glob.glob(os.path.join(pasta, "fuga_*", "teclas", "*.png")))
for f in fotos:
    img = carregar(f)
    # foto do medidor (img): o arco fica no meio; foto das teclas (foto grande): 350 px da esquerda
    cx, cy = (350, 170) if os.sep + "teclas" + os.sep in f else (220, 170)
    centro, _, _ = t.ler_ponteiro(img, (cx, cy + 140))
    centro = centro or (cx, cy + 140)
    m = P.OURO_MEIO
    caixa = t._recorte_tela(img, centro[0] - m, centro[1] - m, centro[0] + m, centro[1] + m)
    n = visao.procurar(caixa, *P.AMARELO_AVISO)["n"] if caixa else 0
    print(f"{os.path.relpath(f, pasta)[:58]:58} dourados {n:5d} {'OURO' if t.peixe_dourado(img, centro) else ''}")
