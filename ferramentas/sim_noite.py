"""Simula 8 horas de pesca com um "jogo" falso cheio de problemas aleatórios (tecla da vara
ignorada, clique no "!" ignorado, coleta demorada...) e mede peixes, maior tempo sem peixe e
tempo com a vara fora da mão. Usa o uma_pesca de verdade; o minijogo é sorteado.

Uso:  python3 ferramentas/sim_noite.py [semente]
Variáveis:  IGNORA=0.3 (30% dos cliques no "!" ignorados)  NOITE=1 (depois de 4 h segurar não
            pega mais)  CEGO=1 (barra de itens ilegível)  FALSO=1 (barra sempre diz "guardada")
            PJ='{"astro":0.88,"antigo":0.8}' (chance de pegar em cada jeito de puxar)
"""
import sys, os, random
from pathlib import Path
sys.path.insert(0, os.environ.get("APP") or str(Path(__file__).resolve().parent.parent))
import tarefas.pescar_project_slayers as P
import tempfile
P.PASTA_DIAGNOSTICO = Path(tempfile.mkdtemp()) / "diagnostico"   # nada vai para a pasta do programa
from tarefas import Parado
random.seed(int(sys.argv[1]) if len(sys.argv)>1 else 1)
ALERTAS=[]
class G: t=0.0; vara=True; agua=False; mordida=None; ignora_ate=-1
g=G()
SV=[0.0,0.0,0.0]   # agora sem vara, maior, total
def avanca(dt):
    g.t+=dt
    if not g.vara: SV[0]+=dt; SV[1]=max(SV[1],SV[0]); SV[2]+=dt
    else: SV[0]=0.0
def bite_check():
    return g.agua and g.mordida is not None and g.t>=g.mordida
class Ctx:
    ajustes={"slot":"5","coleta":"guardar","espera_max":"15"}
    def esperar(s,t): avanca(t)
    def esperar_ate(s,c,tmax,status=None,intervalo=0.05):
        fim=g.t+tmax
        while g.t<fim:
            if c(): return True
            avanca(max(intervalo,0.1))
        return False
    def status(s,t): pass
    def registrar(s,t):
        if t.startswith(("ALERTA","Aprendizado")): ALERTAS.append(f"{g.t/3600:.1f}h {t}")
    def soltar_tudo(s): pass
    def tela(s): return 1920, P.ALTURA_REF       # escala 1,0
    def aguardar_jogo(s): pass
    def tecla(s,k):
        if k=="5" and random.random()>0.05:      # 5% das vezes o jogo não registra a tecla
            g.vara=not g.vara; g.agua=False
    def clicar(s,*a):
        if g.t<g.ignora_ate or not g.vara: return
        if bite_check(): g.mordeu=True; return
        g.agua=not g.agua
        if g.agua:
            # 85% morde em 2-9 s; 15% não morde
            g.mordida = g.t+random.uniform(2,9) if random.random()<0.98 else None
    def segurar(s,t): s.clicar(); avanca(t)
    def contar(s): s.n+=1; s.ult.append(g.t)
c=Ctx(); c.n=0; c.ult=[0.0]
t=P.PescarProjectSlayers()
t.sem_mordida=0; t.talvez_na_agua=False
def olhar(ctx):
    return {"aviso": bite_check(), "medidor": False, "centro": (0,0)}
t.olhar=olhar
import json as _json
PJ=_json.loads(os.environ.get("PJ","{}"))      # chance de pegar por jeito, ex.: {"astro":0.88,"antigo":0.8}
JEITOS={}
def minijogo(ctx,centro,cliques=False,jeito="antigo"):
    g.agua=False; avanca(random.uniform(4,10))
    JEITOS[jeito]=JEITOS.get(jeito,0)+1
    p=PJ.get(jeito,0.8)
    if os.environ.get("NOITE")=="1" and g.t>4*3600:     # de noite segurar não pega mais
        p=0.0 if not cliques else 0.6
    pegou=random.random()<p
    if pegou and random.random()<0.1: g.ignora_ate=g.t+6   # coleta demorada: ignora cliques
    if random.random()<0.01: g.vara=False                  # raro: vara sai da mão sozinha
    return pegou
t.minijogo=minijogo
t._ler_aprendizado=lambda: {"astro": [], "antigo": []}; t._salvar_aprendizado=lambda: None
t.esc=1.0
import os
CEGO=os.environ.get("CEGO")=="1"     # 1 = barra de itens ilegível (comportamento antigo)
t.disco=None; t.ref_vara={}
t.foto_barra=lambda ctx: g.vara
t.mudanca=lambda a,b: 0
def troca(a,b):
    if CEGO or a==b: return None
    if random.random()<0.03: return None          # 3%: não deu para ver a troca
    t.disco=(0,0,1,1); t.ref_vara={True:1,False:0}; return b
t.troca_da_vara=troca
def na_mao(ctx):
    if not t.ref_vara: return None
    if os.environ.get("FALSO")=="1": return False
    return None if random.random()<0.05 else g.vara
t.vara_na_mao=na_mao
_exec=t.executar
# o clique no "!" começa o minijogo (aviso some)
_click=c.clicar
def clicar(*a):
    if bite_check() and random.random()<float(os.environ.get("IGNORA","0")): return   # jogo não viu o clique no "!"
    if bite_check(): g.agua=False; g.mordida=None; t._minijogo_ok=True; return
    _click()
c.clicar=clicar
olhar_orig=t.olhar
def olhar2(ctx):
    r=olhar_orig(ctx)
    if getattr(t,'_minijogo_ok',False): r["medidor"]=True; t._minijogo_ok=False
    return r
t.olhar=olhar2
t.apertar_vara(c, True)
falhas=0; HORAS=8
try:
    while g.t<HORAS*3600:
        falhas=t.uma_pesca(c,falhas)
except Parado as e:
    print("PAROU:",e)
gaps=[b-a for a,b in zip(c.ult,c.ult[1:]+[g.t])]
print(f"{HORAS}h simuladas: {c.n} peixes, maior tempo sem peixe {max(gaps):.0f} s, média {sum(gaps)/len(gaps):.0f} s")
print(f"   vara fora da mão: no máximo {SV[1]:.0f} s seguidos, {SV[2]/60:.1f} min no total")
print("   jeitos:", JEITOS, "| alertas:", len([a for a in ALERTAS if "ALERTA" in a]))
for a in ALERTAS[-4:]: print("   ", a)
