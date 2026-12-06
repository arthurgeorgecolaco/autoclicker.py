# -*- coding: utf-8 -*-
"""v48: testa "Fisgar no !" (clique rápido / segurar / como ensinei) e o modo Ensinar jogando,
com um jogo falso (sem tela). Rode: python3 ferramentas/teste_fisgar.py"""
import os, sys, tempfile, time, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tarefas as tf
tf.PASTA_DADOS = __import__("pathlib").Path(tempfile.mkdtemp())
from tarefas import Parado
from tarefas import pescar_project_slayers as P

ok = True
def confere(nome, cond):
    global ok
    ok &= bool(cond)
    print(("OK   " if cond else "FALHOU ") + nome)

class Ctx:
    def __init__(self, ajustes, medidor_em=None):
        self.ajustes, self.acoes, self.t0 = ajustes, [], time.perf_counter()
        self.medidor_em, self.preso = medidor_em, False
    def agora(self): return time.perf_counter() - self.t0
    def segurar(self, s): self.acoes.append(("segurar", round(s, 2))); time.sleep(s)
    def apertar(self): self.preso = True; self.acoes.append(("apertar", round(self.agora(), 1)))
    def soltar(self): self.preso = False; self.acoes.append(("soltar", round(self.agora(), 1)))
    def esperar(self, s): time.sleep(s)
    def status(self, *a, **k): pass
    def registrar(self, t): self.acoes.append(("reg", t))
    def parar_com_aviso(self, t): raise Parado(t)
    def esperar_ate(self, cond, tmax, status=None, intervalo=0.05):
        fim = time.perf_counter() + tmax
        while time.perf_counter() < fim:
            if cond(): return True
            time.sleep(intervalo)
        return False

t = P.PescarProjectSlayers()
def olhar_falso(ctx):
    m = ctx.medidor_em is not None and ctx.agora() >= ctx.medidor_em
    return {"aviso": not m, "medidor": m, "centro": (1, 1) if m else None}
t.olhar = olhar_falso

c = Ctx({"fisgar": "rapido"}); r = t.fisgar(c, {})
confere("clique rápido = o de sempre (toque 0,08 s)", r is False and c.acoes == [("segurar", P.TOQUE_AVISO)])
c = Ctx({"fisgar": "segurar", "fisgar_segundos": "3"}); r = t.fisgar(c, {})
confere("segurar 3 s sem medidor: aperta e solta aos 3 s", r is False and c.acoes[0][0] == "apertar"
        and c.acoes[-1] == ("soltar", 3.0) and not c.preso)
c = Ctx({"fisgar": "segurar", "fisgar_segundos": "3"}, medidor_em=1.2); achou = {}
r = t.fisgar(c, achou)
confere("medidor veio em 1,2 s: para e continua SEGURANDO para o minijogo",
        r is True and c.preso and achou["medidor"] and c.agora() < 1.5)
c = Ctx({"fisgar": "ensinado"}); r = t.fisgar(c, {})
confere("como ensinei sem nada ensinado: clique rápido + aviso no diário",
        ("segurar", P.TOQUE_AVISO) in c.acoes and any(a[0] == "reg" for a in c.acoes))
confere("média: fica com o nº de cliques mais comum e a mediana",
        P.PescarProjectSlayers.media_fisgadas([[[0.3, 3.0]], [[0.2, 2.8]], [[0.1, 0.1], [0.5, 3]], [[0.4, 3.4]]])
        == [[0.3, 3.0]])

# ---- modo Ensinar: a "pessoa" segura 2,5 s depois do "!", o medidor vem quando ela solta
class Ouvinte:
    atual = None
    def __init__(self, on_click): self.cb = on_click; Ouvinte.atual = self
    def start(self): pass
    def stop(self): pass
botao = types.SimpleNamespace(left="L", right="R")
class OuvinteT:
    atual = None
    def __init__(self, on_press, on_release): self.p, self.r = on_press, on_release; OuvinteT.atual = self
    def start(self): pass
    def stop(self): pass
T = types.SimpleNamespace(char="t")
sys.modules["pynput"] = types.SimpleNamespace(mouse=types.SimpleNamespace(Listener=Ouvinte, Button=botao),
                                              keyboard=types.SimpleNamespace(Listener=OuvinteT))
sys.modules["pynput.mouse"] = sys.modules["pynput"].mouse
estado = {"fase": "espera", "desde": time.perf_counter(), "n": 0}
def olhar_ensino(ctx):
    agora = time.perf_counter(); dt = agora - estado["desde"]
    if estado["fase"] == "espera" and estado.get("t") == "solta-agendado" and dt >= 0.6:
        OuvinteT.atual.p(T); OuvinteT.atual.p(T); estado["t"] = "preso"      # 2x = repetição do Windows
    if estado["fase"] == "espera" and estado.get("t") == "preso" and dt >= 3.8:
        OuvinteT.atual.r(T); estado["t"] = None
    if estado["fase"] == "espera" and dt > 9.5:
        estado.update(fase="aviso", desde=agora)
        # a pessoa aperta 0,25 s depois e segura 2,5 s (em outra "thread": aqui marcamos a hora)
        Ouvinte.atual.cb(0, 0, "R", True)                    # botão direito: ignora
        estado["press"] = agora + 0.25
        return {"aviso": True, "medidor": False, "centro": None}
    if estado["fase"] == "aviso":
        if "press" in estado and agora >= estado["press"]:
            Ouvinte.atual.cb(0, 0, "L", True); del estado["press"]; estado["solta"] = agora + 2.5
        if "solta" in estado and agora >= estado["solta"]:
            Ouvinte.atual.cb(0, 0, "L", False); del estado["solta"]
            estado.update(fase="medidor", desde=agora)
        return {"aviso": estado["fase"] == "aviso", "medidor": estado["fase"] == "medidor", "centro": None}
    if estado["fase"] == "medidor":
        if dt > 0.5: estado.update(fase="espera", desde=agora, t="solta-agendado")
        return {"aviso": False, "medidor": dt <= 0.5, "centro": None}
    return {"aviso": False, "medidor": False, "centro": None}
t.olhar = olhar_ensino
t.medir_tela = lambda ctx: None
c = Ctx({"_ensinar": "fisgada"}); P.ENSINAR_AMOSTRAS = 3
try:
    t.executar(c); msg = ""
except Parado as e:
    msg = e.texto
dados = tf.ler_dados(t.id)
padrao = dados.get("fisgada", {}).get("padrao")
print("   coleta:", dados.get("coleta", {}).get("tipo"), dados.get("coleta", {}).get("espera"), dados.get("coleta", {}).get("segura"))
c_ = dados.get("coleta") or {}
confere("ensinar: coleta = segurar T ~3,2 s, ~0,6 s depois do medidor sumir",
        c_.get("tipo") == "t" and abs(c_["segura"] - 3.2) < 0.25 and abs(c_["espera"] - 0.6) < 0.25
        and dados["ajustes"].get("coleta") == "ensinado")
print("   aviso:", msg); print("   aprendido:", padrao)
confere("ensinar: 3 amostras, espera ~0,25 s e segura ~2,5 s",
        padrao and len(padrao) == 1 and abs(padrao[0][0] - 0.25) < 0.1 and abs(padrao[0][1] - 2.5) < 0.15
        and len(dados["fisgada"]["amostras"]) == 3)
confere("ensinar: 'Fisgar no !' ficou em 'Como ensinei' e não clicou nada",
        dados["ajustes"].get("fisgar") == "ensinado" and not any(a[0] in ("apertar", "segurar") for a in c.acoes))
t2 = P.PescarProjectSlayers(); t2.olhar = olhar_falso
c = Ctx({"fisgar": "ensinado"}, medidor_em=None); t2.fisgar(c, {})
ap = [a for a in c.acoes if a[0] in ("apertar", "soltar")]
confere("como ensinei: repete (aperta ~0,2 s, solta ~2,7 s)",
        len(ap) == 2 and abs(ap[0][1] - 0.25) <= 0.15 and abs(ap[1][1] - 2.75) <= 0.2)
# coleta: segurar o clique / como ensinei
c = Ctx({"coleta": "clique", "segundos_t": "3"}); c.segurar = lambda sec: c.acoes.append(("segurar", sec))
t2.coletar(c); confere("coleta 'Segurar o clique' 3 s", ("segurar", 3.0) in c.acoes)
c = Ctx({"coleta": "ensinado", "segundos_t": "3"}); c.segurar_tecla = lambda k, sec: c.acoes.append((k, round(sec, 1)))
t2.coletar(c); confere("coleta 'Como ensinei' = T por ~3,5 s", any(a[0] == "t" and 3.2 <= a[1] <= 3.8 for a in c.acoes))
c = Ctx({"coleta": "t", "segundos_t": "3"}); c.segurar_tecla = lambda k, sec: c.acoes.append((k, sec))
t2.coletar(c); confere("coleta 'Segurar T' continua igual (T 3 s)", c.acoes == [("t", 3.0)])
print("TUDO OK" if ok else "ALGO FALHOU")
sys.exit(0 if ok else 1)
