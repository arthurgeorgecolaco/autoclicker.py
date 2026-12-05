"""Replay das missões: roda a tarefa de verdade em cima dos quadros de um vídeo (10 quadros/s).
O tempo é falso (anda com as esperas do programa). O vídeo não responde aos cliques, então
serve para ver SE e QUANDO o programa reage a cada coisa da tela (✓, escolhas, ▼, HUD).

Uso:  python3 ferramentas/replay_missao.py <pasta_dos_quadros> [tarefa] [ultimo_quadro]
  tarefa: missao_runo_ps2 (padrão), comprar_isca_ps2 ou missao_akio_ps2 (só a conversa; use INICIO=19)
  AJ='{"segurar_t":"8"}' muda os ajustes.
"""
import glob
import json
import os
import sys
import types
from pathlib import Path

RAIZ = Path(os.environ.get("APP") or Path(__file__).resolve().parent.parent)
sys.path.insert(0, str(RAIZ))
from PIL import Image  # noqa: E402
import visao  # noqa: E402
import tarefas as tf  # noqa: E402

pasta = sys.argv[1]
qual = sys.argv[2] if len(sys.argv) > 2 else "missao_runo_ps2"
ultimo = int(sys.argv[3]) if len(sys.argv) > 3 else len(glob.glob(os.path.join(pasta, "*.png")))
rel = [float(os.environ.get("INICIO", "0"))]   # INICIO=segundos: começa no meio do vídeo
fake = types.SimpleNamespace(perf_counter=lambda: rel[0], time=lambda: rel[0])


class Fim(BaseException):
    pass


def quadro():
    return 1 + int(rel[0] * 10)


cache = {}


def frame(n):
    if n not in cache:
        cache.clear()
        im = Image.open(os.path.join(pasta, f"{n:04d}.png")).convert("RGBA")
        r, g, b, a = im.split()
        cache[n] = visao.Imagem(im.width, im.height, Image.merge("RGBA", (b, g, r, a)).tobytes())
    return cache[n]


def capturar(x1, y1, x2, y2):
    n = quadro()
    if n > ultimo:
        raise Fim()
    rel[0] += 0.03          # uma foto leva ~30 ms
    return frame(n).recorte(int(x1), int(y1), int(x2), int(y2))


visao.capturar = capturar
visao.tamanho_tela = lambda: (frame(1).w, frame(1).h)
tf.time = fake
tf._botao = lambda nome: nome
eventos = []


class Parou(BaseException):
    pass


class Mouse:
    """Mouse falso: guarda a posição e registra os cliques (com movimento de verdade ou não)."""
    def __init__(m): m.position, m.andou = (1239, 663), False   # começa em cima do Max (isca)
    def move(m, dx, dy): m.position = (m.position[0] + dx, m.position[1] + dy); m.andou = True
    def press(m, b): pass
    def release(m, b):
        eventos.append(f"{quadro()}:CLIQUE{m.position}" + ("" if m.andou else " SEM MOVER"))
        m.andou = False
        rel[0] += 0.1


class Ctx(tf.Contexto):
    def __init__(s):
        s.ex = types.SimpleNamespace(mouse=Mouse(), ponto_sobre_app=lambda p=None: False)
        s.ajustes = json.loads(os.environ.get("AJ", "{}"))
        s.alvos = {}
        s._botoes_presos = set()
        s._teclas_presas = set()
        s.cont = 0

    def esperar(s, t): rel[0] += t + 0.01
    def aguardar_jogo(s): pass
    def ev(s, txt): eventos.append(f"{quadro()}:{txt}")
    def clicar_em(s, x, y, botao="left"): s.ev(f"CLIQUE({x},{y})"); s.esperar(0.1)
    def tecla(s, n): s.ev("tecla " + n)
    def apertar_tecla(s, n): s.ev("aperta " + n.upper())
    def soltar_tecla(s, n): s.ev("solta " + n.upper())
    def segurar_tecla(s, n, seg): s.ev(f"T{seg:g}s" if n == "t" else f"segura {n} {seg:g}s"); s.esperar(seg)
    def registrar(s, t): s.ev("LOG " + t.splitlines()[0])
    def status(s, t, diario=True): pass
    def contar(s, n=1): s.cont += n; s.ev(f"MISSAO #{s.cont}")
    def parar_com_aviso(s, t): s.ev("PAROU: " + t.splitlines()[0]); raise Parou()


tarefas, erros = tf.carregar_tarefas()
mod = tarefas[qual]
for nome in ("missao_runo_ps2", "missao_akio_ps2", "comprar_isca_ps2"):
    m = sys.modules.get("tarefas." + nome)
    if m is not None:
        m.time = fake
c = Ctx()
try:
    if qual == "missao_akio_ps2":   # o vídeo não anda: testa só a conversa com o Akio
        mod.falar_com_npc(c, {"menus3": 0, "entregas": 0, "caixa": None}, 8, 4)
        c.ev("CONVERSA TERMINOU")
    else:
        mod.executar(c)
except (Fim, Parou):
    pass
print(" | ".join(eventos))
print(f"missões: {c.cont}   erros ao carregar: {erros}")
