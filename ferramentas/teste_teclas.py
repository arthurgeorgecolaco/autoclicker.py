"""Testa o filtro de tecla de verdade (v42: amarelo em volta da tecla) nas fotos de teclas.

Uso:  python3 ferramentas/teste_teclas.py <pasta diagnostico>
Para cada foto com tecla "acesa", mede em quantos setores de 30° em volta dela há amarelo.
Tecla real tem anel + bolinhas (>= ANEL_SETORES_MIN); o personagem ao lado não.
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


for f in sorted(glob.glob(os.path.join(sys.argv[1], "fuga_*", "teclas", "*viu-[ad]_*.png"))):
    img = carregar(f)
    e = img.w / 700                          # a foto larga vai de cx-350e até cx+350e
    cx, cy = 350 * e, 170 * e
    tecla = os.path.basename(f).split("viu-")[1][0]
    x1, x2 = (0, cx - 200 * e) if tecla == "a" else (cx + 200 * e, img.w)
    lado = img.recorte(int(x1), int(cy + 60 * e), int(x2), int(cy + 220 * e))
    r = visao.procurar(lado, *P.TECLA, bloco=max(6, round(24 * e / 2) * 2))
    t = P.PescarProjectSlayers()
    t.esc = e
    n = P.PescarProjectSlayers.anel_em_volta(lado, *t.centro_tecla(lado, r))
    print(f"{os.path.relpath(f, sys.argv[1])[:62]:62} setores {n:2d} {'TECLA' if n >= P.ANEL_SETORES_MIN else '-'}")
