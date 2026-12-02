"""Testa a leitura das bolinhas do A/D (v40) nas fotos de teclas da caixa-preta do PC.

Uso:  python3 ferramentas/teste_bolinhas.py <pasta diagnostico>
Para cada foto de teclas com uma tecla acesa, acha a tecla do mesmo jeito que o minijogo
(quadradinho claro mais cheio) e conta as bolinhas amarelas embaixo dela (etapas que faltam).
As fotos são salvas pela metade: aqui são ampliadas 2x de volta.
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
bloco = 24
for f in sorted(glob.glob(os.path.join(sys.argv[1], "fuga_*", "teclas", "*viu-[ad]_*.png"))):
    img = carregar(f)
    cx, cy = 350, 170                       # a foto larga começa em cx-350, cy-170
    tecla = os.path.basename(f).split("viu-")[1][0]
    x1, x2 = (0, cx - 200) if tecla == "a" else (cx + 200, img.w)
    lado = img.recorte(x1, cy + 60, x2, cy + 220)
    r = visao.procurar(lado, *P.TECLA, bloco=bloco)
    print(f"{os.path.relpath(f, sys.argv[1])[:60]:60} faltam {t.bolinhas_faltando(img, r['x'], r['y'])}")
