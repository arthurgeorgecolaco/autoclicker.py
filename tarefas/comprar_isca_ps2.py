# -*- coding: utf-8 -*-
"""
Comprar isca no Baitmonger Nori (Project Slayers 2), várias vezes seguidas.

Feito com o vídeo de 05/12/2026:
    1. Na conversa com o Nori ("Bait for every depth. Take your pick.") aparece a loja de iscas
       acima da caixa de fala e 3 escolhas: "Buy the selection / What's the Golden Tent / Farewell".
    2. Clicar na isca seleciona ela (borda branca, "1" e o botão "Max" no MEIO do quadrinho).
       Clicar no Max muda para 99.
    3. "Buy the selection" -> "99 piece(s) then. That will be $971 for the lot. Deal?" ->
       "Deal" -> "Thanks for the business!" -> "Buy more" -> volta para a loja.

O lugar da isca é ensinado uma vez (alvo do tipo ponto): com a isca selecionada, clique em
cima do "Max". O resto (escolhas, falas) é lido sozinho pela tela (veja _dialogo_ps2.py).
"""

import json
import time

from tarefas import PASTA_DADOS

from tarefas.missao_runo_ps2 import MissaoDeEntrega, clicar_roblox


class ComprarIsca(MissaoDeEntrega):
    id = "comprar_isca_ps2"
    nome = "Comprar isca (Baitmonger Nori)"
    jogo = "Project Slayers 2"
    descricao = ("Compra 99 iscas de cada vez no Baitmonger Nori e repete (Buy more). "
                 "Ensine uma vez onde fica o Max da isca que você quer.")
    unidade = "compras"
    alvos = []
    sem_alvos = ("Nada para ensinar aqui: na 1ª vez, ao iniciar, ele pede para você deixar o "
                 "mouse em cima do Max da isca por 5 segundos.")
    recomendado = {
        "compras": ("0", "Compra até o dinheiro acabar ou você parar."),
        "so_no_jogo": (True, "Não aperta nada se outra janela estiver na frente."),
    }
    dicas = [
        "Pare o personagem na frente do Baitmonger Nori.",
        "Na 1ª vez: abra a loja, clique na isca (aparece o Max), aperte Iniciar e deixe o "
        "mouse parado em cima do Max até a contagem acabar.",
        "Não mexa a câmera nem o tamanho da janela depois de ensinar (a loja muda de lugar).",
        "Pode começar com a conversa aberta ou fechada (ele aperta T para falar com o Nori).",
        "Chat fechado (o T iria para o chat).",
    ]
    parametros = [
        {"id": "marcar", "nome": "Marcar o Max de novo", "tipo": "bool", "padrao": False},
        {"id": "compras", "nome": "Quantas compras de 99", "tipo": "escolha", "padrao": "0",
         "opcoes": [("0", "Sem limite")] + [(str(n), f"{n} vezes") for n in (1, 2, 3, 5, 10, 20, 50)]},
        {"id": "so_no_jogo", "nome": "Só agir com o Roblox na frente", "tipo": "bool",
         "padrao": True},
    ]

    def arquivo(self):
        return PASTA_DADOS / f"{self.id}_max.json"

    def ponto_max(self, ctx):
        """Onde fica o Max. Na 1ª vez (ou com "Marcar o Max de novo") pega a posição do mouse
        depois de uma contagem de 5 s, com a pessoa segurando o mouse em cima do Max."""
        if not ctx.ajustes.get("marcar"):
            try:
                x, y = json.loads(self.arquivo().read_text(encoding="utf-8"))["max"]
                return int(x), int(y)
            except (OSError, ValueError, KeyError, TypeError):
                pass
        for falta in range(5, 0, -1):
            ctx.status(f"MARCAR O MAX: no jogo, clique na isca e deixe o mouse PARADO em cima "
                       f"do botão Max ({falta} s)…", diario=False)
            ctx.esperar(1)
        x, y = (int(v) for v in ctx.ex.mouse.position)
        if ctx.ex.ponto_sobre_app((x, y)):
            ctx.parar_com_aviso("O mouse estava em cima do AutoClicker, não do Max. "
                                "Inicie de novo e leve o mouse até o Max do jogo.")
        PASTA_DADOS.mkdir(parents=True, exist_ok=True)
        self.arquivo().write_text(json.dumps({"max": [x, y]}), encoding="utf-8")
        ctx.registrar(f"Max marcado em ({x}, {y}).")
        return x, y

    def executar(self, ctx):
        limite = int(ctx.ajustes.get("compras", "0"))
        ix, iy = self.ponto_max(ctx)
        estado = {"comprando": False}     # True depois do "Buy the selection" (próximo 2 = Deal)
        feitas = 0
        tentativas_t = 0
        parado_desde = None
        mesmo_menu = 0
        ctx.registrar(f"{self.nome}: começou (limite {limite or 'nenhum'}).")
        while True:
            ctx.aguardar_jogo()
            img, leitor, x0, y0 = self.olhar(ctx)
            if leitor.hud_visivel(img):
                if tentativas_t >= 4:
                    ctx.parar_com_aviso("Segurei T 4 vezes e o Nori não respondeu. "
                                        "Pare o personagem na frente dele. Compras: " + str(feitas))
                tentativas_t += 1
                ctx.status(f"Chamando o Nori (T, vez {tentativas_t} de 4)…")
                if not self.segurar_t(ctx, 2):
                    ctx.esperar(0.4)
                continue
            tentativas_t = 0
            opcoes = leitor.opcoes(img)
            if opcoes:
                opcoes, x0, y0 = self.confirma(ctx, lambda l, i: l.opcoes(i), opcoes)
            if opcoes and len(opcoes) == 3:
                # a loja: escolhe a isca, aperta Max e "Buy the selection"
                if limite and feitas >= limite:
                    ctx.registrar(f"Fez as {feitas} compras pedidas: fechando (Farewell).")
                    self.clicar_escolha(ctx, x0, y0, opcoes, 2)
                    ctx.esperar(0.8)
                    return
                mesmo_menu += 1
                if mesmo_menu > 6:
                    ctx.parar_com_aviso("A loja não sai do lugar depois de 6 tentativas de compra. "
                                        "Acabou o dinheiro ou a isca mudou de lugar (ensine de novo). "
                                        "Compras: " + str(feitas))
                ctx.status("Escolhendo a isca e apertando Max…")
                clicar_roblox(ctx, ix, iy)          # 1º clique seleciona a isca
                ctx.esperar(0.4)
                clicar_roblox(ctx, ix, iy)          # 2º clique é no Max (99)
                ctx.esperar(0.4)
                ctx.status("Buy the selection…")
                self.clicar_escolha(ctx, x0, y0, opcoes, 0)
                estado["comprando"] = True
                ctx.esperar(0.9)
                parado_desde = None
                continue
            if opcoes and len(opcoes) == 2:
                # "Deal / Let me look again" ou "Buy more / Close": os dois são a 1ª
                self.clicar_escolha(ctx, x0, y0, opcoes, 0)
                if estado["comprando"]:
                    estado["comprando"] = False
                    feitas += 1
                    mesmo_menu = 0
                    ctx.contar()
                    ctx.registrar(f"Compra {feitas}: Deal.")
                    ctx.status(f"Compra {feitas} feita (Deal).")
                else:
                    ctx.status("Buy more…")
                ctx.esperar(0.9)
                parado_desde = None
                continue
            seta = leitor.seta_continuar(img)
            if seta:
                ctx.status("Passando a fala…")
                self.clicar(ctx, x0, y0, (seta[0], int(leitor.h * 0.86)))
                ctx.esperar(0.45)
                parado_desde = None
                continue
            agora = time.perf_counter()
            if parado_desde is None:
                parado_desde = agora
            elif agora - parado_desde > 30:
                ctx.parar_com_aviso("A conversa com o Nori ficou parada 30 s. Confira o jogo. "
                                    "Compras: " + str(feitas))
            ctx.status("Esperando a conversa…")
            ctx.esperar(0.2)
