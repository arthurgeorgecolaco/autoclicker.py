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


def levar_mouse(ctx, x, y):
    """Leva o mouse ATÉ (x, y) em passinhos (o Roblox só "vê" o mouse em cima de um botão
    quando o mouse anda de verdade) e balança 1 px no fim."""
    m = ctx.ex.mouse
    x, y = int(x), int(y)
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
    m = ctx.ex.mouse
    m.move(0, 1)
    ctx.esperar(0.03)
    m.move(0, -1)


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

    def _qual_acesa(self, ctx, opcoes):
        """Foto agora: índice da escolha branca (com o mouse em cima), None se nenhuma, ou
        "mudou" se o menu na tela já não é o mesmo."""
        img, leitor, _, _ = self.olhar(ctx)
        branca = leitor.pilula_branca(img)
        if branca is None:
            return None, img, leitor
        acesa = min(range(len(opcoes)), key=lambda i: abs(opcoes[i][1] - branca))
        if abs(opcoes[acesa][1] - branca) > 20 * leitor.e:
            return None, img, leitor
        return acesa, img, leitor

    def clicar_escolha(self, ctx, x0, y0, opcoes, k, menu=None):
        """Clica na escolha k SÓ quando ELA está branca (mouse em cima), como o arthur faz.

        06/12: no PC do arthur o mouse não cai onde a foto diz (a escolha errada acendia, ou
        nenhuma). Então, se o 1º toque não acende a certa, VARRE a coluna das escolhas de cima
        para baixo, devagar, olhando qual acende, e para quando a certa ficar branca. A
        diferença encontrada é guardada e usada direto nas próximas vezes."""
        alvo_x, _ = opcoes[k]
        passo = (opcoes[1][1] - opcoes[0][1]) if len(opcoes) > 1 else 34
        x = x0 + alvo_x
        if ctx.ex.ponto_sobre_app((x, y0 + opcoes[k][1])):
            ctx.parar_com_aviso("A conversa fica embaixo do AutoClicker. Mova o app para o lado.")

        def clicar_agora(antes, my):
            dedo = esperar_dedo(ctx, antes, 0.4)
            clique_seco(ctx)
            self._desvio_y = my - (y0 + opcoes[k][1])
            ctx.registrar(f"Escolha {k + 1}: acendeu e cliquei (desvio {self._desvio_y:+d} px"
                          + ("" if dedo is None else f", dedo {'apareceu' if dedo else 'NÃO apareceu'}") + ").")
            return True

        for volta in range(2):
            ctx.aguardar_jogo()
            # 1) toque direto (com o desvio aprendido)
            my = y0 + opcoes[k][1] + self._desvio_y
            levar_mouse(ctx, x - 160, my)       # do lado da escolha (fora dela)
            ctx.esperar(0.05)
            antes = forma_do_cursor()
            levar_mouse(ctx, x, my)
            for _ in range(4):
                ctx.esperar(0.1)
                acesa, img, leitor = self._qual_acesa(ctx, opcoes)
                if acesa is not None:
                    break
                balancar(ctx)
            if acesa == k:
                if menu and leitor.qual_menu(img, leitor.opcoes(img)) not in (menu, None):
                    ctx.registrar("O menu mudou enquanto eu mirava: não cliquei.")
                    return False
                return clicar_agora(antes, my)
            self._desvio_y = 0                  # o desvio guardado não serviu: mede de novo
            # 2) varredura: de 2 escolhas acima da 1ª até 2 abaixo da última
            topo = y0 + opcoes[0][1] - 2 * passo
            fundo = y0 + opcoes[-1][1] + 2 * passo
            ctx.registrar(f"Escolha {k + 1} não acendeu no toque direto (acesa: "
                          f"{'nenhuma' if acesa is None else acesa + 1}): varrendo a coluna.")
            vistas = []
            meio = max(2, int(passo * 0.38))    # da borda da escolha até perto do meio
            my = topo
            levar_mouse(ctx, x, my)
            while my <= fundo:
                ctx.esperar(0.07)
                acesa, img, leitor = self._qual_acesa(ctx, opcoes)
                vistas.append(acesa)
                if acesa == k:
                    # anda mais um pouco para o meio da escolha, confere e clica
                    m = ctx.ex.mouse
                    m.move(0, meio)
                    my += meio
                    ctx.esperar(0.1)
                    acesa2, img, leitor = self._qual_acesa(ctx, opcoes)
                    if acesa2 != k:
                        m.move(0, -meio)
                        my -= meio
                        ctx.esperar(0.1)
                    agora = leitor.opcoes(img)
                    if (len(agora) != len(opcoes)
                            or (menu and leitor.qual_menu(img, agora) not in (menu, None))):
                        ctx.registrar("O menu mudou enquanto eu mirava: não cliquei.")
                        return False
                    return clicar_agora(None, my)
                d = max(2, passo // 6)
                ctx.ex.mouse.move(0, d)          # anda de verdade (o Roblox vê o movimento)
                my += d
            ctx.registrar(f"Varredura sem acender a escolha {k + 1} (viu: "
                          f"{[v + 1 for v in vistas if v is not None] or 'nada'}).")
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
                caixa = conversa.get("caixa")      # só o Runo tem; o Akio nunca recusa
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
        ctx.registrar(f"{self.nome}: começou (segurar T {segurar:.1f} s, até {max_t} vezes).")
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
        "caixa": ("lv60", "A caixa grande (Lv 60) é a do vídeo."),
        "so_no_jogo": (True, "Não aperta nada se outra janela estiver na frente."),
    }
    dicas = [
        "Pare o personagem entre o Angler Runo e a caixa (Fish Crate), como no vídeo.",
        "Tenha os peixes no inventário: 3 OuwFish, 3 Sea Horse, 3 Coral, 3 OuwFwesh, "
        "1 Clown Fish e 1 Zebra Fish por missão.",
        "Pode começar com a missão já aceita ou sem ela: ele aceita sozinho.",
        "Chat fechado (o T iria para o chat).",
        "Não mexa no mouse: ele clica nas escolhas da conversa.",
    ]
    parametros = [
        {"id": "caixa", "nome": "Qual missão aceitar", "tipo": "escolha", "padrao": "lv60",
         "opcoes": [("lv60", "The Good Catch (Lv 60)"), ("lv45", "Ill fill your crates (Lv 45)")]},
        {"id": "segurar_t", "nome": "Segurar T por até", "tipo": "escolha", "padrao": "8",
         "opcoes": [(v, f"{v} s") for v in ("3", "5", "8", "10", "15")]},
        {"id": "max_t", "nome": "Parar se a conversa não abrir em", "tipo": "escolha",
         "padrao": "4", "opcoes": [(str(n), f"{n} vezes segurando T") for n in (2, 3, 4, 6, 9)]},
        {"id": "so_no_jogo", "nome": "Só agir com o Roblox na frente", "tipo": "bool",
         "padrao": True},
    ]
