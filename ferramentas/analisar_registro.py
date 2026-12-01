"""Resumo do diário da pesca (registro_tarefas.txt): quantos peixes, fugas, esperas sem
mordida, erros da vara, A/D depois do dourado e como terminou cada sessão.

Uso:  python3 analisar_registro.py registro_tarefas.txt [--ultimas N]
"""
import re
import sys
from collections import Counter, defaultdict

LINHA = re.compile(r"^(?:\d\d/\d\d/\d{4} )?(\d\d):(\d\d):(\d\d)\s+(?:\[(\d+)\]\s)?(.*)$")
RESUMO = re.compile(r"Minijogo: (\d+) s, vermelho (\d+)x, apertos A=(\d+) D=(\d+), (dourado|sem dourado)"
                    r"(?:, jeito (\w+))?(?:, A/D certos (\d+))?(?:, ícone lido (\d+)%)?(?:, discordou (\d+)%)?")


def hora(s):
    return f"{int(s // 3600) % 24:02d}:{int(s % 3600 // 60):02d}"


def ler(caminho):
    """Divide o diário em sessões (do "Início:" até o "FIM:"/"ERRO:" ou a próxima "Início:")."""
    sessoes, atual, dia, ultimo = [], None, 0, None
    with open(caminho, encoding="utf-8", errors="replace") as f:
        for bruta in f:
            m = LINHA.match(bruta.rstrip("\n"))
            if not m:
                continue
            seg = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
            if ultimo is not None and seg + dia < ultimo - 6 * 3600:
                dia += 86400                     # passou da meia-noite
            seg += dia
            ultimo = seg
            texto = m[5]
            if texto.startswith("Início:"):
                atual = {"inicio": seg, "linhas": [], "fim": None, "como": "(sem FIM no diário)",
                         "ajustes": texto.split("ajustes=", 1)[-1] if "ajustes=" in texto else ""}
                sessoes.append(atual)
                continue
            if atual is None:
                continue
            atual["linhas"].append((seg, texto))
            if texto.startswith(("FIM:", "ERRO:")):
                atual["fim"], atual["como"] = seg, texto
    return sessoes


def analisar(s):
    r = Counter()
    jeitos = defaultdict(lambda: [0, 0])          # jeito -> [minijogos, pegos]
    com_ad, sem_ad = [0, 0], [0, 0]               # [minijogos, fugas]
    pegos_em, sem_mordida_max, seq = [], 0, 0
    dourado_em_curso = False
    ad_depois_dourado = []
    for seg, t in s["linhas"]:
        if t.startswith("Peixe ficou dourado"):
            dourado_em_curso = True
        elif re.match(r"Minijogo: [AD] acesa", t) and dourado_em_curso:
            ad_depois_dourado.append(hora(seg) + " " + t[10:11])
        m = RESUMO.match(t)
        if m:
            dourado_em_curso = False
            pegou = m[5] == "dourado"
            r["minijogos"] += 1
            r["pegos"] += pegou
            ad = int(m[3]) + int(m[4]) > 0
            alvo = com_ad if ad else sem_ad
            alvo[0] += 1
            alvo[1] += not pegou
            if m[6]:
                jeitos[m[6]][0] += 1
                jeitos[m[6]][1] += pegou
            if m[9] is not None:
                r["discordou_soma"] += int(m[9])
                r["icone_soma"] += int(m[8])
                r["com_icone"] += 1
            if pegou:
                pegos_em.append(seg)
        mm = re.search(r"Nada mordeu \((\d+)ª vez", t)
        if mm:
            seq = int(mm[1])
            sem_mordida_max = max(sem_mordida_max, seq)
        if "devia ficar" in t:
            r["vara_ao_contrario"] += 1
        if "não mudou a barra" in t:
            r["tecla_vara_ignorada"] += 1
        if "O minijogo não começou" in t:
            r["clique_no_aviso_falhou"] += 1
        if t.startswith("ALERTA"):
            r["alertas"] += 1
        if t.startswith("Foto da tela salva"):
            r["fotos"] += 1
    return r, jeitos, com_ad, sem_ad, pegos_em, sem_mordida_max, ad_depois_dourado


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "-"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    sessoes = ler(sys.argv[1])
    if "--ultimas" in sys.argv:
        sessoes = sessoes[-int(sys.argv[sys.argv.index("--ultimas") + 1]):]
    for s in sessoes:
        fim = s["fim"] or (s["linhas"][-1][0] if s["linhas"] else s["inicio"])
        dur = max(1, fim - s["inicio"])
        r, jeitos, com_ad, sem_ad, pegos_em, smax, add = analisar(s)
        if not r["minijogos"] and dur < 120:
            continue
        print(f"=== {hora(s['inicio'])} -> {hora(fim)} ({dur / 3600:.1f} h)  ajustes {s['ajustes'][:90]}")
        print(f"  peixes {r['pegos']} de {r['minijogos']} minijogos ({pct(r['pegos'], r['minijogos'])}), "
              f"{r['pegos'] * 3600 / dur:.0f} por hora")
        print(f"  fugas com A/D {com_ad[1]}/{com_ad[0]} ({pct(com_ad[1], com_ad[0])}), "
              f"sem A/D {sem_ad[1]}/{sem_ad[0]} ({pct(sem_ad[1], sem_ad[0])})")
        for j, (n, p) in sorted(jeitos.items()):
            print(f"  jeito {j}: {p}/{n} pegos ({pct(p, n)})")
        if r["com_icone"]:
            print(f"  ícone do mouse lido {r['icone_soma'] / r['com_icone']:.0f}% do tempo, "
                  f"jeito antigo discordou dele {r['discordou_soma'] / r['com_icone']:.0f}%")
        print(f"  maior sequência sem mordida: {smax} | vara ao contrário {r['vara_ao_contrario']}x, "
              f"tecla da vara ignorada {r['tecla_vara_ignorada']}x, clique no \"!\" falhou "
              f"{r['clique_no_aviso_falhou']}x, alertas {r['alertas']}, fotos {r['fotos']}")
        if add:
            print(f"  A/D DEPOIS DO DOURADO (pode mover o boneco): {len(add)}x -> {', '.join(add[-6:])}")
        if pegos_em:
            blocos = Counter(int((t - s["inicio"]) // 1800) for t in pegos_em)
            n = int(dur // 1800) + 1
            print("  peixes por meia hora: " + " ".join(str(blocos.get(i, 0)) for i in range(n)))
            print(f"  último peixe {hora(pegos_em[-1])}; parou {(fim - pegos_em[-1]) / 60:.0f} min depois")
        print(f"  fim: {s['como'][:160]}")


if __name__ == "__main__":
    main()
