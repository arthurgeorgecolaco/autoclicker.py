"""Testes das missões (Runo e Akio): caminho de volta e leitura da conversa nos vídeos.

Uso:  python3 ferramentas/teste_missoes.py [pasta_quadros_runo] [pasta_quadros_akio]
(quadros a 10/s, 0001.png..., feitos com: ffmpeg -i video.mp4 -vf fps=10 pasta/%04d.png)
"""
import glob
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tarefas as tf  # noqa: E402
from tarefas.missao_akio_ps2 import caminho_contrario, limpar  # noqa: E402

# 1) as tarefas carregam (e a pesca continua lá)
tarefas, erros = tf.carregar_tarefas()
assert not erros, erros
for t in ("pescar_ps2", "missao_runo_ps2", "missao_akio_ps2", "comprar_isca_ps2"):
    assert t in tarefas, t
print("carregou:", sorted(tarefas))

# 2) caminho de volta: W 2 s com D no meio -> volta = D vira A, W vira S, de trás para frente
ida = limpar([(0.0, "w", True), (0.5, "d", True), (1.0, "d", False), (2.0, "w", False)], 2.0)
volta = caminho_contrario(ida, 2.0)
assert volta == [(0.0, "s", True), (1.0, "a", True), (1.5, "a", False), (2.0, "s", False)], volta
# tecla esquecida apertada é solta no fim
assert limpar([(0.0, "w", True)], 3.0) == [(0.0, "w", True), (3.0, "w", False)]
# soltar sem apertar some
assert limpar([(0.0, "a", False)], 1.0) == []


def soma_deslocamento(evs, dur):
    pos = {"w": 0, "s": 0, "a": 0, "d": 0}
    presas = {}
    for t, k, d in evs:
        if d:
            presas[k] = t
        else:
            pos[k] += t - presas.pop(k)
    return pos["w"] - pos["s"], pos["d"] - pos["a"]


f, l = soma_deslocamento(ida, 2.0)
vf, vl = soma_deslocamento(volta, 2.0)
assert (f + vf, l + vl) == (0, 0)
print("caminho de volta: ok")

# 3) leitura da conversa nos vídeos
if len(sys.argv) > 1:
    from PIL import Image
    import visao
    from tarefas._dialogo_ps2 import Leitor

    def load(p):
        im = Image.open(p).convert("RGBA")
        r, g, b, a = im.split()
        return visao.Imagem(im.width, im.height, Image.merge("RGBA", (b, g, r, a)).tobytes())

    for pasta in sys.argv[1:]:
        falsos = ok = op = seta = conversa = 0
        for f in sorted(glob.glob(os.path.join(pasta, "*.png")))[::2]:
            img = load(f)
            L = Leitor(img.w, img.h)
            hud = L.hud_visivel(img)
            if hud:
                continue
            conversa += 1
            ok += bool(L.botao_ok(img))
            op += bool(L.opcoes(img))
            seta += bool(L.seta_continuar(img))
        print(f"{pasta}: quadros de conversa {conversa}  ✓ {ok}  escolhas {op}  ▼ {seta}")
        assert op > 0 and (ok > 0 or seta > 0)
print("TUDO OK")
