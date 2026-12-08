# -*- coding: utf-8 -*-
"""
Missão "The Deep Catch" do Shrine Messenger Akio (Project Slayers 2), repetida sem parar.

Feito com o vídeo de 03/12/2026:
    1. Com a missão ativa, anda ~5 s do Akio até a carroça "Gate Stores".
    2. Segura T na carroça para guardar os peixes (5 Crustadon, 5 Krathulon, 12 Clown Fish).
    3. Volta até o Akio, segura T, escolhe a 1ª opção, passa as falas e clica no ✓ verde
       do "Take 'The Deep Catch' again?". Cada volta: +6.150 Wen (2x) e +2.150 de Mastery.

O caminho é GRAVADO uma vez por você: na primeira vez a tarefa pede para você andar do Akio
até a carroça só com W A S D (sem mexer a câmera) e apertar T ao chegar. Ela guarda as teclas
com o tempo de cada uma. Para ir, repete as teclas; para voltar, faz o mesmo caminho AO
CONTRÁRIO (W vira S, A vira D, de trás para frente). Como o movimento é relativo à câmera,
o caminho de volta termina onde o de ida começou.
"""

import json
import time

from tarefas import PASTA_DADOS
from tarefas.missao_runo_ps2 import MissaoDeEntrega

TECLAS_CAMINHO = ("w", "a", "s", "d", "shift", "left", "right")
CONTRARIO = {"w": "s", "s": "w", "a": "d", "d": "a", "shift": "shift",
             "left": "right", "right": "left"}


def arquivo_caminho(tarefa_id):
    return PASTA_DADOS / f"{tarefa_id}_caminho.json"


def ler_caminho(tarefa_id):
    try:
        dados = json.loads(arquivo_caminho(tarefa_id).read_text(encoding="utf-8"))
        eventos = [(float(t), str(k), bool(d)) for t, k, d in dados["eventos"]]
        return eventos, float(dados["duracao"])
    except (OSError, ValueError, KeyError, TypeError):
        return None, 0.0


def salvar_caminho(tarefa_id, eventos, duracao):
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    arquivo_caminho(tarefa_id).write_text(
        json.dumps({"eventos": eventos, "duracao": duracao}, indent=1), encoding="utf-8")


def caminho_contrario(eventos, duracao):
    """O mesmo caminho de trás para frente: cada tecla vira a oposta e apertar vira soltar."""
    return sorted(((duracao - t, CONTRARIO[k], not d) for t, k, d in eventos),
                  key=lambda e: (e[0], e[2]))   # no mesmo instante, solta antes de apertar


def limpar(eventos, duracao):
    """Garante que toda tecla apertada é solta (e só solta o que foi apertado)."""
    presas, saida = set(), []
    for t, k, d in sorted(eventos, key=lambda e: e[0]):
        if d and k not in presas:
            presas.add(k)
            saida.append((round(t, 3), k, True))
        elif not d and k in presas:
            presas.discard(k)
            saida.append((round(t, 3), k, False))
    for k in sorted(presas):
        saida.append((round(duracao, 3), k, False))
    return saida


def _nome_tecla(tecla):
    from pynput import keyboard
    if tecla in (keyboard.Key.shift, keyboard.Key.shift_l, keyboard.Key.shift_r):
        return "shift"
    ch = getattr(tecla, "char", None)
    if ch:
        return ch.lower()
    vk = getattr(tecla, "vk", None)     # com o jogo na frente às vezes só vem o código
    return {0x57: "w", 0x41: "a", 0x53: "s", 0x44: "d", 0x54: "t"}.get(vk)


class MissaoAkio(MissaoDeEntrega):
    id = "missao_akio_ps2"
    nome = "Missão do Akio (The Deep Catch)"
    jogo = "Project Slayers 2"
    descricao = ("Anda do Shrine Messenger Akio até a carroça Gate Stores, guarda os peixes com T, "
                 "volta, entrega e aceita de novo. Na 1ª vez você grava o caminho andando.")
    sem_alvos = ("Nada para ensinar na tela. Na primeira vez ele pede para você andar do Akio "
                 "até a carroça (só W A S D) e apertar T ao chegar: esse é o caminho gravado.")
    recomendado = {
        "cargas": ("2", "Segura T até guardar tudo; a 2ª vez é só por garantia."),
        "segurar_t": ("8", "O jogo pede para segurar T até a carroça encher."),
        "so_no_jogo": (True, "Não aperta nada se outra janela estiver na frente."),
    }
    dicas = [
        "Comece do lado do Akio, com a missão The Deep Catch já aceita e a carroça vazia.",
        "Tenha no inventário 5 Crustadon, 5 Krathulon e 12 Clown Fish por missão.",
        "Modo 'Sozinho': não precisa gravar nada. Ele gira a câmera com as setas, acha a placa "
        "'The Deep Catch' em cima da carroça e anda até ela; depois volta fazendo o contrário.",
        "Modo 'Pelo caminho gravado': NÃO mexa a câmera nem o mouse depois de gravar.",
        "Ao gravar, ande só com W A S D (Shift pode). Nada de pulo nem dash.",
        "Se o caminho errar a carroça, ligue \"Gravar o caminho de novo\" e grave outra vez.",
        "Chat fechado (as teclas iriam para o chat).",
        "Deixe a lista de missões aberta à esquerda: ele vê os peixes ficarem verdes e solta "
        "o T assim que a carroça enche.",
    ]
    parametros = [
        {"id": "modo", "nome": "Como ir até a carroça", "tipo": "escolha", "padrao": "sozinho",
         "opcoes": [("sozinho", "Sozinho (acha a placa girando a câmera)"),
                    ("caminho", "Pelo caminho gravado")]},
        {"id": "gravar", "nome": "Gravar o caminho de novo", "tipo": "bool", "padrao": False},
        {"id": "cargas", "nome": "Na carroça, segurar T", "tipo": "escolha", "padrao": "2",
         "opcoes": [(str(n), f"{n} vezes") for n in (1, 2, 3, 4)]},
        {"id": "segurar_t", "nome": "Segurar T por até", "tipo": "escolha", "padrao": "8",
         "opcoes": [(v, f"{v} s") for v in ("3", "5", "8", "10", "15")]},
        {"id": "max_t", "nome": "Parar se o Akio não responder em", "tipo": "escolha",
         "padrao": "4", "opcoes": [(str(n), f"{n} apertos de T") for n in (2, 3, 4, 6)]},
        {"id": "so_no_jogo", "nome": "Só agir com o Roblox na frente", "tipo": "bool",
         "padrao": True},
    ]

    # ------------------------------------------------------------------ gravar
    def gravar_caminho(self, ctx):
        """Grava as teclas W A S D (e Shift) até a pessoa apertar T na carroça.

        07/12: no PC do arthur a gravação ficou 27 s sem ver nada (nem o T). O "ouvinte" de
        teclado (pynput) às vezes não recebe a letra quando o Roblox está na frente: chega a
        tecla sem o caractere. Agora, no Windows, ele OLHA o estado de cada tecla direto
        (GetAsyncKeyState, 100 vezes por segundo), que funciona com qualquer jogo."""
        import sys
        if sys.platform != "win32":
            return self._gravar_pynput(ctx)
        import ctypes
        ler = ctypes.windll.user32.GetAsyncKeyState
        vks = {"w": 0x57, "a": 0x41, "s": 0x53, "d": 0x44, "shift": 0x10}
        VK_T = 0x54

        def apertada(vk):
            return bool(ler(vk) & 0x8000)

        ctx.registrar("Gravando o caminho do Akio até a carroça (lendo o teclado direto).")
        # espera soltar tudo (o T de quem acabou de falar com o Akio, por exemplo)
        while apertada(VK_T) or any(apertada(v) for v in vks.values()):
            ctx.esperar(0.02)
        eventos, presas = [], set()
        inicio = None
        fim = None
        aviso = time.perf_counter()
        ler(VK_T)
        ler(0x0D)                                  # zera o "apertou desde a última olhada"
        try:
            while True:
                agora = time.perf_counter()
                for nome, vk in vks.items():
                    em_baixo = apertada(vk)
                    if em_baixo and nome not in presas:
                        if inicio is None:
                            inicio = agora
                            ctx.registrar("Gravação: primeira tecla de andar recebida.")
                        presas.add(nome)
                        eventos.append((agora - inicio, nome, True))
                    elif not em_baixo and nome in presas:
                        presas.discard(nome)
                        eventos.append((agora - inicio, nome, False))
                # T (ou Enter) termina; & 0x8001 pega também um toque rápido entre duas olhadas
                if (ler(VK_T) & 0x8001) or (ler(0x0D) & 0x8001):
                    if inicio is None:
                        ctx.status("Você apertou T antes de andar. Ande com W A S D primeiro.",
                                   diario=False)
                    else:
                        fim = agora
                        ctx.registrar("Gravação: T recebido, fim do caminho.")
                        break
                if agora - aviso > 1:
                    aviso = agora
                    seg = 0 if inicio is None else agora - inicio
                    ctx.status(f"GRAVANDO ({seg:.0f} s, {len(eventos)} teclas): ande do Akio até a "
                               "carroça com W A S D e aperte T (ou Enter) quando chegar.",
                               diario=False)
                ctx.esperar(0.01)
        finally:
            if fim is None and inicio is not None and eventos:
                # parou com Esc/Parar no meio: guarda o que andou até aqui mesmo assim
                ultimo = max(t for t, _, _ in eventos) + 0.05
                try:
                    salvar_caminho(self.id, limpar(eventos, ultimo), ultimo)
                    ctx.registrar(f"Gravação interrompida: guardei o caminho até aqui "
                                  f"({len(eventos)} teclas, {ultimo:.1f} s). Na próxima ele anda "
                                  "por esse caminho.")
                except Exception:
                    pass
        return self._fim_gravacao(ctx, eventos, fim - inicio)

    def _fim_gravacao(self, ctx, eventos, duracao):
        eventos = limpar([e for e in eventos if e[0] <= duracao], duracao)
        salvar_caminho(self.id, eventos, duracao)
        ctx.registrar(f"Caminho gravado: {len(eventos)} teclas em {duracao:.1f} s "
                      f"(salvo em {arquivo_caminho(self.id)}).")
        if ctx.ajustes.get("gravar"):
            ctx.registrar("Dica: desligue \"Gravar o caminho de novo\" para não gravar toda vez.")
        return eventos, duracao

    def _gravar_pynput(self, ctx):
        """Fora do Windows: ouvinte do pynput (lê também o código da tecla, não só a letra)."""
        from pynput import keyboard
        eventos, fim, inicio = [], [], []
        presas = set()

        def ao_apertar(tecla):
            nome = _nome_tecla(tecla)
            if nome == "t":
                if inicio:
                    fim.append(time.perf_counter())
                return
            if nome in TECLAS_CAMINHO and nome not in presas:
                if not inicio:
                    inicio.append(time.perf_counter())
                presas.add(nome)
                eventos.append((time.perf_counter() - inicio[0], nome, True))

        def ao_soltar(tecla):
            nome = _nome_tecla(tecla)
            if nome in presas:
                presas.discard(nome)
                eventos.append((time.perf_counter() - inicio[0], nome, False))

        ctx.registrar("Gravando o caminho do Akio até a carroça.")
        ouvinte = keyboard.Listener(on_press=ao_apertar, on_release=ao_soltar)
        ouvinte.start()
        try:
            while not fim:
                ctx.status("GRAVANDO: ande do Akio até a carroça Gate Stores (W A S D, sem mexer "
                           "a câmera) e aperte T quando chegar.", diario=False)
                ctx.esperar(0.1)
        finally:
            ouvinte.stop()
        return self._fim_gravacao(ctx, eventos, fim[0] - inicio[0])

    # ------------------------------------------------------------------ andar
    def andar(self, ctx, eventos, duracao, texto):
        ctx.aguardar_jogo()
        inicio = time.perf_counter()
        try:
            for t, k, d in eventos:
                falta = t - (time.perf_counter() - inicio)
                if falta > 0:
                    ctx.status(f"{texto} ({max(0.0, duracao - t):.0f} s)", diario=False)
                    ctx.esperar(falta)
                if d:
                    ctx.apertar_tecla(k)
                else:
                    ctx.soltar_tecla(k)
            falta = duracao - (time.perf_counter() - inicio)
            if falta > 0:
                ctx.esperar(falta)
        finally:
            for k in TECLAS_CAMINHO:
                ctx.soltar_tecla(k)
        ctx.esperar(0.35)       # o personagem para de deslizar

    # ------------------------------------------------------------------ passos
    def executar(self, ctx):
        aj = ctx.ajustes
        segurar = float(aj.get("segurar_t", "8"))
        cargas = int(aj.get("cargas", "2"))
        max_t = int(aj.get("max_t", "4"))
        # 08/12: o "Gravar o caminho de novo" ligado desligava o modo Sozinho sem avisar.
        # Agora no modo Sozinho ele nunca grava: usa o caminho antigo só como reserva.
        sozinho = aj.get("modo", "sozinho") == "sozinho"
        if sozinho and aj.get("gravar"):
            ctx.registrar("Modo Sozinho: ignorei o 'Gravar o caminho de novo' (não precisa gravar).")
        eventos, duracao = ler_caminho(self.id) if (sozinho or not aj.get("gravar")) else (None, 0.0)
        ja_na_carroca = False
        if not eventos and not sozinho:
            eventos, duracao = self.gravar_caminho(ctx)
            ja_na_carroca = True
        volta = caminho_contrario(eventos, duracao) if eventos else None
        ctx.registrar(f"{self.nome}: {'acha a carroça sozinho pela placa' if sozinho else 'caminho gravado'}"
                      + (f" (caminho gravado de {duracao:.1f} s de reserva)" if eventos else "")
                      + f", {cargas} cargas na carroça.")
        conversa = {"menus3": 0, "entregas": 0, "caixa": None}
        self._comeco = time.perf_counter()
        self._volta = time.perf_counter()
        while True:
            ida = None
            if sozinho and not ja_na_carroca:
                ida = self.ir_ate_placa(ctx)
                if ida is None and not eventos:
                    self.foto_problema(ctx, "nao_achei_placa")
                    ctx.parar_com_aviso(
                        "Girei a câmera e não achei a placa 'The Deep Catch' da carroça. "
                        "Comece do lado do Akio com a missão aceita, ou grave um caminho "
                        "(opção \"Gravar o caminho de novo\"). Missões: " + str(conversa["entregas"]))
                if ida is None:
                    ctx.registrar("Não achei a placa: usando o caminho gravado.")
            if ida is None and not ja_na_carroca:
                self.andar(ctx, eventos, duracao, "Indo até a carroça…")
            ja_na_carroca = False
            self.chegar(ctx, "carroca")
            if not self.carregar(ctx, cargas, segurar):
                # ponto 6: não encheu e nem viu verde -> procura a carroça por perto e tenta de novo
                if self.chegar(ctx, "carroca", forcar=True):
                    self.carregar(ctx, cargas, segurar)
            if ida is not None:
                # volta = o que fez na ida, de trás para frente (W vira S, ← vira →)
                ev_ida, dur_ida = ida
                self.andar(ctx, caminho_contrario(ev_ida, dur_ida), dur_ida, "Voltando para o Akio…")
            else:
                self.andar(ctx, volta, duracao, "Voltando para o Akio…")
            antes = conversa["entregas"]
            self.chegar(ctx, "akio")
            self.falar_com_npc(ctx, conversa, segurar, max_t)
            if conversa["entregas"] > antes:
                agora = time.perf_counter()
                n = conversa["entregas"]
                por_hora = n * 3600 / max(1.0, agora - self._comeco)
                ctx.registrar(f"[Akio] volta {n} em {agora - self._volta:.0f} s | "
                              f"{n * 6150:,} Wen | {n * 2150:,} Mastery | {por_hora:.0f} missões/h"
                              .replace(",", "."))
                self._volta = agora
            if conversa["entregas"] == antes:
                ctx.parar_com_aviso(
                    "A conversa com o Akio acabou sem o ✓ de aceitar a missão de novo.\n"
                    "Faltaram peixes ou a carroça não foi carregada (caminho errado?). "
                    "Missões feitas: " + str(conversa["entregas"]))

    # ------------------------------------------------------------------ achar a carroça sozinho
    def ir_ate_placa(self, ctx, limite=45.0):
        """Acha a carroça SEM caminho gravado (08/12): procura na tela a placa "The Deep Catch"
        (3 barrinhas, veja Leitor.placa_missao), gira a câmera com as setas ← → até ela ficar
        no meio e anda com W, corrigindo, até aparecer o "T  Gate Stores".
        Guarda tudo o que apertou (com o tempo) para voltar fazendo ao contrário.
        Devolve (eventos, duração) ou None se não achou."""
        t0 = time.perf_counter()
        ev = []

        def segura(k, seg):
            ctx.aguardar_jogo()
            ev.append((round(time.perf_counter() - t0, 3), k, True))
            ctx.apertar_tecla(k)
            try:
                ctx.esperar(seg)
            finally:
                ctx.soltar_tecla(k)
                ev.append((round(time.perf_counter() - t0, 3), k, False))

        sinal = 1            # 1: seta → traz para o meio o que está à direita
        giros = parado = 0
        maior = 0
        ctx.status("Procurando a placa 'The Deep Catch' da carroça…")
        while time.perf_counter() - t0 < limite:
            img, leitor, _, _ = self.olhar(ctx)
            a = leitor.aviso_t(img)
            if a and self.ALVOS["carroca"][0] <= a[2] <= self.ALVOS["carroca"][1]:
                ctx.registrar(f"Cheguei na carroça sozinho em {time.perf_counter() - t0:.1f} s "
                              "(vi o 'T  Gate Stores').")
                return ev, time.perf_counter() - t0
            p = leitor.placa_missao(img)
            if p is None:
                if maior >= 110 * leitor.e:
                    # estava bem perto e a placa saiu da tela (fica no alto): já chegou
                    ctx.registrar("A placa saiu da tela de tão perto: estou na carroça.")
                    return ev, time.perf_counter() - t0
                if giros >= 45:
                    ctx.registrar("Girei a câmera ~2 voltas e não vi a placa da carroça.")
                    break
                ctx.status("Girando a câmera procurando a carroça…", diario=False)
                segura("right", 0.12)
                giros += 1
                continue
            dx = (p[0] - leitor.cx) / leitor.w
            if giros:
                # girando com →, a placa entra pela borda de onde a câmera está indo:
                # isso mostra para que lado a seta gira (cada PC/jogo pode ser diferente)
                if abs(dx) > 0.25:
                    sinal = 1 if dx > 0 else -1
                ctx.registrar(f"Placa da carroça achada (largura {p[2]} px).")
            giros = 0
            if abs(dx) > 0.06:
                k = "right" if dx * sinal > 0 else "left"
                segura(k, min(0.25, 0.04 + abs(dx) * 0.5))
                img2, leitor2, _, _ = self.olhar(ctx)
                p2 = leitor2.placa_missao(img2)
                if (p2 is None and abs(dx) > 0.3) or (
                        p2 and abs(p2[0] - leitor.cx) > abs(p[0] - leitor.cx) + 8):
                    sinal = -sinal          # girou para o lado errado: inverte
                    ctx.registrar("As setas giram ao contrário do que eu esperava: invertendo.")
                continue
            ctx.status(f"Andando até a carroça (placa {p[2]} px)…", diario=False)
            segura("w", 0.45 if p[2] < 100 * leitor.e else 0.25)
            if p[2] <= maior + 1:
                parado += 1
            else:
                parado = 0
            maior = max(maior, p[2])
            if parado >= 5:
                ctx.registrar("Parece preso (a placa não cresce): desviando para o lado.")
                segura("d", 0.4)
                parado = 0
        return None

    def verdes(self, ctx):
        img, leitor, _, _ = self.olhar(ctx)
        return leitor.linhas_verdes(img)

    def carregar(self, ctx, cargas, segurar):
        """Segura T na carroça e SOLTA assim que ela enche: a lista de missões à esquerda
        mostra Crustadon, Krathulon e Clown Fish em VERDE (vídeo de 03/12: ~3 s). Antes
        segurava sempre 2 x 8 s. Se a lista não aparece (escondida), volta ao tempo fixo."""
        if self.verdes(ctx) >= 3:
            ctx.registrar("Carroça já estava cheia (3 linhas verdes).")
            return True
        viu_verde = False
        for n in range(cargas):
            ctx.status(f"Guardando os peixes na carroça (T, {n + 1} de {cargas})…")
            ctx.aguardar_jogo()
            t0 = time.perf_counter()
            cheia = 0
            ctx.apertar_tecla(self.tecla_interagir)
            try:
                while time.perf_counter() - t0 < segurar:
                    ctx.esperar(0.2)
                    v = self.verdes(ctx)
                    viu_verde = viu_verde or v > 0
                    cheia = cheia + 1 if v >= 3 else 0
                    if cheia >= 2:
                        break
            finally:
                ctx.soltar_tecla(self.tecla_interagir)
            if cheia >= 2:
                ctx.registrar(f"Carroça cheia em {time.perf_counter() - t0:.1f} s (3 linhas verdes).")
                ctx.esperar(0.3)
                return True
            ctx.esperar(0.4)
        if viu_verde:
            ctx.registrar("A carroça não encheu (menos de 3 linhas verdes): faltam peixes? "
                          "Voltando assim mesmo.")
            return True
        if self.ve_alvo(ctx, "carroca"):
            ctx.registrar("Estou na carroça mas nada ficou verde: faltam peixes ou a lista de "
                          "missões está escondida. Seguindo.")
            return True
        ctx.registrar("Segurei T e nada ficou verde, nem vejo o aviso 'Gate Stores': "
                      "acho que não cheguei na carroça.")
        return False

    # ------------------------------------------------------------------ chegar (pontos 6 e 7)
    ALVOS = {"akio": (150, 400, "Shrine Messenger Akio"), "carroca": (55, 98, "Gate Stores")}
    PROCURA = [("w", 0.25), ("a", 0.3), ("s", 0.3), ("s", 0.3), ("d", 0.3), ("d", 0.3),
               ("w", 0.3), ("w", 0.3), ("w", 0.3), ("a", 0.6), ("s", 0.6), ("s", 0.6),
               ("d", 0.6), ("d", 0.6), ("w", 0.6), ("w", 0.6)]

    def ve_alvo(self, ctx, alvo):
        """True se o aviso do T na tela é o do alvo (pela largura do nome no balão)."""
        lo, hi, _ = self.ALVOS[alvo]
        for _ in range(3):
            img, leitor, _, _ = self.olhar(ctx)
            a = leitor.aviso_t(img)
            if a and lo <= a[2] <= hi:
                return True
            ctx.esperar(0.1)
        return False

    def chegar(self, ctx, alvo, forcar=False):
        """Ponto 7: confere se chegou (o jogo mostra o "T  Gate Stores" ou o
        "T  Shrine Messenger Akio"). Ponto 6: se não, procura por perto em espiral com
        passinhos W A S D, olhando o aviso depois de cada passo. True = achou."""
        nome = self.ALVOS[alvo][2]
        if self.ve_alvo(ctx, alvo):
            return True
        if alvo == "carroca" and not forcar:
            # o aviso da carroça é pequeno e às vezes some atrás dos efeitos: quem confirma
            # de verdade são as linhas verdes ao segurar T (carregar). Só procura se falhar.
            return True
        ctx.status(f"Não vejo o aviso '{nome}': procurando por perto…")
        for k, seg in self.PROCURA:
            ctx.aguardar_jogo()
            ctx.apertar_tecla(k)
            try:
                ctx.esperar(seg)
            finally:
                ctx.soltar_tecla(k)
            ctx.esperar(0.25)
            if self.ve_alvo(ctx, alvo):
                ctx.registrar(f"Achei '{nome}' procurando por perto (depois de {k.upper()}).")
                return True
        ctx.registrar(f"Procurei '{nome}' por perto e não achei.")
        self.foto_problema(ctx, f"nao_achei_{alvo}")
        return False

    def falar_com_npc(self, ctx, conversa, segurar, max_t):
        """Segura T até a conversa abrir, responde tudo e volta quando o HUD reaparece."""
        for tentativa in range(1, max_t + 1):
            ctx.status(f"Chamando o Akio (T, vez {tentativa} de {max_t})…")
            if self.segurar_t(ctx, segurar):
                break
            ctx.esperar(0.5)
        else:
            if self.chegar(ctx, "akio", forcar=True) and self.segurar_t(ctx, segurar):
                ctx.registrar("Akio achado por perto: conversa aberta.")
            else:
                ctx.parar_com_aviso(
                f"Segurei T {max_t} vezes e o Akio não respondeu: o personagem não voltou "
                "para perto dele. Grave o caminho de novo (opção \"Gravar o caminho de novo\"). "
                "Missões feitas: " + str(conversa["entregas"]))
        conversa["menus3"] = 0
        parado_desde = None
        while True:
            ctx.aguardar_jogo()
            img, leitor, x0, y0 = self.olhar(ctx)
            if leitor.hud_visivel(img):
                ctx.esperar(0.3)
                img, leitor, x0, y0 = self.olhar(ctx)
                if leitor.hud_visivel(img):
                    return          # conversa terminou
            if self.responder_conversa(ctx, img, leitor, x0, y0, conversa):
                parado_desde = None
                continue
            agora = time.perf_counter()
            if parado_desde is None:
                parado_desde = agora
            elif agora - parado_desde > 30:
                ctx.parar_com_aviso("A conversa com o Akio ficou parada 30 s. Confira o jogo.")
            elif agora - parado_desde > 6:
                self.clicar(ctx, x0, y0, (leitor.cx, int(leitor.h * 0.86)))
                parado_desde = agora - 3
            ctx.status("Esperando a conversa…")
            ctx.esperar(0.2)
