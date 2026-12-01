"""Teste das abas do aplicativo (precisa de tela: rode com xvfb-run)."""
import os, sys, time, json, tempfile
from pathlib import Path
tmp = Path(tempfile.mkdtemp())
sys.path.insert(0, os.environ.get('APP') or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import autoclicker_v2 as A
A.ARQUIVO_CONFIG = tmp/"cfg.json"; A.ARQUIVO_CONFIG_V1 = tmp/"v1.json"; A.PASTA_GRAVACOES = tmp/"grav"
import tkinter as tk
root = tk.Tk()
A.ESCALA = 1.0
app = A.App(root)
root.update_idletasks()
root.geometry("+50+50")
def pump(s):
    fim=time.time()+s
    while time.time()<fim:
        root.update(); time.sleep(0.01)
print("tamanho janela", root.winfo_reqwidth(), root.winfo_reqheight())
larguras=set()
# captura de tela de cada aba
import subprocess
for aba in ("clicar","gravador","perfis","opcoes"):
    app.abas.selecionar(aba); pump(0.3)
    subprocess.run(["import","-window","root",f"/tmp/aba_{aba}.png"],check=False); larguras.add(root.winfo_width())
# --- teste do clicker: contar chamadas
app.abas.selecionar("clicar"); pump(0.1)
chamadas=[]
app.cfg["atraso"]=0; app.v_vel.set("20"); app.v_infinito.set(False); app._mudou_infinito(); app.v_rep.set("5"); app.v_modo.set("teclado"); app._mudou_modo(); app.cfg["tecla"]="z"
orig = app.executor.teclado.press
app.executor.teclado.press = lambda k: chamadas.append(k)
app.executor.teclado.release = lambda k: None
app.iniciar(); pump(1.0)
print("clicker estado", app.estado, "chamadas", len(chamadas), "msg:", app.lbl_msg.cget("text"))
assert len(chamadas)==5 and app.estado=="parado"
# --- jitter + limite de tempo
chamadas.clear(); app.cfg["infinito"]=True; app.cfg["jitter"]=30; app.cfg["limite_segundos"]=30
app.executor.iniciar  # noqa
app.cfg["limite_segundos"]=0
# --- gravação simulada
app.gravador.iniciar(); 
app.gravador.tecla("a",True); time.sleep(0.1); app.gravador.tecla("a",False)
class B: name="left"
app.gravador._ao_clicar(900,500,B,True); time.sleep(0.05); app.gravador._ao_clicar(900,500,B,False)
app.estado="gravando"; app._parar_gravacao()
print("gravações:", [(g['nome'],g['n'],g['duracao']) for g in app._gravacoes])
assert app._gravacoes and app._gravacoes[0]['n']==4
# --- reprodução
pressionadas=[]; 
app.executor.teclado.press = lambda k: pressionadas.append(("p",k))
app.executor.teclado.release = lambda k: pressionadas.append(("r",k))
mclicks=[]
app.executor.mouse = type("M",(),{"position":(0,0),"press":lambda s,b: mclicks.append(("p",b)),"release":lambda s,b: mclicks.append(("r",b)),"scroll":lambda s,*a: None})()
app.abas.selecionar("gravador"); pump(0.1)
app.v_macro_inf.set(False); app._mudou_macro_infinito(); app.v_macro_rep.set("2"); app.cfg["macro_velocidade"]=4.0
app.iniciar(); pump(1.2)
print("macro estado", app.estado, "teclas", pressionadas, "mouse", mclicks, "msg:", app.lbl_msg.cget("text"))
assert app.estado=="parado" and len(pressionadas)==4 and len(mclicks)==4
# --- perfis
app.v_nome_perfil.set("meu perfil"); app._salvar_perfil()
app.lista_perfis.selection_set(0); app.cfg["cps"]=33.0; app._carregar_perfil()
print("perfil carregado cps", app.cfg["cps"], app.cfg["perfis"].keys())
# --- renomear / excluir
app.v_nome.set("Minha macro"); app._renomear_gravacao(); print("renomeada:", app._gravacoes[0]['nome'])
app._excluir_gravacao(); print("após excluir:", len(app._gravacoes))
# --- config corrompida
(tmp/"cfg.json").write_text('{"cps":"abc","atraso":99,"atalho_alternar":"f6","atalho_parar":"f6","jitter":999,"perfis":5}')
c=A.carregar_config(); print("saneado:", c["cps"], c["atraso"], c["atalho_parar"], c["jitter"], c["perfis"])
# --- gravação adulterada
print("validar:", A.validar_eventos([{"t":"x"},{"t":1,"tipo":"clique","botao":"left","x":1,"y":2,"pressionado":True},{"t":float('nan'),"tipo":"tecla","tecla":"a","pressionado":True},{"t":2,"tipo":"tecla","tecla":"nao_existe","pressionado":True}, 7]))

# --- capturas de estados
app.abas.selecionar("clicar"); app.v_infinito.set(True); app._mudou_infinito(); app.v_modo.set("mouse"); app._mudou_modo()
app.executor.mouse = type("M",(),{"position":(1200,900),"press":lambda s,b:None,"release":lambda s,b:None,"scroll":lambda s,*a:None,"click":lambda s,b,n:None})()
app.iniciar(); pump(1.3); subprocess.run(["import","-window","root","/tmp/estado_rodando.png"])
app.alternar(); pump(0.3); subprocess.run(["import","-window","root","/tmp/estado_pausado.png"])
app.parar(); pump(0.2)
app.v_infinito.set(False); app._mudou_infinito(); app.v_rep.set("40"); app.v_vel.set("20")
app.iniciar(); pump(1.0); subprocess.run(["import","-window","root","/tmp/estado_progresso.png"]); app.parar()
app.alternar_gravacao(); pump(0.8); subprocess.run(["import","-window","root","/tmp/estado_gravando.png"]); app.parar(); pump(0.2)
app.abas.selecionar("gravador"); pump(0.3); subprocess.run(["import","-window","root","/tmp/aba_gravador2.png"])
print("larguras por aba:", larguras, "final:", root.winfo_width()); app._fechar()
print("TUDO OK")
