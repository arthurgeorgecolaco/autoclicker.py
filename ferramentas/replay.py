"""Replay: roda a pesca de verdade em cima dos quadros de um vídeo gravado (10 quadros/s).
O tempo é falso (avança com as esperas do programa), então dá o mesmo resultado sempre.

Uso:  python3 ferramentas/replay.py <pasta_dos_quadros> [formato] [ultimo_quadro]
  formato: como os arquivos se chamam, ex. {:04d} para 0001.png (padrão)
Variáveis:  AJ='{"coleta":"t",...}' ajustes da tarefa;  JEITO=icone|antigo|cliques força o
            jeito de puxar;  APP=pasta  roda outra cópia do programa (padrão: este repositório)
Mostra cada evento (SEGURA/solta, teclas, cliques, LOG do diário) e quantos peixes pegou.
"""
import glob
import json
import os
import sys
import tempfile
import time as _t
import types
from pathlib import Path

RAIZ = Path(os.environ.get("APP") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(RAIZ))
from PIL import Image  # noqa: E402
import visao  # noqa: E402
import tarefas as tf  # noqa: E402
import tarefas.pescar_project_slayers as P  # noqa: E402

pasta = sys.argv[1]
fmt = sys.argv[2] if len(sys.argv) > 2 else "{:04d}"
ultimo = int(sys.argv[3]) if len(sys.argv) > 3 else len(glob.glob(os.path.join(pasta, "*.png")))
rel = [0.0]
fake = types.SimpleNamespace(perf_counter=lambda: rel[0])
P.time = fake
tf.time = fake


class Fim(BaseException):
    pass


def quadro():
    return 1 + int(rel[0] * 10)


cache = {}


def frame(n):
    if n not in cache:
        cache.clear()
        im = Image.open(os.path.join(pasta, fmt.format(n) + ".png")).convert("RGBA")
        r, g, b, a = im.split()
        cache[n] = visao.Imagem(im.width, im.height, Image.merge("RGBA", (b, g, r, a)).tobytes())
    return cache[n]


def capturar(x1, y1, x2, y2):
    n = quadro()
    if n > ultimo:
        raise Fim()
    return frame(n).recorte(int(x1), int(y1), int(x2), int(y2))


if os.environ.get("JEITO"):
    P.PescarProjectSlayers.jeito_de_puxar = lambda self, ctx: os.environ["JEITO"]
DIAG = Path(tempfile.mkdtemp()) / "diagnostico"   # caixa-preta, fotos e aprendizado vão para cá
P.PASTA_DIAGNOSTICO = DIAG
visao.capturar = capturar
visao.tamanho_tela = lambda: (frame(1).w, frame(1).h)
eventos = []


class Ctx(tf.Contexto):
    def __init__(s):
        s.ajustes = json.loads(os.environ.get("AJ", '{"segundos_t":"0"}'))
        s.alvos = {}
        s.preso = False
        s._botoes_presos = set()
        s._teclas_presas = set()
        s.cont = 0
        s.ult = None

    def esperar(s, t): rel[0] += t + 0.01
    def aguardar_jogo(s): pass
    def ev(s, txt): eventos.append(f"{quadro()}:{txt}")

    def apertar(s, b="left"):
        if not s.preso:
            s.preso = True
            s.ev("SEGURA")

    def soltar(s, b="left"):
        if s.preso:
            s.preso = False
            s.ev("solta")

    def clicar(s, *a): s.ev("CLIQUE")
    def tecla(s, n): s.ev("tecla " + n)
    def apertar_tecla(s, n): s.ev("aperta " + n + (" (mouse preso)" if s.preso else " (mouse solto)"))
    def soltar_tecla(s, n): s.ev("solta " + n)
    def segurar_tecla(s, n, seg): s.ev(f"segura {n.upper()} {seg:.0f}s"); s.esperar(seg)
    def registrar(s, t): s.ev("LOG " + t.splitlines()[0])

    def contar(s, n=1):
        s.cont += 1
        s.ev("PEIXE #%d" % s.cont)

    def status(s, t, diario=True):
        if t.startswith("Minijogo") and t != getattr(s, "um", None):
            s.um = t
            s.ev(t[10:20])


c = Ctx()
t0 = _t.perf_counter()
try:
    P.PescarProjectSlayers().executar(c)
except Fim:
    pass
print(" | ".join(eventos))
arquivos = sorted(str(p.relative_to(DIAG)) for p in DIAG.rglob("*") if p.is_file()) if DIAG.exists() else []
print(f"diagnostico: {len(arquivos)} arquivos {arquivos[:4]}")
print(f"peixes: {c.cont}  (tempo real de análise: {_t.perf_counter() - t0:.1f}s para {rel[0]:.0f}s de vídeo)")
