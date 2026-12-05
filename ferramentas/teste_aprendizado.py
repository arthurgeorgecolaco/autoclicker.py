# Testa o aprendizado do jeito de puxar (escolha, troca por fugas, cliques de reserva, arquivo JSON)
import sys, os, json, tempfile, random, pathlib
sys.path.insert(0, os.environ.get('APP') or str(pathlib.Path(__file__).resolve().parent.parent))
import tarefas.pescar_project_slayers as P
tmp=pathlib.Path(tempfile.mkdtemp()); P.PASTA_DIAGNOSTICO=tmp/'diagnostico'
class C:
    ajustes={}; log=[]
    def registrar(s,t): s.log.append(t)
def novo(): return P.PescarProjectSlayers()
c=C(); t=novo()
# 1) começo: alterna icone/antigo até ter APRENDER_MINIMO de cada
seq=[]
for i in range(2*P.APRENDER_MINIMO):
    j=t.jeito_de_puxar(c); seq.append(j); t.resultado_do_peixe(True, j, c)
assert seq[:4]==['astro','antigo','astro','antigo'], seq
assert seq.count('astro')==P.APRENDER_MINIMO and seq.count('antigo')==P.APRENDER_MINIMO, seq
# 2) ícone pega 90%, antigo 50%: deve usar quase sempre o ícone, explorando o antigo 1 a cada 8
random.seed(3); usados={'astro':0,'antigo':0}
for i in range(400):
    j=t.jeito_de_puxar(c); usados[j]+=1
    t.resultado_do_peixe(random.random()<(0.9 if j=='astro' else 0.5), j, c)
print('usados', usados); assert usados['astro']>300 and 30<usados['antigo']<90, usados
# 3) arquivo salvo e lido de novo num programa novo
d=json.loads((tmp/'diagnostico'/P.ARQUIVO_APRENDIZADO).read_text())
assert len(d['astro'])==P.APRENDER_JANELA and set(d)=={'astro','antigo'}, d
t2=novo(); j=t2.jeito_de_puxar(c); assert j=="astro", j
assert t2.aprendido==t.aprendido
# 4) fugas seguidas: troca ícone -> antigo -> cliques e cliques fica por CLIQUES_POR_PEIXES
t3=novo(); t3.aprendido={'astro':[1]*20,'antigo':[1]*20}; t3.peixes_aprendendo=1; t3.fugas_seguidas=0; t3.jeito_atual='astro'
seq=[]
for i in range(60):
    j=t3.jeito_de_puxar(c); seq.append(j)
    t3.resultado_do_peixe(j=='cliques' and i%3!=0, j, c)   # segurar nunca pega; cliques pega 2/3
print(''.join(x[0] for x in seq))
assert 'cliques' in seq, seq
k=seq.index('cliques'); assert k<=12, k
assert seq[k:k+P.CLIQUES_POR_PEIXES+1].count('cliques')>=P.CLIQUES_POR_PEIXES, seq
alertas=[l for l in c.log if l.startswith('ALERTA')]; print(len(alertas), alertas[:3])
# 5) "Clicar rápido" nos ajustes: sempre cliques
c2=C(); c2.ajustes={'puxar':'cliques'}; assert novo().jeito_de_puxar(c2)=='cliques'
# 6) arquivo estragado não trava
(tmp/'diagnostico'/P.ARQUIVO_APRENDIZADO).write_text('{lixo')
assert novo()._ler_aprendizado()=={'astro':[],'antigo':[]}
print('OK APRENDIZADO')
