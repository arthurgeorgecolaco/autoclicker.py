# -*- coding: utf-8 -*-
"""
AutoClicker para Windows
========================
Clica com o mouse ou aperta uma tecla automaticamente, na velocidade que você escolher.

Como rodar (resumo):
    python -m pip install pynput
    python autoclicker.py

Atalhos globais (funcionam mesmo com outra janela em foco):
    F6  -> iniciar / pausar / continuar
    Esc -> parar
Os dois atalhos podem ser trocados na própria janela.
"""

import ctypes
import json
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

try:
    from pynput import keyboard, mouse
except ImportError:
    print("A biblioteca pynput não está instalada.")
    print("Rode no terminal:  python -m pip install pynput")
    sys.exit(1)


# =====================================================================
# CONFIGURAÇÕES (você pode mudar estes valores)
# =====================================================================
MAX_CPS = 50               # limite de segurança: no máximo 50 ações por segundo
MIN_CPS = 0.1              # mínimo: 1 ação a cada 10 segundos
MAX_INTERVALO_MS = 600_000  # intervalo máximo: 10 minutos
CONTAGEM_SEGUNDOS = 3      # contagem regressiva antes de começar

# Valores usados na primeira vez que o programa abre.
# Depois disso, ele lembra o que você escolheu (no ARQUIVO_CONFIG).
PADRAO = {
    "modo": "mouse",           # "mouse" ou "teclado"
    "botao": "esquerdo",       # "esquerdo", "direito" ou "meio"
    "duplo": False,            # True = clique duplo
    "tecla": "space",          # tecla pressionada no modo teclado
    "unidade": "cps",          # "cps" (por segundo) ou "ms" (intervalo)
    "cps": 10.0,
    "intervalo_ms": 100,
    "infinito": True,          # True = repete até você parar
    "repeticoes": 100,         # usado quando infinito = False
    "atalho_alternar": "f6",   # iniciar / pausar
    "atalho_parar": "esc",     # parar
    "no_topo": True,           # manter a janela por cima das outras
}

ARQUIVO_CONFIG = Path.home() / ".autoclicker_config.json"


# =====================================================================
# APARÊNCIA (cores e fontes)
# =====================================================================
COR = {
    "fundo": "#0e1116",
    "cartao": "#161a22",
    "campo": "#1f2531",
    "campo_hover": "#283042",
    "borda": "#2a3140",
    "texto": "#e9ecf2",
    "suave": "#8a93a6",
    "fraco": "#566074",
    "destaque": "#4f8cff",
    "destaque_hover": "#6c9fff",
    "verde": "#22c55e",
    "amarelo": "#f5a524",
    "amarelo_hover": "#f7b84a",
    "vermelho": "#ef4444",
    "vermelho_hover": "#f36a6a",
    "escuro": "#101318",
}
FAMILIA = "Segoe UI" if sys.platform == "win32" else "Helvetica"
ESCALA = 1.0  # ajustado ao iniciar, conforme o zoom da tela (125%, 150%...)


def fonte(tamanho, peso="normal"):
    return (FAMILIA, tamanho, peso)


def px(n):
    """Converte medidas em pixels de acordo com o zoom da tela."""
    return int(round(n * ESCALA))


# =====================================================================
# TECLAS: converter entre o objeto do pynput e um texto salvável
# =====================================================================
NOMES_TECLAS = {
    "space": "Espaço", "enter": "Enter", "esc": "Esc", "tab": "Tab",
    "backspace": "Backspace", "delete": "Delete", "caps_lock": "Caps Lock",
    "shift": "Shift", "shift_r": "Shift dir.", "ctrl_l": "Ctrl", "ctrl_r": "Ctrl dir.",
    "alt_l": "Alt", "alt_gr": "AltGr", "cmd": "Windows",
    "up": "↑", "down": "↓", "left": "←", "right": "→",
    "page_up": "Page Up", "page_down": "Page Down", "home": "Home", "end": "End",
    "insert": "Insert",
}


def tecla_para_texto(key):
    """Transforma a tecla recebida do pynput em texto (ex.: 'f6', 'a', 'space')."""
    if isinstance(key, keyboard.Key):
        return key.name
    char = getattr(key, "char", None)
    if char and char.isprintable():
        return char.lower()
    vk = getattr(key, "vk", None)
    if vk is not None:
        return f"vk:{vk}"
    return None


def texto_para_tecla(texto):
    """Faz o caminho inverso: texto -> tecla que o pynput sabe apertar."""
    if texto in keyboard.Key.__members__:
        return keyboard.Key[texto]
    if texto.startswith("vk:"):
        return keyboard.KeyCode.from_vk(int(texto[3:]))
    return keyboard.KeyCode.from_char(texto)


def nome_amigavel(texto):
    if texto in NOMES_TECLAS:
        return NOMES_TECLAS[texto]
    if texto.startswith("vk:"):
        return f"Tecla {texto[3:]}"
    return texto.upper()


def formatar_numero(v):
    """10.0 -> '10'   2.5 -> '2,5'"""
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}".replace(".", ",")


# =====================================================================
# CONFIGURAÇÃO SALVA (lembra suas escolhas entre um uso e outro)
# =====================================================================
def carregar_config():
    cfg = dict(PADRAO)
    try:
        salvo = json.loads(ARQUIVO_CONFIG.read_text(encoding="utf-8"))
        cfg.update({k: v for k, v in salvo.items() if k in PADRAO})
    except (OSError, ValueError):
        pass  # primeira vez ou arquivo corrompido: usa o padrão
    return cfg


def salvar_config(cfg):
    try:
        ARQUIVO_CONFIG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except OSError:
        pass  # não conseguir salvar não deve travar o programa


# =====================================================================
# EXECUTOR: faz os cliques numa thread separada (a janela não trava)
# =====================================================================
class Executor:
    def __init__(self):
        self.mouse = mouse.Controller()
        self.teclado = keyboard.Controller()
        self.contagem = 0
        self.concluido = False
        self.erro = None
        self.cursor_bloqueado = False
        self.area_proibida = None  # retângulo da janela do app (não clicar nela)
        self._parar = threading.Event()
        self._ativo = threading.Event()
        self._thread = None

    def iniciar(self, acao, intervalo, limite, usa_mouse):
        self.parar()
        self.contagem, self.concluido, self.erro = 0, False, None
        self._parar.clear()
        self._ativo.set()
        self._thread = threading.Thread(
            target=self._laco, args=(acao, intervalo, limite, usa_mouse), daemon=True)
        self._thread.start()

    def pausar(self):
        self._ativo.clear()

    def continuar(self):
        self._ativo.set()

    def parar(self):
        self._parar.set()
        self._ativo.set()  # acorda a thread se ela estiver pausada
        if self._thread:
            self._thread.join(timeout=1)
        self._thread = None
        self.cursor_bloqueado = False

    def _cursor_sobre_app(self):
        area = self.area_proibida
        if not area:
            return False
        x, y = self.mouse.position
        return area[0] <= x <= area[2] and area[1] <= y <= area[3]

    def _esperar(self, segundos):
        """Espera em pedacinhos, para responder rápido a 'parar' e 'pausar'."""
        fim = time.perf_counter() + segundos
        while not self._parar.is_set() and self._ativo.is_set():
            resta = fim - time.perf_counter()
            if resta <= 0:
                return
            self._parar.wait(min(resta, 0.05))

    def _laco(self, acao, intervalo, limite, usa_mouse):
        proximo = time.perf_counter()
        while not self._parar.is_set():
            if not self._ativo.is_set():          # pausado
                self._ativo.wait(0.1)
                proximo = time.perf_counter()
                continue
            if usa_mouse and self._cursor_sobre_app():
                self.cursor_bloqueado = True      # não clica na própria janela
                self._parar.wait(0.1)
                proximo = time.perf_counter()
                continue
            self.cursor_bloqueado = False
            try:
                acao()
            except Exception as e:  # ex.: tecla inválida
                self.erro = str(e)
                return
            self.contagem += 1
            if limite and self.contagem >= limite:
                self.concluido = True
                return
            # Agenda o próximo clique a partir do horário previsto (evita "atrasar" aos poucos)
            proximo += intervalo
            espera = proximo - time.perf_counter()
            if espera > 0:
                self._esperar(espera)
            else:
                proximo = time.perf_counter()


# =====================================================================
# COMPONENTES VISUAIS (botões, seletor segmentado e interruptor)
# =====================================================================
ESTILOS_BOTAO = {
    # estilo: (fundo, fundo ao passar o mouse, cor do texto)
    "primario": (COR["destaque"], COR["destaque_hover"], "#ffffff"),
    "aviso": (COR["amarelo"], COR["amarelo_hover"], COR["escuro"]),
    "perigo": (COR["vermelho"], COR["vermelho_hover"], "#ffffff"),
    "secundario": (COR["campo"], COR["campo_hover"], COR["texto"]),
    "chip": (COR["campo"], COR["campo_hover"], COR["texto"]),
    "chip_ativo": (COR["destaque"], COR["destaque"], "#ffffff"),
}


class Botao(tk.Label):
    """Botão plano com efeito ao passar o mouse e estado desabilitado."""

    def __init__(self, pai, texto, comando, estilo="secundario", tamanho=10, **kw):
        super().__init__(pai, text=texto, font=fonte(tamanho, "bold"), **kw)
        self.comando = comando
        self.estilo = estilo
        self.habilitado = True
        self._dentro = False
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonRelease-1>", self._clique)
        self._pintar()

    def _hover(self, dentro):
        self._dentro = dentro
        self._pintar()

    def _clique(self, e):
        dentro = 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()
        if self.habilitado and dentro and self.comando:
            self.comando()

    def _pintar(self):
        if not self.habilitado:
            self.config(bg=COR["campo"], fg=COR["fraco"], cursor="arrow")
            return
        fundo, hover, texto = ESTILOS_BOTAO[self.estilo]
        self.config(bg=hover if self._dentro else fundo, fg=texto, cursor="hand2")

    def atualizar(self, texto=None, estilo=None, habilitado=None):
        if texto is not None:
            self.config(text=texto)
        if estilo is not None:
            self.estilo = estilo
        if habilitado is not None:
            self.habilitado = habilitado
        self._pintar()


class Segmentado(tk.Frame):
    """Seletor de opções lado a lado (tipo 'abas')."""

    def __init__(self, pai, opcoes, variavel, ao_mudar=None):
        super().__init__(pai, bg=COR["campo"], padx=px(3), pady=px(3))
        self.var = variavel
        self.ao_mudar = ao_mudar
        self.habilitado = True
        self.itens = {}
        for i, (chave, rotulo) in enumerate(opcoes):
            lbl = tk.Label(self, text=rotulo, font=fonte(9, "bold"), padx=px(10), pady=px(6))
            lbl.grid(row=0, column=i, sticky="nsew")
            self.columnconfigure(i, weight=1, uniform="seg")
            lbl.bind("<Button-1>", lambda e, c=chave: self._escolher(c))
            lbl.bind("<Enter>", lambda e, c=chave: self._pintar(c))
            lbl.bind("<Leave>", lambda e: self._pintar())
            self.itens[chave] = lbl
        variavel.trace_add("write", lambda *a: self._pintar())
        self._pintar()

    def _escolher(self, chave):
        if not self.habilitado or self.var.get() == chave:
            return
        self.var.set(chave)
        if self.ao_mudar:
            self.ao_mudar(chave)

    def _pintar(self, hover=None):
        for chave, lbl in self.itens.items():
            if chave == self.var.get():
                fundo = COR["destaque"] if self.habilitado else COR["borda"]
                texto = "#ffffff" if self.habilitado else COR["suave"]
            elif chave == hover and self.habilitado:
                fundo, texto = COR["campo_hover"], COR["texto"]
            else:
                fundo = COR["campo"]
                texto = COR["suave"] if self.habilitado else COR["fraco"]
            lbl.config(bg=fundo, fg=texto, cursor="hand2" if self.habilitado else "arrow")

    def set_enabled(self, ligado):
        self.habilitado = ligado
        self._pintar()


class Interruptor(tk.Canvas):
    """Chave liga/desliga (estilo celular)."""

    def __init__(self, pai, variavel, ao_mudar=None, fundo=None):
        self.w, self.h = px(40), px(22)
        super().__init__(pai, width=self.w, height=self.h, bg=fundo or COR["cartao"],
                         highlightthickness=0, cursor="hand2")
        self.var = variavel
        self.ao_mudar = ao_mudar
        self.habilitado = True
        self.bind("<Button-1>", self._clique)
        variavel.trace_add("write", lambda *a: self._desenhar())
        self._desenhar()

    def _clique(self, e):
        if not self.habilitado:
            return
        self.var.set(not self.var.get())
        if self.ao_mudar:
            self.ao_mudar()

    def _desenhar(self):
        self.delete("all")
        ligado = bool(self.var.get())
        if not self.habilitado:
            cor = COR["borda"]
        else:
            cor = COR["destaque"] if ligado else COR["fraco"]
        w, h, r = self.w, self.h, self.h / 2
        self.create_oval(0, 0, h, h, fill=cor, outline="")
        self.create_oval(w - h, 0, w, h, fill=cor, outline="")
        self.create_rectangle(r, 0, w - r, h, fill=cor, outline="")
        m = px(3)
        cx = w - r if ligado else r
        self.create_oval(cx - r + m, m, cx + r - m, h - m, fill="#ffffff", outline="")
        self.config(cursor="hand2" if self.habilitado else "arrow")

    def set_enabled(self, ligado):
        self.habilitado = ligado
        self._desenhar()


class Deslizante(tk.Canvas):
    """Barra deslizante com trilho arredondado e bolinha (substitui o slider padrão)."""

    def __init__(self, pai, ao_mover):
        self.h = px(22)
        super().__init__(pai, height=self.h, bg=COR["cartao"], highlightthickness=0, cursor="hand2")
        self.ao_mover = ao_mover
        self.de, self.ate, self.valor = 0.0, 1.0, 0.0
        self.habilitado = True
        self.bind("<Configure>", lambda e: self._desenhar())
        self.bind("<Button-1>", self._arrastar)
        self.bind("<B1-Motion>", self._arrastar)

    def configurar(self, de, ate, valor):
        self.de, self.ate = float(de), float(ate)
        self.valor = min(max(float(valor), self.de), self.ate)
        self._desenhar()

    def _arrastar(self, e):
        if not self.habilitado:
            return
        r = self.h / 2
        largura = max(1, self.winfo_width() - 2 * r)
        fracao = min(max((e.x - r) / largura, 0), 1)
        self.valor = self.de + fracao * (self.ate - self.de)
        self._desenhar()
        self.ao_mover(self.valor)

    def _desenhar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.h
        if w < 10:
            return
        r, t = h / 2, px(3)
        fracao = (self.valor - self.de) / ((self.ate - self.de) or 1)
        cx = r + fracao * (w - 2 * r)
        cor = COR["destaque"] if self.habilitado else COR["borda"]
        self.create_line(r, r, w - r, r, fill=COR["campo"], width=2 * t, capstyle="round")
        self.create_line(r, r, cx, r, fill=cor, width=2 * t, capstyle="round")
        self.create_oval(cx - r + 2, 2, cx + r - 2, h - 2,
                         fill="#ffffff" if self.habilitado else COR["fraco"], outline=cor, width=2)
        self.config(cursor="hand2" if self.habilitado else "arrow")

    def set_enabled(self, ligado):
        self.habilitado = ligado
        self._desenhar()


# =====================================================================
# APLICATIVO (a janela)
# =====================================================================
class App:
    def __init__(self, root):
        self.root = root
        self.cfg = carregar_config()
        self.executor = Executor()
        self.fila = queue.Queue()         # teclas vindas do "ouvinte" global
        self.estado = "parado"            # parado | contando | rodando | pausado
        self.capturando = None            # None | "tecla" | "atalho_alternar" | "atalho_parar"
        self._teclas_presas = set()
        self._ultima_tecla = (None, 0.0)
        self._after_contagem = None
        self._after_msg = None
        self._sinc = False                # evita loop entre slider e campo
        self.controles = []               # o que fica travado durante a execução

        self._configurar_janela()
        self._montar_interface()
        self._atualizar_tudo()

        # Ouvinte global do teclado (funciona com qualquer janela em foco)
        self.ouvinte = keyboard.Listener(on_press=self._ao_pressionar, on_release=self._ao_soltar)
        self.ouvinte.daemon = True
        self.ouvinte.start()

        self.root.protocol("WM_DELETE_WINDOW", self._fechar)
        self.root.after(30, self._ciclo)

    # ---------------------------------------------------------------- janela
    def _configurar_janela(self):
        r = self.root
        r.title("AutoClicker")
        r.configure(bg=COR["fundo"])
        r.resizable(False, False)
        r.attributes("-topmost", bool(self.cfg["no_topo"]))

    def _barra_titulo_escura(self):
        """No Windows 10/11, deixa a barra de título escura (combina com o app)."""
        if sys.platform != "win32":
            return
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            valor = ctypes.c_int(1)
            for atributo in (20, 19):  # 20 = Win11/Win10 novo, 19 = Win10 antigo
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                        hwnd, atributo, ctypes.byref(valor), ctypes.sizeof(valor)) == 0:
                    break
        except Exception:
            pass

    # ------------------------------------------------------------ interface
    def _cartao(self, pai, titulo):
        borda = tk.Frame(pai, bg=COR["borda"])
        borda.pack(fill="x", pady=(0, px(12)))
        corpo = tk.Frame(borda, bg=COR["cartao"], padx=px(16), pady=px(14))
        corpo.pack(fill="both", padx=1, pady=1)
        tk.Label(corpo, text=titulo.upper(), bg=COR["cartao"], fg=COR["suave"],
                 font=fonte(8, "bold")).pack(anchor="w", pady=(0, px(10)))
        return corpo

    def _rotulo(self, pai, texto, cor="texto", tamanho=10, peso="normal", fundo="cartao"):
        return tk.Label(pai, text=texto, bg=COR[fundo], fg=COR[cor], font=fonte(tamanho, peso))

    def _campo(self, pai, var, largura=7):
        e = tk.Entry(pai, textvariable=var, width=largura, justify="center",
                     bg=COR["campo"], fg=COR["texto"], insertbackground=COR["texto"],
                     disabledbackground=COR["cartao"], disabledforeground=COR["fraco"],
                     relief="flat", font=fonte(13, "bold"), highlightthickness=1,
                     highlightbackground=COR["borda"], highlightcolor=COR["destaque"])
        self.controles.append(e)
        return e

    def _montar_interface(self):
        corpo = tk.Frame(self.root, bg=COR["fundo"], padx=px(20), pady=px(18))
        corpo.pack(fill="both", expand=True)

        # --- Cabeçalho: nome + etiqueta de status
        topo = tk.Frame(corpo, bg=COR["fundo"])
        topo.pack(fill="x", pady=(0, px(14)))
        titulos = tk.Frame(topo, bg=COR["fundo"])
        titulos.pack(side="left")
        self._rotulo(titulos, "AutoClicker", tamanho=16, peso="bold", fundo="fundo").pack(anchor="w")
        self._rotulo(titulos, "Cliques e teclas automáticos", cor="suave", tamanho=9,
                     fundo="fundo").pack(anchor="w")
        self.lbl_status = tk.Label(topo, font=fonte(9, "bold"), padx=px(10), pady=px(4))
        self.lbl_status.pack(side="right", anchor="n", pady=(px(4), 0))

        # --- Cartão 1: o que repetir
        c = self._cartao(corpo, "O que repetir")
        self.v_modo = tk.StringVar(value=self.cfg["modo"])
        seg = Segmentado(c, [("mouse", "🖱  Clique do mouse"), ("teclado", "⌨  Tecla")],
                         self.v_modo, ao_mudar=lambda _: self._mudou_modo())
        seg.pack(fill="x")
        self.controles.append(seg)

        self.area_modo = tk.Frame(c, bg=COR["cartao"])
        self.area_modo.pack(fill="x", pady=(px(12), 0))

        # painel do mouse
        self.painel_mouse = tk.Frame(self.area_modo, bg=COR["cartao"])
        linha = tk.Frame(self.painel_mouse, bg=COR["cartao"])
        linha.pack(fill="x")
        self._rotulo(linha, "Botão", cor="suave").pack(side="left")
        self.v_botao = tk.StringVar(value=self.cfg["botao"])
        seg = Segmentado(linha, [("esquerdo", "Esquerdo"), ("meio", "Meio"), ("direito", "Direito")],
                         self.v_botao, ao_mudar=lambda v: self.cfg.update(botao=v))
        seg.pack(side="right")
        self.controles.append(seg)
        linha = tk.Frame(self.painel_mouse, bg=COR["cartao"])
        linha.pack(fill="x", pady=(px(10), 0))
        self._rotulo(linha, "Clique duplo", cor="suave").pack(side="left")
        self.v_duplo = tk.BooleanVar(value=self.cfg["duplo"])
        sw = Interruptor(linha, self.v_duplo, ao_mudar=lambda: self.cfg.update(duplo=self.v_duplo.get()))
        sw.pack(side="right")
        self.controles.append(sw)

        # painel do teclado
        self.painel_teclado = tk.Frame(self.area_modo, bg=COR["cartao"])
        linha = tk.Frame(self.painel_teclado, bg=COR["cartao"])
        linha.pack(fill="x")
        self._rotulo(linha, "Tecla a pressionar", cor="suave").pack(side="left")
        self.b_tecla = Botao(linha, "", lambda: self._capturar("tecla"), estilo="chip",
                             tamanho=10, padx=px(14), pady=px(6))
        self.b_tecla.pack(side="right")
        self.controles.append(self.b_tecla)
        self._rotulo(self.painel_teclado, "Clique no botão acima e aperte a tecla desejada.",
                     cor="fraco", tamanho=8).pack(anchor="w", pady=(px(8), 0))

        # --- Cartão 2: velocidade
        c = self._cartao(corpo, "Velocidade")
        self.v_unidade = tk.StringVar(value=self.cfg["unidade"])
        seg = Segmentado(c, [("cps", "Por segundo"), ("ms", "Intervalo (ms)")],
                         self.v_unidade, ao_mudar=self._trocar_unidade)
        seg.pack(fill="x")
        self.controles.append(seg)

        linha = tk.Frame(c, bg=COR["cartao"])
        linha.pack(fill="x", pady=(px(12), px(6)))
        self.v_vel = tk.StringVar()
        e = self._campo(linha, self.v_vel)
        e.pack(side="left", ipady=px(4))
        e.bind("<Return>", lambda ev: (self._aplicar_velocidade(), self.root.focus_set()))
        e.bind("<FocusOut>", lambda ev: self._aplicar_velocidade())
        self.lbl_unidade = self._rotulo(linha, "", cor="suave")
        self.lbl_unidade.pack(side="left", padx=(px(10), 0))
        self.lbl_equivalente = self._rotulo(linha, "", cor="fraco", tamanho=9)
        self.lbl_equivalente.pack(side="right")

        self.escala = Deslizante(c, self._slider_movido)
        self.escala.pack(fill="x", pady=(px(4), 0))
        self.controles.append(self.escala)
        self._rotulo(c, f"Limite de segurança: até {MAX_CPS} ações por segundo.",
                     cor="fraco", tamanho=8).pack(anchor="w", pady=(px(6), 0))

        # --- Cartão 3: repetições
        c = self._cartao(corpo, "Repetições")
        linha = tk.Frame(c, bg=COR["cartao"])
        linha.pack(fill="x")
        self._rotulo(linha, "Repetir até eu parar", cor="suave").pack(side="left")
        self.v_infinito = tk.BooleanVar(value=self.cfg["infinito"])
        sw = Interruptor(linha, self.v_infinito, ao_mudar=self._mudou_infinito)
        sw.pack(side="right")
        self.controles.append(sw)

        self.linha_qtd = tk.Frame(c, bg=COR["cartao"])
        self._rotulo(self.linha_qtd, "Quantidade", cor="suave").pack(side="left")
        self._rotulo(self.linha_qtd, "vezes", cor="suave").pack(side="right")
        self.v_rep = tk.StringVar(value=str(self.cfg["repeticoes"]))
        e = self._campo(self.linha_qtd, self.v_rep, largura=8)
        e.pack(side="right", padx=px(8), ipady=px(3))
        e.bind("<Return>", lambda ev: (self._aplicar_repeticoes(), self.root.focus_set()))
        e.bind("<FocusOut>", lambda ev: self._aplicar_repeticoes())

        # --- Painel de progresso (número grande)
        painel = tk.Frame(corpo, bg=COR["fundo"])
        painel.pack(fill="x", pady=(px(4), px(12)))
        self.lbl_numero = self._rotulo(painel, "0", tamanho=30, peso="bold", fundo="fundo")
        self.lbl_numero.pack()
        self.lbl_legenda = self._rotulo(painel, "", cor="suave", tamanho=9, fundo="fundo")
        self.lbl_legenda.pack()

        # --- Botões principais
        botoes = tk.Frame(corpo, bg=COR["fundo"])
        botoes.pack(fill="x")
        botoes.columnconfigure(0, weight=3)
        botoes.columnconfigure(1, weight=2)
        self.b_principal = Botao(botoes, "", self.alternar, estilo="primario", tamanho=11,
                                 pady=px(12))
        self.b_principal.grid(row=0, column=0, sticky="nsew", padx=(0, px(8)))
        self.b_parar = Botao(botoes, "", self.parar, estilo="perigo", tamanho=11, pady=px(12))
        self.b_parar.grid(row=0, column=1, sticky="nsew")

        # --- Rodapé: atalhos e "manter no topo"
        tk.Frame(corpo, bg=COR["borda"], height=1).pack(fill="x", pady=(px(18), px(12)))
        rodape = tk.Frame(corpo, bg=COR["fundo"])
        rodape.pack(fill="x")
        self._rotulo(rodape, "Atalhos:", cor="fraco", tamanho=9, fundo="fundo").pack(side="left")
        self._rotulo(rodape, "  iniciar/pausar", cor="suave", tamanho=9, fundo="fundo").pack(side="left")
        self.b_atalho_alternar = Botao(rodape, "", lambda: self._capturar("atalho_alternar"),
                                       estilo="chip", tamanho=8, padx=px(8), pady=px(2))
        self.b_atalho_alternar.pack(side="left", padx=(px(4), px(8)))
        self._rotulo(rodape, "parar", cor="suave", tamanho=9, fundo="fundo").pack(side="left")
        self.b_atalho_parar = Botao(rodape, "", lambda: self._capturar("atalho_parar"),
                                    estilo="chip", tamanho=8, padx=px(8), pady=px(2))
        self.b_atalho_parar.pack(side="left", padx=(px(4), 0))
        self._rotulo(rodape, "clique para trocar", cor="fraco", tamanho=8,
                     fundo="fundo").pack(side="right")
        self.controles += [self.b_atalho_alternar, self.b_atalho_parar]

        linha = tk.Frame(corpo, bg=COR["fundo"])
        linha.pack(fill="x", pady=(px(10), 0))
        self._rotulo(linha, "Manter a janela por cima das outras", cor="suave", tamanho=9,
                     fundo="fundo").pack(side="left")
        self.v_topo = tk.BooleanVar(value=self.cfg["no_topo"])
        Interruptor(linha, self.v_topo, ao_mudar=self._mudou_topo,
                    fundo=COR["fundo"]).pack(side="right")

        # --- Linha de mensagens (erros, avisos, dicas)
        self.lbl_msg = self._rotulo(corpo, "", cor="suave", tamanho=9, fundo="fundo")
        self.lbl_msg.config(wraplength=px(380), justify="center")
        self.lbl_msg.pack(fill="x", pady=(px(12), 0))

    # ------------------------------------------------- atualização da tela
    def _atualizar_tudo(self):
        self._mudou_modo()
        self._mudou_infinito()
        self._mostrar_velocidade()
        self._mostrar_teclas()
        self._pintar_estado()

    def _mudou_modo(self):
        self.cfg["modo"] = self.v_modo.get()
        self.painel_mouse.pack_forget()
        self.painel_teclado.pack_forget()
        (self.painel_mouse if self.cfg["modo"] == "mouse" else self.painel_teclado).pack(fill="x")

    def _mudou_infinito(self):
        self.cfg["infinito"] = self.v_infinito.get()
        if self.cfg["infinito"]:
            self.linha_qtd.pack_forget()
        else:
            self.linha_qtd.pack(fill="x", pady=(px(10), 0))
        if self.estado == "parado":
            self._mostrar_legenda_parado()

    def _mudou_topo(self):
        self.cfg["no_topo"] = self.v_topo.get()
        self.root.attributes("-topmost", self.cfg["no_topo"])

    def _mostrar_teclas(self):
        cap = self.capturando
        for alvo, botao in (("tecla", self.b_tecla),
                            ("atalho_alternar", self.b_atalho_alternar),
                            ("atalho_parar", self.b_atalho_parar)):
            if cap == alvo:
                botao.atualizar(texto="Aperte uma tecla…", estilo="chip_ativo")
            else:
                botao.atualizar(texto=nome_amigavel(self.cfg[alvo]), estilo="chip")

    def _pintar_estado(self):
        e = self.estado
        alternar = nome_amigavel(self.cfg["atalho_alternar"])
        parar = nome_amigavel(self.cfg["atalho_parar"])
        status = {
            "parado": ("●  Parado", COR["campo"], COR["suave"]),
            "contando": ("●  Preparando", COR["amarelo"], COR["escuro"]),
            "rodando": ("●  Rodando", COR["verde"], COR["escuro"]),
            "pausado": ("●  Pausado", COR["amarelo"], COR["escuro"]),
        }[e]
        self.lbl_status.config(text=status[0], bg=status[1], fg=status[2])

        principal = {
            "parado": (f"▶   Iniciar   ·   {alternar}", "primario"),
            "contando": ("✕   Cancelar", "secundario"),
            "rodando": (f"❚❚   Pausar   ·   {alternar}", "aviso"),
            "pausado": (f"▶   Continuar   ·   {alternar}", "primario"),
        }[e]
        self.b_principal.atualizar(texto=principal[0], estilo=principal[1])
        self.b_parar.atualizar(texto=f"■   Parar   ·   {parar}", habilitado=(e != "parado"))

        livre = e == "parado"
        for w in self.controles:
            if isinstance(w, tk.Entry):
                w.config(state="normal" if livre else "disabled")
            elif isinstance(w, Botao):
                w.atualizar(habilitado=livre)
            else:
                w.set_enabled(livre)

    def _mostrar_legenda_parado(self):
        if self.cfg["infinito"]:
            self.lbl_legenda.config(text="ações realizadas", fg=COR["suave"])
        else:
            self.lbl_legenda.config(text=f"de {self.cfg['repeticoes']} ações", fg=COR["suave"])

    def _mensagem(self, texto, tipo="info", segundos=5):
        cor = {"info": COR["suave"], "erro": COR["vermelho"],
               "ok": COR["verde"], "aviso": COR["amarelo"]}[tipo]
        self.lbl_msg.config(text=texto, fg=cor)
        if self._after_msg:
            self.root.after_cancel(self._after_msg)
        self._after_msg = self.root.after(segundos * 1000, lambda: self.lbl_msg.config(text=""))

    # ------------------------------------------------------------ velocidade
    def _mostrar_velocidade(self, mover_slider=True):
        self._sinc = True
        if self.cfg["unidade"] == "cps":
            v = self.cfg["cps"]
            self.v_vel.set(formatar_numero(v))
            self.lbl_unidade.config(text="por segundo")
            self.lbl_equivalente.config(text=f"= {formatar_numero(round(1000 / v))} ms entre ações")
            if mover_slider:
                self.escala.configurar(1, MAX_CPS, v)
        else:
            ms = self.cfg["intervalo_ms"]
            self.v_vel.set(str(ms))
            self.lbl_unidade.config(text="ms entre ações")
            self.lbl_equivalente.config(text=f"≈ {formatar_numero(round(1000 / ms, 1))} por segundo")
            if mover_slider:
                self.escala.configurar(self._min_ms(), 2000, ms)
        self._sinc = False

    @staticmethod
    def _min_ms():
        return -(-1000 // MAX_CPS)  # arredonda para cima: 50/s -> 20 ms

    def _slider_movido(self, valor):
        if self._sinc:
            return
        v = float(valor)
        if self.cfg["unidade"] == "cps":
            self.cfg["cps"] = float(round(v))
        else:
            self.cfg["intervalo_ms"] = max(self._min_ms(), int(round(v / 10) * 10))
        self._mostrar_velocidade(mover_slider=False)

    def _trocar_unidade(self, unidade):
        self._aplicar_velocidade()
        self.cfg["unidade"] = unidade
        if unidade == "ms":
            self.cfg["intervalo_ms"] = max(self._min_ms(), round(1000 / self.cfg["cps"]))
        else:
            self.cfg["cps"] = round(min(max(1000 / self.cfg["intervalo_ms"], MIN_CPS), MAX_CPS), 1)
        self._mostrar_velocidade()

    def _aplicar_velocidade(self):
        """Lê o que foi digitado, corrige se passar dos limites. Retorna False se inválido."""
        texto = self.v_vel.get().strip().replace(",", ".")
        try:
            v = float(texto)
        except ValueError:
            self._mensagem("Digite só números na velocidade (ex.: 10 ou 2,5).", "erro")
            self._mostrar_velocidade()
            return False
        if self.cfg["unidade"] == "cps":
            ajustado = round(min(max(v, MIN_CPS), MAX_CPS), 1)
            if ajustado != v:
                self._mensagem(f"Velocidade ajustada para {formatar_numero(ajustado)} por segundo "
                               f"(permitido: {formatar_numero(MIN_CPS)} a {MAX_CPS}).", "aviso")
            self.cfg["cps"] = ajustado
        else:
            ajustado = int(min(max(v, self._min_ms()), MAX_INTERVALO_MS))
            if ajustado != v:
                self._mensagem(f"Intervalo ajustado para {ajustado} ms "
                               f"(permitido: {self._min_ms()} a {MAX_INTERVALO_MS} ms).", "aviso")
            self.cfg["intervalo_ms"] = ajustado
        self._mostrar_velocidade()
        return True

    def _aplicar_repeticoes(self):
        try:
            n = int(self.v_rep.get().strip().replace(".", ""))
            if n < 1:
                raise ValueError
        except ValueError:
            self._mensagem("A quantidade precisa ser um número inteiro maior que zero.", "erro")
            self.v_rep.set(str(self.cfg["repeticoes"]))
            return False
        self.cfg["repeticoes"] = min(n, 10_000_000)
        self.v_rep.set(str(self.cfg["repeticoes"]))
        if self.estado == "parado":
            self._mostrar_legenda_parado()
        return True

    # ------------------------------------------------- capturar teclas
    def _capturar(self, alvo):
        if self.estado != "parado":
            return
        self.root.focus_set()
        self.capturando = alvo
        self._mostrar_teclas()
        self._mensagem("Aperte a tecla desejada…  (Esc cancela)", "info", segundos=10)

    def _finalizar_captura(self, tecla):
        alvo, self.capturando = self.capturando, None
        if tecla == "esc" and alvo != "atalho_parar":
            self._mostrar_teclas()
            self._mensagem("Escolha de tecla cancelada.")
            return
        nomes = {"tecla": "tecla a pressionar", "atalho_alternar": "atalho de iniciar/pausar",
                 "atalho_parar": "atalho de parar"}
        for outro in nomes:
            if outro != alvo and self.cfg[outro] == tecla:
                self._mostrar_teclas()
                self._mensagem(f"“{nome_amigavel(tecla)}” já é o {nomes[outro]}. Escolha outra.", "erro")
                return
        self.cfg[alvo] = tecla
        salvar_config(self.cfg)
        self._mostrar_teclas()
        self._pintar_estado()
        self._mensagem(f"Pronto: {nomes[alvo]} = {nome_amigavel(tecla)}.", "ok")

    # ------------------------------------------------------- ações
    def alternar(self):
        if self.capturando:
            return
        if self.estado == "parado":
            self.iniciar()
        elif self.estado == "contando":
            self._cancelar_contagem()
        elif self.estado == "rodando":
            self.executor.pausar()
            self.estado = "pausado"
            self._pintar_estado()
            self.lbl_legenda.config(text="pausado — aperte de novo para continuar", fg=COR["amarelo"])
        elif self.estado == "pausado":
            self._comecar_contagem(retomar=True)

    def iniciar(self):
        if not (self._aplicar_velocidade() and
                (self.cfg["infinito"] or self._aplicar_repeticoes())):
            return
        salvar_config(self.cfg)
        self.root.focus_set()
        self._comecar_contagem(retomar=False)

    def parar(self):
        if self.estado == "parado":
            return
        if self._after_contagem:
            self.root.after_cancel(self._after_contagem)
            self._after_contagem = None
        total = self.executor.contagem
        self.executor.parar()
        self.estado = "parado"
        self._pintar_estado()
        self.lbl_numero.config(text=f"{total:,}".replace(",", "."), fg=COR["texto"])
        self._mostrar_legenda_parado()
        self._mensagem(f"Parado. Total: {total} ações.")

    def _comecar_contagem(self, retomar):
        self._retomando = retomar
        self._estado_antes = self.estado
        self.estado = "contando"
        self._restante = CONTAGEM_SEGUNDOS
        self._pintar_estado()
        self._tique()

    def _tique(self):
        if self._restante <= 0:
            self._fim_contagem()
            return
        dica = ("Posicione o cursor onde quer clicar" if self.cfg["modo"] == "mouse"
                else "Clique na janela que deve receber a tecla")
        self.lbl_numero.config(text=str(self._restante), fg=COR["amarelo"])
        self.lbl_legenda.config(text=f"{dica}…", fg=COR["amarelo"])
        self._restante -= 1
        self._after_contagem = self.root.after(1000, self._tique)

    def _cancelar_contagem(self):
        if self._after_contagem:
            self.root.after_cancel(self._after_contagem)
            self._after_contagem = None
        self.estado = self._estado_antes
        self._pintar_estado()
        self.lbl_numero.config(text=f"{self.executor.contagem:,}".replace(",", "."), fg=COR["texto"])
        if self.estado == "parado":
            self._mostrar_legenda_parado()
        self._mensagem("Contagem cancelada.")

    def _fim_contagem(self):
        self._after_contagem = None
        usa_mouse = self.cfg["modo"] == "mouse"
        if usa_mouse and self.executor._cursor_sobre_app():
            self.estado = self._estado_antes
            self._pintar_estado()
            self.lbl_numero.config(text=f"{self.executor.contagem}", fg=COR["texto"])
            self._mostrar_legenda_parado()
            self._mensagem("O cursor está em cima do AutoClicker. Leve-o até onde quer clicar "
                           f"e aperte {nome_amigavel(self.cfg['atalho_alternar'])}.", "erro", 8)
            return

        self.estado = "rodando"
        self._pintar_estado()
        self.lbl_numero.config(fg=COR["verde"])
        if self._retomando:
            self.executor.continuar()
            return

        if usa_mouse:
            botao = {"esquerdo": mouse.Button.left, "meio": mouse.Button.middle,
                     "direito": mouse.Button.right}[self.cfg["botao"]]
            vezes = 2 if self.cfg["duplo"] else 1
            acao = lambda: self.executor.mouse.click(botao, vezes)
        else:
            tecla = texto_para_tecla(self.cfg["tecla"])

            def acao():
                self.executor.teclado.press(tecla)
                self.executor.teclado.release(tecla)

        if self.cfg["unidade"] == "cps":
            intervalo = 1 / self.cfg["cps"]
        else:
            intervalo = self.cfg["intervalo_ms"] / 1000
        limite = None if self.cfg["infinito"] else self.cfg["repeticoes"]
        self.executor.iniciar(acao, intervalo, limite, usa_mouse)

    # ----------------------------------------- teclado global (outra thread)
    def _ao_pressionar(self, key):
        t = tecla_para_texto(key)
        if t is None or t in self._teclas_presas:  # ignora a repetição de tecla segurada
            return
        self._teclas_presas.add(t)
        self.fila.put(t)

    def _ao_soltar(self, key):
        self._teclas_presas.discard(tecla_para_texto(key))

    def _tratar_tecla(self, t):
        # ignora toques duplicados (a mesma tecla de novo em menos de 0,25 s)
        agora = time.perf_counter()
        if t == self._ultima_tecla[0] and agora - self._ultima_tecla[1] < 0.25:
            return
        self._ultima_tecla = (t, agora)
        if self.capturando:
            self._finalizar_captura(t)
        elif t == self.cfg["atalho_alternar"]:
            self.alternar()
        elif t == self.cfg["atalho_parar"] and self.estado != "parado":
            self.parar()

    # ------------------------------------------------ ciclo (a cada 30 ms)
    def _ciclo(self):
        try:
            while True:
                self._tratar_tecla(self.fila.get_nowait())
        except queue.Empty:
            pass

        # informa ao executor onde está a janela (para não clicar nela)
        r = self.root
        if r.state() == "iconic":
            self.executor.area_proibida = None
        else:
            x, y = r.winfo_rootx(), r.winfo_rooty()
            self.executor.area_proibida = (x - px(8), y - px(36),
                                           x + r.winfo_width() + px(8), y + r.winfo_height() + px(8))

        if self.estado == "rodando":
            ex = self.executor
            self.lbl_numero.config(text=f"{ex.contagem:,}".replace(",", "."))
            if ex.erro:
                self.parar()
                self._mensagem(f"Erro ao executar: {ex.erro}", "erro", 10)
            elif ex.concluido:
                self.parar()
                self._mensagem(f"Concluído! {ex.contagem} ações realizadas.", "ok", 8)
            elif ex.cursor_bloqueado:
                self.lbl_legenda.config(text="Cursor sobre o AutoClicker — cliques suspensos",
                                        fg=COR["amarelo"])
            else:
                total = "ações realizadas" if self.cfg["infinito"] else f"de {self.cfg['repeticoes']} ações"
                self.lbl_legenda.config(text=total, fg=COR["suave"])

        self.root.after(30, self._ciclo)

    def _fechar(self):
        self.executor.parar()
        self.ouvinte.stop()
        salvar_config(self.cfg)
        self.root.destroy()


# =====================================================================
# INÍCIO DO PROGRAMA
# =====================================================================
def main():
    global ESCALA
    if sys.platform == "win32":
        try:  # deixa o texto nítido em telas com zoom (125%, 150%...)
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    ESCALA = max(1.0, root.winfo_fpixels("1i") / 96)
    app = App(root)

    # centraliza a janela na tela
    root.update_idletasks()
    w, h = root.winfo_reqwidth(), root.winfo_reqheight()
    x = (root.winfo_screenwidth() - w) // 2
    y = (root.winfo_screenheight() - h) // 3
    root.geometry(f"+{x}+{y}")
    app._barra_titulo_escura()
    root.mainloop()


if __name__ == "__main__":
    main()
