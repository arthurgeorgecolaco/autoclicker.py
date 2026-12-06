# -*- coding: utf-8 -*-
"""
Pescar no Project Slayers 2 (Roblox).

Feito com dois vídeos do jogo (30/11/2026, 5 pescas):
    1. Depois de lançar, aparece um "!" AMARELO em cima da boia, na água.
       É preciso CLICAR nessa hora para começar o minijogo (a tela pisca vermelho).
    2. Aparece o medidor redondo: arco VERDE e um ponteiro branco.
       Setas VERDES (>>) em cima do ponteiro = pode puxar (segurar o botão).
       Setas / ponteiro VERMELHO VIVO = solte, senão a linha estica demais.
       Em alguns peixes a ponta direita do arco fica vermelho-ESCURO (zona de perigo,
       tamanho muda a cada peixe). Quando o ponteiro entra nela o arco inteiro escurece.
       O programa só reage ao vermelho VIVO, então a zona escura não engana.
    3. No fim o peixe do meio fica dourado, o ponteiro para e o medidor some.
    4. Para coletar, segura a tecla T por alguns segundos.

Ele acha o "!" e o medidor sozinho (procura as cores na tela), então não precisa
ensinar nada. A câmera balança: durante o minijogo ele vai "seguindo" o medidor.
"""

from datetime import datetime
import json
import math
import os
import shutil
import struct
import sys
import time
from time import thread_time as _cpu_tempo   # v45 (fica certo mesmo no replay)
import traceback
import zlib

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _u32.FindWindowW.restype = wintypes.HWND
    _u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _u32.GetForegroundWindow.restype = wintypes.HWND
    _u32.GetForegroundWindow.argtypes = []
    _u32.GetWindowTextW.restype = ctypes.c_int
    _u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _u32.IsIconic.restype = wintypes.BOOL
    _u32.IsIconic.argtypes = [wintypes.HWND]
    _u32.GetClientRect.restype = wintypes.BOOL
    _u32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _u32.ClientToScreen.restype = wintypes.BOOL
    _u32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    _u32.GetCursorPos.restype = wintypes.BOOL
    _u32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]


def cursor_na_tela():
    """Onde está o cursor (x, y), ou None fora do Windows."""
    if sys.platform != "win32":
        return None
    p = wintypes.POINT()
    return (p.x, p.y) if _u32.GetCursorPos(ctypes.byref(p)) else None


def _k32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    H, D = wintypes.HANDLE, wintypes.DWORD
    k.GetCurrentProcess.restype = H
    k.GetCurrentProcess.argtypes = []
    k.GetCurrentThread.restype = H
    k.GetCurrentThread.argtypes = []
    k.SetPriorityClass.restype = wintypes.BOOL
    k.SetPriorityClass.argtypes = [H, D]
    k.SetThreadPriority.restype = wintypes.BOOL
    k.SetThreadPriority.argtypes = [H, ctypes.c_int]
    if hasattr(k, "SetProcessInformation"):
        k.SetProcessInformation.restype = wintypes.BOOL
        k.SetProcessInformation.argtypes = [H, ctypes.c_int, ctypes.c_void_p, D]
    return k


def prioridade_alta(linha_da_pesca=True):
    """v45/v47: prioridade ALTA para o AutoClicker (e a linha da pesca na frente), sem o "modo de
    economia" do Windows (EcoQoS) e relógio de 1 ms. Chamada ao ABRIR o app e de novo ao começar
    a pesca. A v45 falhava sem avisar: o "ponteiro" do processo (-1) não cabia no número que o
    ctypes manda por padrão, dava erro e só o relógio de 1 ms pegava (diário de 05/12). Agora cada
    passo é tentado separado e com os tipos certos. Devolve o que conseguiu, para o diário."""
    if sys.platform != "win32":
        return "fora do Windows"
    feito = []
    try:
        k32 = _k32()
        proc = k32.GetCurrentProcess()
    except Exception as e:
        return f"nada ({e})"
    if k32.SetPriorityClass(proc, 0x00000080):                # HIGH_PRIORITY_CLASS
        feito.append("prioridade alta")
    elif k32.SetPriorityClass(proc, 0x00008000):              # ABOVE_NORMAL_PRIORITY_CLASS
        feito.append("prioridade acima do normal")
    if linha_da_pesca and k32.SetThreadPriority(k32.GetCurrentThread(), 2):  # THREAD_PRIORITY_HIGHEST
        feito.append("linha da pesca na frente")
    try:
        class _Throttle(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG),
                        ("StateMask", wintypes.ULONG)]
        # PROCESS_POWER_THROTTLING_EXECUTION_SPEED | IGNORE_TIMER_RESOLUTION, estado 0 = desligado
        st = _Throttle(1, 0x1 | 0x4, 0)
        if hasattr(k32, "SetProcessInformation") and k32.SetProcessInformation(
                proc, 4, ctypes.byref(st), ctypes.sizeof(st)):          # 4 = ProcessPowerThrottling
            feito.append("sem modo de economia")
    except Exception:
        pass
    try:
        if ctypes.WinDLL("winmm").timeBeginPeriod(1) == 0:
            feito.append("relógio de 1 ms")
    except Exception:
        pass
    return ", ".join(feito) or "nada (o Windows não deixou)"


def memoria():
    """v47: (memória do PC em uso em %, memória do AutoClicker em MB), ou None. A lentidão cresce
    sem parar depois de ~4 h (05/12: CPU por olhada 21 -> 252 ms, a MESMA conta); suspeita: o
    Roblox vai enchendo a memória e o PC passa a trocar memória com o disco."""
    if sys.platform != "win32":
        return None
    try:
        class _Mem(ctypes.Structure):
            _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
                (n, ctypes.c_ulonglong) for n in ("tf", "af", "tp", "ap", "tv", "av", "ae")]
        m = _Mem()
        m.dwLength = ctypes.sizeof(m)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None

        class _Pmc(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (n, ctypes.c_size_t) for n in ("pk", "ws", "qppu", "qpu", "qnppu", "qnpu", "pf", "ppf")]
        pmc = _Pmc()
        pmc.cb = ctypes.sizeof(pmc)
        ps = ctypes.WinDLL("psapi")
        ps.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        k = _k32()
        mb = (pmc.ws / 2 ** 20 if ps.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(pmc),
                                                          pmc.cb) else 0)
        return int(m.dwMemoryLoad), int(mb)
    except Exception:
        return None


def janela_do_jogo(titulo="Roblox"):
    """v41: (x, y, largura, altura) da parte da janela do jogo onde ele desenha, em pixels da
    tela. Com a janela reduzida (não em tela cheia) tudo é medido dentro dela. None se não
    achar a janela (fora do Windows, minimizada): aí usa a tela inteira, como antes."""
    if sys.platform != "win32":
        return None
    try:
        hwnd = _u32.GetForegroundWindow()
        buf = ctypes.create_unicode_buffer(256)
        if hwnd:
            _u32.GetWindowTextW(hwnd, buf, 256)
        if not hwnd or titulo.lower() not in buf.value.lower():
            hwnd = _u32.FindWindowW(None, titulo)
        if not hwnd or _u32.IsIconic(hwnd):
            return None
        r, p = wintypes.RECT(), wintypes.POINT(0, 0)
        if not _u32.GetClientRect(hwnd, ctypes.byref(r)) or not _u32.ClientToScreen(hwnd, ctypes.byref(p)):
            return None
        if r.right < 300 or r.bottom < 200:
            return None
        return p.x, p.y, r.right, r.bottom
    except Exception:
        return None

import visao
from tarefas import ARQUIVO_REGISTRO, Parado, Tarefa
import tarefas as _tf

# cores medidas nos vídeos (R, G, B) e tolerância
VERDE = (103, 255, 14), 40          # arco do medidor
VERDE_ESCURO = (70, 180, 35), 25    # arco quando o ponteiro está no vermelho
VERMELHO_VIVO = (235, 75, 95), 45   # setas / ponteiro no vermelho (a zona escura não entra)
AMARELO_AVISO = (245, 200, 75), 30  # o "!" em cima da boia
BRANCO = (255, 255, 255), 20        # ponteiro
# O anel do medidor (vídeo de 01/12): zona VERDE no topo, AZUL à esquerda, VERMELHA à direita.
# Em alguns peixes os tracinhos da zona vermelha ficam ACESOS na cor do vermelho vivo. Antes
# isso contava como "vermelho" o tempo todo: o programa soltava o botão o minijogo inteiro e o
# peixe fugia em ~10 s (diário de 30/11: de 88% para 0% de peixes pegos). Agora "soltar" é só
# quando aparecem as SETAS vermelhas, que ficam FORA do anel (os tracinhos ficam dentro).
PONTEIRO_BRANCO = (255, 255, 255), 22
PEIXE_CINZA = (228, 228, 228), 22   # peixe no meio do medidor (centro do anel)
RAIO_ANEL = 150                     # raio do anel (em 1072p), do centro do peixe ao ponteiro
FOLGA_ZONA = 4                      # graus além da zona verde antes de agir
SETAS_DE, SETAS_ATE = 1.28, 1.75    # setas vermelhas: entre esses raios (tracinhos vão até ~1,17)
TECLA = (235, 235, 235), 45         # tecla acesa: quadradinho claro (branco ou cinza-claro, muda com a luz)
ANEL_TECLA = (245, 200, 75), 45     # anel amarelo em volta da tecla que deve ser apertada
DENSIDADE_TECLA = 0.6               # a tecla acesa enche ~75% do quadradinho
# A/D (vídeo de 01/12 quadro a quadro): o desafio tem 3 ETAPAS (as 3 bolinhas: amarela =
# falta, cinza = feita). Em cada etapa UMA tecla acende (quadrado branco + anel amarelo que vai
# diminuindo = o tempo que falta) e pode ser A ou D. Quando dá certo aparece um ✓ verde no
# lugar da tecla. Então: aperta só a tecla que está acesa AGORA. Tecla apagada = não aperta
# (o programa antigo completava "3 apertos" e apertava A depois do peixe pego: o boneco andava).
TEMPO_TECLA = 0.05                  # quanto tempo A/D fica apertada (o Roblox vê)
INTERVALO_TECLA = 0.12              # entre uma olhada e outra das teclas
MAX_SEM_CERTO = 3                   # apertos de A/D seguidos sem ✓: depois disso para (o boneco anda)
# v38: a MESMA tecla pode vir em duas etapas seguidas (ex.: D, D). O jogo não apaga a tecla
# entre elas: o anel amarelo (cronômetro) só volta a ficar cheio. Fotos das fugas de 02/12:
# o anel caía 1029 → 593 e pulava para 794 = etapa nova, e o programa não apertava de novo.
# v38: aperto logo que a tecla acende (anel ainda cheio) o jogo IGNORA: nas fotos de 02/12 o
# 1º aperto (~0,1 s depois de acender) nunca valeu e só a repetição 0,6 s depois contava.
# v43: vídeo do Astro Macro (03/12, 30 quadros/s): a tecla D ficou na tela só 2 quadros (~0,07 s)
# e já virou ✓, duas vezes seguidas. Então o jogo ACEITA aperto logo que a tecla acende. Agora o
# 1º aperto sai 0,1 s depois de a tecla acender e, se não vier ✓ em 0,3 s, repete (antes: 1º aperto
# só aos 0,3 s e repetição 0,6 s depois). Pior caso igual à v42: um aperto ignorado a mais, e
# ainda mais tentativas antes de o anel (~1,4 s) acabar. O resumo conta quantos 1ºs apertos valeram.
# v44: o "jeito Astro" (vídeo do Astro Macro, 03/12, medido quadro a quadro): o ícone do mouse
# embaixo do medidor mostra o botão APERTADO (não é ordem do jogo) e as setas << >> mostram para
# onde o ponteiro anda. O Astro segura/solta em blocos de 0,3-0,6 s: solta quando o ponteiro passa
# de ~+5..+20° (média ~+11°) e volta a segurar em ~-14..-23° (média ~-19°); entre os dois mantém.
# No puxão do peixe (⌄ azul, peixe cinza) o ponteiro cai até o azul e ele segue SEGURANDO.
ASTRO_SOLTA = 12                    # graus: ponteiro (previsto) passou disso = solta (melhor ajuste ao vídeo)
ASTRO_SEGURA = -14                  # graus: caiu abaixo disso = segura de novo
ASTRO_MARGEM = 10                   # zona verde estreita: limites ficam a isso das pontas dela
ESPERA_TECLA = 0.1                  # espera a tecla ficar acesa isso antes do 1º aperto (s)
REPETIR_RAPIDO = 0.3                # 1º aperto sem ✓ por esse tempo: repete (as outras repetições: REPETIR_TECLA)
ANEL_PULO = 120                     # o anel cresceu pelo menos isso (e 15%) = etapa nova
REPETIR_TECLA = 0.6                 # mesma tecla ainda acesa sem ✓ por esse tempo = o jogo não viu: aperta de novo
# v40: as BOLINHAS embaixo da tecla contam as etapas que faltam (amarela = falta). Nas fugas de
# 02/12 (rodada da v39) o anel quase não "pulava" entre etapas da mesma tecla (A, A, A): o
# programa achava que era a mesma etapa, apertava 2 vezes e a 3ª etapa ficava sem aperto até o
# tempo acabar (4 das 6 fugas com A/D que tinham fotos). Bolinha amarela a menos = etapa nova.
BOLINHA_DY = (54, 90)               # faixa das bolinhas abaixo do centro da tecla (em 1072p)
BOLINHA_DX = 50                     # meia largura da faixa
BOLINHA_PIXELS = 104                # pixels amarelos de uma bolinha (em 1072p)
# v42: com a janela reduzida o PERSONAGEM fica na área da tecla A (roupa branca + brilhos
# amarelos) e virava "A acesa": ~4 apertos de A por desafio, o boneco andou até sair da água
# (03/12 14:48). Tecla de verdade = amarelo em VOLTA dela (anel + bolinhas). Fotos de 03/12:
# teclas reais 6–12 setores de 30° com amarelo (centro da tecla pelo bloco mais cheio), personagem 1–5.
ANEL_SETORES_MIN = 6
LENTO_OLHADAS = 5                   # menos olhadas por segundo que isso no minijogo = lento (normal ~12)
LENTO_SEGUIDOS = 5                  # minijogos lentos seguidos para avisar
LENTO_AVISO_A_CADA = 30 * 60        # no máximo um aviso de lentidão a cada 30 min (s)
DIST_TECLA = 270                    # A e D ficam a essa distância do centro do anel (em 1072p)
# Ícone do mouse embaixo do medidor (vídeos de 30/11 e 01/12): é o JOGO dizendo o que fazer.
# Botão esquerdo VERDE = segure; mouse todo branco (com setas vermelhas piscando) = solte.
# Ele some no desafio A/D. Ele muda ANTES de o programa reagir, então é instrução do jogo
# (não é o mouse do programa). O jeito antigo (setas + zonas) discordava dele 26% do tempo.
ICONE_DY = 236                      # centro do ícone: abaixo do centro do anel (em 1072p)
ICONE_VERDE = (130, 245, 55), 55    # metade esquerda do mouse quando é para segurar
#                                    (vai de verde vivo 110,250,20 a verde claro 155,250,95)
ICONE_BRANCO = (235, 235, 235), 25  # corpo do mouse
ICONE_PRESO_MAX = 6.0
# Ponteiro caindo para a esquerda (lado azul, linha frouxa): SEMPRE segurar. O ícone do jogo
# só manda segurar em ~-18° e às vezes nem manda quando o peixe puxa rápido: no vídeo de
# 01/12 13:55 o ponteiro caiu até o fim do azul com o ícone branco e o peixe fugiu.
LIMITE_ESQUERDA = -15               # nos vídeos cada ordem dura até ~4 s: mais que isso = leitura errada
# Aprende sozinho qual jeito pega mais peixe: seguir o ícone ou o jeito antigo (setas + zonas)
ARQUIVO_APRENDIZADO = "aprendizado_pesca.json"
APRENDER_MINIMO = 8                 # resultados de cada jeito antes de escolher
APRENDER_JANELA = 40                # só os últimos resultados de cada jeito contam
APRENDER_EXPLORAR = 8               # 1 a cada 8 peixes testa o outro jeito

ALTURA_REF = 1072                   # altura da tela nos vídeos (o resto é proporcional)
DENSIDADE_DOURADO = 0.9            # peixe do meio dourado enche ~100%; brilhos/bolinhas ficam abaixo de ~0,75
# v39: o peixe dourado também é procurado num quadrado em volta do CENTRO DO ANEL (o mesmo
# lugar sempre). O jeito antigo usa quadradinhos fixos de 24 px perto do arco verde e falhava
# quando aparece a tela de raridade (estrelas + diamantes azuis): na rodada de 02/12 10:49,
# ~8 peixes PEGOS foram contados como fuga. Medido: peixe dourado = 1600 a 4000 pixels
# dourados no quadrado; peixe branco, bolinhas e bola amarela do anel = no máximo ~400.
OURO_MEIO = 55                      # meio lado do quadrado em volta do centro do anel (em 1072p)
OURO_MINIMO = 1200                  # pixels dourados no quadrado = peixe dourado (em 1072p)
DENSIDADE_AVISO = 0.45              # "!" enche ~50-90% do quadradinho; brilhos no máx. ~33%
SEGURANCA_VERMELHO = 0.25           # depois de ver vermelho fica solto pelo menos isso (s)
ANTECIPA = 0.15                     # v28: onde o ponteiro estará daqui a isso (s); se passar do verde, solta já
TEMPO_SUMIDO_FIM = 1.0              # medidor fora da tela por esse tempo = pesca acabou
TEMPO_MAX_MINIJOGO = 45
TEMPO_SO_ESCURO = 5.0              # só verde-escuro (sem verde vivo nem vermelho) por isso = acabou
                                   # (folhas verdes da água têm a mesma cor do arco escurecido)
# Vara na mão: o slot da vara na barra de itens fica com um círculo CLARO quando ela está
# na mão e um círculo ESCURO quando não está (é da tela do jogo: não muda com a luz).
# A barra de itens SOME durante o minijogo e volta quando ele acaba.
LIMIAR_TROCA = 300                 # pixels (em 1072p) que mudam no slot quando a vara entra/sai
TEMPO_TECLA_VARA = 0.8             # depois da tecla da vara, até a barra mostrar a troca
TENTATIVAS_VARA = 4
CLIQUES_POR_SEGUNDO = 10
# Troca sozinho o jeito de puxar quando os peixes começam a escapar em sequência
# (noite de 30/11: pegava 88% às 16h30 e 0% depois das 23h, sempre do mesmo jeito)
CLIQUES_NO_AVISO = 3                # cliques no "!" se o jogo não começar o minijogo
TOQUE_AVISO = 0.08                  # clique no "!" um pouco mais longo (o de 0,03 s às vezes falhava)
# v48: "Fisgar o peixe" (pedido do arthur 06/12: ensinar a pegada no clique, segurando ~3 s)
ENSINAR_AMOSTRAS = 3                # fisgadas que deram certo para o programa aprender
ENSINAR_ESPERA_AVISO = 180          # s esperando o "!" no modo Ensinar antes de desistir
FISGAR_MAX = 8.0                    # nunca segura mais que isso no "!" (s)
FUGAS_PARA_TROCAR = 5               # fugas seguidas: troca na hora (ícone -> antigo -> clicar rápido)
CLIQUES_POR_PEIXES = 30             # depois de cair no "clicar rápido", volta a testar os outros
#                                     (30 peixes; se cair de novo, 60, 120... até 240)
# Caixa-preta: guarda o que aconteceu nos últimos peixes que escaparam (para descobrir o porquê)
PASTA_DIAGNOSTICO = ARQUIVO_REGISTRO.parent / "diagnostico"
FUGAS_GUARDADAS = 30
FOTOS_POR_FUGA = 12
# v36: fotos LARGAS (com as teclas A/D) nos momentos do desafio A/D, para ver por que a
# leitura troca A com D. Só diagnóstico: não muda como o programa pesca.
FOTOS_TECLAS_MAX = 24               # guarda as últimas N (vão para fuga_*/teclas/)
FOTO_TECLA_INTERVALO = 0.15         # no máximo uma foto a cada isso (s)
FOTOS_TELA = 20                     # fotos da tela quando os peixes param de morder
FOTOS_SEM_MORDIDA = (6, 30)         # na 6ª e na 30ª volta seguida sem mordida (e ao parar)
# Barra de vida (vermelha, embaixo à esquerda). Em 01/12 15:47 o personagem apanhou enquanto
# pescava (tela vermelha), morreu, voltou na vila e o programa ficou 12 min lançando no chão.
VIDA_COR = (205, 25, 10), 30
VIDA_DANO = 0.85                    # abaixo disto (da barra cheia): está levando dano -> ALERTA
VOLTAS_DEPOIS_DO_DANO = 3           # depois do dano, tantas voltas sem mordida = morreu -> para
FALHAS_SEGUIDAS_MAX = 25           # ~5 min sem nenhum peixe morder (jogo caiu? saiu da água?): para
INTERVALO_S = 30 * 60               # a cada quanto tempo recua com S
TEMPO_S = 0.08                      # quanto tempo segura S: só um toque (0,3 s andava demais)
TEMPO_DESLIGAR = 60                 # v46: segundos entre a parada e o PC desligar (dá para cancelar)
PAUSA_ENTRE_PESCAS = 1.5           # depois do T: o jogo ignora o clique enquanto coleta
TEMPO_VARA_GUARDADA = 0.8          # vara fora da mão (além dos 0,8 s da conferência): o jogo coleta o peixe
TEMPO_EQUIPAR = 1.0                # depois de pegar a vara de novo, antes de lançar


def metade(img):
    """A foto com metade da largura e da altura (rápido: pula pixels)."""
    px = memoryview(img.dados).cast("I")
    linhas = [px[y * img.w:(y + 1) * img.w:2].tobytes() for y in range(0, img.h, 2)]
    return type(img)((img.w + 1) // 2, len(linhas), b"".join(linhas), img.x, img.y)


def salvar_png(caminho, img, passo=1):
    """Salva uma foto (Imagem BGRA) em PNG, diminuída `passo` vezes. Sem bibliotecas extras."""
    d, w = img.dados, img.w
    linhas = []
    for y in range(0, img.h, passo):
        i, f = y * w * 4, (y + 1) * w * 4
        # v39: fatias (feitas em C) em vez de pixel a pixel: o mesmo PNG, e a caixa-preta de
        # uma fuga (até 36 fotos) é salva na metade do tempo, antes de lançar de novo.
        azul = d[i:f:4 * passo]
        rgb = bytearray(3 * len(azul))
        rgb[0::3] = d[i + 2:f:4 * passo]
        rgb[1::3] = d[i + 1:f:4 * passo]
        rgb[2::3] = azul
        linhas.append(b"\x00" + bytes(rgb))
    largura, altura = len(linhas[0]) // 3 if linhas else 0, len(linhas)

    def bloco(tipo, dados):
        return (struct.pack(">I", len(dados)) + tipo + dados
                + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF))
    png = (b"\x89PNG\r\n\x1a\n"
           + bloco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
           + bloco(b"IDAT", zlib.compress(b"".join(linhas), 6)) + bloco(b"IEND", b""))
    caminho.write_bytes(png)


class PescarProjectSlayers(Tarefa):
    id = "pescar_ps2"
    nome = "Pescar"
    jogo = "Project Slayers 2"
    descricao = ("Lança a vara, clica quando aparece o \"!\", segura no verde e solta no "
                 "vermelho, coleta segurando T e repete. Fique na beira da água.")
    unidade = "peixes"
    janela = "Roblox"
    alvos = []
    sem_alvos = ("Nada para ensinar: ele acha o \"!\" e o medidor sozinho. "
                 "Deixe o Roblox em tela cheia e a água limpa à frente.")
    # v48: coisas que a pessoa ensina JOGANDO (a aba Tarefas mostra um botão para cada uma)
    ensinos = [
        {"id": "fisgada", "nome": "Pegar o peixe (fisgar e coletar)",
         "dica": (f"Aperte Ensinar e pesque você mesmo {ENSINAR_AMOSTRAS} peixes, do começo ao fim: "
                  "clique no \"!\" e, no final, segure o clique ou o T para pegar o peixe (Claim). "
                  "O programa só olha (não clica) e aprende quando apertar e quanto tempo segurar. "
                  "Esc cancela.")},
    ]

    recomendado = {
        "puxar": ("segurar", "Puxa como o Astro Macro (meio do verde) e aprende sozinho o melhor jeito.",
                  "Automático (jeito Astro)"),
        "lancar": ("clique", "O jogo lança com um clique."),
        "espera_max": ("8", "No dia 30/11 todos os 801 peixes morderam em até 3 s."),
        "coleta": ("guardar", "Coleta sozinho e o programa confere na barra.", "Guardar a vara"),
        "so_no_jogo": (True, "Não aperta nada se outra janela estiver na frente."),
    }
    dicas = [
        "Escolha em \"Equipar a vara\" o número do slot onde a vara está.",
        "Roblox em tela cheia ou janela maximizada, sem nada por cima.",
        "Barra de itens visível embaixo: é por ela que o programa confere a vara.",
        "Personagem parado na beira da água, câmera parada. Não mexa no mouse.",
        "Chat fechado (as teclas iriam para o chat).",
        "Fuja de lugar com frio/dano (neve): a vida cai e o personagem pode morrer.",
        "No Windows: tela e PC sem desligar sozinhos enquanto pesca.",
    ]

    # estado da vara (o executar zera tudo no começo)
    disco = None
    ref_vara = {}
    sem_conferir = 0
    alarmes_falsos = 0
    primeira_troca = None

    parametros = [
        {"id": "slot", "nome": "Equipar a vara (tecla)", "tipo": "escolha", "padrao": "0",
         "opcoes": [("0", "Já está")] + [(str(n), str(n)) for n in range(1, 10)]},
        {"id": "puxar", "nome": "No verde", "tipo": "escolha", "padrao": "segurar",
         "opcoes": [("segurar", "Automático (jeito Astro + jeito antigo)"), ("cliques", "Clicar rápido")]},
        {"id": "fisgar", "nome": "Fisgar no \"!\"", "tipo": "escolha", "padrao": "rapido",
         "opcoes": [("rapido", "Clique rápido"), ("segurar", "Segurar"), ("ensinado", "Como ensinei")]},
        {"id": "fisgar_segundos", "nome": "Fisgar: segurar por", "tipo": "escolha", "padrao": "3",
         "opcoes": [(str(n), f"{n} s") for n in (1, 2, 3, 4, 5)]},
        {"id": "lancar", "nome": "Lançar a vara", "tipo": "escolha", "padrao": "clique",
         "opcoes": [("clique", "Clique"), ("segurar", "Segurar 1 s")]},
        {"id": "espera_max", "nome": "Espera máxima pelo \"!\"", "tipo": "escolha",
         "padrao": "15", "opcoes": [(str(n), f"{n} s") for n in (5, 8, 10, 15, 20, 30, 60)]},
        {"id": "coleta", "nome": "Pegar o peixe", "tipo": "escolha", "padrao": "t",
         "opcoes": [("t", "Segurar T"), ("clique", "Segurar clique"), ("ensinado", "Como ensinei"),
                    ("guardar", "Guardar vara")]},
        {"id": "segundos_t", "nome": "Coletar: segurar por", "tipo": "escolha",
         "padrao": "3", "opcoes": [("0", "Não coletar")] + [(str(n), f"{n} s") for n in range(1, 7)]},
        {"id": "recuar_s", "nome": "A cada 30 min, recuar um passo (S)", "tipo": "bool",
         "padrao": True},
        {"id": "so_no_jogo", "nome": "Só agir com o Roblox na frente", "tipo": "bool",
         "padrao": True},
        {"id": "desligar_pc", "nome": "Desligar o PC se a pesca parar sozinha", "tipo": "bool",
         "padrao": False},
    ]

    # ------------------------------------------------------------------ passos
    def executar(self, ctx):
        """v46: com "Desligar o PC se a pesca parar sozinha" ligado, quando a pesca para por conta
        própria (Roblox desconectou, sem mordida, vara não entra, erro) o Windows desliga em
        TEMPO_DESLIGAR s. Esc / botão Parar / limite de tempo NÃO desligam."""
        if ctx.ajustes.get("_ensinar") == "fisgada":
            return self.ensinar_fisgada(ctx)        # v48: só olha a pessoa pescar (nunca desliga o PC)
        try:
            self._executar(ctx)
        except Parado as e:
            if e.motivo == "aviso":
                self.desligar_pc(ctx, e.texto)
            raise
        except Exception:
            self.desligar_pc(ctx, "deu erro no programa")
            raise

    def desligar_pc(self, ctx, motivo):
        if not ctx.ajustes.get("desligar_pc", False) or sys.platform != "win32":
            return
        try:
            import subprocess
            subprocess.run(["shutdown", "/s", "/t", str(TEMPO_DESLIGAR), "/c",
                            "A pesca parou. O PC vai desligar. Para cancelar: Windows+R, shutdown /a"],
                           creationflags=0x08000000, timeout=15)   # sem janela preta
            ctx.registrar(f"ALERTA: a pesca parou ({motivo[:200]}). O PC vai DESLIGAR em "
                          f"{TEMPO_DESLIGAR} s. Para cancelar: aperte Windows+R, digite shutdown /a e Enter.")
        except Exception as erro:
            ctx.registrar(f"ALERTA: a pesca parou e não consegui desligar o PC ({erro}).")

    def _executar(self, ctx):
        aj = ctx.ajustes
        ctx.registrar(f"Velocidade: {prioridade_alta()}.")
        self.medir_tela(ctx)

        if aj.get("coleta") == "guardar" and aj.get("slot", "0") == "0":
            ctx.parar_com_aviso(
                "Para coletar guardando a vara, escolha em \"Equipar a vara (tecla)\" o número "
                "do slot onde a vara está (ex.: 1). É essa tecla que guarda e pega a vara.")
        self.disco = None             # onde fica o slot da vara na tela (aprende na 1ª troca)
        self.ref_vara = {}            # como o slot fica com a vara (True) e sem (False)
        falhas = 0
        self.sem_mordida = 0          # voltas seguidas sem "!" (decide o que tentar)
        self.talvez_na_agua = False
        self.sem_conferir = 0         # apertos seguidos sem conseguir conferir na barra
        self.alarmes_falsos = 0       # vezes seguidas que "a vara saiu" estava errado
        if aj.get("slot", "0") != "0":
            ctx.status(f"Pegando a vara (tecla {aj['slot']}) e conferindo na barra de itens…")
            try:
                self.apertar_vara(ctx, True)
            except Parado:
                raise
            except Exception:
                ctx.registrar("Problema ao pegar a vara (continuando):\n" + traceback.format_exc())
        ultimo_s = time.perf_counter()
        while True:
            # (pedido do arthur): a cada 30 min dá um passinho para trás com S, longe da
            # beira, antes de lançar. Evita que o boneco vá escorregando para a água.
            if aj.get("recuar_s", True) and time.perf_counter() - ultimo_s >= INTERVALO_S:
                ultimo_s = time.perf_counter()
                ctx.status("Recuando um passo (tecla S) para não cair na água…")
                ctx.segurar_tecla("s", TEMPO_S)
                ctx.esperar(0.5)
            try:
                falhas = self.uma_pesca(ctx, falhas)
            except Parado:
                raise
            except Exception:      # um problema inesperado não derruba a pesca toda
                ctx.registrar("Problema inesperado (continuando):\n" + traceback.format_exc())
                falhas += 1
                ctx.esperar(1.5)

    def uma_pesca(self, ctx, falhas):
        """Uma volta: lançar, esperar o "!", minijogo, coletar. Devolve as falhas seguidas.

        Para não travar NUNCA, ele não confia em cores que mudam com a luz do jogo (água,
        respingo). Só confia no "!", no medidor e na barra de itens (são da tela do jogo).
        A vara: toda vez que aperta a tecla dela, confere na barra de itens se ela entrou ou
        saiu da mão e corrige na hora. Enquanto espera o "!", olha se a vara ainda está na mão.
        Se o "!" não vem: guarda e pega a vara de novo (isso recolhe a linha) e lança de novo.
        Se a barra de itens não puder ser lida, usa o rodízio antigo (clique, clique, tecla)."""
        aj = ctx.ajustes
        self.acertar_janela(ctx)
        self.conferir_vida(ctx)
        if getattr(self, "dano_em", None) is not None and self.sem_mordida >= VOLTAS_DEPOIS_DO_DANO:
            self.foto_da_tela(ctx, "parou")
            ctx.parar_com_aviso(
                "Parei: o personagem levou dano e depois os peixes pararam de morder. Ele deve ter "
                "morrido e voltado em outro lugar (ou foi empurrado). Leve-o de volta para a beira "
                "da água e aperte Iniciar.")
        if falhas >= FALHAS_SEGUIDAS_MAX:
            self.foto_da_tela(ctx, "parou")
            ctx.parar_com_aviso(
                f"Parei: {falhas} voltas seguidas sem nenhum peixe morder (uns 5 min). O jogo "
                "pode ter caído ou o personagem saiu da beira da água. Confira e aperte Iniciar.")

        achou = {"aviso": False, "medidor": False, "centro": None}
        tem_slot = aj.get("slot", "0") != "0"
        if self.talvez_na_agua:
            # a volta anterior terminou com um clique que pode ter lançado: só espera
            self.talvez_na_agua = False
        else:
            if tem_slot and self.confiar_slot() and self.vara_na_mao(ctx) is False:
                ctx.registrar("A vara não está na mão (barra de itens). Pegando antes de lançar.")
                self.apertar_vara(ctx, True)
                self.conferir_alarme(ctx)
            self.lancar(ctx)

        # 1. esperar o "!" (ou o medidor, se o jogo já começar sozinho). De tempos em tempos
        #    confere se a vara continua na mão: se saiu, não fica esperando à toa.
        sem_vara = {"vezes": 0, "proxima": time.perf_counter() + 1.5}
        def mordeu():
            achou.update(self.olhar(ctx))
            if achou["aviso"] or achou["medidor"]:
                return True
            if tem_slot and self.confiar_slot() and time.perf_counter() >= sem_vara["proxima"]:
                sem_vara["proxima"] = time.perf_counter() + 1.0
                sem_vara["vezes"] = sem_vara["vezes"] + 1 if self.vara_na_mao(ctx) is False else 0
                if sem_vara["vezes"] >= 2:
                    return True
            return False
        if not ctx.esperar_ate(mordeu, float(aj.get("espera_max", 30)),
                               status="Esperando o \"!\" aparecer", intervalo=0.03) \
                or not (achou["aviso"] or achou["medidor"]):
            self.sem_mordida += 1
            n = self.sem_mordida
            if n in FOTOS_SEM_MORDIDA:
                self.foto_da_tela(ctx, f"sem_mordida_{n}")
            ctx.soltar_tudo()
            if tem_slot and self.disco:
                if sem_vara["vezes"] >= 2:
                    ctx.registrar("A vara saiu da mão enquanto esperava o \"!\" (barra de itens). "
                                  "Pegando de novo.")
                    self.apertar_vara(ctx, True)
                    self.conferir_alarme(ctx)
                else:
                    ctx.registrar(f"Nada mordeu ({n}ª vez seguida). Guardando e pegando a vara "
                                  "de novo (recolhe a linha) para lançar outra vez.")
                    self.apertar_vara(ctx, True)
                return falhas + 1
            if n % 3 == 0 and tem_slot:
                ctx.registrar(f"Nada mordeu ({n}ª vez seguida): a vara pode ter saído da mão.")
                ctx.soltar_tudo()
                self.trocar_vara(ctx)
            else:
                ctx.status("Nada mordeu. Clicando uma vez (recolhe ou lança)…")
                ctx.registrar(f"Nada mordeu ({n}ª vez seguida). Um clique e espero de novo.")
                ctx.soltar_tudo()
                ctx.clicar()
                ctx.esperar(1.0)
                self.talvez_na_agua = True
            return falhas + 1
        self.sem_mordida = 0

        # 2. clicar no "!" para começar o minijogo
        #    (01/12: às vezes o jogo não via o clique e o programa lançava de novo, o que
        #    recolhia a linha: parecia um clique duplo. Agora o clique é mais longo e, se o
        #    "!" continua lá sem minijogo, clica de novo no "!" em vez de lançar.)
        if not achou["medidor"]:
            ctx.status("Peixe! Clicando…")
            for tentativa in range(CLIQUES_NO_AVISO):
                if self.fisgar(ctx, achou):
                    break                       # o medidor apareceu enquanto segurava
                if ctx.esperar_ate(lambda: achou.update(self.olhar(ctx)) or achou["medidor"],
                                   1.0, intervalo=0.03):
                    break
                if not achou["aviso"]:
                    # o "!" sumiu sem minijogo: espera mais um pouco, ele pode estar abrindo
                    ctx.esperar_ate(lambda: achou.update(self.olhar(ctx)) or achou["medidor"],
                                    1.5, intervalo=0.03)
                    break
                ctx.registrar("O jogo não viu o clique no \"!\". Clicando de novo.")
            if not achou["medidor"]:
                ctx.registrar("O minijogo não começou. Recolhendo a linha antes de lançar de novo.")
                ctx.soltar_tudo()
                if tem_slot and self.disco:
                    self.apertar_vara(ctx, False)
                    ctx.esperar(0.3)
                    self.apertar_vara(ctx, True)
                else:
                    ctx.esperar(1.5)
                return falhas + 1

        # 3. minijogo
        jeito = self.jeito_de_puxar(ctx)
        pegou = self.minijogo(ctx, achou["centro"], cliques=(jeito == "cliques"), jeito=jeito)
        self.resultado_do_peixe(pegou, jeito, ctx)
        if not pegou:
            # peixe escapou: o macro está funcionando (teve minijogo), então não é "falha"
            # No dia 30/11, em 55% das vezes o lançamento logo depois de uma fuga não pegava
            # (15 s perdidos). Depois de pegar peixe nunca falhou, e lá a vara é guardada e
            # pega de novo: então faz o mesmo aqui.
            if aj.get("slot", "0") != "0" and self.disco:
                ctx.status("O peixe escapou. Guardando e pegando a vara para lançar de novo…")
                ctx.esperar(0.4)
                self.apertar_vara(ctx, False)
                ctx.esperar(0.3)
                self.apertar_vara(ctx, True)
            else:
                ctx.status("O peixe escapou. Lançando de novo…")
                ctx.esperar(2.5)
            return 0

        # 4. coletar
        ctx.esperar(0.4)
        self.coletar(ctx)
        ctx.contar()
        ctx.status("Peixe pego! Lançando de novo…")
        ctx.esperar(0.3 if aj.get("coleta") == "guardar" else PAUSA_ENTRE_PESCAS)
        return 0

    # ------------------------------------------------------------ v48: fisgar
    def fisgada_ensinada(self):
        """[(começo, duração), ...] em segundos depois do "!", do jeito que a pessoa ensinou."""
        try:
            padrao = _tf.ler_dados(self.id).get("fisgada", {}).get("padrao") or []
            return [(max(0.0, float(i)), min(FISGAR_MAX, max(0.03, float(d)))) for i, d in padrao][:6]
        except Exception:
            return []

    def fisgar(self, ctx, achou):
        """Clique no "!" para fisgar. "Clique rápido" = o de sempre (toque de TOQUE_AVISO).
        "Segurar" = segura o botão N s. "Como ensinei" = repete os cliques gravados no Ensinar.
        Se o medidor aparece enquanto segura, para na hora e devolve True com o botão AINDA
        apertado (o minijogo começa segurando, então não há solta-e-aperta à toa)."""
        aj = ctx.ajustes
        modo = aj.get("fisgar", "rapido")
        if modo == "segurar":
            padrao = [(0.0, min(FISGAR_MAX, float(aj.get("fisgar_segundos", "3"))))]
        elif modo == "ensinado":
            padrao = self.fisgada_ensinada()
            if not padrao and not getattr(self, "_avisou_sem_fisgada", False):
                self._avisou_sem_fisgada = True
                ctx.registrar("Fisgar \"Como ensinei\", mas nada foi ensinado ainda: usando o clique rápido.")
        else:
            padrao = []
        if not padrao:
            ctx.segurar(TOQUE_AVISO)
            return False
        t0 = time.perf_counter()
        for comeco, duracao in padrao:
            while time.perf_counter() < t0 + comeco:
                achou.update(self.olhar(ctx))
                if achou["medidor"]:
                    return True
                ctx.esperar(0.02)
            ctx.status(f"Peixe! Fisgando (segurando {duracao:.1f} s)…")
            ctx.apertar()
            fim = time.perf_counter() + duracao
            while time.perf_counter() < fim:
                achou.update(self.olhar(ctx))
                if achou["medidor"]:
                    return True
                ctx.esperar(0.02)
            ctx.soltar()
        return False

    def ensinar_fisgada(self, ctx):
        """Modo Ensinar: a pessoa pesca sozinha e o programa NÃO clica. Ele vê o "!" na tela e
        ouve o botão esquerdo do mouse: anota quanto tempo depois do "!" cada clique começou e
        quanto durou, até o medidor aparecer. Com ENSINAR_AMOSTRAS fisgadas que deram certo,
        guarda o jeito médio e passa "Fisgar no !" para "Como ensinei"."""
        from pynput import mouse as _mouse, keyboard as _teclado
        self.medir_tela(ctx)
        eventos = []                                  # (hora, apertou?) do botão esquerdo
        apertos_t = []                                # (hora, apertou?) da tecla T (coleta)
        def ao_clicar(x, y, botao, apertou):
            if botao == _mouse.Button.left:
                eventos.append((time.perf_counter(), bool(apertou)))
        def tecla_t(k, apertou):
            if getattr(k, "char", None) in ("t", "T"):
                if apertou and apertos_t and apertos_t[-1][1]:
                    return                            # repetição do Windows com T segurada
                apertos_t.append((time.perf_counter(), apertou))
        ouvinte = _mouse.Listener(on_click=ao_clicar)
        ouvinte.start()
        ouvinte_t = _teclado.Listener(on_press=lambda k: tecla_t(k, True),
                                      on_release=lambda k: tecla_t(k, False))
        ouvinte_t.start()
        amostras, coletas, falhou = [], [], 0
        ctx.registrar("ENSINAR fisgada: pesque você mesmo; o programa só olha.")
        try:
            while len(amostras) < ENSINAR_AMOSTRAS:
                n = len(amostras)
                achou = {}
                if not ctx.esperar_ate(lambda: achou.update(self.olhar(ctx)) or achou.get("aviso"),
                                       ENSINAR_ESPERA_AVISO, intervalo=0.03,
                                       status=f"ENSINAR {n}/{ENSINAR_AMOSTRAS}: lance a vara. Quando "
                                              f"aparecer o \"!\", fisgue do seu jeito."):
                    ctx.parar_com_aviso("Ensinar: não vi nenhum \"!\" em 3 min. Fique na beira da água, "
                                        "lance a vara e tente de novo.")
                t_aviso = time.perf_counter()
                ctx.status(f"ENSINAR {n}/{ENSINAR_AMOSTRAS}: vi o \"!\". Fisgue!")
                del apertos_t[:]
                medidor_em = None
                while time.perf_counter() - t_aviso < 10:
                    if self.olhar(ctx)["medidor"]:
                        medidor_em = time.perf_counter()
                        break
                    ctx.esperar(0.02)
                corte = medidor_em or time.perf_counter()
                cliques, apertou_em = [], None
                for t, apertou in list(eventos):
                    if t < t_aviso - 0.3 or t > corte:
                        continue
                    if apertou:
                        apertou_em = t
                    elif apertou_em is not None:
                        cliques.append((apertou_em, t))
                        apertou_em = None
                if apertou_em is not None:            # ainda segurando quando o medidor veio
                    cliques.append((apertou_em, corte))
                del eventos[:]
                texto = ", ".join(f"{max(0, a - t_aviso):.2f} s +{b - a:.2f} s" for a, b in cliques)
                if medidor_em and cliques:
                    amostras.append([[round(max(0.0, a - t_aviso), 2), round(b - a, 2)] for a, b in cliques])
                    falhou = 0
                    ctx.registrar(f"ENSINAR fisgada {len(amostras)}: deu certo. Cliques: {texto}; "
                                  f"medidor {medidor_em - t_aviso:.2f} s depois do \"!\".")
                    ctx.status(f"ENSINAR {len(amostras)}/{ENSINAR_AMOSTRAS}: anotado! Termine o peixe.")
                else:
                    falhou += 1
                    ctx.registrar(f"ENSINAR: essa não valeu ({'sem clique' if not cliques else 'o medidor não veio'}"
                                  f"{': ' + texto if texto else ''}).")
                    ctx.status("ENSINAR: essa não valeu. Lance de novo.")
                    if falhou >= 10:
                        ctx.parar_com_aviso("Ensinar: 10 fisgadas seguidas sem o medidor aparecer. "
                                            "Confira se o \"!\" aparece na tela e tente de novo.")
                # espera o minijogo acabar (o medidor sumir por 1,5 s) antes da próxima
                sumiu, fim = None, time.perf_counter() + 90
                while time.perf_counter() < fim:
                    if self.olhar(ctx)["medidor"]:
                        sumiu = None
                    else:
                        sumiu = sumiu or time.perf_counter()
                        if time.perf_counter() - sumiu > 1.5 or (time.perf_counter() - sumiu > 0.5
                                                                 and self.olhar(ctx)["aviso"]):
                            break
                    ctx.esperar(0.1)
                # v48: a coleta (pegar o peixe no fim): o que a pessoa segura (clique ou T) até
                # ~8 s depois do medidor sumir. Clique curto (lançar a vara de novo) não conta.
                if medidor_em and cliques and sumiu:
                    ctx.status("ENSINAR: agora pegue o peixe (segure o clique ou o T)…")
                    fim = sumiu + 8.0
                    while time.perf_counter() < fim:
                        ctx.esperar(0.1)
                        if time.perf_counter() - sumiu > 1.0 and self.olhar(ctx)["aviso"]:
                            break
                    segurou = []
                    for tipo, lista in (("clique", eventos), ("t", apertos_t)):
                        desde = None
                        for t, apertou in list(lista):
                            if apertou:
                                desde = t
                            elif desde is not None:
                                segurou.append((t - desde, tipo, desde))
                                desde = None
                        if desde is not None:
                            segurou.append((time.perf_counter() - desde, tipo, desde))
                    segurou = [x for x in segurou if x[0] >= 0.5 and x[2] >= sumiu - 1.0]
                    if segurou:
                        dur, tipo, desde = max(segurou)
                        coletas.append({"tipo": tipo, "espera": round(max(0.0, desde - sumiu), 2),
                                        "segura": round(dur, 2)})
                        ctx.registrar(f"ENSINAR coleta: {'clique' if tipo == 'clique' else 'T'} "
                                      f"{desde - sumiu:.2f} s depois do medidor sumir, segurou {dur:.2f} s.")
                    else:
                        ctx.registrar("ENSINAR coleta: não vi o clique nem o T segurado (≥0,5 s).")
                del eventos[:]
        finally:
            ouvinte.stop()
            ouvinte_t.stop()
        padrao = self.media_fisgadas(amostras)
        dados = _tf.ler_dados(self.id)
        dados["fisgada"] = {"padrao": padrao, "amostras": amostras,
                            "quando": datetime.now().strftime("%d/%m/%Y %H:%M")}
        dados["ajustes"]["fisgar"] = "ensinado"
        coleta = self.media_coletas(coletas)
        texto_coleta = ""
        if coleta:
            dados["coleta"] = coleta
            dados["ajustes"]["coleta"] = "ensinado"
            texto_coleta = f" Para pegar o peixe: {self.texto_coleta(coleta)}."
        _tf.salvar_dados(self.id, dados)
        ctx.registrar(f"ENSINAR: aprendi a fisgada ({self.texto_fisgada(padrao)}).{texto_coleta}")
        ctx.parar_com_aviso(f"Aprendi! Fisgar: {self.texto_fisgada(padrao)}.{texto_coleta} Os ajustes "
                            "ficaram em \"Como ensinei\". Aperte Iniciar para pescar.")

    @staticmethod
    def media_coletas(coletas):
        """O jeito mais usado (clique ou T) e a mediana da espera e do tempo segurado."""
        if not coletas:
            return None
        tipos = [c["tipo"] for c in coletas]
        tipo = max(set(tipos), key=lambda t: (tipos.count(t), t == "t"))
        cs = [c for c in coletas if c["tipo"] == tipo]
        def mediana(v):
            v = sorted(v)
            m = len(v) // 2
            return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2
        return {"tipo": tipo, "espera": round(mediana([c["espera"] for c in cs]), 2),
                "segura": round(mediana([c["segura"] for c in cs]), 2), "amostras": coletas}

    @staticmethod
    def texto_coleta(c):
        nome = "o clique" if c["tipo"] == "clique" else "o T"
        return f"espera {c['espera']:.1f} s e segura {nome} {c['segura']:.1f} s".replace(".", ",")

    @staticmethod
    def media_fisgadas(amostras):
        """Junta as fisgadas: fica com as que têm o número de cliques mais comum e tira a
        mediana de cada começo e duração (uma fisgada estranha não estraga o resto)."""
        if not amostras:
            return []
        qtd = max(set(len(a) for a in amostras), key=lambda q: (sum(len(a) == q for a in amostras), -q))
        iguais = [a for a in amostras if len(a) == qtd]
        def mediana(v):
            v = sorted(v)
            m = len(v) // 2
            return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2
        return [[round(mediana([a[i][0] for a in iguais]), 2), round(mediana([a[i][1] for a in iguais]), 2)]
                for i in range(qtd)]

    def resumo_ensino(self, eid, dados):
        """Linha mostrada na aba Tarefas embaixo de "Fisgar o peixe" depois de ensinado."""
        f = dados.get(eid) or {}
        texto = (f"Aprendido{' em ' + f['quando'] if f.get('quando') else ''}: fisgar "
                 f"{self.texto_fisgada(f.get('padrao'))}")
        if dados.get("coleta"):
            texto += f"; pegar o peixe: {self.texto_coleta(dados['coleta'])}"
        return texto + "."

    @staticmethod
    def texto_fisgada(padrao):
        if not padrao:
            return "nada"
        partes = [f"espera {i:.1f} s e segura {d:.1f} s".replace(".", ",") for i, d in padrao]
        if len(partes) == 1:
            return partes[0]
        return f"{len(partes)} cliques (" + "; ".join(partes) + ")"

    def coletar(self, ctx):
        """Coleta o peixe: segurando T, ou guardando a vara (o jogo coleta sozinho) e
        pegando ela de novo com a tecla do slot."""
        aj = ctx.ajustes
        if aj.get("coleta") == "guardar":
            slot = aj.get("slot", "0")
            ctx.status(f"Coletando: guardando a vara (tecla {slot})…")
            if self.apertar_vara(ctx, False) is False:
                ctx.registrar("Não consegui confirmar a vara guardada (o peixe pode não ter sido coletado).")
            ctx.esperar(TEMPO_VARA_GUARDADA)
            ctx.status(f"Pegando a vara de novo (tecla {slot})…")
            self.apertar_vara(ctx, True)
            return
        segundos = float(aj.get("segundos_t", "3"))
        tipo, espera = ("clique" if aj.get("coleta") == "clique" else "t"), 0.0
        if aj.get("coleta") == "ensinado":
            c = self.coleta_ensinada()
            if c:
                # v48: o ensinado conta do medidor sumir; aqui já passaram ~1,4 s (fim + 0,4 s)
                tipo, espera, segundos = c["tipo"], max(0.0, c["espera"] - 1.4), c["segura"] + 0.3
            else:
                ctx.registrar("Coletar \"Como ensinei\", mas nada foi ensinado ainda: segurando T.")
        if segundos > 0:
            if espera:
                ctx.esperar(espera)
            if tipo == "clique":
                ctx.status(f"Pegando o peixe (segurando o clique por {segundos:.1f} s)…")
                ctx.segurar(segundos)
            else:
                ctx.status(f"Coletando (segurando T por {segundos:.1f} s)…")
                ctx.segurar_tecla("t", segundos)

    def coleta_ensinada(self):
        """{"tipo": "t"|"clique", "espera": s depois do medidor sumir, "segura": s} ou None."""
        try:
            c = _tf.ler_dados(self.id).get("coleta") or {}
            if c.get("tipo") in ("t", "clique"):
                return {"tipo": c["tipo"], "espera": min(5.0, max(0.0, float(c["espera"]))),
                        "segura": min(FISGAR_MAX, max(0.1, float(c["segura"])))}
        except Exception:
            pass
        return None

    def tela_jogo(self, ctx):
        """(x0, y0, w, h): onde o jogo está na tela. Tela cheia = (0, 0, largura, altura)."""
        j = janela_do_jogo(self.janela)
        if j is None:
            w, h = ctx.tela()
            return 0, 0, w, h
        return j

    def medir_tela(self, ctx):
        """Escala e área de busca pela janela do jogo (ela pode ter sido movida ou mudado de
        tamanho). Em tela cheia dá exatamente o mesmo de antes."""
        x0, y0, w, h = self.tela_jogo(ctx)
        self.esc = h / ALTURA_REF
        # onde procurar o "!" e o medidor: quase a tela toda, sem as barras de baixo
        self.area = (x0 + int(w * 0.04), y0 + int(h * 0.03), x0 + int(w * 0.96), y0 + int(h * 0.85))

    def acertar_janela(self, ctx):
        """v41 (janela reduzida): mede a janela do jogo de novo. Se ela mudou de lugar ou de
        tamanho, reaprende o slot da vara. Com a janela menor que a tela, o clique cai onde o
        cursor está: espera o cursor ficar DENTRO da janela do jogo."""
        antes = getattr(self, "_janela_medida", None)
        self.medir_tela(ctx)
        self._janela_medida = (self.esc, self.area)
        if antes is not None and antes != self._janela_medida:
            ctx.registrar("A janela do jogo mudou de lugar ou de tamanho: medindo de novo.")
            self.disco, self.ref_vara = None, {}
        x0, y0, w, h = self.tela_jogo(ctx)
        avisou = False
        while True:
            c = cursor_na_tela()
            if c is None or (x0 <= c[0] < x0 + w and y0 <= c[1] < y0 + h):
                return
            if not avisou:
                avisou = True
                ctx.registrar("O cursor está fora da janela do jogo: esperando ele voltar para dentro.")
            ctx.status("Leve o cursor para DENTRO da janela do Roblox (o clique cai onde ele está)…")
            ctx.esperar(0.5)
            x0, y0, w, h = self.tela_jogo(ctx)

    def conferir_vida(self, ctx):
        """Olha a barra de vida. Se ela cair, avisa (ALERTA vai para o Discord) e lembra a hora."""
        try:
            x0, y0, w, h = self.tela_jogo(ctx)
            foto = ctx.foto_area(x0, y0 + h * 0.88, x0 + w * 0.2, y0 + h * 0.98)
            n = ctx.procurar(foto, *VIDA_COR, passo=1)["n"]
        except Exception:
            return
        e2 = self.esc * self.esc
        if n < 40 * e2:
            return                              # barra escondida (minijogo, menu): não dá para ler
        self.vida_max = max(getattr(self, "vida_max", 0), n)
        vida = n / self.vida_max
        if vida < VIDA_DANO and getattr(self, "dano_em", None) is None:
            self.dano_em = time.perf_counter()
            ctx.registrar(f"ALERTA: o personagem está levando dano (vida em ~{round(100 * vida)}%). "
                          "Pode ser um demônio ou outro jogador perto da água.")
            self.foto_da_tela(ctx, "dano")
        elif (vida >= 0.98 and getattr(self, "dano_em", None) is not None and self.sem_mordida == 0
              and time.perf_counter() - self.dano_em > 120):
            self.dano_em = None                 # 2 min depois, vida cheia e ainda mordendo: passou

    def foto_barra(self, ctx):
        """Foto da barra de itens (embaixo, no meio da tela)."""
        x0, y0, w, h = self.tela_jogo(ctx)
        return ctx.foto_area(x0 + w * 0.3, y0 + h * 0.86, x0 + w * 0.7, y0 + h * 0.995)

    @staticmethod
    def mudanca(a, b, passo=2):
        """Quantos pixels mudaram bastante entre duas fotos do mesmo lugar."""
        if a.w != b.w or a.h != b.h:
            return 10 ** 9
        da, db, w = a.dados, b.dados, a.w
        n = 0
        for y in range(0, a.h, passo):
            base = y * w * 4
            for x in range(0, w, passo):
                i = base + x * 4
                if abs(da[i] - db[i]) + abs(da[i + 1] - db[i + 1]) + abs(da[i + 2] - db[i + 2]) > 60:
                    n += 1
        return n * passo * passo

    # ------------------------------------------------------------- a vara na mão
    def foto_barra_parada(self, ctx):
        """Foto da barra de itens depois que ela parou de mudar (ela some no minijogo e
        volta aos poucos). Espera no máximo ~1 s."""
        e2 = self.esc * self.esc
        a, paradas = self.foto_barra(ctx), 0
        for _ in range(10):
            ctx.esperar(0.12)
            b = self.foto_barra(ctx)
            # 2 olhadas seguidas sem mudar: a barra terminou de aparecer (no dia 30/11, 12 vezes
            # a foto saiu com a barra ainda surgindo e a vara foi lida ao contrário)
            paradas = paradas + 1 if self.mudanca(a, b) < 200 * e2 else 0
            if paradas >= 2:
                return b
            a = b
        return a

    def apertar_vara(self, ctx, querer):
        """Aperta a tecla da vara e CONFERE na barra de itens se ela ficou como `querer`
        (True = na mão, False = guardada). Se a tecla não pegou ou a vara ficou ao contrário,
        aperta de novo. Devolve True (conferido), False (não conseguiu) ou None (a barra de
        itens nunca pôde ser lida: apertou uma vez só, como antigamente)."""
        slot = ctx.ajustes.get("slot", "0")
        if slot == "0":
            return None
        quer = "na mão" if querer else "guardada"
        self.primeira_troca = None
        for tentativa in range(TENTATIVAS_VARA):
            ctx.aguardar_jogo()        # a foto tem que ser do jogo, não de outra janela na frente
            antes = self.foto_barra_parada(ctx)
            ctx.tecla(slot)
            ctx.esperar(TEMPO_TECLA_VARA)
            ficou = self.troca_da_vara(antes, self.foto_barra(ctx))
            if ficou is None and self.disco is not None:
                # o jogo pode ter demorado: olha de novo antes de apertar outra vez
                # (apertar à toa troca a vara de volta)
                ctx.esperar(0.5)
                ficou = self.troca_da_vara(antes, self.foto_barra(ctx))
            if tentativa == 0:
                self.primeira_troca = ficou
            if ficou is not None:
                self.sem_conferir = 0
            if ficou is None:
                if self.disco is None:
                    if not getattr(self, "avisou_barra", False):
                        self.avisou_barra = True
                        ctx.registrar("Ainda não deu para ver a vara na barra de itens (a barra "
                                      "precisa aparecer na tela). Seguindo sem conferir por enquanto.")
                    return None
                ctx.registrar(f"A tecla {slot} não mudou a barra de itens (vara devia ficar {quer}). "
                              "Apertando de novo.")
                ctx.esperar(0.3)
                continue
            if ficou == querer:
                if tentativa:
                    ctx.registrar(f"Vara {quer} (conferido na barra de itens).")
                return True
            ctx.registrar(f"A vara ficou {'na mão' if ficou else 'guardada'} e devia ficar {quer} "
                          f"(estava ao contrário). Apertando {slot} de novo.")
        ctx.registrar(f"Não consegui deixar a vara {quer} depois de {TENTATIVAS_VARA} apertos.")
        self.sem_conferir += 1
        if self.sem_conferir >= 2 and self.disco is not None:
            # o slot pode ter mudado de lugar (janela mexeu, barra mudou): aprende de novo
            ctx.registrar("A barra de itens parece ter mudado de lugar. Vou aprender o slot de novo.")
            self.disco, self.ref_vara, self.sem_conferir = None, {}, 0
        return False

    @staticmethod
    def _brilhos(img, passo=2):
        """Brilho (R+G+B) dos pixels, pulando de `passo` em `passo`: lista de linhas."""
        d, w, linhas = img.dados, img.w, []
        for y in range(0, img.h, passo):
            i, f = y * w * 4, (y + 1) * w * 4
            linhas.append([b + g + r for b, g, r in zip(d[i:f:4 * passo], d[i + 1:f:4 * passo],
                                                        d[i + 2:f:4 * passo])])
        return linhas

    def troca_da_vara(self, antes, depois):
        """Compara a barra de itens antes e depois da tecla da vara. Devolve True (o slot
        ficou CLARO = vara entrou na mão), False (ficou ESCURO = saiu) ou None (não mudou
        nada ou mudou a tela toda). Na 1ª troca clara aprende onde fica o slot da vara."""
        if antes.w != depois.w or antes.h != depois.h or not antes.w:
            return None
        p, e = 2, self.esc
        dif = [[b - a for a, b in zip(la, lb)]
               for la, lb in zip(self._brilhos(antes, p), self._brilhos(depois, p))]
        todos = sorted(v for linha in dif for v in linha)
        base = todos[len(todos) // 2]   # a tela toda clareou/escureceu (pisca vermelho): desconta
        pts = [(x * p, y * p, v - base) for y, linha in enumerate(dif)
               for x, v in enumerate(linha) if abs(v - base) > 90]
        todos_pts = pts
        if self.disco:                   # já sabe onde fica o slot: só olha lá
            x0, y0, x1, y1 = (c - o for c, o in zip(self.disco, (antes.x, antes.y) * 2))
            pts = [q for q in pts if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
            if len(pts) * p * p < LIMIAR_TROCA * e * e and len(todos_pts) * p * p >= LIMIAR_TROCA * e * e:
                pts = todos_pts          # nada no slot conhecido, mas algo mudou em outro lugar
        if len(pts) * p * p < LIMIAR_TROCA * e * e:
            return None
        xs, ys, k = sorted(q[0] for q in pts), sorted(q[1] for q in pts), len(pts) // 20
        bx0, bx1, by0, by1 = xs[k], xs[-1 - k], ys[k], ys[-1 - k]
        if bx1 - bx0 > 150 * e or by1 - by0 > 150 * e:
            return None                  # mudou muita coisa (não foi só o slot)
        claros = sum(1 for q in pts if q[2] > 0) / len(pts)
        if 0.25 < claros < 0.75:
            return None
        ficou = claros >= 0.75
        m = 14 * e
        novo = (antes.x + bx0 - m, antes.y + by0 - m, antes.x + bx1 + m, antes.y + by1 + m)
        if not self.disco or pts is todos_pts:
            self.disco = novo            # 1ª vez, ou o slot mudou de lugar
        self.ref_vara = {ficou: self._slot(depois), (not ficou): self._slot(antes)}
        return ficou

    def _slot(self, img):
        """Brilhos do slot da vara (recortado de uma foto da barra), descontando a cor do
        fundo em volta (borda do recorte): assim um pisca-vermelho não engana."""
        x0, y0, x1, y1 = (int(c - o) for c, o in zip(self.disco, (img.x, img.y) * 2))
        linhas = self._brilhos(img.recorte(x0, y0, x1, y1), 2)
        if not linhas or not linhas[0]:
            return []
        borda = linhas[0] + linhas[-1] + [l[0] for l in linhas] + [l[-1] for l in linhas]
        fundo = sum(borda) / len(borda)
        return [v - fundo for l in linhas for v in l]

    @staticmethod
    def _distancia(a, b):
        if not a or len(a) != len(b):
            return None
        return sum(abs(x - y) for x, y in zip(a, b)) / len(a)

    def distancias_vara(self, ctx):
        """(distância para 'vara na mão', distância para 'vara guardada') do slot agora."""
        if len(self.ref_vara) < 2:
            return None, None
        agora = self._slot(self.foto_barra(ctx))
        return (self._distancia(agora, self.ref_vara[True]),
                self._distancia(agora, self.ref_vara[False]))

    def confiar_slot(self):
        return len(self.ref_vara) == 2 and self.alarmes_falsos < 3

    def conferir_alarme(self, ctx):
        """Depois de pegar a vara porque a barra disse "saiu": se o 1º aperto GUARDOU a vara,
        ela estava na mão e o aviso era falso. 3 falsos seguidos = para de vigiar assim."""
        if self.primeira_troca is False:
            self.alarmes_falsos += 1
            if self.alarmes_falsos == 3:
                ctx.registrar("A barra de itens deu 3 avisos falsos de vara fora da mão. "
                              "Paro de vigiar a vara entre as pescas (as teclas continuam conferidas).")
        elif self.primeira_troca is True:
            self.alarmes_falsos = 0

    def vara_na_mao(self, ctx):
        """True/False olhando o slot da vara agora (comparando com a última troca
        conferida), ou None se não dá para ter certeza."""
        com, sem = self.distancias_vara(ctx)
        if com is None or sem is None:
            return None
        if com < 0.6 * sem:
            return True
        if sem < 0.6 * com:
            return False
        return None

    def lancar(self, ctx):
        ctx.status("Lançando a vara…")
        if ctx.ajustes.get("lancar") == "segurar":
            ctx.segurar(1.0)
        else:
            ctx.clicar()
        ctx.esperar(0.5)

    def trocar_vara(self, ctx):
        """Aperta a tecla do slot UMA vez: se a vara estava fora da mão, volta; se estava na
        mão, sai (e 3 voltas depois volta de novo)."""
        slot = ctx.ajustes.get("slot", "0")
        ctx.status(f"Apertando a tecla da vara ({slot})…")
        ctx.tecla(slot)
        ctx.esperar(TEMPO_EQUIPAR)

    # ------------------------------------------------------------------ visão
    def olhar(self, ctx):
        """Uma olhada na área grande: tem "!"? tem medidor? onde?"""
        e2 = self.esc * self.esc
        img = ctx.foto_area(*self.area)
        bloco = max(6, round(24 * self.esc / 3) * 3)
        a = ctx.procurar(img, *AMARELO_AVISO, passo=3, bloco=bloco)
        g = ctx.procurar(img, *VERDE, passo=3)
        medidor = g["n"] >= 1200 * e2
        return {"aviso": (a["dens"] >= DENSIDADE_AVISO and not medidor),
                "medidor": medidor, "centro": (g["x"], g["y"]) if medidor else None}

    @staticmethod
    def _pontos(img, cor, tol):
        m = visao.mascara(img, cor, tol)
        if m is None:
            return []
        w, out, i = img.w, [], m.find(b"\x01")
        while i >= 0:
            out.append((img.x + i % w, img.y + i // w))
            i = m.find(b"\x01", i + 1)
        return out

    def _pontos_perto(self, foto, cor_tol, cx, cy, raio):
        """Os pontos da cor só no quadrado que cobre o círculo (cx, cy, raio). Dá os mesmos
        pontos de dentro do círculo que procurar na foto inteira, mas olha bem menos pixels
        (v39: a leitura do ponteiro e da zona verde ficou ~3x mais rápida)."""
        caixa = foto.recorte(int(cx - raio - 2 - foto.x), int(cy - raio - 2 - foto.y),
                             int(cx + raio + 2 - foto.x), int(cy + raio + 2 - foto.y))
        return self._pontos(caixa, *cor_tol)

    def ler_ponteiro(self, foto, estimado, anterior=None):
        """Lê o medidor em volta do peixe do meio.
        Devolve (centro, ângulo do ponteiro branco em graus (0 = topo, + = direita) ou None,
        quantos pontos vermelhos há bem FORA do anel (as setas que mandam soltar)).
        Os tracinhos da zona vermelha vão até ~1,17 do raio e não contam: eram eles que
        deixavam o programa "no vermelho" o minijogo inteiro (noite de 30/11).
        `anterior` = centro da olhada passada: o peixe do meio balança, então o centro é
        suavizado, e se o peixe sumir (escapando) continua usando o último centro."""
        e = self.esc
        r = RAIO_ANEL * e
        ex, ey = estimado
        peixe = [p for p in self._pontos_perto(foto, PEIXE_CINZA, ex, ey, 70 * e)
                 if (p[0] - ex) ** 2 + (p[1] - ey) ** 2 < (70 * e) ** 2]
        if len(peixe) >= 150 * e * e:
            cx = sum(p[0] for p in peixe) / len(peixe)
            cy = sum(p[1] for p in peixe) / len(peixe)
            if anterior is not None:
                cx, cy = 0.7 * anterior[0] + 0.3 * cx, 0.7 * anterior[1] + 0.3 * cy
        elif anterior is not None:
            cx, cy = anterior
        else:
            return None, None, None

        def raio2(p):
            return (p[0] - cx) ** 2 + (p[1] - cy) ** 2
        agulha = [p for p in self._pontos_perto(foto, PONTEIRO_BRANCO, cx, cy, 1.25 * r)
                  if (0.8 * r) ** 2 < raio2(p) < (1.25 * r) ** 2]
        setas = sum(1 for p in self._pontos_perto(foto, VERMELHO_VIVO, cx, cy, SETAS_ATE * r)
                    if (SETAS_DE * r) ** 2 < raio2(p) < (SETAS_ATE * r) ** 2)
        if len(agulha) < 40 * e * e:
            return (cx, cy), None, setas
        angulos = sorted(math.degrees(math.atan2(x - cx, cy - y)) for x, y in agulha)
        return (cx, cy), angulos[len(angulos) // 2], setas

    @staticmethod
    def _recorte_tela(foto, x1, y1, x2, y2):
        """Pedaço da foto pelas coordenadas da TELA (None se ficar fora da foto)."""
        a = max(0, int(x1 - foto.x))
        b = max(0, int(y1 - foto.y))
        c = min(foto.w, int(x2 - foto.x))
        d = min(foto.h, int(y2 - foto.y))
        if c - a < 4 or d - b < 4:
            return None
        return foto.recorte(a, b, c, d)

    def ler_icone(self, foto, centro):
        """O ícone do mouse embaixo do medidor: "segurar" (botão esquerdo verde), "soltar"
        (mouse todo branco) ou None (escondido, como no desafio A/D, ou fora da foto)."""
        e = self.esc
        x, y = centro[0], centro[1] + ICONE_DY * e
        caixa = self._recorte_tela(foto, x - 22 * e, y - 34 * e, x + 22 * e, y + 34 * e)
        if caixa is None or visao.procurar(caixa, *ICONE_BRANCO)["n"] < 250 * e * e:
            return None
        return "segurar" if visao.procurar(caixa, *ICONE_VERDE)["n"] >= 60 * e * e else "soltar"

    def viu_certo(self, foto, centro):
        """O ✓ verde que aparece no lugar da tecla quando o A/D deu certo ("a", "d" ou None)."""
        e = self.esc
        for tecla, lado in (("a", -1), ("d", 1)):
            kx, ky = centro[0] + lado * DIST_TECLA * e, centro[1] - 7 * e
            caixa = self._recorte_tela(foto, kx - 42 * e, ky - 40 * e, kx + 42 * e, ky + 40 * e)
            if caixa is not None and visao.procurar(caixa, *VERDE)["n"] >= 500 * e * e:
                return tecla
        return None

    def texto_memoria(self):
        """v47: memória no resumo do minijogo, no máximo 1 vez por minuto (a leitura é barata)."""
        agora = time.perf_counter()
        if agora - getattr(self, "_mem_em", -1e9) < 60:
            return ""
        self._mem_em = agora
        m = memoria()
        self.mem = m
        return f", memória do PC {m[0]}% (macro {m[1]} MB)" if m else ""

    def conferir_lentidao(self, ctx, por_segundo, ms_foto, ms_cpu=None):
        """v41: na noite de 03/12 o minijogo foi ficando lento (de ~12 para ~2,7 olhadas por
        segundo) e das 06:00 às 08:30 os peixes começaram a fugir. Avisa (vai para o Discord)
        quando LENTO_SEGUIDOS minijogos seguidos ficam abaixo de LENTO_OLHADAS."""
        self.lentos = getattr(self, "lentos", 0) + 1 if por_segundo < LENTO_OLHADAS else 0
        agora = time.perf_counter()
        if self.lentos >= LENTO_SEGUIDOS and agora - getattr(self, "avisou_lento", -1e9) > LENTO_AVISO_A_CADA:
            self.avisou_lento = agora
            ms_olhada = 1000 / max(0.1, por_segundo)
            if ms_foto >= 0.5 * ms_olhada:
                onde = "tirar a foto da tela está demorando: o Roblox ou o PC ficou pesado"
            elif ms_cpu is not None and ms_cpu < 0.4 * ms_olhada:
                onde = (f"o macro quase não está recebendo CPU ({ms_cpu:.0f} ms de conta em "
                        f"{ms_olhada:.0f} ms por olhada): outro programa (Roblox?) está tomando o PC")
            elif getattr(self, "mem", None) and self.mem[0] >= 90:
                onde = (f"a memória do PC está quase cheia ({self.mem[0]}%): o Roblox vai enchendo a "
                        "memória com as horas")
            else:
                onde = "a análise das fotos está demorando"
            ctx.registrar(f"ALERTA: o macro ficou lento ({por_segundo:.1f} olhadas/s, o normal é "
                          f"mais de 8; foto {ms_foto:.0f} ms). {onde[0].upper() + onde[1:]}. "
                          "Os peixes vão escapar mais: feche e abra o Roblox de novo.")

    def centro_tecla(self, lado, achado):
        """Centro do quadradinho claro da tecla, olhando só perto do bloco mais cheio. O centro
        de TODOS os pixels claros puxava para o personagem quando ele ficava ao lado da tecla A
        (janela reduzida, 03/12) e as bolinhas eram lidas no lugar errado. Guarda em achado."""
        bx, by = achado.get("bx"), achado.get("by")
        centro = (achado["x"], achado["y"])
        if bx is not None:
            m = 30 * self.esc
            perto = self._recorte_tela(lado, bx - m, by - m, bx + m, by + m)
            r = visao.procurar(perto, *TECLA) if perto is not None else None
            if r and r["x"] is not None:
                centro = (r["x"], r["y"])
        achado["centro"] = centro
        return centro

    @staticmethod
    def anel_em_volta(lado, kx, ky):
        """Em quantos dos 12 setores de 30° em volta do centro da tecla (kx, ky) há amarelo do
        anel/bolinhas (contando só o que está longe do centro, não brilhos em cima da tecla)."""
        if kx is None:
            return 0
        pts = PescarProjectSlayers._pontos(lado, ANEL_TECLA[0], ANEL_TECLA[1])
        if not pts:
            return 0
        dist = [math.hypot(x - kx, y - ky) for x, y in pts]
        meio = sorted(dist)[len(dist) // 2] * 0.5
        return len({int(math.degrees(math.atan2(y - ky, x - kx)) // 30)
                    for (x, y), d in zip(pts, dist) if d > meio})

    def bolinhas_faltando(self, foto, bx, by):
        """Quantas bolinhas amarelas (etapas que faltam) há embaixo da tecla, com (bx, by) = centro
        dos pixels claros da tecla (o centro do "bloco" fica preso numa grade e erra até 40 px).
        None se não der para ler (fora da foto). Fotos de 02/12: 3 → 2 → 1 bem separados."""
        if bx is None:
            return None
        e = self.esc
        caixa = self._recorte_tela(foto, bx - BOLINHA_DX * e, by + BOLINHA_DY[0] * e,
                                   bx + BOLINHA_DX * e, by + BOLINHA_DY[1] * e)
        if caixa is None:
            return None
        n = round(visao.procurar(caixa, *ANEL_TECLA)["n"] / (BOLINHA_PIXELS * e * e))
        # v42: mais de 3 não existe (brilho do personagem na faixa, janela reduzida): não sei
        return n if n <= 3 else None

    def peixe_dourado(self, foto, centro):
        """O peixe do meio está dourado? Conta os pixels dourados num quadrado em volta do
        centro do anel (as bolinhas amarelas do anel ficam de fora: estão a ~90 px)."""
        if not centro:
            return False
        e = self.esc
        m = OURO_MEIO * e
        caixa = self._recorte_tela(foto, centro[0] - m, centro[1] - m, centro[0] + m, centro[1] + m)
        return caixa is not None and visao.procurar(caixa, *AMARELO_AVISO)["n"] >= OURO_MINIMO * e * e

    def zona_verde(self, foto, centro):
        """Ângulos (início, fim) da zona verde do anel, ou None. Ela muda de tamanho a cada
        peixe; à esquerda dela fica a zona AZUL (linha frouxa) e à direita a VERMELHA."""
        e = self.esc
        r = RAIO_ANEL * e
        cx, cy = centro
        caixa = foto.recorte(int(cx - 1.2 * r - 2 - foto.x), int(cy - 1.2 * r - 2 - foto.y),
                             int(cx + 1.2 * r + 2 - foto.x), int(cy + 1.2 * r + 2 - foto.y))
        angulos = sorted(math.degrees(math.atan2(x - cx, cy - y))
                         for x, y in self._pontos(caixa, *VERDE) + self._pontos(caixa, *VERDE_ESCURO)
                         if (0.85 * r) ** 2 < (x - cx) ** 2 + (y - cy) ** 2 < (1.2 * r) ** 2)
        if len(angulos) < 200 * e * e:
            return None
        corte = len(angulos) // 50              # ignora 2% de cada ponta (pontinhos soltos)
        return angulos[corte], angulos[-1 - corte]

    def foto_da_tela(self, ctx, nome):
        """Peixes pararam de morder: salva a tela inteira (pela metade, ~1 MB) em diagnostico/
        para ver o que houve (jogo caiu? personagem morreu?). Fica só com as últimas FOTOS_TELA."""
        try:
            PASTA_DIAGNOSTICO.mkdir(exist_ok=True)
            x0, y0, w, h = self.tela_jogo(ctx)
            arquivo = PASTA_DIAGNOSTICO / datetime.now().strftime(f"tela_%Y%m%d_%H%M%S_{nome}.png")
            salvar_png(arquivo, ctx.foto_area(x0, y0, x0 + w, y0 + h), passo=2)
            ctx.registrar(f"Foto da tela salva: diagnostico\\{arquivo.name}")
            fotos = sorted(PASTA_DIAGNOSTICO.glob("tela_*.png"))
            for velha in fotos[:-FOTOS_TELA]:
                velha.unlink(missing_ok=True)
        except Exception as erro:          # a foto nunca pode parar a pesca
            ctx.registrar(f"Não consegui salvar a foto da tela: {erro}")

    def guardar_caixa_preta(self, ctx):
        """Peixe escapou: grava o que o programa viu e fez (CSV + fotos do medidor) numa
        pasta diagnostico/. Fica só com as últimas FUGAS_GUARDADAS fugas (não enche o disco)."""
        try:
            PASTA_DIAGNOSTICO.mkdir(exist_ok=True)
            pasta = PASTA_DIAGNOSTICO / datetime.now().strftime("fuga_%Y%m%d_%H%M%S")
            pasta.mkdir(exist_ok=True)
            linhas = ["segundos;verde;vermelho;verde_escuro;ponteiro_graus;segurando;tecla;dourado;"
                      "icone;certo;jeito"]
            linhas += [";".join(str(v) for v in c) for c in self.caixa]
            (pasta / "minijogo.csv").write_text("\n".join(linhas), encoding="utf-8")
            fotos = self.fotos_caixa
            if len(fotos) > FOTOS_POR_FUGA:
                # espalhadas pelo minijogo e SEMPRE com a última (a hora da fuga). Antes ficava só
                # com as 12 primeiras e a fuga de minijogos de mais de ~6 s nunca saía na foto.
                ultima = len(fotos) - 1
                fotos = [fotos[round(i * ultima / (FOTOS_POR_FUGA - 1))] for i in range(FOTOS_POR_FUGA)]
            for t, foto in fotos:
                salvar_png(pasta / f"{t:05.1f}s.png", foto)
            if getattr(self, "fotos_teclas", None):
                (pasta / "teclas").mkdir(exist_ok=True)
                for nome, foto in self.fotos_teclas:
                    salvar_png(pasta / "teclas" / f"{nome}.png", foto)
            antigas = sorted(p for p in PASTA_DIAGNOSTICO.iterdir() if p.name.startswith("fuga_"))
            for velha in antigas[:-FUGAS_GUARDADAS]:
                shutil.rmtree(velha, ignore_errors=True)
        except Exception as erro:          # diagnóstico nunca pode parar a pesca
            ctx.registrar(f"Não consegui salvar o diagnóstico da fuga: {erro}")

    # ------------------------------------------------------------ aprendizado
    NOMES_JEITO = {"astro": "jeito Astro (meio do verde)", "antigo": "jeito antigo (setas e zonas)",
                   "cliques": "clicar rápido"}

    def jeito_de_puxar(self, ctx):
        """Escolhe como puxar neste peixe. Com "Clicar rápido" nos ajustes, é sempre clicar.
        No automático testa os dois jeitos (jeito Astro, v44, e o jeito antigo),
        guarda quantos peixes cada um pegou e usa o que pega mais, testando o outro de vez
        em quando. Se FUGAS_PARA_TROCAR peixes escapam seguidos, troca na hora; se os dois
        jeitos de segurar falharem, clica rápido por CLIQUES_POR_PEIXES peixes."""
        if ctx.ajustes.get("puxar", "segurar") == "cliques":
            return "cliques"
        if not hasattr(self, "aprendido"):
            self.aprendido = self._ler_aprendizado()
            self.peixes_aprendendo = 0
            self.fugas_seguidas = 0
            self.jeito_atual = "astro"
        r = self.aprendido
        outro = {"astro": "antigo", "antigo": "astro"}
        if self.fugas_seguidas >= FUGAS_PARA_TROCAR:
            falharam = getattr(self, "jeitos_que_falharam", set())
            if self.jeito_atual == "cliques":
                novo = "astro"                      # nem clicando deu: volta a escolher
            elif "astro" not in falharam:
                novo = "astro"
            elif "antigo" not in falharam:
                novo = "antigo"
            else:
                novo = "cliques"                    # os dois jeitos de segurar falharam
            ctx.registrar(f"ALERTA: {self.fugas_seguidas} peixes seguidos escaparam. Trocando o jeito "
                          f"de puxar: {self.NOMES_JEITO[novo]}.")
            self.fugas_seguidas = 0
            self.jeito_atual = novo
            if novo == "cliques":
                self.vezes_cliques = getattr(self, "vezes_cliques", 0) + 1
                self.cliques_restantes = min(240, CLIQUES_POR_PEIXES * 2 ** (self.vezes_cliques - 1))
            else:
                self.cliques_restantes = 0
            return novo
        if self.jeito_atual == "cliques" and getattr(self, "cliques_restantes", 0) > 0:
            self.cliques_restantes -= 1
            return "cliques"
        self.peixes_aprendendo += 1
        poucos = [j for j in ("astro", "antigo") if len(r[j]) < APRENDER_MINIMO]
        if poucos:
            # começo: alterna, começando pelo que tem menos resultados
            jeito = min(poucos, key=lambda j: (len(r[j]), j != "astro"))
        else:
            taxa = {j: (sum(r[j]) + 1) / (len(r[j]) + 2) for j in r}
            melhor = max(taxa, key=lambda j: (taxa[j], j == "astro"))
            jeito = outro[melhor] if self.peixes_aprendendo % APRENDER_EXPLORAR == 0 else melhor
        self.jeito_atual = jeito
        return jeito

    def resultado_do_peixe(self, pegou, jeito=None, ctx=None):
        if pegou:
            self.fugas_seguidas, self.jeitos_que_falharam = 0, set()
            if jeito in ("astro", "antigo"):
                self.vezes_cliques = 0          # segurar voltou a funcionar
        else:
            self.fugas_seguidas = getattr(self, "fugas_seguidas", 0) + 1
            self.jeitos_que_falharam = getattr(self, "jeitos_que_falharam", set()) | {jeito}
        r = getattr(self, "aprendido", None)
        if r is None or jeito not in ("astro", "antigo"):
            return
        r[jeito] = (r[jeito] + [1 if pegou else 0])[-APRENDER_JANELA:]
        self._salvar_aprendizado()
        if ctx is not None and self.peixes_aprendendo % 20 == 0:
            partes = [f"{self.NOMES_JEITO[j]} {round(100 * sum(r[j]) / len(r[j]))}% "
                      f"(últimos {len(r[j])})" for j in ("astro", "antigo") if r[j]]
            ctx.registrar("Aprendizado: " + ", ".join(partes) + ".")

    @staticmethod
    def _arquivo_aprendizado():
        return PASTA_DIAGNOSTICO / ARQUIVO_APRENDIZADO

    def _ler_aprendizado(self):
        """Resultados guardados das outras vezes (assim não começa do zero a cada Iniciar)."""
        try:
            dados = json.loads(self._arquivo_aprendizado().read_text(encoding="utf-8"))
            return {j: [1 if v else 0 for v in dados.get(j, [])][-APRENDER_JANELA:]
                    for j in ("astro", "antigo")}
        except Exception:
            return {"astro": [], "antigo": []}

    def _salvar_aprendizado(self):
        try:
            PASTA_DIAGNOSTICO.mkdir(exist_ok=True)
            self._arquivo_aprendizado().write_text(json.dumps(self.aprendido), encoding="utf-8")
        except Exception:
            pass                            # sem arquivo, só não lembra na próxima vez

    def minijogo(self, ctx, centro, cliques=False, jeito="antigo"):
        """Segura ou solta o botão conforme o jeito escolhido e aperta A/D quando o jogo pede.
        jeito "astro" (v44): como o Astro Macro no vídeo de 03/12: solta quando o ponteiro passa um
        pouco da direita do topo e volta a segurar quando cai um pouco à esquerda; no meio fica como
        estava (e segura direto no puxão do peixe). Sem ponteiro lido, faz o jeito antigo.
        jeito "antigo": solta com as setas vermelhas / zona vermelha, segura no resto.
        Devolve True quando o peixe foi pego."""
        e, e2 = self.esc, self.esc * self.esc
        meia_l, meia_a = 220 * e, 170 * e          # caixa em volta do medidor
        lado_l, baixo = 350 * e, (140 + ICONE_DY + 45) * e   # foto maior: teclas A/D e o ícone do mouse
        bloco = max(6, round(24 * e / 2) * 2)
        proxima_tecla = 0.0
        tecla_presa, soltar_tecla_em = None, 0.0
        ultima_acesa, ultima_vez_acesa = None, -10.0
        # um aperto por tecla acesa (v27): apertar de novo enquanto a tela ainda mostrava a
        # tecla velha "furava a ordem" quando o jogo já tinha passado para a próxima
        apertada, apertada_em, apagou_depois, vista_antes = None, -10.0, True, None
        ponteiro_antes, t_antes = None, -10.0
        # v29: cada A/D apertado sem desafio na tela ANDA com o boneco. Na rodada de 01/12 17:20
        # sobraram ~90 apertos sem ✓ (tecla "acesa" por engano, 3 apertos) e o boneco acabou na água.
        sem_certo, repetiu, avisou_trava = 0, 0, False
        anel_antes = None                  # (tecla, anel) da última olhada com tecla acesa
        bolinhas_ref = None                # (tecla, bolinhas amarelas) no começo da etapa de agora
        bolinhas_menos = 0                 # olhadas seguidas com menos bolinhas que a referência
        etapa_desde = 0.0                  # quando a etapa do A/D de agora começou
        apertos = {"a": 0, "d": 0}
        primeiros, primeiros_valeu, esperando_primeiro = 0, 0, None   # v43: 1º aperto de cada etapa
        icone_estado, icone_desde = None, 0.0
        astro_segura = True                # v44: estado do jeito Astro (começa segurando, como ele)
        olhadas = olhadas_icone = discordou = 0
        tempo_foto, volta_antes, dt_volta = 0.0, None, 0.0   # v41: quanto tempo cada olhada leva
        # v43: onde vai o tempo de cada olhada (a rodada de 03/12 19h-22h caiu de 14 para 5 olhadas/s
        # com a foto sempre em 6 ms: a demora é em outra parte)
        tempos = {"teclas": 0.0, "medidor": 0.0, "barra": 0.0, "espera": 0.0}
        cpu_inicio = _cpu_tempo()    # v45: CPU de verdade gasta pela pesca (sem a espera do Windows)
        certos, certo_visto_em = 0, -10.0
        vezes_vermelho, estava_vermelho = 0, False
        verde_max = 0
        cx, cy = centro
        inicio = time.perf_counter()
        ultimo_vermelho = -10.0
        ultimo_forte = ultimo_medidor = time.perf_counter()
        sumiu_desde = parado_desde = x_anterior = None
        proximo_clique = 0.0
        dourado_seguido = 0
        proxima_barra, barra_max, barra_volta = 0.0, 0.0, 0
        self.viu_dourado = False
        # caixa-preta deste peixe: uma linha por olhada + algumas fotos do medidor
        self.caixa, self.fotos_caixa, proxima_foto = [], [], 0.0
        self.fotos_teclas, ultima_foto_tecla = [], -10.0
        centro_anel = None
        apertou_agora = ""
        try:
            while time.perf_counter() - inicio < TEMPO_MAX_MINIJOGO:
                agora = time.perf_counter()
                ctx.aguardar_jogo()
                if volta_antes is not None:
                    dt_volta = agora - volta_antes
                volta_antes = agora
                foto = ctx.foto_area(cx - lado_l, cy - meia_a, cx + lado_l, cy + baixo)
                tempo_foto += time.perf_counter() - agora
                ox, oy = foto.x, foto.y               # canto da foto na tela
                img = foto.recorte(int(cx - meia_l - ox), int(cy - meia_a - oy),
                                   int(cx + meia_l - ox), int(cy + meia_a - oy))

                # teclas A/D: quadradinho claro à esquerda (A) ou à direita (D), abaixo do centro.
                # A tecla fica apertada TEMPO_TECLA (um toque de 0 ms o Roblox pode não ver)
                # e o botão do mouse continua como está (segurando na fase azul/verde).
                if tecla_presa and agora >= soltar_tecla_em:
                    ctx.soltar_tecla(tecla_presa)
                    tecla_presa = None
                t_parte = time.perf_counter()
                if agora >= proxima_tecla and not tecla_presa and not self.viu_dourado:
                    # (peixe dourado = pegou: o minijogo acabou e A/D agora ANDA com o boneco)
                    y1, y2 = int(cy + 60 * e - oy), int(cy + 220 * e - oy)
                    acesa, anel_max = None, 0
                    medidas, achados = {}, {}
                    for tecla, x1, x2 in (("a", cx - lado_l, cx - 200 * e),
                                          ("d", cx + 200 * e, cx + lado_l)):
                        lado = foto.recorte(int(x1 - ox), y1, int(x2 - ox), y2)
                        # tecla acesa = quadradinho claro + anel amarelo em volta (neve não tem anel).
                        # Se as duas parecerem acesas, vale a que tem mais anel.
                        achados[tecla] = ctx.procurar(lado, *TECLA, passo=2, bloco=bloco)
                        dens = achados[tecla]["dens"]
                        anel = ctx.procurar(lado, *ANEL_TECLA, passo=2)["n"] if dens >= DENSIDADE_TECLA else 0
                        medidas[tecla] = (dens, anel)
                        if dens >= DENSIDADE_TECLA:
                            if (anel >= 60 * e2 and anel > anel_max
                                    and self.anel_em_volta(lado, *self.centro_tecla(lado, achados[tecla]))
                                    >= ANEL_SETORES_MIN):
                                acesa, anel_max = tecla, anel
                    # v36: foto larga enquanto alguma tecla parece acesa (ou logo depois de apertar)
                    if ((acesa or agora - apertada_em < 1.5 or any(d >= DENSIDADE_TECLA for d, _ in medidas.values()))
                            and agora - ultima_foto_tecla >= FOTO_TECLA_INTERVALO):
                        ultima_foto_tecla = agora
                        nome = (f"{agora - inicio:06.2f}s_viu-{acesa or 'nada'}"
                                f"_A{medidas['a'][0]:.2f}-{medidas['a'][1]}"
                                f"_D{medidas['d'][0]:.2f}-{medidas['d'][1]}")
                        self.fotos_teclas.append((nome, metade(foto)))
                        del self.fotos_teclas[:-FOTOS_TECLAS_MAX]
                    apertar = None
                    if acesa != apertada:
                        apagou_depois = True      # ✓, tecla apagada ou a outra tecla: pode a próxima
                    # v40: bolinhas amarelas que faltam embaixo da tecla acesa
                    faltam = (self.bolinhas_faltando(foto, achados[acesa]["x"], achados[acesa]["y"])
                              if acesa else None)
                    if faltam is None or not bolinhas_ref or bolinhas_ref[0] != acesa:
                        bolinhas_ref = (acesa, faltam) if faltam is not None else None
                        bolinhas_menos = 0
                    elif faltam < bolinhas_ref[1]:
                        bolinhas_menos += 1           # 2 olhadas seguidas: não é foto tremida
                    else:
                        bolinhas_menos = 0
                        if faltam > bolinhas_ref[1]:
                            bolinhas_ref = (acesa, faltam)   # desafio novo (bolinhas cheias de novo)
                    bolinha_foi = bolinhas_menos >= 2
                    if bolinha_foi:
                        bolinhas_ref, bolinhas_menos = (acesa, faltam), 0
                    # v38: mesma tecla, anel cheio de novo = etapa nova (o aperto anterior valeu)
                    if acesa and (bolinha_foi or (anel_antes and anel_antes[0] == acesa and anel_max
                                                  >= anel_antes[1] + max(ANEL_PULO * e2, 0.15 * anel_antes[1]))):
                        if acesa == apertada and not apagou_depois:
                            motivo = "bolinha" if bolinha_foi else "anel cheio"
                            ctx.registrar(f"Minijogo: {acesa.upper()} de novo (etapa nova, {motivo})")
                        apagou_depois = True
                        sem_certo = 0
                        etapa_desde = agora
                        if esperando_primeiro is not None:
                            primeiros_valeu += 1
                            esperando_primeiro = None
                    elif acesa and not (ultima_acesa == acesa and agora - ultima_vez_acesa < 0.3):
                        etapa_desde = agora           # acendeu agora (ou trocou de tecla)
                    anel_antes = (acesa, anel_max) if acesa else None
                    # v41: com o PC lento (0,35 s por olhada, noite de 03/12) "medidor visto há
                    # menos de 0,4 s" nunca era verdade e a tecla acesa NUNCA era apertada
                    if acesa and agora - ultimo_medidor < max(0.4, 2.5 * dt_volta):
                        if acesa != ultima_acesa or agora - ultima_vez_acesa > 0.6:
                            ctx.registrar(f"Minijogo: {acesa.upper()} acesa")
                        ultima_acesa, ultima_vez_acesa = acesa, agora
                        # só aperta se a tecla apareceu em duas olhadas seguidas (tela já trocou)
                        # e se ainda não apertou ESTA vez que ela acendeu
                        nova = acesa != apertada or apagou_depois
                        # sem bolinha lida: só 1 repetição (como na v39). Com bolinha: a etapa
                        # continua igual = o jogo não viu o aperto, então pode repetir mais uma vez
                        max_repetir = 2 if faltam else 1
                        espera_repetir = REPETIR_RAPIDO if repetiu == 0 else REPETIR_TECLA
                        # v44: com o PC lento (olhada de 0,1 s ou mais) não espera a 2ª olhada:
                        # a tecla já passou pelo filtro do amarelo em volta (v42)
                        if ((vista_antes == acesa or dt_volta >= 0.1) and agora - etapa_desde >= ESPERA_TECLA
                                and (nova or (
                                repetiu < max_repetir and agora - apertada_em > espera_repetir))):
                            apertar = acesa
                            repetiu = 0 if nova else repetiu + 1
                        if apertar and sem_certo >= MAX_SEM_CERTO:
                            apertar = None            # 3 apertos sem ✓: para de andar com o boneco
                            if not avisou_trava:
                                avisou_trava = True
                                ctx.registrar("Minijogo: A/D sem ✓ 3 vezes, parei de apertar "
                                              "(para o boneco não andar).")
                    vista_antes = acesa
                    if apertar:
                        if repetiu == 0:
                            primeiros += 1
                            esperando_primeiro = apertar
                        else:
                            esperando_primeiro = None     # precisou repetir: o 1º não valeu
                        apertou_agora = apertar
                        ctx.apertar_tecla(apertar)
                        tecla_presa, soltar_tecla_em = apertar, agora + TEMPO_TECLA
                        apertos[apertar] += 1
                        apertada, apertada_em, apagou_depois = apertar, agora, False
                        sem_certo += 1
                        proxima_tecla = agora + INTERVALO_TECLA
                tempos["teclas"] += time.perf_counter() - t_parte
                t_parte = time.perf_counter()
                verm = ctx.procurar(img, *VERMELHO_VIVO, passo=2)
                verde = ctx.procurar(img, *VERDE, passo=2)
                escuro = ctx.procurar(img, *VERDE_ESCURO, passo=2)
                azul = False
                zona = None
                centro_anel, ponteiro, setas = self.ler_ponteiro(foto, centro_anel or (cx, cy + 140 * e),
                                                                  centro_anel)
                if setas is None:
                    # não achei o centro do medidor: fica com o jeito antigo (qualquer vermelho vivo)
                    vermelho = verm["n"] >= 60 * e2
                else:
                    # só as SETAS vermelhas (fora do anel) mandam soltar; os tracinhos acesos
                    # da zona vermelha ficam dentro do anel e não contam mais
                    vermelho = setas >= 25 * e2
                    zona = self.zona_verde(foto, centro_anel) if ponteiro is not None else None
                    if zona:
                        if ponteiro > zona[1] + FOLGA_ZONA:
                            # ponteiro passou da zona verde para a VERMELHA: soltar
                            vermelho = True
                        elif ponteiro < zona[0] - FOLGA_ZONA:
                            # ponteiro na zona AZUL (linha frouxa): segurar, mesmo com setas
                            azul = True
                            vermelho = False
                # o ícone do mouse (instrução do jogo) e o ✓ verde do A/D
                icone = self.ler_icone(foto, centro_anel) if centro_anel else None
                if icone != icone_estado:
                    icone_estado, icone_desde = icone, agora
                # mesma ordem por tempo demais = leitura errada (ex.: folha verde atrás do ícone)
                icone_ok = icone is not None and agora - icone_desde < ICONE_PRESO_MAX
                olhadas += 1
                olhadas_icone += icone_ok
                certo = self.viu_certo(foto, centro_anel) if centro_anel else None
                if certo and agora - certo_visto_em > 0.4:
                    certos += 1
                if certo:
                    certo_visto_em = agora
                    sem_certo = 0
                    if esperando_primeiro == certo:   # ✓ no lugar da tecla apertada
                        primeiros_valeu += 1
                        esperando_primeiro = None
                # vermelho só conta com algum sinal do medidor junto: um tapete/telhado vermelho
                # atrás do medidor deixava o minijogo "vivo" até 45 s depois da fuga (01/12)
                tem_medidor = (ponteiro is not None or verde["n"] >= 100 * e2
                               or escuro["n"] >= 150 * e2)
                forte = (vermelho and tem_medidor) or verde["n"] >= 400 * e2
                if forte:
                    ultimo_forte = agora
                # o verde-escuro sozinho só vale por pouco tempo: vitórias-régias e grama têm
                # essa cor e, sem isso, o minijogo "continuava" sem medidor nenhum (30/11)
                na_tela = forte or (escuro["n"] >= 150 * e2 and agora - ultimo_forte < TEMPO_SO_ESCURO)
                if vermelho:
                    ultimo_vermelho = agora
                if forte or ponteiro is not None or escuro["n"] >= 150 * e2 or verde["n"] >= 100 * e2:
                    ultimo_medidor = agora

                # segue o medidor (a câmera balança). Só confia no centro quando o arco verde
                # está quase inteiro: com parte dele escura/azul o centro ficaria torto.
                verde_max = max(verde_max, verde["n"])
                if verde["x"] is not None and verde["n"] >= 0.7 * verde_max and verde["n"] >= 400 * e2:
                    cx, cy = verde["x"], verde["y"]

                # a barra de itens some no minijogo e volta quando ele acaba. Se o slot da vara
                # voltou a ficar igual ao "vara na mão", acabou (nenhuma cor da água engana isso)
                tempos["medidor"] += time.perf_counter() - t_parte
                t_parte = time.perf_counter()
                if self.ref_vara and agora - inicio > 1.0 and agora >= proxima_barra:
                    proxima_barra = agora + 0.3
                    com, _ = self.distancias_vara(ctx)
                    if com is not None:
                        barra_max = max(barra_max, com)
                        voltou = barra_max >= 40 and com < 0.35 * barra_max
                        barra_volta = barra_volta + 1 if voltou else 0
                        if barra_volta >= 3:
                            ctx.registrar("Minijogo: a barra de itens voltou, acabou.")
                            return self.viu_dourado

                tempos["barra"] += time.perf_counter() - t_parte
                # fim: medidor sumiu, ou ponteiro parado (peixe dourado)
                if not na_tela:
                    sumiu_desde = sumiu_desde or agora
                    if agora - sumiu_desde > TEMPO_SUMIDO_FIM:
                        # pegou só se o peixe ainda estava dourado logo antes de o medidor sumir
                        return self.viu_dourado
                else:
                    sumiu_desde = None
                # peixe dourado = pegou. Só vale o peixe do MEIO do medidor (abaixo do arco),
                # bem cheio de amarelo, em 3 olhadas seguidas, e ainda dourado no fim.
                ouro = ctx.procurar(img, *AMARELO_AVISO, passo=2, bloco=bloco)
                dourado_agora = ((ouro["dens"] >= DENSIDADE_DOURADO
                                  and abs(ouro["bx"] - cx) <= 80 * e
                                  and 95 * e <= ouro["by"] - cy <= 200 * e)
                                 or self.peixe_dourado(foto, centro_anel or (cx, cy + 140 * e)))
                dourado_seguido = dourado_seguido + 1 if dourado_agora else 0
                if dourado_seguido >= 3 and not self.viu_dourado:
                    ctx.registrar("Peixe ficou dourado (pegou).")
                    self.viu_dourado = True
                x = ctx.procurar(img, *BRANCO, passo=2)["x"]
                if ponteiro is not None and ponteiro < LIMITE_ESQUERDA:
                    azul = True                     # lado esquerdo: segura, diga o ícone o que disser
                    vermelho = False
                # v28: no lado direito, solta ANTES do vermelho. Nas fugas de 01/12 17h o jeito antigo
                # segurava com o ponteiro subindo rápido (+22 → +60 em 0,3 s, ícone mandando soltar),
                # ele passava longe no vermelho e a linha arrebentava.
                vel = 0.0
                if ponteiro is not None and ponteiro_antes is not None and 0.04 <= agora - t_antes < 0.3:
                    vel = (ponteiro - ponteiro_antes) / max(agora - t_antes, 0.01)
                if ponteiro is not None and ponteiro >= 0:
                    fim_verde = zona[1] if zona else 20
                    if (ponteiro + vel * ANTECIPA > fim_verde
                            or (icone_ok and icone == "soltar")):
                        ultimo_vermelho = agora
                if ponteiro is None or agora - t_antes >= 0.04:
                    ponteiro_antes, t_antes = ponteiro, agora
                segurando_antigo = azul or (not cliques and agora - ultimo_vermelho >= SEGURANCA_VERMELHO)
                pelo_icone = False                 # v44: o ícone mostra o próprio botão; não manda nada
                pelo_astro = jeito == "astro" and ponteiro is not None and not cliques
                if pelo_astro:
                    # onde o ponteiro estará na próxima olhada (com o PC lento a olhada demora)
                    previsto = ponteiro + vel * 0.5 * min(dt_volta, 0.15)
                    solta_em, segura_em = ASTRO_SOLTA, ASTRO_SEGURA
                    if zona:
                        solta_em = min(solta_em, zona[1] - ASTRO_MARGEM)
                        segura_em = max(segura_em, zona[0] + ASTRO_MARGEM)
                        if segura_em > solta_em - 8:          # zona muito estreita: meio dela
                            meio = (zona[0] + zona[1]) / 2
                            solta_em, segura_em = meio + 4, meio - 4
                    if previsto >= solta_em:
                        astro_segura = False
                    elif previsto <= segura_em:
                        astro_segura = True
                    segurando = astro_segura
                else:
                    segurando = segurando_antigo
                if icone_ok and (icone == "segurar") != segurando_antigo:
                    discordou += 1
                self.caixa.append((round(agora - inicio, 2), verde["n"], verm["n"], escuro["n"],
                                   "" if ponteiro is None else round(ponteiro), int(segurando),
                                   apertou_agora, int(dourado_agora),
                                   {"segurar": "S", "soltar": "L"}.get(icone, "-"), certo or "",
                                   jeito))
                apertou_agora = ""
                if agora >= proxima_foto:
                    proxima_foto = agora + 0.5
                    self.fotos_caixa.append((round(agora - inicio, 1), metade(img)))
                    del self.fotos_caixa[:-30]       # só os últimos ~15 s (pouca memória)
                if x is not None and x_anterior is not None and abs(x - x_anterior) < 1.5:
                    parado_desde = parado_desde or agora
                    if agora - parado_desde > 0.7 and agora - inicio > 2 and self.viu_dourado:
                        ctx.soltar()
                        ctx.status("Peixe dourado! Esperando o medidor sumir…")
                        ctx.esperar_ate(lambda: not self.olhar(ctx)["medidor"], 5,
                                        intervalo=0.1)
                        return True
                else:
                    parado_desde = None
                x_anterior = x

                if vermelho and not estava_vermelho:
                    vezes_vermelho += 1
                estava_vermelho = vermelho
                if pelo_astro:
                    if segurando:
                        ctx.apertar()
                        ctx.status("Minijogo: jeito Astro, segurando…", diario=False)
                    else:
                        ctx.soltar()
                        ctx.status("Minijogo: jeito Astro, soltando…", diario=False)
                elif azul:
                    # fase AZUL: a linha está frouxa e o peixe foge se o ponteiro cair até o fim
                    # da esquerda (vídeo de 01/12). Segura sempre, até no modo de cliques.
                    ctx.apertar()
                    ctx.status("Minijogo: azul, segurando…", diario=False)
                elif agora - ultimo_vermelho < SEGURANCA_VERMELHO:
                    ctx.soltar()
                    ctx.status("Minijogo: vermelho, soltando…", diario=False)
                elif cliques:
                    ctx.soltar()
                    if agora >= proximo_clique:
                        ctx.clicar()
                        proximo_clique = agora + 1 / CLIQUES_POR_SEGUNDO
                    ctx.status("Minijogo: verde, clicando…", diario=False)
                else:
                    ctx.apertar()
                    ctx.status("Minijogo: verde, segurando…", diario=False)
                t_parte = time.perf_counter()
                ctx.esperar(0.02)
                tempos["espera"] += time.perf_counter() - t_parte
            return False
        finally:
            if tecla_presa:
                ctx.soltar_tecla(tecla_presa)
            ctx.soltar()
            ctx.registrar(f"Minijogo: {time.perf_counter() - inicio:.0f} s, vermelho {vezes_vermelho}x, "
                          f"apertos A={apertos['a']} D={apertos['d']}, "
                          f"{'dourado' if self.viu_dourado else 'sem dourado'}, "
                          f"jeito {jeito}, A/D certos {certos}, "
                          f"ícone lido {round(100 * olhadas_icone / max(1, olhadas))}%, "
                          f"discordou {round(100 * discordou / max(1, olhadas_icone))}%, "
                          f"{olhadas / max(0.1, time.perf_counter() - inicio):.1f} olhadas/s "
                          f"(foto {1000 * tempo_foto / max(1, olhadas):.0f} ms), "
                          f"1º aperto valeu {primeiros_valeu}/{primeiros}, ms por olhada: "
                          + " ".join(f"{k} {1000 * v / max(1, olhadas):.0f}" for k, v in tempos.items())
                          + f" resto {1000 * (time.perf_counter() - inicio - tempo_foto - sum(tempos.values())) / max(1, olhadas):.0f}"
                          + f", CPU {1000 * (_cpu_tempo() - cpu_inicio) / max(1, olhadas):.0f} ms por olhada"
                          + self.texto_memoria())
            self.conferir_lentidao(ctx, olhadas / max(0.1, time.perf_counter() - inicio),
                                   1000 * tempo_foto / max(1, olhadas),
                                   1000 * (_cpu_tempo() - cpu_inicio) / max(1, olhadas))
            if not self.viu_dourado:
                self.guardar_caixa_preta(ctx)
            self.caixa, self.fotos_caixa, self.fotos_teclas = [], [], []
