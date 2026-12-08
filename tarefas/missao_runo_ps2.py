# -*- coding: utf-8 -*-
"""
Missão "The Good Catch" do Angler Runo (Project Slayers 2), repetida sem parar.

Feito com o vídeo de 04/12/2026:
    1. Com a missão ativa, o personagem fica parado entre o Runo e a caixa (Fish Crate).
    2. Segurar T na caixa carrega os peixes do inventário (3 OuwFish, 3 Sea Horse, 3 Coral,
       3 OuwFwesh, 1 Clown Fish, 1 Zebra Fish). Quando a caixa enche, o aviso da caixa some
       e o T passa a falar com o Runo.
    3. Na conversa: escolhe "The crate is loaded", passa as falas (triângulo ▼) e no
       "Take 'The Good Catch' again?" clica no ✓ verde. A missão recomeça (0/7).
    Cada volta: +1.035 Wen e +1.150 de Mastery, ~14 s.

Não precisa ensinar nada: a conversa é lida pela posição na tela (veja _dialogo_ps2.py).
Se faltar peixe, a caixa não enche, a conversa não abre e a tarefa para com um aviso.
"""

import time

from tarefas import Tarefa
from tarefas._dialogo_ps2 import Leitor

try:   # mesma medida de janela da pesca (janela reduzida ou tela cheia)
    from tarefas.pescar_project_slayers import janela_do_jogo
except Exception:  # pesca antiga sem essa função: usa a tela inteira
    def janela_do_jogo(titulo="Roblox"):
        return None


# Escolhas com 3 opções, na ordem em que aparecem quando a missão ainda NÃO foi aceita
# (vídeo de 04/12):  "A better rod / The crate / Close"  -> 2ª
#                    "Anything bigger? / Ill fill your crates(Lv 45) / Close"  -> 1ª (Lv 60) ou 2ª (Lv 45)
#                    "And bigger than that? / Ill land the good catch(Lv 60) / Close"  -> 2ª
CAMINHO_ACEITAR = {
    "lv60": [1, 0, 1],
    "lv45": [1, 1],
}


def forma_do_cursor():
    """Qual desenho o cursor tem agora (número do Windows). Quando o mouse para em cima de um
    botão do Roblox, o cursor vira a MÃOZINHA (dedo), e esse número muda. None fora do Windows."""
    import sys
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class CURSORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("hCursor", wintypes.HANDLE), ("ptScreenPos", wintypes.POINT)]
        ci = CURSORINFO()
        ci.cbSize = ctypes.sizeof(CURSORINFO)
        if not ctypes.windll.user32.GetCursorInfo(ctypes.byref(ci)):
            return None
        return int(ci.hCursor or 0)
    except Exception:
        return None


def esperar_dedo(ctx, antes, tempo=0.8):
    """Espera o cursor mudar de desenho (aparecer o dedo). True = mudou, False = não mudou,
    None = não dá para saber (fora do Windows)."""
    if antes is None:
        return None
    fim = time.perf_counter() + tempo
    while time.perf_counter() < fim:
        agora = forma_do_cursor()
        if agora is not None and agora != antes:
            return True
        balancar(ctx)
        ctx.esperar(0.05)
    return False


def _cursor():
    try:
        from tarefas.pescar_project_slayers import cursor_na_tela
        return cursor_na_tela()
    except Exception:
        return None


def _win():
    import sys
    return sys.platform == "win32"


def ligar_dpi():
    """Solução 2 (06/12): o programa enxerga a tela em pixels REAIS, mesmo com a escala do
    Windows em 125%/150%. Assim a foto e o mouse usam a mesma medida."""
    if not _win():
        return
    import ctypes
    try:   # Windows 10+: por monitor (v2)
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def escala_do_windows():
    """Escala do Windows em % (100, 125, 150...), ou None."""
    if not _win():
        return None
    try:
        import ctypes
        return round(ctypes.windll.user32.GetDpiForSystem() * 100 / 96)
    except Exception:
        return None


def _mover_relativo(dx, dy):
    """Solução 1 (06/12): move como um MOUSE DE VERDADE (evento de movimento relativo do
    Windows, o mesmo que um mouse físico manda), em vez de teletransportar o cursor."""
    import ctypes
    from ctypes import wintypes

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class INPUT(ctypes.Structure):
        class _U(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT), ("pad", ctypes.c_byte * 32)]
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    inp = INPUT()
    inp.type = 0                      # INPUT_MOUSE
    inp.mi = MOUSEINPUT(int(dx), int(dy), 0, 0x0001, 0, None)   # MOUSEEVENTF_MOVE
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def mexer(ctx, dx, dy):
    """Anda (dx, dy) px de verdade. No Windows confere onde o cursor parou (a "precisão do
    ponteiro" do Windows pode aumentar/diminuir o passo) e completa o que faltou."""
    if not _win():
        ctx.ex.mouse.move(dx, dy)
        return
    c = _cursor()
    if c is None:
        _mover_relativo(dx, dy)
        return
    alvo = (c[0] + dx, c[1] + dy)
    _ir_relativo(ctx, *alvo)


def _ir_relativo(ctx, x, y):
    for _ in range(150):
        c = _cursor()
        if c is None:
            return
        dx, dy = x - c[0], y - c[1]
        if dx == 0 and dy == 0:
            return
        dist = max(abs(dx), abs(dy))
        lim = 30 if dist > 120 else 10 if dist > 20 else 3   # longe: rápido; perto: devagar
        _mover_relativo(max(-lim, min(lim, dx)), max(-lim, min(lim, dy)))
        time.sleep(0.005)
    try:   # não chegou (mouse muito acelerado): completa do jeito antigo
        ctx.ex.mouse.position = (int(x), int(y))
    except Exception:
        pass


def levar_mouse(ctx, x, y):
    """Leva o mouse ATÉ (x, y) andando de verdade (o Roblox só "vê" o mouse em cima de um
    botão quando o mouse anda como um mouse físico) e balança 1 px no fim."""
    x, y = int(x), int(y)
    if _win() and _cursor() is not None:
        _ir_relativo(ctx, x, y)
        mexer(ctx, 1, 0)
        ctx.esperar(0.03)
        mexer(ctx, -1, 0)
        return
    m = ctx.ex.mouse
    try:
        ax, ay = (int(v) for v in m.position)
    except Exception:
        ax, ay = x - 40, y - 20
    passos = 8
    for i in range(1, passos + 1):
        m.position = (ax + (x - ax) * i // passos, ay + (y - ay) * i // passos)
        ctx.esperar(0.012)
    m.move(1, 0)
    ctx.esperar(0.03)
    m.move(-1, 0)


def balancar(ctx):
    mexer(ctx, 0, 1)
    ctx.esperar(0.03)
    mexer(ctx, 0, -1)


def clique_seco(ctx):
    from tarefas import _botao
    m = ctx.ex.mouse
    b = _botao("left")
    m.press(b)
    ctx.esperar(0.08)
    m.release(b)
    ctx.esperar(0.05)


def clicar_roblox(ctx, x, y):
    """Clique simples para o que não acende (isca, caixa de fala): anda até lá, espera, clica."""
    x, y = int(x), int(y)
    if ctx.ex.ponto_sobre_app((x, y)):
        ctx.parar_com_aviso("O botão do jogo fica embaixo do AutoClicker. Mova o app para o lado.")
    ctx.aguardar_jogo()
    levar_mouse(ctx, x, y)
    ctx.esperar(0.15)
    clique_seco(ctx)


class MissaoDeEntrega(Tarefa):
    """Base das missões de entregar peixe: lê a conversa e responde sozinha."""

    janela = "Roblox"
    alvos = []
    unidade = "missões"
    tecla_interagir = "t"

    # ------------------------------------------------------------------ tela
    def tela_jogo(self, ctx):
        j = janela_do_jogo(self.janela)
        if j is None:
            w, h = ctx.tela()
            return 0, 0, w, h
        return j

    def olhar(self, ctx):
        """Foto da janela do jogo + leitor + onde ela está na tela."""
        x0, y0, w, h = self.tela_jogo(ctx)
        img = ctx.foto_area(x0, y0, x0 + w, y0 + h)
        return img, Leitor(img.w, img.h), x0, y0

    def clicar(self, ctx, x0, y0, ponto):
        clicar_roblox(ctx, x0 + ponto[0], y0 + ponto[1])

    _desvio_y = 0      # quanto o mouse precisa andar a mais (aprendido na varredura)

    def _clareou(self, ctx, opcoes, base):
        """Foto agora: índice da escolha que clareou (mouse em cima), None, e a foto."""
        img, leitor, _, _ = self.olhar(ctx)
        agora = leitor.brilhos(img, opcoes)
        difs = [a - b for a, b in zip(agora, base)]
        i = max(range(len(difs)), key=lambda j: difs[j])
        return (i if difs[i] >= 20 else None), difs[i], img, leitor

    def esperar_menu_parado(self, ctx, opcoes, tempo=3.0):
        """True quando as escolhas ficaram no mesmo lugar em 3 fotos seguidas (~0,5 s).
        08/12 (de dia, neve branca atrás): uma foto ou outra não via o menu e a versão
        anterior desistia na hora. Agora só desiste se o menu sumir por ~0,8 s seguidos."""
        fim = time.perf_counter() + tempo
        ultimo, iguais, sumiu = None, 0, 0
        while time.perf_counter() < fim:
            img, leitor, _, _ = self.olhar(ctx)
            agora = leitor.opcoes(img)
            if len(agora) != len(opcoes):
                if not agora and leitor.hud_visivel(img):
                    return False            # a conversa fechou
                sumiu += 1
                if sumiu >= 5:
                    return False
                ctx.esperar(0.15)
                continue
            sumiu = 0
            marca = tuple(y for _, y in agora)
            if ultimo and all(abs(a - b) <= 3 for a, b in zip(marca, ultimo)):
                iguais += 1
                if iguais >= 2:
                    return True
            else:
                iguais = 0
            ultimo = marca
            ctx.esperar(0.2)
        return ultimo is not None

    def clicar_escolha(self, ctx, x0, y0, opcoes, k, menu=None):
        """Passa o mouse na escolha k e só clica com ELA branca, como no vídeo do arthur
        (06/12): o mouse entra na escolha, ela clareia aos poucos (~0,3 s) até ficar branca,
        ele SEGURA o mouse parado em cima um instante e então clica.

        Se o mouse não cai onde a foto diz (PC do arthur, 06/12), desce devagar pela coluna
        das escolhas olhando qual delas começa a clarear, e para na certa. A diferença fica
        guardada para as próximas."""
        alvo_x, _ = opcoes[k]
        passo = (opcoes[1][1] - opcoes[0][1]) if len(opcoes) > 1 else 34
        x = x0 + alvo_x
        if ctx.ex.ponto_sobre_app((x, y0 + opcoes[k][1])):
            ctx.parar_com_aviso("A conversa fica embaixo do AutoClicker. Mova o app para o lado.")

        # Solução 4 (06/12): só mira com o menu PARADO (texto acabou de ser escrito e as
        # escolhas iguais por ~0,5 s); antes disso o jogo pode ainda não aceitar o clique.
        if not self.esperar_menu_parado(ctx, opcoes):
            ctx.registrar("O menu não parou quieto (mudou ou fechou): não cliquei.")
            return False

        for volta in range(3):
            ctx.aguardar_jogo()
            my = y0 + opcoes[k][1] + self._desvio_y
            levar_mouse(ctx, x - 170, my)        # do lado das escolhas, fora delas
            ctx.esperar(0.25)
            img, leitor, _, _ = self.olhar(ctx)
            if len(leitor.opcoes(img)) != len(opcoes):
                ctx.registrar("O menu mudou (ou fechou) enquanto eu mirava: não cliquei.")
                return False
            base = leitor.brilhos(img, opcoes)
            antes = forma_do_cursor()

            # 1) entra direto na escolha (com o desvio aprendido) e espera clarear
            levar_mouse(ctx, x, my)
            achou = None
            for _ in range(8):                   # erro 3: dá ~0,8 s para começar a clarear
                ctx.esperar(0.1)
                achou, _, img, leitor = self._clareou(ctx, opcoes, base)
                if achou is not None:
                    break
            if achou is not None and achou != k:
                # pegou a vizinha: anda a diferença e confere de novo
                ctx.registrar(f"Clareou a escolha {achou + 1} em vez da {k + 1}: ajustando.")
                mexer(ctx, 0, (k - achou) * passo)
                my += (k - achou) * passo
                achou = None
                for _ in range(5):
                    ctx.esperar(0.08)
                    achou, _, img, leitor = self._clareou(ctx, opcoes, base)
                    if achou is not None:
                        break
            if achou is None:
                # 2) desce devagar pela coluna olhando qual escolha começa a clarear
                ctx.registrar(f"Escolha {k + 1} não clareou no toque direto: descendo pela coluna.")
                my = y0 + opcoes[0][1] - 2 * passo
                levar_mouse(ctx, x, my)
                fundo = y0 + opcoes[-1][1] + 2 * passo
                vistas = []
                while my <= fundo:
                    ctx.esperar(0.12)                # erro 3: devagar, dá tempo de clarear
                    achou, _, img, leitor = self._clareou(ctx, opcoes, base)
                    if achou is not None:
                        vistas.append(achou + 1)
                    if achou == k:
                        d = max(2, int(passo * 0.35))   # da borda até perto do meio
                        mexer(ctx, 0, d)
                        my += d
                        break
                    d = max(2, passo // 7)
                    mexer(ctx, 0, d)                     # anda de verdade
                    my += d
                if achou != k:
                    ctx.registrar(f"Descendo pela coluna a escolha {k + 1} não clareou "
                                  f"(clarearam: {sorted(set(vistas)) or 'nenhuma'}).")
                    self._desvio_y = 0
                    continue

            # 3) segura parado em cima até ficar BRANCA, mais um instante, e clica
            branca = False
            for _ in range(10):
                ctx.esperar(0.1)
                img, leitor, _, _ = self.olhar(ctx)
                b = leitor.pilula_branca(img)
                if b is not None and abs(b - opcoes[k][1]) <= 0.4 * passo:
                    branca = True
                    break
            if not branca:
                ctx.registrar(f"A escolha {k + 1} clareou mas não ficou branca: tentando de novo.")
                continue
            agora = leitor.opcoes(img)
            if agora and (len(agora) != len(opcoes)
                          or (menu and leitor.qual_menu(img, agora) not in (menu, None))):
                ctx.registrar("O menu mudou enquanto eu mirava: não cliquei.")
                return False
            dedo = esperar_dedo(ctx, antes, 0.4)
            # erro 3: no vídeo o arthur segura 0,7 a 2,6 s com ela branca antes de clicar
            ctx.esperar(0.6)
            img, leitor, _, _ = self.olhar(ctx)
            b = leitor.pilula_branca(img)
            if b is None or abs(b - opcoes[k][1]) > 0.4 * passo:
                ctx.registrar(f"A escolha {k + 1} apagou antes do clique: tentando de novo.")
                continue
            self._desvio_y = my - (y0 + opcoes[k][1])
            w1 = leitor.larguras(img, opcoes[:1])[0]
            for clique in range(3):
                clique_seco(ctx)
                for _ in range(8):
                    ctx.esperar(0.12)
                    img, leitor, _, _ = self.olhar(ctx)
                    agora = leitor.opcoes(img)
                    if (leitor.pilula_branca(img) is None or len(agora) != len(opcoes)
                            or abs(leitor.larguras(img, agora[:1])[0] - w1) > 10):
                        ctx.registrar(f"Escolha {k + 1}: branca, cliquei e o menu andou "
                                      f"(desvio {self._desvio_y:+d} px"
                                      + ("" if dedo is None else f", dedo {'sim' if dedo else 'não'}")
                                      + (f", {clique + 1} cliques" if clique else "") + ").")
                        return True
                balancar(ctx)
            ctx.registrar(f"Escolha {k + 1}: cliquei 3 vezes com ela branca e nada mudou.")
            self.foto_problema(ctx, "clique_sem_efeito")
            return False
        ctx.registrar(f"A escolha {k + 1} não acendeu (mouse em {_cursor()}). Não cliquei.")
        self.foto_problema(ctx, "escolha_nao_acendeu")
        return False

    def clicar_ok(self, ctx, x0, y0, ok, dx=0):
        """Clica no ✓ como o arthur sugeriu (05/12): passa o mouse por cima, espera aparecer o
        DEDO e só então clica. Confere que o ✓ sumiu (senão tenta de novo um pouco deslocado)."""
        for desvio in (0, -4, 4, 0, 0):
            x, y = x0 + ok[0] + dx, y0 + ok[1] + desvio
            ctx.aguardar_jogo()
            levar_mouse(ctx, x, y - 45)          # em cima do texto "again?" (sem botão)
            ctx.esperar(0.1)
            antes = forma_do_cursor()
            levar_mouse(ctx, x, y)
            dedo = esperar_dedo(ctx, antes)
            ctx.esperar(0.08)
            clique_seco(ctx)
            for _ in range(6):
                ctx.esperar(0.15)
                img, leitor, _, _ = self.olhar(ctx)
                if not leitor.botao_ok(img):
                    if dedo is not None:
                        ctx.registrar(f"✓: dedo {'apareceu' if dedo else 'NÃO apareceu'} antes do clique.")
                    return True
            if dedo is not None:
                ctx.registrar(f"✓ continua na tela (dedo {'apareceu' if dedo else 'não apareceu'}).")
        ctx.registrar(f"O ✓ não sumiu depois de 5 cliques (mouse em {_cursor()}).")
        self.foto_problema(ctx, "ok_nao_pegou")
        return False

    def foto_problema(self, ctx, nome):
        """Guarda uma foto da tela em diagnostico/ para eu ver o que aconteceu (no máx. 10)."""
        try:
            from pathlib import Path
            from tarefas.pescar_project_slayers import salvar_png
            pasta = Path(__file__).resolve().parent.parent / "diagnostico" / "missoes"
            pasta.mkdir(parents=True, exist_ok=True)
            if len(list(pasta.glob("*.png"))) >= 10:
                return
            img, _, _, _ = self.olhar(ctx)
            caminho = pasta / f"{nome}_{time.strftime('%H%M%S')}.png"
            salvar_png(caminho, img)
            ctx.registrar(f"Foto da tela salva: {caminho}")
        except Exception:
            pass

    def confirma(self, ctx, funcao, primeiro):
        """Olha de novo um instante depois: só age se a mesma coisa continua lá (o jogo faz as
        caixas aparecerem aos poucos e um quadro no meio da animação engana)."""
        ctx.esperar(0.12)
        img, leitor, x0, y0 = self.olhar(ctx)
        if leitor.hud_visivel(img):
            return None, x0, y0
        segundo = funcao(leitor, img)
        if not segundo:
            return None, x0, y0
        if isinstance(primeiro, list) and len(primeiro) != len(segundo):
            return None, x0, y0
        return segundo, x0, y0

    def segurar_t(self, ctx, segundos):
        """Segura T por até `segundos` para encher a caixa, mas SOLTA e aperta de novo a cada
        ~2,5 s. Vídeo do arthur (05/12): com a caixa cheia o aviso do T passa para o Runo, e o
        jogo só abre a conversa depois que o T é solto e apertado de novo (antes ficava
        segurando até o fim dos 8 s). Para assim que a conversa abre (o HUD some).
        Devolve True se a conversa abriu."""
        fim = time.perf_counter() + segundos
        while time.perf_counter() < fim:
            pedaco = time.perf_counter() + min(2.5, fim - time.perf_counter())
            ctx.apertar_tecla(self.tecla_interagir)
            try:
                while time.perf_counter() < pedaco:
                    ctx.esperar(min(0.25, max(0.0, pedaco - time.perf_counter())))
                    img, leitor, _, _ = self.olhar(ctx)
                    if not leitor.hud_visivel(img):
                        return True
            finally:
                ctx.soltar_tecla(self.tecla_interagir)
            ctx.esperar(0.12)
            img, leitor, _, _ = self.olhar(ctx)
            if not leitor.hud_visivel(img):
                return True
        return False

    # ------------------------------------------------------------------ conversa
    def escolher(self, opcoes, conversa, menu=None):
        """Qual escolha clicar (índice), pelo menu que está NA TELA (não por contagem):
        2 escolhas = a 1ª ("The crate is loaded").  Menu A ("A better rod / The crate") = 2ª.
        Menu B ("Anything bigger? / Lv 45") = 1ª para a missão Lv 60, 2ª para a Lv 45.
        Menu C ("And bigger than that? / Lv 60") = 2ª."""
        if len(opcoes) == 2:
            return 0
        if conversa.get("caixa") == "manual":
            return "mao"
        lv45 = conversa.get("caixa") == "lv45"
        return {"A": 1, "B": 1 if lv45 else 0, "C": 1}.get(menu)

    def responder_conversa(self, ctx, img, leitor, x0, y0, conversa):
        """Um passo da conversa. Devolve True se fez alguma coisa."""
        ok = leitor.botao_ok(img)
        if ok:
            ok, x0, y0 = self.confirma(ctx, lambda l, i: l.botao_ok(i), ok)
            if ok:
                conversa["ultimo"] = "ok"
                # 06/12: o ✓ aceita de novo a MESMA missão. Se a que está ativa é a errada
                # ("The Morning Haul", Lv 45), o macro ficava preso nela para sempre. Mede o
                # nome amarelo: se for a errada, clica no ✗ vermelho e pega a certa no menu.
                img2, leitor2, _, _ = self.olhar(ctx)
                largura = max(leitor.largura_nome_missao(img, ok),
                              leitor2.largura_nome_missao(img2, ok))
                caixa = conversa.get("caixa")      # só o Runo tem; Akio e "manual" nunca recusam
                errada = ((caixa == "lv60" and largura >= 120)
                          or (caixa == "lv45" and 0 < largura < 120))
                if errada:
                    nome = "The Morning Haul (Lv 45)" if largura >= 120 else "The Good Catch (Lv 60)"
                    ctx.status(f"Missão errada ({nome}): recusando no ✗…")
                    ctx.registrar(f"Conversa: o ✓ ia repetir {nome} (nome com {largura} px), "
                                  "que não é a escolhida: cliquei no ✗ para pegar a certa no menu.")
                    self.clicar_ok(ctx, x0, y0, ok, dx=int(65 * leitor.e))
                    conversa["recusas"] = conversa.get("recusas", 0) + 1
                    if conversa["recusas"] in (1, 5):
                        self.foto_problema(ctx, "missao_errada_recusada")
                    ctx.esperar(0.6)
                    return True
                ctx.status("Aceitando a missão de novo (✓)…")
                if self.clicar_ok(ctx, x0, y0, ok):
                    ctx.registrar("Conversa: clicou no ✓ (aceitar de novo) e ele sumiu.")
                    ctx.contar()
                    conversa["entregas"] += 1
                ctx.esperar(0.6)
                return True
        opcoes = leitor.opcoes(img)
        if opcoes:
            opcoes, x0, y0 = self.confirma(ctx, lambda l, i: l.opcoes(i), opcoes)
            if opcoes:
                img, leitor, x0, y0 = self.olhar(ctx)
                menu = leitor.qual_menu(img, opcoes) if len(opcoes) == 3 else None
                k = self.escolher(opcoes, conversa, menu)
                if k == "mao":
                    # solução 10: a pessoa aceita a missão na mão; o macro só espera
                    if not conversa.get("avisou_mao"):
                        ctx.registrar("Menu de escolher missão: esperando você aceitar a "
                                      "The Good Catch na mão (modo 'aceito na mão').")
                        conversa["avisou_mao"] = True
                    ctx.status("ACEITE A MISSÃO NA MÃO (The Good Catch). Eu continuo depois.")
                    conversa["parado_mao"] = time.perf_counter()
                    ctx.esperar(0.5)
                    return True
                conversa["avisou_mao"] = False
                if k is None or k >= len(opcoes):
                    ctx.registrar(f"Menu de {len(opcoes)} escolhas que não reconheci "
                                  f"(larguras {leitor.larguras(img, opcoes)}): olhando de novo.")
                    conversa["desconhecido"] = conversa.get("desconhecido", 0) + 1
                    if conversa["desconhecido"] in (3, 10):
                        self.foto_problema(ctx, "menu_desconhecido")
                    ctx.esperar(0.4)
                    return True
                conversa["desconhecido"] = 0
                ctx.status(f"Menu {menu or '2'}: escolhendo a opção {k + 1} de {len(opcoes)}…")
                ctx.registrar(f"Conversa: menu {menu or 'de 2'}, clicou na {k + 1}ª.")
                self.clicar_escolha(ctx, x0, y0, opcoes, k, menu)
                ctx.esperar(0.8)
                return True
        seta = leitor.seta_continuar(img)
        if seta:
            conversa["ultimo"] = "fala"
            ctx.status("Passando a fala…")
            # o arthur passa as falas clicando em cima da caixa de texto (04/12)
            self.clicar(ctx, x0, y0, (seta[0], int(leitor.h * 0.86)))
            ctx.esperar(0.45)
            return True
        return False

    # ------------------------------------------------------------------ passos
    def executar(self, ctx):
        aj = ctx.ajustes
        segurar = float(aj.get("segurar_t", "8"))
        max_t = int(aj.get("max_t", "4"))
        conversa = {"menus3": 0, "entregas": 0, "caixa": aj.get("caixa", "lv60")}
        tentativas_t = 0
        parado_desde = None       # conversa aberta sem nada para clicar desde quando
        ligar_dpi()
        esc = escala_do_windows()
        ctx.registrar(f"{self.nome}: começou (segurar T {segurar:.1f} s, até {max_t} vezes, "
                      f"missão {conversa['caixa']}, escala do Windows {esc or '?'}%).")
        while True:
            ctx.aguardar_jogo()
            img, leitor, x0, y0 = self.olhar(ctx)
            if leitor.hud_visivel(img):
                # sem conversa: carrega a caixa / chama o NPC com T
                conversa["menus3"] = 0
                parado_desde = None
                if tentativas_t >= max_t:
                    ctx.parar_com_aviso(
                        f"Segurei T {tentativas_t} vezes e a conversa não abriu.\n"
                        "Faltam peixes para encher a caixa, ou o personagem saiu de perto "
                        "da caixa e do NPC. Missões feitas: " + str(conversa["entregas"]))
                tentativas_t += 1
                ctx.status(f"Segurando T (caixa / NPC), vez {tentativas_t} de {max_t}…")
                if not self.segurar_t(ctx, segurar):
                    ctx.esperar(0.3)
                continue
            tentativas_t = 0
            if self.responder_conversa(ctx, img, leitor, x0, y0, conversa):
                parado_desde = None
                continue
            # conversa aberta, mas nada para clicar ainda (texto aparecendo, animação)
            agora = time.perf_counter()
            if parado_desde is None:
                parado_desde = agora
            elif agora - parado_desde > 45:
                ctx.parar_com_aviso("A tela ficou 45 s sem o HUD e sem nada da conversa para "
                                    "clicar. Confira o jogo e comece de novo.")
            elif agora - parado_desde > 15 and tentativas_t == 0:
                # pode ser o HUD escondido/diferente (barra de vida não achada): tenta o T
                ctx.registrar("15 s sem HUD e sem conversa: tentando T mesmo assim.")
                tentativas_t = 1
                self.segurar_t(ctx, segurar)
            elif agora - parado_desde > 6:
                # tenta um clique no meio da caixa de fala (às vezes é isso que passa a fala)
                ctx.registrar("Conversa parada há 6 s: clicando no meio da caixa de fala.")
                self.clicar(ctx, x0, y0, (leitor.cx, int(leitor.h * 0.86)))
                parado_desde = agora - 3     # se continuar parada, clica de novo em 3 s
            ctx.status("Esperando a conversa…")
            ctx.esperar(0.2)


class MissaoRuno(MissaoDeEntrega):
    id = "missao_runo_ps2"
    nome = "Missão do Runo (The Good Catch)"
    jogo = "Project Slayers 2"
    descricao = ("Enche a caixa de peixes com T, entrega para o Angler Runo e aceita a missão "
                 "de novo, sem parar. Fique entre o Runo e a caixa, com os peixes no inventário.")
    sem_alvos = ("Nada para ensinar: ele lê a conversa com o Runo sozinho. "
                 "Fique parado entre o Runo e a caixa (Fish Crate).")
    recomendado = {
        "segurar_t": ("8", "Segura T até a caixa encher (solta sozinho quando o Runo começa a falar)."),
        "caixa": ("manual", "Aceite a The Good Catch na mão uma vez; ele repete com o ✓."),
        "so_no_jogo": (True, "Não aperta nada se outra janela estiver na frente."),
    }
    dicas = [
        "Pare o personagem entre o Angler Runo e a caixa (Fish Crate), como no vídeo.",
        "Tenha os peixes no inventário: 3 OuwFish, 3 Sea Horse, 3 Coral, 3 OuwFwesh, "
        "1 Clown Fish e 1 Zebra Fish por missão.",
        "Aceite a The Good Catch (Lv 60) na mão uma vez; depois ele repete sozinho com o ✓. "
        "(Ou escolha em 'Qual missão aceitar' para ele mesmo escolher nos menus.)",
        "Chat fechado (o T iria para o chat).",
        "Não mexa no mouse: ele clica nas escolhas da conversa.",
    ]
    parametros = [
        {"id": "caixa", "nome": "Qual missão aceitar", "tipo": "escolha", "padrao": "manual",
         "opcoes": [("manual", "A que eu aceitei na mão (mais seguro)"),
                    ("lv60", "The Good Catch (Lv 60), ele escolhe"),
                    ("lv45", "Ill fill your crates (Lv 45), ele escolhe")]},
        {"id": "segurar_t", "nome": "Segurar T por até", "tipo": "escolha", "padrao": "8",
         "opcoes": [(v, f"{v} s") for v in ("3", "5", "8", "10", "15")]},
        {"id": "max_t", "nome": "Parar se a conversa não abrir em", "tipo": "escolha",
         "padrao": "4", "opcoes": [(str(n), f"{n} vezes segurando T") for n in (2, 3, 4, 6, 9)]},
        {"id": "so_no_jogo", "nome": "Só agir com o Roblox na frente", "tipo": "bool",
         "padrao": True},
    ]
