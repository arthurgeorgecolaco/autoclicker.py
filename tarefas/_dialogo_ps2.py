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

    def largura_nome_missao(self, img, ok):
        """Largura (px da tela de referência) do NOME AMARELO da missão no "Take '...' again?",
        que fica acima do ✓. Medido no vídeo de 06/12: "The Good Catch" ~106-117,
        "The Deep Catch" (Akio) ~116, "The Morning Haul" (Lv 45) ~123-131. 0 = não achou."""
        e = self.e
        gx, gy = ok
        x1, x2 = max(0, int(self.cx - 160 * e)), min(self.w - 1, int(self.cx + 160 * e))
        y1, y2 = max(0, int(gy - 60 * e)), max(0, int(gy - 30 * e))
        esq = dir_ = None
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                r, g, b = img.pixel(x, y)
                if r > 200 and 130 < g < 200 and b < 90:
                    if esq is None or x < esq:
                        esq = x
                    if dir_ is None or x > dir_:
                        dir_ = x
        if esq is None:
            return 0
        return round((dir_ - esq) / e)

    # ------------------------------------------------------------------ lista de missões
    def linhas_verdes(self, img):
        """Quantas linhas VERDES (riscadas = feitas) há na lista de missões à esquerda.
        Vídeo do Akio (03/12): "Crustadon stocked 5/5", "Krathulon stocked 5/5" e
        "Clown Fish stocked 12/12" ficam verdes (~65,135,65) quando a carroça recebe tudo.
        3 linhas verdes = carroça cheia."""
        e = self.e
        x2 = int(self.w * 0.25)
        passo = max(1, int(2 * e))
        linhas = []
        for y in range(int(self.h * 0.25), int(self.h * 0.88)):
            n = 0
            for x in range(0, x2, passo):
                r, g, b = img.pixel(x, y)
                if 110 <= g <= 175 and 35 <= r <= 100 and 35 <= b <= 100 and g - r >= 40 and g - b >= 35:
                    n += 1
            if n >= 8 * e / passo:
                linhas.append(y)
        faixas = []
        for y in linhas:
            if faixas and y - faixas[-1][1] <= max(2, int(4 * e)):
                faixas[-1][1] = y
            else:
                faixas.append([y, y])
        return sum(1 for a, b in faixas if 5 * e <= b - a + 1 <= 22 * e)

    # ------------------------------------------------------------------ aviso do T
    def aviso_t(self, img):
        """(x, y, largura_do_nome) do aviso de interagir do jogo (bolinha/losango BRANCO com
        o T escuro e, à direita, o balão com o nome: "Shrine Messenger Akio", "Gate Stores"),
        ou None. Vídeos de 03/12 e 08/12. O nome diz QUEM está perto: Akio ~190 px de texto,
        Gate Stores ~110."""
        e = self.e
        passo = max(2, int(3 * e))
        x1, x2 = int(self.w * 0.15), int(self.w * 0.85)
        y1, y2 = int(self.h * 0.12), int(self.h * 0.92)
        brancos = set()
        for y in range(y1, y2, passo):
            for x in range(x1, x2, passo):
                r, g, b = img.pixel(x, y)
                if r >= 230 and g >= 230 and b >= 230:
                    brancos.add((x // passo, y // passo))
        vistos = set()
        for c in brancos:
            if c in vistos:
                continue
            pilha, blob = [c], []
            vistos.add(c)
            while pilha:
                a = pilha.pop()
                blob.append(a)
                for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    v = (a[0] + d[0], a[1] + d[1])
                    if v in brancos and v not in vistos:
                        vistos.add(v)
                        pilha.append(v)
            xs = [a[0] for a in blob]
            ys = [a[1] for a in blob]
            bw = (max(xs) - min(xs) + 1) * passo
            bh = (max(ys) - min(ys) + 1) * passo
            if not (24 * e <= bw <= 80 * e and 24 * e <= bh <= 80 * e and 0.7 <= bw / bh <= 1.4):
                continue
            if len(blob) * passo * passo < bw * bh * 0.6:
                continue
            cx = (min(xs) + max(xs) + 1) * passo // 2
            cy = (min(ys) + max(ys) + 1) * passo // 2
            # o T no meio é escuro
            r0 = max(2, int(bw * 0.12))
            if not any(max(img.pixel(cx + dx, cy + dy)) < 110
                       for dx in range(-r0, r0 + 1, 2) for dy in range(-r0, r0 + 1, 2)):
                continue
            # balão com texto branco à direita
            ini = cx + int(bw / 2 + 6 * e)
            colunas = []
            for x in range(ini, min(self.w - 1, ini + int(260 * e)), max(1, int(e))):
                if any(min(img.pixel(x, yy)) >= 200
                       for yy in range(max(0, cy - int(10 * e)), min(self.h, cy + int(6 * e)), max(1, int(2 * e)))):
                    colunas.append(x)
            if len(colunas) < 25 * e / max(1, int(e)):
                continue
            return cx, cy, round((max(colunas) - min(colunas)) / e)
        return None

    # ------------------------------------------------------------------ placa da carroça
    def placa_missao(self, img):
        """(x, y, largura) da placa "The Deep Catch" em cima da carroça do Akio, ou None.
        Vídeo de 08/12: caixinha escura com o título claro e TRÊS barras horizontais finas,
        do mesmo tamanho e igualmente espaçadas (Crustadon / Krathulon / Clown Fish). De longe
        e à noite a placa fica apagada, mas as 3 barras seguem visíveis (~+35 de brilho)."""
        w, h = self.w, self.h
        d = img.dados
        y1, y2 = max(5, int(h * 0.06)), min(h - 6, int(h * 0.80))
        # só o meio da tela: nas laterais ficam a lista de missões e a de jogadores, que
        # também têm linhas finas (dia 08/12 a lista enganou o leitor)
        xa, xb = int(w * 0.12), int(w * 0.88)
        segs = {}                       # y -> lista de (x0, x1, brilho)
        for y in range(y1, y2):
            off = y * w * 4
            g0 = d[off + 1: off + w * 4: 8]          # canal G, a cada 2 px
            ga = d[off - 4 * w * 4 + 1: off - 3 * w * 4: 8]
            gb = d[off + 4 * w * 4 + 1: off + 5 * w * 4: 8]
            # "linha fina mais clara que em cima e embaixo"
            g = bytes(min(255, max(0, v - max(a, b) + 100)) if v - max(a, b) >= 12 else 0
                      for v, a, b in zip(g0, ga, gb))
            n = len(g)
            i = 0
            lista = []
            while i < n:
                if g[i]:
                    j = i
                    soma = 0
                    while j + 1 < n and g[j + 1] and abs(g0[j + 1] - g0[j]) <= 14:
                        j += 1
                        soma += g[j]
                    comp = j - i + 1
                    if 10 <= comp <= 150 and xa <= (i + j) <= xb:
                        lista.append((i * 2, j * 2, sum(g0[i:j + 1]) // comp))
                    i = j + 1
                else:
                    i += 1
            if lista:
                segs[y] = lista

        def escuro_entre(ya, yb, x0, x1, ref):
            y = (ya + yb) // 2
            off = y * w * 4
            g = d[off + 1 + x0 * 4: off + 1 + x1 * 4: 8]
            return g and sum(g) / len(g) < ref - 15

        for ya, la in segs.items():
            for x0, x1, br in la:
                comp = x1 - x0
                for esp in range(5, 41):
                    ok = True
                    for k in (1, 2):
                        achou = False
                        for dy in (-1, 0, 1):
                            for bx0, bx1, bb in segs.get(ya + k * esp + dy, ()):
                                if abs(bx0 - x0) <= comp * 0.12 + 3 and abs(bx1 - x1) <= comp * 0.12 + 3:
                                    achou = True
                                    break
                            if achou:
                                break
                        if not achou:
                            ok = False
                            break
                    if not ok:
                        continue
                    if not (escuro_entre(ya, ya + esp, x0, x1, br)
                            and escuro_entre(ya + esp, ya + 2 * esp, x0, x1, br)):
                        continue
                    if not (2.5 <= comp / esp <= 8):
                        continue
                    # título claro acima da 1ª barra
                    topo = max(0, ya - int(esp * 1.6))
                    claro = 0
                    for y in range(topo, ya - 2):
                        off = y * w * 4
                        g = d[off + 1 + x0 * 4: off + 1 + x1 * 4: 4]
                        if g and max(g) >= br + 40:
                            claro += 1
                    if claro >= 2:
                        return (x0 + x1) // 2, ya + esp, comp
        return None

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

    def larguras(self, img, opcoes):
        """Largura do TEXTO de cada escolha (px da tela de referência). Cada texto tem um
        tamanho, então isso diz QUAL menu está aberto, sem ler as letras. Mede o texto branco
        (o chão escuro atrás pode ter a mesma cor da pílula, o texto branco não). Na escolha
        acesa (pílula branca, texto escuro) mede a pílula branca e desconta a borda."""
        e = self.e
        cx = self._x(290)
        # só perto das escolhas: mais à esquerda fica o texto da fala, que também é branco
        x1, x2 = max(0, int(cx - 125 * e)), min(self.w - 1, int(cx + 125 * e))
        saida = []
        for _, y in opcoes:
            ys = range(max(0, int(y - 7 * e)), min(self.h, int(y + 7 * e) + 1), max(1, int(e)))
            # pílula acesa? (linha do meio quase toda branca em volta do centro)
            meio = [img.pixel(x, int(y - 7 * e)) for x in range(int(cx - 20 * e), int(cx + 20 * e))]
            if sum(1 for c in meio if min(c) >= 205) >= len(meio) * 0.8:
                yy = int(y - 7 * e)
                l = r = cx
                while l > x1 and min(img.pixel(l - 1, yy)) >= 190:
                    l -= 1
                while r < x2 and min(img.pixel(r + 1, yy)) >= 190:
                    r += 1
                run = round((r - l) / e)
                # a pílula tem largura MÍNIMA (~125-135 px): texto curto = pílula mínima
                saida.append(80 if run <= 136 else run - 30)   # pílula = texto + ~30 px
                continue
            esq, dir_ = None, None
            for x in range(x1, x2):
                for yy in ys:
                    if min(img.pixel(x, yy)) >= 200:
                        esq = x
                        break
                if esq is not None:
                    break
            for x in range(x2, x1, -1):
                for yy in ys:
                    if min(img.pixel(x, yy)) >= 200:
                        dir_ = x
                        break
                if dir_ is not None:
                    break
            saida.append(round((dir_ - esq) / e) if esq is not None else 0)
        return saida

    def qual_menu(self, img, opcoes):
        """Qual menu de 3 escolhas do Runo está aberto, pela largura do texto da 1ª escolha
        (medido nos vídeos de 04 e 05/12, px da tela de referência):
             "A better rod"            ~80  -> menu "A" (A better rod / The crate / Close)
             "Anything bigger?"        ~115 -> menu "B" (... / Ill fill your crates(Lv 45) / Close)
             "And bigger than that?"   ~148 -> menu "C" (... / Ill land the good catch(Lv 60) / Close)
        None = não deu para ter certeza (olhe de novo)."""
        if len(opcoes) != 3:
            return None
        w1 = self.larguras(img, opcoes[:1])[0]
        if 55 <= w1 <= 97:
            return "A"
        if 102 <= w1 <= 132:
            return "B"
        if 137 <= w1 <= 175:
            return "C"
        return None

    def brilhos(self, img, opcoes):
        """Quão clara está cada escolha (média do canal mais escuro na faixa da pílula).
        Vídeo do arthur (06/12): com o mouse em cima a pílula clareia AOS POUCOS (cinza ->
        cinza claro -> branca em ~0,3 s). Comparar com o brilho de antes mostra qual escolha
        o mouse pegou já no começo, antes de ficar toda branca."""
        e = self.e
        xs = range(self._x(250), min(self.w - 1, self._x(335)), max(1, int(3 * e)))
        saida = []
        for _, y in opcoes:
            ys = range(max(0, int(y - 9 * e)), min(self.h, int(y + 9 * e) + 1), max(1, int(2 * e)))
            v = [min(img.pixel(x, yy)) for yy in ys for x in xs]
            saida.append(sum(v) / len(v) if v else 0)
        return saida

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
