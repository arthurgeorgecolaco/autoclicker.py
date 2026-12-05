# -*- coding: utf-8 -*-
"""
Ler a conversa com NPC do Project Slayers 2 (usado pelas tarefas de missão).

Medido nos vídeos de 03/12 (Akio) e 04/12 (Runo), jogo em 1920x1008:
  - Caixa de fala escura embaixo, no meio. Enquanto o texto está sendo escrito ou espera um
    clique, aparece um TRIÂNGULO BRANCO (▼) embaixo do texto, no meio (y ~ 0,93 da altura).
  - Escolhas: "pílulas" cinza-escuras (33,33,33) com texto branco, empilhadas à DIREITA da
    caixa (começam ~230 px à direita do meio). A que está com o mouse em cima fica branca.
  - "Take '...' again?": botão VERDE ✓ (41,170,36) e vermelho ✗ logo abaixo da caixa, no meio.
  - Durante a conversa o HUD some, inclusive a barra de vida VERMELHA embaixo à esquerda.

Tudo é medido em proporção à janela do jogo (altura de referência 1008), então serve para
qualquer resolução. As funções recebem uma foto (visao.Imagem) da janela INTEIRA do jogo.
"""

ALTURA_REF = 1008

VERDE_OK = (41, 170, 36)
VERMELHO_X = (114, 21, 32)
VERMELHO_VIDA = (200, 2, 11)


def _perto(c, alvo, tol):
    return abs(c[0] - alvo[0]) <= tol and abs(c[1] - alvo[1]) <= tol and abs(c[2] - alvo[2]) <= tol


class Leitor:
    """Sabe onde olhar numa foto da janela do jogo de largura w e altura h."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.e = h / ALTURA_REF          # escala da interface
        self.cx = w // 2

    def _x(self, dx):
        return int(self.cx + dx * self.e)

    def _y(self, fy):
        return int(self.h * fy)

    # ------------------------------------------------------------------ HUD
    def hud_visivel(self, img):
        """A barra de vida vermelha embaixo à esquerda (some durante a conversa)."""
        y1, y2 = self._y(0.972), self._y(0.984)
        x1, x2 = int(25 * self.e), int(120 * self.e)
        n = tot = 0
        for y in range(y1, y2 + 1, max(1, int(3 * self.e))):
            for x in range(x1, x2, max(1, int(4 * self.e))):
                tot += 1
                r, g, b = img.pixel(x, y)
                if r > 120 and g < 60 and b < 60:
                    n += 1
        return tot > 0 and n >= tot * 0.5

    # ------------------------------------------------------------------ ✓ verde
    def botao_ok(self, img):
        """(x, y) do botão verde ✓ do "Take ... again?", ou None."""
        x1, x2 = self._x(-160), self._x(160)
        y1, y2 = self._y(0.88), min(self.h - 1, self._y(0.995))
        passo = max(1, int(2 * self.e))
        sx = sy = n = 0
        for y in range(y1, y2, passo):
            for x in range(x1, x2, passo):
                if _perto(img.pixel(x, y), VERDE_OK, 35):
                    sx += x
                    sy += y
                    n += 1
        # o botão tem ~55x22 px: em passo 2 são ~300 pontos; exige uma boa parte
        minimo = (55 * 22 * 0.15) * (self.e * self.e) / (passo * passo)
        if n < minimo:
            return None
        gx, gy = sx // n, sy // n
        # confirma: o ✗ vermelho fica logo à direita (~65 px)
        vermelho = 0
        for y in range(gy - int(8 * self.e), gy + int(9 * self.e), passo):
            for x in range(gx + int(40 * self.e), gx + int(90 * self.e), passo):
                if 0 <= x < self.w and 0 <= y < self.h:
                    r, g, b = img.pixel(x, y)
                    if r > 80 and r > 3 * g and r > 2 * b:
                        vermelho += 1
        if vermelho < minimo * 0.3:
            return None
        return gx, gy

    # ------------------------------------------------------------------ escolhas
    def opcoes(self, img):
        """Lista de (x, y) das escolhas (pílulas) de cima para baixo. [] se não há.

        As pílulas têm ~28 px de altura e ficam a cada ~34 px. O texto delas abre "buracos" na
        cor cinza, então em vez de separar pílula por pílula mede a altura da PILHA inteira e
        divide pelo passo de 34 px."""
        e = self.e
        x1, x2 = self._x(240), self._x(345)
        y1, y2 = self._y(0.74), self._y(0.965)
        passo_x = max(1, int(3 * e))
        cols = list(range(x1, min(x2, self.w), passo_x))
        if not cols:
            return []
        n = len(cols)
        tipos = []
        for y in range(y1, min(y2, self.h)):
            cinza = branco = neutro = 0
            for x in cols:
                r, g, b = img.pixel(x, y)
                if max(r, g, b) - min(r, g, b) <= 8 and r >= 22:
                    neutro += 1
                    if r <= 46:
                        cinza += 1
                    elif r >= 215:
                        branco += 1
            if cinza >= n * 0.25 and neutro >= n * 0.8:
                tipos.append((y, "c"))
            elif branco >= n * 0.3 and neutro >= n * 0.6:
                tipos.append((y, "b"))
        if not tipos:
            return []
        # pilhas: linhas marcadas com buracos de até 10 px
        buraco = max(2, int(10 * e))
        pilhas, atual = [], None
        for y, t in tipos:
            if atual and y - atual[1] <= buraco:
                atual[1] = y
                atual[2] += t == "c"
            else:
                if atual:
                    pilhas.append(atual)
                atual = [y, y, int(t == "c")]
        pilhas.append(atual)
        passo, alt = 34 * e, 28 * e
        for topo, fundo, n_cinza in pilhas:
            altura = fundo - topo + 1
            qtd = round((altura + passo - alt) / passo)
            if qtd < 2 or qtd > 5 or n_cinza < 8 * e:
                continue
            if abs(altura - (alt + (qtd - 1) * passo)) > 9 * e:
                continue
            xc = self._x(290)
            return [(xc, int(topo + alt / 2 + k * passo)) for k in range(qtd)]
        return []

    def pilula_branca(self, img):
        """y do centro da escolha que está BRANCA (o mouse está em cima dela), ou None.
        O arthur (05/12): "quando a fala fica branca ela consegue ser clicada"."""
        e = self.e
        x1, x2 = self._x(250), self._x(335)
        y1, y2 = self._y(0.74), self._y(0.965)
        cols = list(range(x1, min(x2, self.w), max(1, int(3 * e))))
        if not cols:
            return None
        linhas = []
        for y in range(y1, min(y2, self.h)):
            n = sum(1 for x in cols if min(img.pixel(x, y)) >= 205)
            if n >= len(cols) * 0.3:
                linhas.append(y)
        if not linhas:
            return None
        # maior bloco de linhas brancas (o texto escuro abre buracos de poucos px)
        blocos, atual = [], [linhas[0], linhas[0]]
        for y in linhas[1:]:
            if y - atual[1] <= max(2, int(8 * e)):
                atual[1] = y
            else:
                blocos.append(atual)
                atual = [y, y]
        blocos.append(atual)
        bons = [b for b in blocos if 14 * e <= b[1] - b[0] + 1 <= 36 * e]
        if not bons:
            return None
        b = max(bons, key=lambda b: b[1] - b[0])
        return (b[0] + b[1]) // 2

    # ------------------------------------------------------------------ ▼ branco
    def seta_continuar(self, img):
        """(x, y) do triângulo branco ▼ embaixo do texto (falta clicar para continuar), ou None."""
        x1, x2 = self._x(-14), self._x(15)
        y1, y2 = self._y(0.895), self._y(0.975)
        larguras = []
        for y in range(y1, min(y2, self.h)):
            n = 0
            for x in range(x1, x2):
                r, g, b = img.pixel(x, y)
                if r >= 205 and g >= 205 and b >= 205:
                    n += 1
            larguras.append((y, n))
        com = [(y, n) for y, n in larguras if n > 0]
        if not com:
            return None
        # pega o primeiro grupo de linhas seguidas com branco
        grupo = [com[0]]
        for y, n in com[1:]:
            if y == grupo[-1][0] + 1:
                grupo.append((y, n))
            else:
                break
        altura = len(grupo)
        topo = max(n for _, n in grupo[:3])
        fundo = grupo[-1][1]
        if not (6 * self.e <= altura <= 20 * self.e):
            return None
        if topo < 10 * self.e or fundo > topo * 0.5:
            return None        # não afina para baixo: não é o ▼
        return self.cx, (grupo[0][0] + grupo[-1][0]) // 2

    def conversa_aberta(self, img):
        return bool(self.botao_ok(img) or self.opcoes(img) or self.seta_continuar(img))
