"""Teste da aba Tarefas e da pesca com uma tela falsa (precisa de tela: rode com xvfb-run)."""
import os, sys, time, tempfile, subprocess, shutil
from pathlib import Path
sys.path.insert(0, os.environ.get('APP') or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
tmp = Path(tempfile.mkdtemp())
import visao, tarefas as tf
tf.PASTA_DADOS = tmp/"tarefas"
import autoclicker_v2 as A
A.ARQUIVO_CONFIG = tmp/"cfg.json"; A.ARQUIVO_CONFIG_V1 = tmp/"v1.json"; A.PASTA_GRAVACOES = tmp/"grav"
import tkinter as tk
import tarefas.pescar_project_slayers as P
P.PASTA_DIAGNOSTICO = tmp/"diagnostico"   # fotos e aprendizado do teste não vão para a pasta do programa

# tela falsa 1280x1000: "!" amarelo quando cena["aviso"]; medidor verde quando cena["medidor"];
# setas vermelhas quando cena["vermelho"]
W, H = 1280, 1000
cena = {"aviso": False, "medidor": False, "vermelho": False, "dourado": False}
def imagem_cheia(w=W, h=H):
    px = bytearray(b"\x80\x40\x20\xff" * (w*h))
    def ret(x1,y1,x2,y2,bgr):
        for y in range(y1,y2):
            i=(y*w+x1)*4; px[i:i+(x2-x1)*4]=(bytes(bgr)+b"\xff")*(x2-x1)
    for k in range(300):                           # brilho espalhado do personagem (não é o "!")
        xb, yb = 860 + (k * 37) % 50, 590 + (k * 53) % 60
        ret(xb, yb, xb + 1, yb + 1, (75, 200, 245))
    if cena["aviso"]: ret(700,300,745,345,(75,200,245))
    if cena["medidor"]:
        ret(1000,130,1150,160,(14,255,103))        # arco verde (BGR)
        ret(1070,125,1074,160,(255,255,255))       # ponteiro branco
    if cena["vermelho"]: ret(1060,100,1090,115,(95,75,235))
    if cena["dourado"]: ret(1055,255,1095,295,(75,200,245))   # peixe do meio, abaixo do arco
    return visao.Imagem(w,h,bytes(px))
visao.tamanho_tela = lambda: (W,H)
visao.capturar = lambda x1,y1,x2,y2: imagem_cheia().recorte(int(x1),int(y1),int(x2),int(y2))
visao.capturar_tela = lambda: imagem_cheia()
visao.janela_ativa = lambda: "Roblox"

root = tk.Tk(); A.ESCALA = 1.0
app = A.App(root); root.geometry("+0+0")
def pump(s):
    fim=time.time()+s
    while time.time()<fim: root.update(); time.sleep(0.01)
pump(0.3); print("janela clicar", root.winfo_width(), root.winfo_height())
app.abas.selecionar("tarefas"); pump(0.3); print("janela tarefas", root.winfo_width(), root.winfo_height())
if shutil.which("import"): subprocess.run(["import","-window","root","/tmp/aba_tarefas.png"])
print("tarefas:", list(app.tarefas), "erros:", app._erros_tarefas)
t = app._tarefa_escolhida()
print("faltando:", [a["id"] for a in app._alvos_faltando(t)])

print("sem alvos:", app._alvos_faltando(t) == [])
app._mudou_ajuste_tarefa("slot","5"); pump(0.2)
if shutil.which("import"): subprocess.run(["import","-window","root","/tmp/aba_tarefas2.png"])
print("janela tarefas2", root.winfo_width(), root.winfo_height())

ações=[]
class M:
    position=(1200,900)
    def press(s,b): ações.append(("press",))
    def release(s,b): ações.append(("release",))
    def click(s,b,n): ações.append(("click", s.position))
class K:
    def press(s,k): ações.append(("tecla", str(k), time.time()))
    def release(s,k): ações.append(("solta_tecla", str(k), time.time()))
app.executor.mouse = M(); app.executor.teclado = K()
app.cfg["atraso"]=0
app._mudou_ajuste_tarefa("segundos_t","3x2.5"); pump(0.2)
app.iniciar(); pump(0.4)
print("estado:", app.estado, "| status:", app.executor.status)
pump(1.4); n0=len([a for a in ações if a[0]=="click"])
cena["aviso"]=True; pump(0.3)
print("clicou no !:", len([a for a in ações if a[0]=="click"]) == n0+1, "|", app.executor.status)
cena["aviso"]=False; cena["medidor"]=True; pump(0.6)
print("segurou no verde:", ações[-1][0]=="press", app.executor.status)
cena["vermelho"]=True; pump(0.4); print("no vermelho:", app.executor.status, "| último:", ações[-1][0])
cena["vermelho"]=False; pump(0.5); print("volta verde:", app.executor.status)
cena["dourado"]=True; pump(0.6); cena["medidor"]=False; cena["dourado"]=False; pump(10.0)
print("peixes:", app.executor.contagem, "| status:", app.executor.status)
teclas=[a for a in ações if a[0] in ("tecla","solta_tecla")]
print("teclas:", [(a[0],a[1]) for a in teclas])
t_press=[a[2] for a in teclas if a[1]=="'t'" and a[0]=="tecla"]; t_rel=[a[2] for a in teclas if a[1]=="'t'" and a[0]=="solta_tecla"]
print("segurou T:", ["%.1f s" % (b-a) for a, b in zip(t_press, t_rel)])
app.parar(); pump(0.3); print("parado:", app.estado)
assert app.executor.contagem == 1
assert ("tecla","'5'") in [(a[0],a[1]) for a in teclas]
assert len(t_press) == 3 and all(2.3 < b - a < 2.9 for a, b in zip(t_press, t_rel))

# falhas seguidas -> aviso
P.FALHAS_SEGUIDAS_MAX = 2
orig = t.executar
def rapido(ctx):
    ctx.ajustes["espera_max"]=0.3
    return orig(ctx)
t.executar = rapido
app.iniciar()
for _ in range(9): pump(1); print("  ", app.executor.status)
print("após falhas:", app.estado, "msg:", app.lbl_msg.cget("text"))
app._fechar(); print("OK TAREFAS")
print(open(tf.ARQUIVO_REGISTRO, encoding="utf-8").read()[-600:])
