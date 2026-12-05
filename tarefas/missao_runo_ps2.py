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


def clicar_roblox(ctx, x, y):
    """Clique que o Roblox aceita nos botões da conversa (corrigido 05/12, vídeo do arthur).

    Antes o mouse era TELEPORTADO para o botão e clicava na hora: o Roblox não percebia o
    mouse em cima (o botão nem ficava branco) e ignorava o clique, então a conversa travava
    no menu. Agora: leva o mouse para perto, ANDA uns pixels até o botão (movimento de
    verdade), espera o botão acender e clica segurando um pouquinho. O mouse fica lá."""
    from tarefas import _botao
    ex = ctx.ex
    x, y = int(x), int(y)
    if ex.ponto_sobre_app((x, y)):
        ctx.parar_com_aviso("O botão do jogo fica embaixo do AutoClicker. Mova o app para o lado.")
    ctx.aguardar_jogo()
    m = ex.mouse
    m.position = (x - 8, y - 4)
    ctx.esperar(0.05)
    for _ in range(4):
        m.move(2, 1)
        ctx.esperar(0.025)
    ctx.esperar(0.12)
    b = _botao("left")
    m.press(b)
    ctx.esperar(0.07)
    m.release(b)
    ctx.esperar(0.05)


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
        """Segura T por até `segundos` (o jogo pede para SEGURAR até a caixa encher). Solta antes
        se a conversa abrir (o HUD some). Devolve True se a conversa abriu."""
        fim = time.perf_counter() + segundos
        ctx.apertar_tecla(self.tecla_interagir)
        try:
            while time.perf_counter() < fim:
                ctx.esperar(min(0.3, max(0.0, fim - time.perf_counter())))
                img, leitor, _, _ = self.olhar(ctx)
                if not leitor.hud_visivel(img):
                    return True
        finally:
            ctx.soltar_tecla(self.tecla_interagir)
        return False

    # ------------------------------------------------------------------ conversa
    def escolher(self, opcoes, conversa):
        """Qual escolha clicar (índice). 2 opções = a 1ª ("The crate is loaded" / entregar)."""
        if len(opcoes) == 2:
            conversa["ultimo"] = "menu2"
            return 0
        caminho = CAMINHO_ACEITAR.get(conversa.get("caixa"), [1])
        if conversa.get("ultimo") == "menu3" and conversa["menus3"] > 0:
            # o mesmo menu continua na tela (o clique anterior não pegou): repete a escolha
            conversa["menus3"] -= 1
        conversa["ultimo"] = "menu3"
        k = conversa["menus3"]
        conversa["menus3"] += 1
        return caminho[k] if k < len(caminho) else 1

    def responder_conversa(self, ctx, img, leitor, x0, y0, conversa):
        """Um passo da conversa. Devolve True se fez alguma coisa."""
        ok = leitor.botao_ok(img)
        if ok:
            ok, x0, y0 = self.confirma(ctx, lambda l, i: l.botao_ok(i), ok)
            if ok:
                conversa["ultimo"] = "ok"
                ctx.status("Aceitando a missão de novo (✓)…")
                ctx.registrar("Conversa: clicou no ✓ (aceitar de novo).")
                self.clicar(ctx, x0, y0, ok)
                ctx.contar()
                conversa["entregas"] += 1
                ctx.esperar(0.9)
                return True
        opcoes = leitor.opcoes(img)
        if opcoes:
            opcoes, x0, y0 = self.confirma(ctx, lambda l, i: l.opcoes(i), opcoes)
            if opcoes:
                k = self.escolher(opcoes, conversa)
                ctx.status(f"Escolhendo a opção {k + 1} de {len(opcoes)}…")
                ctx.registrar(f"Conversa: {len(opcoes)} escolhas, clicou na {k + 1}ª.")
                self.clicar(ctx, x0, y0, opcoes[k])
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
