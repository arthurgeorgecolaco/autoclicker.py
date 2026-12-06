# -*- coding: utf-8 -*-
"""
AutoClicker 2 para Windows
==========================
Clica com o mouse, aperta uma tecla ou REPRODUZ ações gravadas por você.

Como rodar (resumo):
    python -m pip install pynput
    python autoclicker_v2.py

Atalhos globais (funcionam mesmo com outra janela em foco):
    F6  -> iniciar / pausar / continuar
    Esc -> parar (também finaliza uma gravação)
    F7  -> começar / finalizar gravação de ações
    F8  -> definir o ponto fixo de clique (na aba Opções)
Todos os atalhos podem ser trocados na aba Opções.

Novidades em relação à versão 1:
    - Início imediato (ou com contagem de 3, 5 ou 10 s)
    - Gravador de ações (cliques, rolagem e teclas) com gravações salvas
    - Clicar em ponto fixo da tela
    - Variação humana no intervalo, limite de tempo, som, perfis salvos
"""

import ctypes
import json
import math
import queue
import random
import sys
import threading
import time
import traceback
import tkinter as tk
import tkinter.font as tkfont
from datetime import datetime
from pathlib import Path

try:
    from pynput import keyboard, mouse
except ImportError:
    print("A biblioteca pynput não está instalada.")
    print("Rode no terminal:  python -m pip install pynput")
    sys.exit(1)

import visao
import tarefas as tf
import discord_avisos

try:
    import winsound  # só existe no Windows
except ImportError:
    winsound = None


# =====================================================================
# CONFIGURAÇÕES (você pode mudar estes valores)
# =====================================================================
MAX_CPS = 50                # limite de segurança: no máximo 50 ações por segundo
MIN_CPS = 0.1               # mínimo: 1 ação a cada 10 segundos
MAX_INTERVALO_MS = 600_000  # intervalo máximo: 10 minutos
MAX_EVENTOS = 20_000        # tamanho máximo de uma gravação
MAX_PAUSA_MACRO = 600       # numa gravação, esperas maiores que 10 min são encurtadas

# Opções mostradas na aba Opções: (valor, texto)
OPCOES_ATRASO = [(0, "Imediato"), (3, "3 s"), (5, "5 s"), (10, "10 s")]
OPCOES_LIMITE = [(0, "Só no Esc"), (30, "30 s"), (60, "1 min"), (300, "5 min"), (1800, "30 min")]
OPCOES_VEL_MACRO = [(0.5, "0,5×"), (1.0, "1×"), (2.0, "2×"), (4.0, "4×")]

# Valores usados na primeira vez que o programa abre.
# Depois disso, ele lembra o que você escolheu (no ARQUIVO_CONFIG).
PADRAO = {
    "modo": "mouse",            # "mouse" ou "teclado"
    "botao": "esquerdo",        # "esquerdo", "direito" ou "meio"
    "duplo": False,             # True = clique duplo
    "tecla": "space",           # tecla pressionada no modo teclado
    "unidade": "cps",           # "cps" (por segundo) ou "ms" (intervalo)
    "cps": 10.0,
    "intervalo_ms": 100,
    "infinito": True,           # True = repete até você parar
    "repeticoes": 100,          # usado quando infinito = False
    "atraso": 0,                # segundos de contagem antes de começar (0 = imediato)
    "posicao": "cursor",        # "cursor" (onde o mouse estiver) ou "fixa" (ponto escolhido)
    "pos_x": 0,
    "pos_y": 0,
    "jitter": 0,                # variação aleatória do intervalo, em % (0 a 50)
    "limite_segundos": 0,       # para sozinho depois de X segundos (0 = nunca)
    "som": True,                # bipe ao iniciar/parar (só Windows)
    "no_topo": True,            # manter a janela por cima das outras
    "atalho_alternar": "f6",    # iniciar / pausar
    "atalho_parar": "esc",      # parar
    "atalho_gravar": "f7",      # começar / finalizar gravação
    "atalho_posicao": "f8",     # definir o ponto fixo
    "macro_velocidade": 1.0,    # velocidade de reprodução das gravações
    "macro_infinito": False,
    "macro_repeticoes": 1,
    "perfis": {},               # configurações salvas com nome
    "tarefa_atual": "",         # última tarefa escolhida na aba Tarefas
}

# O que cada "perfil" guarda (só as opções de clique, não os atalhos)
PERFIL_CHAVES = ["modo", "botao", "duplo", "tecla", "unidade", "cps", "intervalo_ms",
                 "infinito", "repeticoes", "atraso", "posicao", "pos_x", "pos_y",
                 "jitter", "limite_segundos"]

ARQUIVO_CONFIG = Path.home() / ".autoclicker_v2_config.json"
ARQUIVO_CONFIG_V1 = Path.home() / ".autoclicker_config.json"   # da versão 1 (só leitura)
PASTA_GRAVACOES = Path.home() / ".autoclicker_gravacoes"


# =====================================================================
# APARÊNCIA (cores e fontes)
# =====================================================================
# Paleta "painel de instrumentos": índigo profundo e uma cor para cada estado.
COR = {
    "fundo": "#131629",          # área de configurações (direita)
    "painel": "#191d36",         # coluna do mostrador (esquerda)
    "cartao": "#131629",         # (compatibilidade) igual ao fundo
    "campo": "#232847",          # botões, campos e seletores
    "campo_hover": "#2e3459",
    "borda": "#2a3052",          # linhas finas e trilhos
    "texto": "#eceeff",
    "suave": "#a1a8cc",
    "fraco": "#7b82ab",
    "destaque": "#4f5df0",       # azul-violeta: ação principal
    "destaque_hover": "#6372ff",
    "destaque_texto": "#a3adff",
    "verde": "#3ddc97",          # rodando
    "amarelo": "#ffc247",        # preparando / pausado
    "amarelo_hover": "#ffd27a",
    "vermelho": "#ff6370",       # gravando / parar
    "vermelho_hover": "#ff8590",
    "escuro": "#10132a",         # texto sobre cores fortes
}

FAMILIA = "Segoe UI" if sys.platform == "win32" else "Helvetica"
FAMILIA_TITULO = FAMILIA   # no Windows vira "Bahnschrift" (definido em main)
ESCALA = 1.0  # ajustado ao iniciar, conforme o zoom da tela (125%, 150%...)


def fonte(tamanho, peso="normal", titulo=False):
    return (FAMILIA_TITULO if titulo else FAMILIA, tamanho, peso)


def px(n):
    """Converte medidas em pixels de acordo com o zoom da tela."""
    return int(round(n * ESCALA))


def misturar(c1, c2, t):
    """Mistura duas cores '#rrggbb': t=0 devolve c1, t=1 devolve c2."""
    t = min(max(t, 0.0), 1.0)
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def retangulo_arredondado(cv, x1, y1, x2, y2, r, **kw):
    """Desenha um retângulo com cantos arredondados num Canvas."""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pontos = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
              x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pontos, smooth=True, **kw)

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


def tecla_valida(texto):
    if not isinstance(texto, str) or not texto:
        return False
    if texto in keyboard.Key.__members__:
        return True
    if texto.startswith("vk:"):
        return texto[3:].isdigit()
    return len(texto) == 1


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


def formatar_milhar(n):
    return f"{n:,}".replace(",", ".")


def formatar_duracao(segundos):
    if segundos < 60:
        return f"{segundos:.1f} s".replace(".", ",")
    m, s = divmod(int(segundos), 60)
    return f"{m} min {s} s"


def tocar_som(tipo):
    """Bipe curto (só no Windows). Roda em outra thread porque o bipe 'trava' enquanto toca."""
    if winsound is None:
        return
    freq, ms = {"inicio": (880, 70), "fim": (520, 110), "gravar": (1040, 90)}.get(tipo, (700, 80))
    threading.Thread(target=lambda: _bipe(freq, ms), daemon=True).start()


def _bipe(freq, ms):
    try:
        winsound.Beep(freq, ms)
    except Exception:
        pass


# =====================================================================
# CONFIGURAÇÃO SALVA (lembra suas escolhas entre um uso e outro)
# =====================================================================
def _como(tipo, valor, padrao):
    try:
        return tipo(valor)
    except (TypeError, ValueError):
        return padrao


def sanear_config(cfg):
    """Garante que cada valor tem o tipo e os limites certos (o arquivo pode ter sido editado)."""
    p = PADRAO

    def escolha(chave, validos):
        if cfg[chave] not in validos:
            cfg[chave] = p[chave]

    escolha("modo", ("mouse", "teclado"))
    escolha("botao", ("esquerdo", "meio", "direito"))
    escolha("unidade", ("cps", "ms"))
    escolha("posicao", ("cursor", "fixa"))
    escolha("atraso", [o[0] for o in OPCOES_ATRASO])
    escolha("limite_segundos", [o[0] for o in OPCOES_LIMITE])
    escolha("macro_velocidade", [o[0] for o in OPCOES_VEL_MACRO])
    for chave in ("duplo", "infinito", "no_topo", "som", "macro_infinito"):
        cfg[chave] = bool(cfg[chave])
    cfg["cps"] = round(min(max(_como(float, cfg["cps"], p["cps"]), MIN_CPS), MAX_CPS), 1)
    cfg["intervalo_ms"] = int(min(max(_como(int, cfg["intervalo_ms"], p["intervalo_ms"]),
                                      -(-1000 // MAX_CPS)), MAX_INTERVALO_MS))
    cfg["repeticoes"] = int(min(max(_como(int, cfg["repeticoes"], p["repeticoes"]), 1), 10_000_000))
    cfg["macro_repeticoes"] = int(min(max(_como(int, cfg["macro_repeticoes"], 1), 1), 1_000_000))
    cfg["jitter"] = int(min(max(_como(int, cfg["jitter"], 0), 0), 50))
    cfg["pos_x"] = _como(int, cfg["pos_x"], 0)
    cfg["pos_y"] = _como(int, cfg["pos_y"], 0)
    if not tecla_valida(cfg["tecla"]):
        cfg["tecla"] = p["tecla"]
    atalhos = ("atalho_alternar", "atalho_parar", "atalho_gravar", "atalho_posicao")
    valores = [cfg[a] for a in atalhos]
    if not all(tecla_valida(v) for v in valores) or len(set(valores)) != len(valores):
        for a in atalhos:
            cfg[a] = p[a]
    perfis = cfg["perfis"] if isinstance(cfg["perfis"], dict) else {}
    cfg["tarefa_atual"] = str(cfg["tarefa_atual"])[:60]
    cfg["perfis"] = {str(n)[:40]: v for n, v in list(perfis.items())[:50] if isinstance(v, dict)}
    return cfg


def carregar_config():
    cfg = dict(PADRAO)
    cfg["perfis"] = {}
    for arquivo in (ARQUIVO_CONFIG_V1, ARQUIVO_CONFIG):   # a v2 vale mais que a v1
        try:
            salvo = json.loads(arquivo.read_text(encoding="utf-8"))
            if isinstance(salvo, dict):
                cfg.update({k: v for k, v in salvo.items() if k in PADRAO})
        except (OSError, ValueError):
            pass  # primeira vez ou arquivo corrompido: usa o padrão
    return sanear_config(cfg)


def salvar_config(cfg):
    try:
        ARQUIVO_CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # não conseguir salvar não deve travar o programa


# =====================================================================
# GRAVAÇÕES (macros): salvar, listar, carregar e validar
# =====================================================================
def validar_eventos(brutos):
    """Confere cada ação de uma gravação (o arquivo pode ter sido editado à mão)."""
    if not isinstance(brutos, list):
        raise ValueError("a gravação está num formato inválido")
    eventos, ultimo = [], 0.0
    for ev in brutos[:MAX_EVENTOS]:
        try:
            t = float(ev["t"])
            if not math.isfinite(t):
                continue
            t = min(max(t, ultimo), ultimo + MAX_PAUSA_MACRO)
            tipo = ev["tipo"]
            if tipo == "clique":
                if ev["botao"] not in ("left", "right", "middle"):
                    continue
                novo = {"t": t, "tipo": tipo, "botao": ev["botao"], "x": int(ev["x"]),
                        "y": int(ev["y"]), "pressionado": bool(ev["pressionado"])}
            elif tipo == "tecla":
                if not tecla_valida(ev["tecla"]):
                    continue
                novo = {"t": t, "tipo": tipo, "tecla": ev["tecla"],
                        "pressionado": bool(ev["pressionado"])}
            elif tipo == "rolar":
                novo = {"t": t, "tipo": tipo, "x": int(ev["x"]), "y": int(ev["y"]),
                        "dx": int(ev["dx"]), "dy": int(ev["dy"])}
            else:
                continue
        except (KeyError, TypeError, ValueError):
            continue
        ultimo = t
        eventos.append(novo)
    return eventos


def salvar_gravacao(eventos, nome=None):
    PASTA_GRAVACOES.mkdir(parents=True, exist_ok=True)
    agora = datetime.now()
    arquivo = PASTA_GRAVACOES / f"{agora:%Y%m%d-%H%M%S-%f}.json"
    dados = {"nome": nome or f"Gravação {agora:%d/%m %H:%M:%S}",
             "criado": agora.isoformat(timespec="seconds"), "eventos": eventos}
    arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return arquivo


def ler_gravacao(arquivo):
    """Retorna (nome, eventos) ou levanta ValueError/OSError."""
    dados = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    if not isinstance(dados, dict):
        raise ValueError("a gravação está num formato inválido")
    nome = str(dados.get("nome") or Path(arquivo).stem)[:60]
    return nome, validar_eventos(dados.get("eventos"))


def listar_gravacoes():
    itens = []
    try:
        arquivos = sorted(PASTA_GRAVACOES.glob("*.json"), reverse=True)
    except OSError:
        return itens
    for arq in arquivos:
        try:
            nome, eventos = ler_gravacao(arq)
        except (OSError, ValueError):
            continue
        itens.append({"arquivo": arq, "nome": nome, "n": len(eventos),
                      "duracao": eventos[-1]["t"] if eventos else 0.0})
    return itens


# =====================================================================
# GRAVADOR: observa o mouse e o teclado e anota o que você faz
# =====================================================================
class Gravador:
    def __init__(self, area_app):
        self.area_app = area_app        # função que devolve o retângulo da janela do app
        self.ativo = False
        self.cheio = False
        self.eventos = []
        self.t0 = 0.0
        self._ouvinte = None
        self._botoes_presos = set()
        self._botoes_ignorados = set()
        self._teclas_presas = set()

    def _agora(self):
        return time.perf_counter() - self.t0

    def _dentro_do_app(self, x, y):
        a = self.area_app()
        return bool(a) and a[0] <= x <= a[2] and a[1] <= y <= a[3]

    def _anotar(self, ev):
        if len(self.eventos) >= MAX_EVENTOS:
            self.cheio = True
            return
        self.eventos.append(ev)

    def iniciar(self):
        self.eventos, self.cheio = [], False
        self._botoes_presos.clear()
        self._botoes_ignorados.clear()
        self._teclas_presas.clear()
        self.t0 = time.perf_counter()
        self.ativo = True
        self._ouvinte = mouse.Listener(on_click=self._ao_clicar, on_scroll=self._ao_rolar)
        self._ouvinte.daemon = True
        self._ouvinte.start()

    def parar(self):
        """Encerra e devolve as ações, com o tempo contado a partir da primeira."""
        if not self.ativo:
            return []
        self.ativo = False
        if self._ouvinte:
            self._ouvinte.stop()
            self._ouvinte = None
        fim = self._agora()
        x, y = mouse.Controller().position
        for botao in list(self._botoes_presos):      # solta o que ficou apertado
            self.eventos.append({"t": fim, "tipo": "clique", "botao": botao, "x": int(x),
                                 "y": int(y), "pressionado": False})
        for tecla in list(self._teclas_presas):
            self.eventos.append({"t": fim, "tipo": "tecla", "tecla": tecla, "pressionado": False})
        if not self.eventos:
            return []
        inicio = self.eventos[0]["t"]
        for ev in self.eventos:
            ev["t"] = round(max(ev["t"] - inicio, 0.0), 4)
        return self.eventos

    def _ao_clicar(self, x, y, botao, pressionado):
        if not self.ativo:
            return
        nome = botao.name
        if nome not in ("left", "right", "middle"):
            return
        if pressionado:
            if self._dentro_do_app(x, y):            # cliques na janela do app não entram
                self._botoes_ignorados.add(nome)
                return
            self._botoes_presos.add(nome)
        else:
            if nome in self._botoes_ignorados:
                self._botoes_ignorados.discard(nome)
                return
            if nome not in self._botoes_presos:      # soltou algo que não foi gravado
                return
            self._botoes_presos.discard(nome)
        self._anotar({"t": self._agora(), "tipo": "clique", "botao": nome, "x": int(x),
                      "y": int(y), "pressionado": bool(pressionado)})

    def _ao_rolar(self, x, y, dx, dy):
        if self.ativo and not self._dentro_do_app(x, y):
            self._anotar({"t": self._agora(), "tipo": "rolar", "x": int(x), "y": int(y),
                          "dx": int(dx), "dy": int(dy)})

    def tecla(self, texto, pressionado):
        if not self.ativo:
            return
        if pressionado:
            self._teclas_presas.add(texto)
        elif texto in self._teclas_presas:
            self._teclas_presas.discard(texto)
        else:
            return  # soltou uma tecla que não foi gravada (ex.: o próprio atalho de gravar)
        self._anotar({"t": self._agora(), "tipo": "tecla", "tecla": texto,
                      "pressionado": bool(pressionado)})


# =====================================================================
# EXECUTOR: faz os cliques / reproduz gravações numa thread separada
# =====================================================================
class Executor:
    def __init__(self):
        self.mouse = mouse.Controller()
        self.teclado = keyboard.Controller()
        self.contagem = 0
        self.passo = 0              # (gravações) qual ação da repetição atual
        self.total_passos = 0
        self.concluido = False
        self.motivo = ""
        self.erro = None
        self.cursor_bloqueado = False
        self.area_proibida = None   # retângulo da janela do app (não clicar nela)
        self._parar = threading.Event()
        self._ativo = threading.Event()
        self._thread = None
        self._pausa_total = 0.0

    # ---- controle
    def _comecar(self, alvo, args):
        self.parar()
        self.contagem, self.passo, self.total_passos = 0, 0, 0
        self.concluido, self.motivo, self.erro = False, "", None
        self.status, self.aviso = "", ""
        self._pausa_total = 0.0
        self._parar.clear()
        self._ativo.set()
        self._thread = threading.Thread(target=alvo, args=args, daemon=True)
        self._thread.start()

    def iniciar(self, acao, intervalo, limite, usa_mouse, jitter=0, limite_s=0, alvo=None):
        self._comecar(self._laco, (acao, intervalo, limite, usa_mouse, jitter, limite_s, alvo))

    def iniciar_gravacao(self, eventos, repeticoes, velocidade):
        self._comecar(self._laco_gravacao, (eventos, repeticoes, velocidade))

    def iniciar_tarefa(self, tarefa, ctx):
        self._comecar(self._laco_tarefa, (tarefa, ctx))

    def _laco_tarefa(self, tarefa, ctx):
        try:
            tarefa.executar(ctx)
            self.concluido, self.motivo = True, "fim"
            ctx.registrar("FIM: a tarefa terminou sozinha.")
        except tf.Parado as e:
            if e.motivo in ("aviso", "tempo"):
                self.concluido, self.motivo, self.aviso = True, e.motivo, e.texto
            ctx.registrar({"parado": "FIM: você parou (Esc ou botão Parar).",
                           "tempo": "FIM: acabou o limite de tempo da aba Opções."}.get(
                               e.motivo, f"FIM: {e.texto}"))
        except Exception as e:
            self.erro = f"{type(e).__name__}: {e}"
            ctx.registrar("ERRO:\n" + traceback.format_exc())
        finally:
            ctx.soltar_tudo()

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

    @property
    def rodando(self):
        return bool(self._thread and self._thread.is_alive())

    # ---- ajudas
    def ponto_sobre_app(self, ponto=None):
        area = self.area_proibida
        if not area:
            return False
        x, y = ponto or self.mouse.position
        return area[0] <= x <= area[2] and area[1] <= y <= area[3]

    def _esperar(self, segundos):
        """Espera em pedacinhos (volta cedo se pausar ou parar). Usada pelo clicker."""
        fim = time.perf_counter() + segundos
        while not self._parar.is_set() and self._ativo.is_set():
            resta = fim - time.perf_counter()
            if resta <= 0:
                return
            self._parar.wait(min(resta, 0.05))

    def _esperar_pausavel(self, segundos):
        """Espera o tempo todo, congelando enquanto estiver pausado. Usada nas gravações."""
        resta = segundos
        ultimo = time.perf_counter()
        while resta > 0 and not self._parar.is_set():
            if not self._ativo.is_set():
                self._ativo.wait(0.1)
                ultimo = time.perf_counter()
                continue
            agora = time.perf_counter()
            resta -= agora - ultimo
            ultimo = agora
            if resta > 0:
                self._parar.wait(min(resta, 0.05))

    # ---- clicar / apertar tecla repetidamente
    def _laco(self, acao, intervalo, limite, usa_mouse, jitter, limite_s, alvo):
        inicio = time.perf_counter()
        proximo = inicio
        while not self._parar.is_set():
            if not self._ativo.is_set():          # pausado
                t0 = time.perf_counter()
                self._ativo.wait(0.1)
                self._pausa_total += time.perf_counter() - t0
                proximo = time.perf_counter()
                continue
            if limite_s and time.perf_counter() - inicio - self._pausa_total >= limite_s:
                self.concluido, self.motivo = True, "tempo"
                return
            if usa_mouse and self.ponto_sobre_app(alvo):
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
                self.concluido, self.motivo = True, "limite"
                return
            # Agenda o próximo clique a partir do horário previsto (evita "atrasar" aos poucos)
            passo = intervalo
            if jitter:
                passo = max(intervalo * random.uniform(1 - jitter / 100, 1 + jitter / 100),
                            1 / MAX_CPS)
            proximo += passo
            espera = proximo - time.perf_counter()
            if espera > 0:
                self._esperar(espera)
            else:
                proximo = time.perf_counter()

    # ---- reproduzir uma gravação
    def _laco_gravacao(self, eventos, repeticoes, velocidade):
        botoes = {"left": mouse.Button.left, "right": mouse.Button.right,
                  "middle": mouse.Button.middle}
        botoes_presos, teclas_presas = set(), set()
        self.total_passos = len(eventos)
        try:
            while not self._parar.is_set():
                anterior = 0.0
                for i, ev in enumerate(eventos):
                    self.passo = i + 1
                    espera = (ev["t"] - anterior) / velocidade
                    anterior = ev["t"]
                    if espera > 0:
                        self._esperar_pausavel(espera)
                    if self._parar.is_set():
                        return
                    tipo = ev["tipo"]
                    if tipo == "clique":
                        self.mouse.position = (ev["x"], ev["y"])
                        botao = botoes[ev["botao"]]
                        if ev["pressionado"]:
                            self.mouse.press(botao)
                            botoes_presos.add(botao)
                        else:
                            self.mouse.release(botao)
                            botoes_presos.discard(botao)
                    elif tipo == "tecla":
                        tecla = texto_para_tecla(ev["tecla"])
                        if ev["pressionado"]:
                            self.teclado.press(tecla)
                            teclas_presas.add(tecla)
                        else:
                            self.teclado.release(tecla)
                            teclas_presas.discard(tecla)
                    elif tipo == "rolar":
                        self.mouse.position = (ev["x"], ev["y"])
                        self.mouse.scroll(ev["dx"], ev["dy"])
                self.contagem += 1
                if repeticoes and self.contagem >= repeticoes:
                    self.concluido, self.motivo = True, "limite"
                    return
                self._esperar_pausavel(0.05)   # respiro entre uma repetição e outra
        except Exception as e:
            self.erro = str(e)
        finally:
            for botao in botoes_presos:        # nunca deixa botão/tecla "agarrado"
                try:
                    self.mouse.release(botao)
                except Exception:
                    pass
            for tecla in teclas_presas:
                try:
                    self.teclado.release(tecla)
                except Exception:
                    pass


# =====================================================================
# COMPONENTES VISUAIS (desenhados à mão no Canvas, com cantos arredondados)
# =====================================================================
ESTILOS_BOTAO = {
    # estilo: (fundo, fundo ao passar o mouse, cor do texto)
    "primario": (COR["destaque"], COR["destaque_hover"], "#ffffff"),
    "aviso": (COR["amarelo"], COR["amarelo_hover"], COR["escuro"]),
    "perigo": (COR["vermelho"], COR["vermelho_hover"], COR["escuro"]),
    "secundario": (COR["campo"], COR["campo_hover"], COR["texto"]),
    "chip": (COR["campo"], COR["campo_hover"], COR["texto"]),
    "chip_ativo": (COR["destaque"], COR["destaque"], "#ffffff"),
    "tecla": (COR["campo"], COR["campo"], COR["texto"]),
}


class Botao(tk.Canvas):
    """Botão arredondado com efeito ao passar o mouse, ao apertar e estado desabilitado."""

    def __init__(self, pai, texto, comando, estilo="secundario", tamanho=10, padx=14, pady=8,
                 fundo=None, raio=9, titulo=False, interativo=True):
        self._fonte = fonte(tamanho, "bold", titulo)
        self._medidor = tkfont.Font(font=self._fonte)
        self._padx, self._pady, self._raio = px(padx), px(pady), px(raio)
        super().__init__(pai, bg=fundo or COR["fundo"], highlightthickness=0, bd=0)
        self.texto = texto
        self.comando = comando
        self.estilo = estilo
        self.interativo = interativo
        self.habilitado = True
        self._dentro = False
        self._apertado = False
        self._medir()
        if interativo:
            self.bind("<Enter>", lambda e: self._hover(True))
            self.bind("<Leave>", lambda e: self._hover(False))
            self.bind("<ButtonPress-1>", self._pressionar)
            self.bind("<ButtonRelease-1>", self._clique)
        self.bind("<Configure>", lambda e: self._pintar())
        self._pintar()

    def _medir(self):
        largura = self._medidor.measure(self.texto) + 2 * self._padx
        altura = self._medidor.metrics("linespace") + 2 * self._pady
        self.config(width=largura, height=altura)

    def _tamanho(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1 or h <= 1:
            w, h = int(self["width"]), int(self["height"])
        return w, h

    def _hover(self, dentro):
        self._dentro = dentro
        if not dentro:
            self._apertado = False
        self._pintar()

    def _pressionar(self, e):
        if self.habilitado:
            self._apertado = True
            self._pintar()

    def _clique(self, e):
        self._apertado = False
        w, h = self._tamanho()
        dentro = 0 <= e.x <= w and 0 <= e.y <= h
        self._pintar()
        if self.habilitado and dentro and self.comando:
            self.comando()

    def _pintar(self):
        self.delete("all")
        w, h = self._tamanho()
        if not self.habilitado:
            fundo, texto = COR["campo"], COR["fraco"]
        else:
            base, hover, texto = ESTILOS_BOTAO[self.estilo]
            fundo = hover if (self._dentro and self.interativo) else base
            if self._apertado:
                fundo = misturar(fundo, "#000000", 0.18)
        retangulo_arredondado(self, 0, 0, w, h, self._raio, fill=fundo, outline="")
        self.create_text(w / 2, h / 2, text=self.texto, font=self._fonte, fill=texto)
        self.config(cursor="hand2" if (self.habilitado and self.interativo) else "arrow")

    def atualizar(self, texto=None, estilo=None, habilitado=None):
        if texto is not None and texto != self.texto:
            self.texto = texto
            self._medir()
        if estilo is not None:
            self.estilo = estilo
        if habilitado is not None:
            self.habilitado = habilitado
        self._pintar()


class Abas(tk.Frame):
    """Barra de abas com um traço colorido embaixo da aba ativa."""

    def __init__(self, pai, itens, ao_mudar):
        super().__init__(pai, bg=COR["fundo"])
        self.ao_mudar = ao_mudar
        self.atual = itens[0][0]
        self.itens = {}
        for i, (chave, rotulo) in enumerate(itens):
            col = tk.Frame(self, bg=COR["fundo"], cursor="hand2")
            col.grid(row=0, column=i, sticky="nsew")
            self.columnconfigure(i, weight=1, uniform="aba")
            lbl = tk.Label(col, text=rotulo, font=fonte(12, "bold", True), bg=COR["fundo"],
                           pady=px(9), cursor="hand2")
            lbl.pack(fill="x")
            barra = tk.Frame(col, height=px(3), bg=COR["borda"])
            barra.pack(fill="x")
            for w in (col, lbl):
                w.bind("<Button-1>", lambda e, c=chave: self.selecionar(c))
                w.bind("<Enter>", lambda e, c=chave: self._pintar(c))
                w.bind("<Leave>", lambda e: self._pintar())
            self.itens[chave] = (lbl, barra)
        self._pintar()

    def selecionar(self, chave):
        if chave == self.atual:
            return
        self.atual = chave
        self._pintar()
        self.ao_mudar(chave)

    def _pintar(self, hover=None):
        for chave, (lbl, barra) in self.itens.items():
            if chave == self.atual:
                lbl.config(fg=COR["texto"])
                barra.config(bg=COR["destaque"])
            else:
                lbl.config(fg=COR["texto"] if chave == hover else COR["fraco"])
                barra.config(bg=COR["campo_hover"] if chave == hover else COR["borda"])


class Segmentado(tk.Canvas):
    """Seletor de opções lado a lado, com a opção escolhida destacada numa 'pílula'."""

    def __init__(self, pai, opcoes, variavel, ao_mudar=None, padx=12, fundo=None):
        self.opcoes = list(opcoes)
        self._fonte = fonte(9, "bold")
        medidor = tkfont.Font(font=self._fonte)
        self._m = px(3)
        self._larguras = [medidor.measure(t) + 2 * px(padx) for _, t in self.opcoes]
        altura = medidor.metrics("linespace") + 2 * px(7) + 2 * self._m
        super().__init__(pai, width=sum(self._larguras) + 2 * self._m, height=altura,
                         bg=fundo or COR["fundo"], highlightthickness=0, bd=0)
        self.var = variavel
        self.ao_mudar = ao_mudar
        self.habilitado = True
        self._sobre = None
        self.bind("<Configure>", lambda e: self._pintar())
        self.bind("<Motion>", lambda e: self._marcar(self._em(e.x)))
        self.bind("<Leave>", lambda e: self._marcar(None))
        self.bind("<Button-1>", self._clicar)
        variavel.trace_add("write", lambda *a: self._pintar())
        self._pintar()

    def _tamanho(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1 or h <= 1:
            w, h = int(self["width"]), int(self["height"])
        return w, h

    def _segmentos(self):
        w, _ = self._tamanho()
        extra = max(0, w - 2 * self._m - sum(self._larguras)) / len(self._larguras)
        x, res = self._m, []
        for (chave, rotulo), larg in zip(self.opcoes, self._larguras):
            res.append((x, x + larg + extra, chave, rotulo))
            x += larg + extra
        return res

    def _em(self, x):
        for x1, x2, chave, _ in self._segmentos():
            if x1 <= x < x2:
                return chave
        return None

    def _marcar(self, chave):
        if chave != self._sobre:
            self._sobre = chave
            self._pintar()

    def _clicar(self, e):
        chave = self._em(e.x)
        if chave is None or not self.habilitado or self.var.get() == chave:
            return
        self.var.set(chave)
        if self.ao_mudar:
            self.ao_mudar(chave)

    def _pintar(self):
        self.delete("all")
        w, h = self._tamanho()
        m = self._m
        retangulo_arredondado(self, 0, 0, w, h, px(10), fill=COR["campo"], outline="")
        for x1, x2, chave, rotulo in self._segmentos():
            if chave == self.var.get():
                cor_f = COR["destaque"] if self.habilitado else COR["borda"]
                retangulo_arredondado(self, x1, m, x2, h - m, px(8), fill=cor_f, outline="")
                cor_t = "#ffffff" if self.habilitado else COR["suave"]
            elif chave == self._sobre and self.habilitado:
                retangulo_arredondado(self, x1, m, x2, h - m, px(8), fill=COR["campo_hover"],
                                      outline="")
                cor_t = COR["texto"]
            else:
                cor_t = COR["suave"] if self.habilitado else COR["fraco"]
            self.create_text((x1 + x2) / 2, h / 2, text=rotulo, font=self._fonte, fill=cor_t)
        self.config(cursor="hand2" if self.habilitado else "arrow")

    def set_enabled(self, ligado):
        self.habilitado = ligado
        self._pintar()


class Interruptor(tk.Canvas):
    """Chave liga/desliga (estilo celular)."""

    def __init__(self, pai, variavel, ao_mudar=None, fundo=None):
        self.w, self.h = px(42), px(24)
        super().__init__(pai, width=self.w, height=self.h, bg=fundo or COR["fundo"],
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
            cor = COR["destaque"] if ligado else COR["campo_hover"]
        w, h, r = self.w, self.h, self.h / 2
        self.create_oval(0, 0, h, h, fill=cor, outline="")
        self.create_oval(w - h, 0, w, h, fill=cor, outline="")
        self.create_rectangle(r, 0, w - r, h, fill=cor, outline="")
        m = px(3)
        cx = w - r if ligado else r
        bolinha = "#ffffff" if self.habilitado else COR["fraco"]
        self.create_oval(cx - r + m, m, cx + r - m, h - m, fill=bolinha, outline="")
        self.config(cursor="hand2" if self.habilitado else "arrow")

    def set_enabled(self, ligado):
        self.habilitado = ligado
        self._desenhar()


class Deslizante(tk.Canvas):
    """Barra deslizante com trilho arredondado e bolinha (substitui o slider padrão)."""

    def __init__(self, pai, ao_mover, fundo=None):
        self.h = px(24)
        super().__init__(pai, height=self.h, bg=fundo or COR["fundo"], highlightthickness=0,
                         cursor="hand2")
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
        self.create_oval(cx - r + 3, 3, cx + r - 3, h - 3,
                         fill="#ffffff" if self.habilitado else COR["fraco"], outline=cor, width=2)
        self.config(cursor="hand2" if self.habilitado else "arrow")

    def set_enabled(self, ligado):
        self.habilitado = ligado
        self._desenhar()


class Mostrador(tk.Canvas):
    """O mostrador redondo: mostra o estado com marcas que acendem e serve de botão Iniciar/Pausar.

    - parado: botão de play
    - preparando: as marcas apagam conforme a contagem regressiva
    - rodando: com quantidade definida, as marcas enchem com o progresso;
               sem limite, um "cometa" gira em volta
    - gravando: as marcas pulsam em vermelho
    """

    CORES = {"parado": "destaque_texto", "contando": "amarelo", "rodando": "verde",
             "pausado": "amarelo", "gravando": "vermelho"}

    def __init__(self, pai, comando, tamanho=232):
        self.d = px(tamanho)
        super().__init__(pai, width=self.d, height=self.d, bg=COR["painel"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.comando = comando
        self.estado = "parado"
        self.progresso = None     # None ou 0..1
        self.angulo = 0.0
        self.fase = 0.0
        self.texto = "0"
        self.cor_texto = COR["texto"]
        self.rotulo_inicio = "Iniciar"
        self.dica_inicio = ""
        self.legenda_curta = ""
        self.hover = False
        self.habilitado = True
        self._agendado = False
        self.bind("<Enter>", lambda e: self._marcar(True))
        self.bind("<Leave>", lambda e: self._marcar(False))
        self.bind("<ButtonRelease-1>", self._clique)
        self.desenhar()

    def _marcar(self, dentro):
        self.hover = dentro
        self.desenhar()

    def _clique(self, e):
        c = self.d / 2
        if self.habilitado and self.comando and math.hypot(e.x - c, e.y - c) <= c:
            self.comando()

    def agendar(self):
        """Pede um redesenho (vários pedidos seguidos viram um só)."""
        if not self._agendado:
            self._agendado = True
            self.after_idle(self.desenhar)

    def tick(self, dt):
        if self.estado == "rodando" and self.progresso is None:
            self.angulo = (self.angulo + dt * 200) % 360
            self.desenhar()
        elif self.estado == "gravando":
            self.fase += dt * 4.0
            self.desenhar()

    def _brilho(self, i, n):
        e, p = self.estado, self.progresso
        if e == "parado":
            return 0.0
        if e == "gravando":
            return 0.45 + 0.4 * math.sin(self.fase)
        if p is not None:
            return 1.0 if (i + 0.5) / n <= p else 0.0
        distancia = (self.angulo / 360 * n - i) % n
        return max(0.0, 1 - distancia / 16)

    def desenhar(self):
        self._agendado = False
        self.delete("all")
        c = self.d / 2
        cor = COR[self.CORES[self.estado]]
        r_ext = c - px(4)
        n = 60
        for i in range(n):
            a = math.radians(-90 + i * 360 / n)
            longa = i % 5 == 0
            r_int = r_ext - (px(13) if longa else px(8))
            base = misturar(COR["borda"], COR["suave"], 0.22) if longa else COR["borda"]
            self.create_line(c + r_int * math.cos(a), c + r_int * math.sin(a),
                             c + r_ext * math.cos(a), c + r_ext * math.sin(a),
                             fill=misturar(base, cor, self._brilho(i, n)),
                             width=px(3) if longa else px(2), capstyle="round")

        r = r_ext - px(24)
        ativo = self.hover and self.habilitado
        fundo = COR["campo_hover"] if ativo else COR["campo"]
        forca = 0.6 if self.estado != "parado" else (0.95 if ativo else 0.45)
        self.create_oval(c - r, c - r, c + r, c + r, fill=fundo,
                         outline=misturar(COR["borda"], cor, forca), width=px(2))

        e = self.estado
        if e == "parado":
            s = px(30)
            cy = c - px(16)
            self.create_polygon(c - s * 0.36, cy - s * 0.5, c - s * 0.36, cy + s * 0.5,
                                c + s * 0.52, cy, fill=cor, outline=cor, joinstyle="round",
                                width=px(3))
            self.create_text(c, cy + s * 0.5 + px(20), text=self.rotulo_inicio,
                             font=fonte(13, "bold", True), fill=COR["texto"])
            self.create_text(c, cy + s * 0.5 + px(40), text=self.dica_inicio, font=fonte(8),
                             fill=COR["suave"])
            return

        tam = 40 if len(self.texto) <= 4 else (30 if len(self.texto) <= 6 else 22)
        self.create_text(c, c - px(6), text=self.texto, font=fonte(tam, "bold", True),
                         fill=self.cor_texto)
        legenda = {"contando": "preparando", "pausado": "pausado"}.get(e, self.legenda_curta)
        self.create_text(c, c + px(32), text=legenda, font=fonte(9), fill=COR["suave"])
        if e == "gravando":
            rp = px(4) + px(2) * (1 + math.sin(self.fase)) / 2
            y = c - px(48)
            self.create_oval(c - rp, y - rp, c + rp, y + rp, fill=COR["vermelho"], outline="")
        elif e == "pausado":
            y, a, g = c - px(48), px(5), px(3)
            self.create_rectangle(c - g - a, y - a, c - g, y + a, fill=cor, outline="")
            self.create_rectangle(c + g, y - a, c + g + a, y + a, fill=cor, outline="")


class _Numero:
    """Ponte para o código antigo que escrevia no 'lbl_numero': agora o número vai no mostrador."""

    def __init__(self, mostrador):
        self.m = mostrador

    def config(self, text=None, fg=None):
        if text is not None:
            self.m.texto = str(text)
        if fg is not None:
            self.m.cor_texto = fg
        self.m.agendar()


class Ensinador(tk.Toplevel):
    """Tela cheia com a 'foto' do jogo: você arrasta para marcar a área e clica na cor."""

    def __init__(self, raiz, img, alvo, ao_terminar):
        super().__init__(raiz)
        self.img, self.alvo, self.ao_terminar = img, alvo, ao_terminar
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.geometry(f"{img.w}x{img.h}+0+0")
        self.configure(bg="#000000", cursor="crosshair")
        self.foto = tk.PhotoImage(data=visao.para_ppm(img))
        self.cv = tk.Canvas(self, width=img.w, height=img.h, highlightthickness=0, bd=0,
                            bg="#000000", cursor="crosshair")
        self.cv.pack()
        self.cv.create_image(0, 0, anchor="nw", image=self.foto)
        self.etapa = "regiao"
        self.inicio = None
        self.regiao = None
        self._ret = None
        self.cv.bind("<ButtonPress-1>", self._apertou)
        self.cv.bind("<B1-Motion>", self._arrastou)
        self.cv.bind("<ButtonRelease-1>", self._soltou)
        self.bind("<Escape>", lambda e: self._fim(None))
        if alvo.get("tipo") == "ponto":
            self.etapa = "ponto"
            self._faixa(f"Clique em: {alvo['nome']}",
                        f"{alvo.get('dica', 'Clique no lugar exato').rstrip('.')}.  Esc cancela.")
        else:
            self._faixa(f"Arraste para marcar a área de: {alvo['nome']}",
                        "Marque um retângulo justo em volta do que deve ser vigiado.  Esc cancela.")
        self.after(50, self.focus_force)

    def _faixa(self, titulo, sub):
        self.cv.delete("faixa")
        w = self.img.w
        largura = min(px(720), w - px(40))
        x1, y1 = (w - largura) / 2, px(24)
        retangulo_arredondado(self.cv, x1, y1, x1 + largura, y1 + px(70), px(14),
                              fill=COR["painel"], outline=COR["destaque"], width=2, tags="faixa")
        self.cv.create_text(w / 2, y1 + px(24), text=titulo, fill=COR["texto"],
                            font=fonte(13, "bold", True), tags="faixa")
        self.cv.create_text(w / 2, y1 + px(50), text=sub, fill=COR["suave"], font=fonte(9),
                            tags="faixa")

    def _apertou(self, e):
        if self.etapa == "regiao":
            self.inicio = (e.x, e.y)
            if self._ret:
                self.cv.delete(self._ret)
            self._ret = self.cv.create_rectangle(e.x, e.y, e.x, e.y, outline=COR["verde"], width=2)

    def _arrastou(self, e):
        if self.etapa == "regiao" and self.inicio and self._ret:
            self.cv.coords(self._ret, self.inicio[0], self.inicio[1], e.x, e.y)

    def _soltou(self, e):
        if self.etapa == "ponto":
            self._fim({"ponto": [e.x + self.img.x, e.y + self.img.y]})
        elif self.etapa == "regiao" and self.inicio:
            x1, x2 = sorted((self.inicio[0], e.x))
            y1, y2 = sorted((self.inicio[1], e.y))
            self.inicio = None
            if x2 - x1 < 4 or y2 - y1 < 4:
                self._faixa("Área pequena demais. Arraste de novo.",
                            "Segure o botão e arraste para formar um retângulo.  Esc cancela.")
                return
            self.regiao = (x1, y1, x2, y2)
            self.etapa = "cor"
            self._faixa("Agora clique na cor que deve ser procurada",
                        "Clique dentro do retângulo verde, bem em cima da cor.  Esc cancela.")
        elif self.etapa == "cor":
            x1, y1, x2, y2 = self.regiao
            if not (x1 <= e.x < x2 and y1 <= e.y < y2):
                self._faixa("Clique dentro do retângulo verde",
                            "A cor precisa estar dentro da área marcada.  Esc cancela.")
                return
            cor = self.img.cor_media(e.x, e.y)
            fracao, _ = visao.analisar_cor(self.img.recorte(x1, y1, x2, y2), cor, 40)
            self._fim({"regiao": [x1 + self.img.x, y1 + self.img.y, x2 + self.img.x, y2 + self.img.y],
                       "cor": list(cor), "fracao_ref": round(max(fracao, 0.001), 4),
                       "tolerancia": 40})

    def _fim(self, resultado):
        self.destroy()
        self.ao_terminar(resultado)


# =====================================================================
# APLICATIVO (a janela)
# =====================================================================
class App:
    def __init__(self, root):
        self.root = root
        self.cfg = carregar_config()
        try:   # avisos no Discord rodam em segundo plano (só mandam algo se tiver link)
            discord_avisos.iniciar_em_segundo_plano()
        except Exception:
            pass
        self.executor = Executor()
        self.gravador = Gravador(lambda: self.executor.area_proibida)
        self.fila = queue.Queue()         # teclas vindas do "ouvinte" global
        self.estado = "parado"            # parado | contando | rodando | pausado | gravando
        self.trabalho = "clicar"          # o que está rodando: "clicar" ou "gravacao"
        self.pagina = "clicar"
        self.capturando = None            # None ou o nome da opção que espera uma tecla
        self._teclas_presas = set()
        self._ultima_tecla = (None, 0.0)
        self._after_contagem = None
        self._after_msg = None
        self._sinc = False                # evita loop entre slider e campo
        self._retomando = False
        self._estado_antes = "parado"
        self._restante = 0
        self._gravacoes = []              # lista mostrada na aba Gravador
        self._eventos_em_uso = []         # gravação que está sendo reproduzida
        self._resumo = None               # frase mostrada embaixo do mostrador
        self._t_ciclo = time.perf_counter()
        self.controles = []               # o que fica travado durante a execução
        self.tarefas, self._erros_tarefas = tf.carregar_tarefas()
        self._controles_tarefa = []       # controles da aba Tarefas (refeitos ao trocar)
        self._tarefa_rodando = None
        self._ensinando = False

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
        r.title("AutoClicker 2")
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
    def _rotulo(self, pai, texto, cor="texto", tamanho=10, peso="normal", fundo="fundo",
                titulo=False):
        return tk.Label(pai, text=texto, bg=COR[fundo], fg=COR[cor],
                        font=fonte(tamanho, peso, titulo))

    def _campo(self, pai, var, largura=7, tamanho=13, titulo=True):
        e = tk.Entry(pai, textvariable=var, width=largura, justify="center",
                     bg=COR["campo"], fg=COR["texto"], insertbackground=COR["texto"],
                     disabledbackground=COR["fundo"], disabledforeground=COR["fraco"],
                     relief="flat", font=fonte(tamanho, "bold" if titulo else "normal", titulo),
                     highlightthickness=1, highlightbackground=COR["borda"],
                     highlightcolor=COR["destaque"])
        self.controles.append(e)
        return e

    def _secao(self, pai, titulo, ultimo=False):
        secao = tk.Frame(pai, bg=COR["fundo"])
        secao.pack(fill="x", pady=(0, 0 if ultimo else px(16)))
        self._rotulo(secao, titulo, tamanho=12, peso="bold", titulo=True).pack(anchor="w",
                                                                              pady=(0, px(4)))
        return secao

    def _linha(self, pai, rotulo, dica=None, separador=True):
        """Linha de ajuste: texto à esquerda; o controle vai à direita (pack side='right').
        A linha inteira (com o separador) fica em linha.externo, para esconder/mostrar."""
        externo = tk.Frame(pai, bg=COR["fundo"])
        externo.pack(fill="x")
        linha = tk.Frame(externo, bg=COR["fundo"])
        linha.pack(fill="x", pady=px(7))
        esquerda = tk.Frame(linha, bg=COR["fundo"])
        esquerda.pack(side="left")
        self._rotulo(esquerda, rotulo).pack(anchor="w")
        if dica:
            self._rotulo(esquerda, dica, cor="fraco", tamanho=8).pack(anchor="w")
        if separador:
            tk.Frame(externo, bg=COR["borda"], height=1).pack(fill="x")
        linha.externo = externo
        return linha

    def _interruptor(self, pai, variavel, ao_mudar, fundo=None):
        sw = Interruptor(pai, variavel, ao_mudar=ao_mudar, fundo=fundo)
        self.controles.append(sw)
        return sw

    def _segmentado(self, pai, opcoes, variavel, ao_mudar, padx=12):
        seg = Segmentado(pai, opcoes, variavel, ao_mudar=ao_mudar, padx=padx)
        self.controles.append(seg)
        return seg

    def _lista(self, pai, altura):
        lb = tk.Listbox(pai, height=altura, bg=COR["campo"], fg=COR["texto"],
                        selectbackground=COR["destaque"], selectforeground="#ffffff",
                        disabledforeground=COR["fraco"], relief="flat", highlightthickness=0,
                        activestyle="none", exportselection=False, font=fonte(10), bd=px(6))
        self.controles.append(lb)
        return lb

    def _montar_interface(self):
        esquerda = tk.Frame(self.root, bg=COR["painel"], padx=px(26), pady=px(22))
        esquerda.grid(row=0, column=0, sticky="nsew")
        direita = tk.Frame(self.root, bg=COR["fundo"], padx=px(30), pady=px(16))
        direita.grid(row=0, column=1, sticky="nsew")
        self.root.rowconfigure(0, weight=1)
        self._montar_painel(esquerda)

        self.abas = Abas(direita, [("clicar", "Clicar"), ("gravador", "Gravador"),
                                   ("tarefas", "Tarefas"), ("recomendado", "Ideal"),
                                   ("perfis", "Perfis"), ("opcoes", "Opções")], self._ir_para)
        self.abas.pack(fill="x", pady=(0, px(18)))

        # Páginas (uma por aba)
        self.area_paginas = tk.Frame(direita, bg=COR["fundo"])
        self.area_paginas.pack(fill="both", expand=True)
        self.paginas = {}
        for chave, montar in (("clicar", self._montar_clicar), ("gravador", self._montar_gravador),
                              ("tarefas", self._montar_tarefas),
                              ("recomendado", self._montar_recomendado), ("perfis", self._montar_perfis),
                              ("opcoes", self._montar_opcoes)):
            quadro = tk.Frame(self.area_paginas, bg=COR["fundo"])
            montar(quadro)
            self.paginas[chave] = quadro

        # Deixa a área das abas com altura fixa (a da maior), para a janela não "pular"
        maior = 0
        for quadro in self.paginas.values():
            quadro.pack(fill="x")
            self.root.update_idletasks()
            maior = max(maior, quadro.winfo_reqheight())
            quadro.pack_forget()
        self.area_paginas.pack_propagate(False)
        self.area_paginas.config(width=px(470), height=maior)
        self._ir_para("clicar")

    def _desenhar_logo(self, cv, t):
        """Marca do app: seta do mouse com 'ondas' de clique, num quadrado arredondado."""
        retangulo_arredondado(cv, 0, 0, t, t, px(10), fill=COR["destaque"], outline="")
        u = t / 36
        seta = [(11, 9), (11, 27), (15.5, 22.5), (19, 30), (22, 28.6), (18.6, 21.4), (25, 21.4)]
        cv.create_polygon([v * u for p in seta for v in p], fill="#ffffff", outline="")
        for raio in (5, 9):
            cv.create_arc((11 - raio) * u, (9 - raio) * u, (11 + raio) * u, (9 + raio) * u,
                          start=100, extent=-110, style="arc", outline="#ffffff", width=px(1.6))

    def _montar_painel(self, p):
        """Coluna da esquerda: marca, status, mostrador, botões e atalhos."""
        topo = tk.Frame(p, bg=COR["painel"])
        topo.pack(fill="x")
        t = px(36)
        logo = tk.Canvas(topo, width=t, height=t, bg=COR["painel"], highlightthickness=0)
        logo.pack(side="left", padx=(0, px(10)))
        self._desenhar_logo(logo, t)
        nomes = tk.Frame(topo, bg=COR["painel"])
        nomes.pack(side="left")
        self._rotulo(nomes, "AutoClicker", tamanho=16, peso="bold", fundo="painel",
                     titulo=True).pack(anchor="w")
        self._rotulo(nomes, "Clique, grave e repita.", cor="suave", tamanho=9,
                     fundo="painel").pack(anchor="w")

        self.lbl_status = tk.Label(p, font=fonte(9, "bold"), padx=px(12), pady=px(3))
        self.lbl_status.pack(pady=(px(20), px(6)))

        self.mostrador = Mostrador(p, self.alternar)
        self.mostrador.pack()
        self.lbl_numero = _Numero(self.mostrador)
        self.lbl_legenda = tk.Label(p, bg=COR["painel"], fg=COR["suave"], font=fonte(9),
                                    wraplength=px(250), justify="center", height=2, width=34)
        self.lbl_legenda.pack(fill="x", pady=(px(4), px(10)))

        self.b_principal = Botao(p, "", self.alternar, estilo="primario", tamanho=11, pady=11,
                                 fundo=COR["painel"], raio=12, titulo=True)
        self.b_principal.pack(fill="x")
        self.b_parar = Botao(p, "", self.parar, estilo="perigo", tamanho=11, pady=11,
                             fundo=COR["painel"], raio=12, titulo=True)
        self.b_parar.pack(fill="x", pady=(px(8), 0))

        # Atalhos em "teclas" (atualizados quando você troca um atalho)
        grade = tk.Frame(p, bg=COR["painel"])
        grade.pack(fill="x", pady=(px(18), 0))
        grade.columnconfigure(0, weight=1, uniform="leg")
        grade.columnconfigure(1, weight=1, uniform="leg")
        self.chips_atalho = {}
        for i, (chave, rotulo) in enumerate((("atalho_alternar", "iniciar / pausar"),
                                             ("atalho_parar", "parar"),
                                             ("atalho_gravar", "gravar"),
                                             ("atalho_posicao", "ponto fixo"))):
            cel = tk.Frame(grade, bg=COR["painel"])
            cel.grid(row=i // 2, column=i % 2, sticky="w", pady=(0, px(6)))
            chip = Botao(cel, "", None, estilo="tecla", tamanho=8, padx=7, pady=2,
                         fundo=COR["painel"], raio=5, titulo=True, interativo=False)
            chip.pack(side="left")
            self._rotulo(cel, rotulo, cor="suave", tamanho=8, fundo="painel").pack(
                side="left", padx=(px(6), 0))
            self.chips_atalho[chave] = chip

        self.lbl_msg = tk.Label(p, bg=COR["painel"], fg=COR["suave"], font=fonte(9),
                                wraplength=px(250), justify="center", height=3, width=34)
        self.lbl_msg.pack(fill="x", pady=(px(8), 0))

    def _ir_para(self, chave):
        for quadro in self.paginas.values():
            quadro.pack_forget()
        self.paginas[chave].pack(fill="both", expand=True)
        self.pagina = chave
        if chave == "gravador":
            self._atualizar_lista_gravacoes()
        if chave == "recomendado":
            self._mostrar_recomendado()
        if self.estado == "parado":
            self._mostrar_legenda_parado()
        self._pintar_estado()

    # ---- aba Clicar
    def _montar_clicar(self, pagina):
        s = self._secao(pagina, "O que repetir")
        self.v_modo = tk.StringVar(value=self.cfg["modo"])
        self._segmentado(s, [("mouse", "Clique do mouse"), ("teclado", "Tecla do teclado")],
                         self.v_modo, lambda _: self._mudou_modo()).pack(fill="x", pady=(px(4), 0))
        self.area_modo = tk.Frame(s, bg=COR["fundo"])
        self.area_modo.pack(fill="x", pady=(px(4), 0))

        self.painel_mouse = tk.Frame(self.area_modo, bg=COR["fundo"])
        linha = self._linha(self.painel_mouse, "Botão do mouse")
        self.v_botao = tk.StringVar(value=self.cfg["botao"])
        self._segmentado(linha, [("esquerdo", "Esquerdo"), ("meio", "Meio"), ("direito", "Direito")],
                         self.v_botao, lambda v: self.cfg.update(botao=v), padx=10).pack(side="right")
        linha = self._linha(self.painel_mouse, "Clique duplo", separador=False)
        self.v_duplo = tk.BooleanVar(value=self.cfg["duplo"])
        self._interruptor(linha, self.v_duplo,
                          lambda: self.cfg.update(duplo=self.v_duplo.get())).pack(side="right")

        self.painel_teclado = tk.Frame(self.area_modo, bg=COR["fundo"])
        linha = self._linha(self.painel_teclado, "Tecla a pressionar",
                            dica="Clique no botão e aperte a tecla desejada", separador=False)
        self.b_tecla = Botao(linha, "", lambda: self._capturar("tecla"), estilo="chip",
                             tamanho=11, padx=16, pady=6, titulo=True)
        self.b_tecla.pack(side="right")
        self.controles.append(self.b_tecla)

        s = self._secao(pagina, "Velocidade")
        self.v_unidade = tk.StringVar(value=self.cfg["unidade"])
        self._segmentado(s, [("cps", "Ações por segundo"), ("ms", "Intervalo em ms")],
                         self.v_unidade, self._trocar_unidade).pack(fill="x", pady=(px(4), 0))
        linha = tk.Frame(s, bg=COR["fundo"])
        linha.pack(fill="x", pady=(px(12), px(6)))
        self.v_vel = tk.StringVar()
        e = self._campo(linha, self.v_vel, largura=6, tamanho=18)
        e.pack(side="left", ipady=px(3))
        e.bind("<Return>", lambda ev: (self._aplicar_velocidade(), self.root.focus_set()))
        e.bind("<FocusOut>", lambda ev: self._aplicar_velocidade())
        self.lbl_unidade = self._rotulo(linha, "", cor="suave")
        self.lbl_unidade.pack(side="left", padx=(px(12), 0))
        self.lbl_equivalente = self._rotulo(linha, "", cor="fraco", tamanho=9)
        self.lbl_equivalente.pack(side="right")
        self.escala = Deslizante(s, self._slider_movido)
        self.escala.pack(fill="x", pady=(px(2), 0))
        self.controles.append(self.escala)

        s = self._secao(pagina, "Repetições", ultimo=True)
        linha = self._linha(s, "Repetir até eu parar")
        self.v_infinito = tk.BooleanVar(value=self.cfg["infinito"])
        self._interruptor(linha, self.v_infinito, self._mudou_infinito).pack(side="right")
        linha = self._linha(s, "Quantidade", separador=False)
        self.linha_qtd = linha.externo
        self._rotulo(linha, "vezes", cor="suave").pack(side="right")
        self.v_rep = tk.StringVar(value=str(self.cfg["repeticoes"]))
        e = self._campo(linha, self.v_rep, largura=8, tamanho=12)
        e.pack(side="right", padx=px(8), ipady=px(3))
        e.bind("<Return>", lambda ev: (self._aplicar_repeticoes(), self.root.focus_set()))
        e.bind("<FocusOut>", lambda ev: self._aplicar_repeticoes())

    # ---- aba Gravador
    def _montar_gravador(self, pagina):
        s = self._secao(pagina, "Gravar ações")
        self._rotulo(s, "Grave cliques, rolagens e teclas para repetir quando quiser.",
                     cor="suave", tamanho=9).pack(anchor="w")
        self._rotulo(s, "⚠  Não grave enquanto digita senhas: as teclas ficam salvas num arquivo.",
                     cor="amarelo", tamanho=8).pack(anchor="w", pady=(px(4), px(10)))
        self.b_gravar = Botao(s, "", self.alternar_gravacao, estilo="perigo", tamanho=11,
                              pady=10, raio=12, titulo=True)
        self.b_gravar.pack(fill="x")

        s = self._secao(pagina, "Gravações salvas")
        self.lista = self._lista(s, 4)
        self.lista.pack(fill="x", pady=(px(4), 0))
        self.lista.bind("<<ListboxSelect>>", lambda e: self._escolheu_gravacao())
        linha = tk.Frame(s, bg=COR["fundo"])
        linha.pack(fill="x", pady=(px(8), 0))
        self.v_nome = tk.StringVar()
        e = self._campo(linha, self.v_nome, largura=16, tamanho=10, titulo=False)
        e.config(justify="left")
        e.pack(side="left", fill="x", expand=True, ipady=px(5))
        e.bind("<Return>", lambda ev: self._renomear_gravacao())
        self.b_renomear = Botao(linha, "Renomear", self._renomear_gravacao, tamanho=9, padx=12,
                                pady=6)
        self.b_renomear.pack(side="left", padx=(px(8), px(6)))
        self.b_excluir = Botao(linha, "Excluir", self._excluir_gravacao, tamanho=9, padx=12,
                               pady=6)
        self.b_excluir.pack(side="left")
        self.controles += [self.b_renomear, self.b_excluir]

        s = self._secao(pagina, "Reprodução", ultimo=True)
        linha = self._linha(s, "Velocidade")
        self.v_vel_macro = tk.StringVar(value=str(self.cfg["macro_velocidade"]))
        self._segmentado(linha, [(str(v), t) for v, t in OPCOES_VEL_MACRO], self.v_vel_macro,
                         lambda k: self.cfg.update(macro_velocidade=float(k)), padx=9).pack(side="right")
        linha = self._linha(s, "Repetir até eu parar")
        self.v_macro_inf = tk.BooleanVar(value=self.cfg["macro_infinito"])
        self._interruptor(linha, self.v_macro_inf, self._mudou_macro_infinito).pack(side="right")
        linha = self._linha(s, "Quantidade", separador=False)
        self.linha_macro_qtd = linha.externo
        self._rotulo(linha, "vezes", cor="suave").pack(side="right")
        self.v_macro_rep = tk.StringVar(value=str(self.cfg["macro_repeticoes"]))
        e = self._campo(linha, self.v_macro_rep, largura=6, tamanho=12)
        e.pack(side="right", padx=px(8), ipady=px(3))
        e.bind("<Return>", lambda ev: (self._aplicar_macro_repeticoes(), self.root.focus_set()))
        e.bind("<FocusOut>", lambda ev: self._aplicar_macro_repeticoes())

    # ---- aba Perfis
    def _montar_perfis(self, pagina):
        s = self._secao(pagina, "Salvar a configuração atual")
        self._rotulo(s, "Guarda modo, botão, velocidade, repetições e as opções de início e posição.",
                     cor="suave", tamanho=9).pack(anchor="w", pady=(0, px(10)))
        linha = tk.Frame(s, bg=COR["fundo"])
        linha.pack(fill="x")
        self.v_nome_perfil = tk.StringVar()
        e = self._campo(linha, self.v_nome_perfil, largura=18, tamanho=10, titulo=False)
        e.config(justify="left")
        e.pack(side="left", fill="x", expand=True, ipady=px(6))
        e.bind("<Return>", lambda ev: self._salvar_perfil())
        b = Botao(linha, "Salvar perfil", self._salvar_perfil, estilo="primario", tamanho=9,
                  padx=14, pady=7)
        b.pack(side="left", padx=(px(8), 0))
        self.controles.append(b)

        s = self._secao(pagina, "Meus perfis", ultimo=True)
        self.lista_perfis = self._lista(s, 7)
        self.lista_perfis.pack(fill="x", pady=(px(4), 0))
        self.lista_perfis.bind("<Double-Button-1>", lambda e: self._carregar_perfil())
        linha = tk.Frame(s, bg=COR["fundo"])
        linha.pack(fill="x", pady=(px(10), 0))
        for texto, cmd, estilo in (("Usar perfil", self._carregar_perfil, "primario"),
                                   ("Excluir", self._excluir_perfil, "secundario")):
            b = Botao(linha, texto, cmd, estilo=estilo, tamanho=9, padx=14, pady=7)
            b.pack(side="left", padx=(0, px(8)))
            self.controles.append(b)
        self._rotulo(linha, "ou clique duas vezes no perfil", cor="fraco", tamanho=8).pack(
            side="left", padx=(px(4), 0))

    # ---- aba Tarefas
    def _montar_tarefas(self, pagina):
        s = self._secao(pagina, "Tarefa")
        self.lista_tarefas = self._lista(s, 5)   # 05/12: cabem 5 tarefas sem rolar
        self.lista_tarefas.pack(fill="x", pady=(px(4), 0))
        self.lista_tarefas.bind("<<ListboxSelect>>", lambda e: self._escolheu_tarefa())
        self.lbl_desc_tarefa = self._rotulo(s, "", cor="suave", tamanho=9)
        self.lbl_desc_tarefa.config(wraplength=px(460), justify="left")
        self.lbl_desc_tarefa.pack(anchor="w", pady=(px(6), 0))

        # a parte "Ensinar ao programa" saiu da tela (pedido do arthur, 01/12): a pesca acha
        # tudo sozinha. O quadro continua existindo, só não aparece.
        self.quadro_alvos = tk.Frame(pagina, bg=COR["fundo"])

        # v48 (pedido do arthur, 06/12): "Ensinar jogando": a pessoa joga e o programa só olha
        # e aprende (ex.: a fisgada no "!" da pesca). Só aparece se a tarefa tiver ensinos.
        self.secao_ensinos = self._secao(pagina, "Ensinar jogando")
        self.quadro_ensinos = tk.Frame(self.secao_ensinos, bg=COR["fundo"])
        self.quadro_ensinos.pack(fill="x")

        s = self._secao(pagina, "Ajustes", ultimo=True)
        self.secao_ajustes = s
        self.quadro_ajustes = tk.Frame(s, bg=COR["fundo"])
        self.quadro_ajustes.pack(fill="x")

        self._ids_tarefas = sorted(self.tarefas, key=lambda i: self.tarefas[i].nome.lower())
        for i in self._ids_tarefas:
            t = self.tarefas[i]
            self.lista_tarefas.insert("end", f"  {t.nome}   ({t.jogo})")
        if self._ids_tarefas:
            atual = self.cfg["tarefa_atual"]
            indice = self._ids_tarefas.index(atual) if atual in self._ids_tarefas else 0
            self.lista_tarefas.selection_set(indice)
        self._mostrar_tarefa()

    def _tarefa_escolhida(self):
        sel = self.lista_tarefas.curselection()
        if sel and sel[0] < len(self._ids_tarefas):
            return self.tarefas[self._ids_tarefas[sel[0]]]
        return None

    def _escolheu_tarefa(self):
        t = self._tarefa_escolhida()
        if t:
            self.cfg["tarefa_atual"] = t.id
        self._mostrar_tarefa()

    def _dados_tarefa(self, t):
        return tf.ler_dados(t.id)

    def _ajustes_tarefa(self, t):
        salvos = self._dados_tarefa(t)["ajustes"]
        ajustes = t.ajustes_padrao()
        for p in t.parametros:
            v = salvos.get(p["id"])
            if p["tipo"] == "escolha" and v in [o[0] for o in p["opcoes"]]:
                ajustes[p["id"]] = v
            elif p["tipo"] == "bool" and isinstance(v, bool):
                ajustes[p["id"]] = v
        return ajustes

    def _alvos_faltando(self, t):
        alvos = self._dados_tarefa(t)["alvos"]
        return [a for a in t.alvos_necessarios(self._ajustes_tarefa(t))
                if not tf.alvo_valido(alvos.get(a["id"]))]

    def _mostrar_tarefa(self):
        """(Re)monta as linhas de 'Ensinar' e 'Ajustes' da tarefa escolhida."""
        for w in self._controles_tarefa:
            if w in self.controles:
                self.controles.remove(w)
        self._controles_tarefa = []
        for quadro in (self.quadro_alvos, self.quadro_ensinos, self.quadro_ajustes):
            for filho in quadro.winfo_children():
                filho.destroy()

        t = self._tarefa_escolhida()
        if not t:
            texto = "Nenhuma tarefa encontrada na pasta tarefas."
            if self._erros_tarefas:
                texto += " Erros: " + "; ".join(self._erros_tarefas)
            self.lbl_desc_tarefa.config(text=texto)
            return
        texto = t.descricao
        if self._erros_tarefas:
            texto += "  (Arquivos com erro: " + "; ".join(self._erros_tarefas) + ")"
        self.lbl_desc_tarefa.config(text=texto)

        n0 = len(self.controles)
        dados = self._dados_tarefa(t)
        ajustes = self._ajustes_tarefa(t)
        necessarios = t.alvos_necessarios(ajustes)
        for i, alvo in enumerate(necessarios):
            linha = self._linha(self.quadro_alvos, alvo["nome"], dica=alvo.get("dica"),
                                separador=i < len(necessarios) - 1)
            pronto = tf.alvo_valido(dados["alvos"].get(alvo["id"]))
            b = Botao(linha, "Refazer" if pronto else "Ensinar",
                      lambda a=alvo: self._ensinar_alvo(a),
                      estilo="secundario" if pronto else "primario", tamanho=9, padx=12, pady=5)
            b.pack(side="right")
            self.controles.append(b)
            self._rotulo(linha, "✓ pronto" if pronto else "falta ensinar",
                         cor="verde" if pronto else "amarelo", tamanho=9).pack(
                side="right", padx=(0, px(10)))

        if not necessarios:
            aviso = self._rotulo(self.quadro_alvos, getattr(t, "sem_alvos", "Nada para ensinar."),
                                 cor="verde", tamanho=9)
            aviso.config(wraplength=px(440), justify="left")
            aviso.pack(anchor="w", pady=(px(2), px(4)))

        ensinos = getattr(t, "ensinos", [])
        if ensinos:
            self.secao_ensinos.pack(fill="x", pady=(0, px(16)), before=self.secao_ajustes)
        else:
            self.secao_ensinos.pack_forget()
        for i, en in enumerate(ensinos):
            linha = self._linha(self.quadro_ensinos, en["nome"], separador=i < len(ensinos) - 1)
            feito = en["id"] in dados
            b = Botao(linha, "Refazer" if feito else "Ensinar",
                      lambda eid=en["id"]: self._iniciar_tarefa(ensinar=eid),
                      estilo="secundario" if feito else "primario", tamanho=9, padx=12, pady=5)
            b.pack(side="right")
            self.controles.append(b)
            self._rotulo(linha, "✓ ensinado" if feito else "não ensinado",
                         cor="verde" if feito else "suave", tamanho=9).pack(side="right", padx=(0, px(10)))
            texto_dica = en.get("dica", "")
            if feito and hasattr(t, "resumo_ensino"):
                texto_dica = t.resumo_ensino(en["id"], dados) + "  " + texto_dica
            dica = self._rotulo(self.quadro_ensinos, texto_dica, cor="fraco", tamanho=8)
            dica.config(wraplength=px(440), justify="left")
            dica.pack(anchor="w", pady=(0, px(4)))

        for i, p in enumerate(t.parametros):
            linha = self._linha(self.quadro_ajustes, p["nome"], separador=i < len(t.parametros) - 1)
            if p["tipo"] == "escolha":
                var = tk.StringVar(value=str(ajustes[p["id"]]))
                self._segmentado(linha, [(str(v), txt) for v, txt in p["opcoes"]], var,
                                 lambda k, pid=p["id"]: self._mudou_ajuste_tarefa(pid, k),
                                 padx=8).pack(side="right")
            elif p["tipo"] == "bool":
                var = tk.BooleanVar(value=bool(ajustes[p["id"]]))
                self._interruptor(linha, var, lambda pid=p["id"], v=var: self._mudou_ajuste_tarefa(
                    pid, v.get())).pack(side="right")
            linha.var = var   # mantém a variável viva enquanto a linha existir
        self._controles_tarefa = self.controles[n0:]
        if self.estado != "parado":
            self._pintar_estado()

    def _mudou_ajuste_tarefa(self, pid, valor):
        t = self._tarefa_escolhida()
        if not t:
            return
        dados = self._dados_tarefa(t)
        dados["ajustes"][pid] = valor
        try:
            tf.salvar_dados(t.id, dados)
        except OSError as e:
            self._mensagem(f"Não consegui salvar o ajuste: {e}", "erro")
        # alguns ajustes mudam o que precisa ser ensinado (ex.: tipo de minijogo)
        self.root.after_idle(self._mostrar_tarefa)

    # ---- ensinar (foto da tela + marcar área e cor)
    def _ensinar_alvo(self, alvo):
        if self.estado != "parado" or self._ensinando:
            return
        self._ensinando = True
        self.root.withdraw()
        aviso = tk.Toplevel(self.root)
        aviso.overrideredirect(True)
        aviso.attributes("-topmost", True)
        aviso.configure(bg=COR["destaque"])
        lbl = tk.Label(aviso, bg=COR["painel"], fg=COR["texto"], font=fonte(11, "bold", True),
                       padx=px(20), pady=px(12), justify="center")
        lbl.pack(padx=2, pady=2)
        self._aviso_captura = (aviso, lbl)
        self._contar_captura(alvo, 5)

    def _contar_captura(self, alvo, n):
        aviso, lbl = self._aviso_captura
        if n <= 0:
            aviso.destroy()
            self.root.after(250, lambda: self._capturar_para_ensinar(alvo))
            return
        lbl.config(text=f"Abra o jogo e deixe aparecer: {alvo['quando']}\n"
                        f"A foto da tela será tirada em {n} s")
        aviso.update_idletasks()
        x = (self.root.winfo_screenwidth() - aviso.winfo_reqwidth()) // 2
        aviso.geometry(f"+{max(x, 0)}+{px(16)}")
        self.root.after(1000, lambda: self._contar_captura(alvo, n - 1))

    def _capturar_para_ensinar(self, alvo):
        try:
            img = visao.capturar_tela()
        except Exception as e:
            self._ensinado(alvo, None, erro=f"Não consegui tirar a foto da tela: {e}")
            return
        Ensinador(self.root, img, alvo, lambda r: self._ensinado(alvo, r))

    def _ensinado(self, alvo, resultado, erro=None):
        self._ensinando = False
        self.root.deiconify()
        self.root.attributes("-topmost", bool(self.cfg["no_topo"]))
        if erro:
            self._mensagem(erro, "erro", 10)
            return
        if resultado is None:
            self._mensagem("Ensino cancelado.")
            return
        t = self._tarefa_escolhida()
        dados = self._dados_tarefa(t)
        dados["alvos"][alvo["id"]] = resultado
        try:
            tf.salvar_dados(t.id, dados)
        except OSError as e:
            self._mensagem(f"Não consegui salvar: {e}", "erro", 10)
            return
        self._mostrar_tarefa()
        if "ponto" in resultado:
            x, y = resultado["ponto"]
            self._mensagem(f"“{alvo['nome']}” ensinado: ponto {x}, {y} da tela.", "ok", 8)
            return
        r, g, b = resultado["cor"]
        if resultado["fracao_ref"] < 0.01:
            self._mensagem(f"“{alvo['nome']}” salvo, mas a cor quase não aparece na área. "
                           "Se não funcionar, refaça com um retângulo mais justo.", "aviso", 10)
        else:
            self._mensagem(f"“{alvo['nome']}” ensinado: cor RGB {r}, {g}, {b}.", "ok", 8)

    def _iniciar_tarefa(self, ensinar=None):
        t = self._tarefa_escolhida()
        if not t:
            self._mensagem("Escolha uma tarefa na lista.", "erro")
            return
        faltam = self._alvos_faltando(t)
        if faltam:
            self._mensagem("Ensine antes de iniciar: " + ", ".join(a["nome"] for a in faltam) + ".",
                           "erro", 8)
            return
        self.trabalho = "tarefa"
        self._tarefa_rodando = t
        self._ensinar_id = ensinar      # v48: None = tarefa normal
        salvar_config(self.cfg)
        self.root.focus_set()
        self._comecar_contagem(retomar=False)

    # ---- aba Ideal (configurações recomendadas)
    # Opções do próprio AutoClicker recomendadas para tarefas de jogo
    RECOMENDADO_APP = {
        "atraso": (5, "Começar", "5 s para você trocar para o jogo depois de apertar Iniciar."),
        "limite_segundos": (0, "Parar sozinho após", "Só no Esc: para rodar por horas."),
    }

    def _montar_recomendado(self, pagina):
        self.lbl_rec_titulo = self._rotulo(pagina, "", cor="suave", tamanho=9)
        self.lbl_rec_titulo.config(wraplength=px(460), justify="left")
        self.lbl_rec_titulo.pack(anchor="w", pady=(0, px(6)))
        s = self._secao(pagina, "Ajustes recomendados")
        self.quadro_rec = tk.Frame(s, bg=COR["fundo"])
        self.quadro_rec.pack(fill="x")
        b = Botao(s, "Aplicar recomendadas", self._aplicar_recomendado, estilo="primario",
                  tamanho=10, padx=16, pady=7)
        b.pack(anchor="e", pady=(px(8), 0))
        self.controles.append(b)
        s = self._secao(pagina, "Deixe o jogo assim", ultimo=True)
        self.lbl_dicas = self._rotulo(s, "", cor="suave", tamanho=9)
        self.lbl_dicas.config(wraplength=px(460), justify="left")
        self.lbl_dicas.pack(anchor="w")
        self._mostrar_recomendado()

    def _texto_opcao(self, p, valor):
        if p["tipo"] == "bool":
            return "Ligado" if valor else "Desligado"
        return dict((str(v), t) for v, t in p["opcoes"]).get(str(valor), str(valor))

    def _mostrar_recomendado(self):
        if not hasattr(self, "quadro_rec"):
            return
        for filho in self.quadro_rec.winfo_children():
            filho.destroy()
        t = self._tarefa_escolhida() if hasattr(self, "lista_tarefas") else None
        linhas = []          # (nome, por quê, recomendado em texto, igual?)
        if t:
            self.lbl_rec_titulo.config(text=f"Para a tarefa “{t.nome}” ({t.jogo}). Mude a tarefa "
                                            "na aba Tarefas.")
            ajustes = self._ajustes_tarefa(t)
            for p in t.parametros:
                if p["id"] in t.recomendado:
                    valor, por_que, *curto = t.recomendado[p["id"]]
                    linhas.append((p["nome"], por_que, curto[0] if curto else self._texto_opcao(p, valor),
                                   ajustes.get(p["id"]) == valor))
            self.lbl_dicas.config(text="\n".join("•  " + d for d in t.dicas) or "Nada especial.")
        else:
            self.lbl_rec_titulo.config(text="Nenhuma tarefa escolhida.")
            self.lbl_dicas.config(text="")
        opcoes = {"atraso": OPCOES_ATRASO, "limite_segundos": OPCOES_LIMITE}
        for chave, (valor, nome, por_que) in self.RECOMENDADO_APP.items():
            linhas.append((nome, por_que, dict(opcoes[chave]).get(valor, str(valor)),
                           self.cfg.get(chave) == valor))
        for i, (nome, por_que, texto, igual) in enumerate(linhas):
            linha = self._linha(self.quadro_rec, nome, dica=por_que, separador=i < len(linhas) - 1)
            self._rotulo(linha, "✓" if igual else "mudar", cor="verde" if igual else "amarelo",
                         tamanho=9, peso="bold").pack(side="right", padx=(px(8), 0))
            self._rotulo(linha, texto, tamanho=10, peso="bold").pack(side="right")

    def _aplicar_recomendado(self):
        if self.estado != "parado":
            self._mensagem("Pare antes de mudar os ajustes.", "erro")
            return
        t = self._tarefa_escolhida()
        if t and t.recomendado:
            dados = self._dados_tarefa(t)
            for pid, (valor, *_) in t.recomendado.items():
                dados["ajustes"][pid] = valor
            try:
                tf.salvar_dados(t.id, dados)
            except OSError as e:
                self._mensagem(f"Não consegui salvar: {e}", "erro")
                return
            self._mostrar_tarefa()
        for chave, (valor, _, _) in self.RECOMENDADO_APP.items():
            self.cfg[chave] = valor
        if hasattr(self, "v_atraso"):
            self.v_atraso.set(str(self.cfg["atraso"]))
            self.v_limite.set(str(self.cfg["limite_segundos"]))
        salvar_config(self.cfg)
        self._mostrar_recomendado()
        aviso = ""
        if t and any(p["id"] == "slot" for p in t.parametros) and self._ajustes_tarefa(t).get("slot") == "0":
            aviso = " Falta escolher o slot da vara na aba Tarefas."
        self._mensagem("Configurações recomendadas aplicadas." + aviso, "aviso" if aviso else "ok", 8)

    # ---- aba Opções
    def _montar_opcoes(self, pagina):
        s = self._secao(pagina, "Início e fim")
        linha = self._linha(s, "Começar")
        self.v_atraso = tk.StringVar(value=str(self.cfg["atraso"]))
        self._segmentado(linha, [(str(v), t) for v, t in OPCOES_ATRASO], self.v_atraso,
                         lambda k: self.cfg.update(atraso=int(k)), padx=9).pack(side="right")
        linha = self._linha(s, "Parar sozinho após", separador=False)
        self.v_limite = tk.StringVar(value=str(self.cfg["limite_segundos"]))
        self._segmentado(linha, [(str(v), t) for v, t in OPCOES_LIMITE], self.v_limite,
                         lambda k: self.cfg.update(limite_segundos=int(k)), padx=7).pack(side="right")

        s = self._secao(pagina, "Onde clicar")
        linha = self._linha(s, "Posição do clique")
        self.v_posicao = tk.StringVar(value=self.cfg["posicao"])
        self._segmentado(linha, [("cursor", "Onde o mouse estiver"), ("fixa", "Ponto fixo")],
                         self.v_posicao, lambda _: self._mudou_posicao(), padx=9).pack(side="right")
        self.linha_ponto = tk.Frame(s, bg=COR["fundo"])
        self.lbl_ponto = self._rotulo(self.linha_ponto, "", peso="bold", titulo=True)
        self.lbl_ponto.pack(side="left")
        self.lbl_dica_ponto = self._rotulo(self.linha_ponto, "", cor="fraco", tamanho=8)
        self.lbl_dica_ponto.pack(side="right")

        s = self._secao(pagina, "Comportamento")
        linha = self._linha(s, "Variação no intervalo", dica="Deixa o ritmo menos robótico",
                            separador=False)
        self.lbl_jitter = self._rotulo(linha, "", peso="bold", titulo=True)
        self.lbl_jitter.pack(side="right")
        self.desliz_jitter = Deslizante(s, self._jitter_movido)
        self.desliz_jitter.pack(fill="x", pady=(0, px(8)))
        self.controles.append(self.desliz_jitter)
        tk.Frame(s, bg=COR["borda"], height=1).pack(fill="x")
        linha = self._linha(s, "Som ao iniciar e parar")
        self.v_som = tk.BooleanVar(value=self.cfg["som"])
        self._interruptor(linha, self.v_som,
                          lambda: self.cfg.update(som=self.v_som.get())).pack(side="right")
        linha = self._linha(s, "Manter a janela por cima das outras", separador=False)
        self.v_topo = tk.BooleanVar(value=self.cfg["no_topo"])
        self._interruptor(linha, self.v_topo, self._mudou_topo).pack(side="right")

        self._montar_discord(pagina)

        s = self._secao(pagina, "Atalhos", ultimo=True)
        self._rotulo(s, "Clique numa tecla para trocar o atalho.", cor="fraco",
                     tamanho=8).pack(anchor="w", pady=(0, px(6)))
        grade = tk.Frame(s, bg=COR["fundo"])
        grade.pack(fill="x")
        grade.columnconfigure(0, weight=1, uniform="at")
        grade.columnconfigure(1, weight=1, uniform="at")
        self.b_atalhos = {}
        for i, (chave, rotulo) in enumerate((("atalho_alternar", "Iniciar / pausar"),
                                             ("atalho_parar", "Parar"),
                                             ("atalho_gravar", "Gravar"),
                                             ("atalho_posicao", "Definir ponto fixo"))):
            cel = tk.Frame(grade, bg=COR["fundo"])
            cel.grid(row=i // 2, column=i % 2, sticky="ew", pady=(0, px(8)),
                     padx=(0, px(12)) if i % 2 == 0 else (px(12), 0))
            self._rotulo(cel, rotulo, cor="suave", tamanho=9).pack(side="left")
            b = Botao(cel, "", lambda k=chave: self._capturar(k), estilo="chip", tamanho=9,
                      padx=10, pady=4, titulo=True, raio=6)
            b.pack(side="right")
            self.b_atalhos[chave] = b
            self.controles.append(b)

    # ---- avisos no Discord (cada pessoa cola o link do webhook do próprio servidor)
    def _montar_discord(self, pagina):
        dcfg = discord_avisos.ler_config()
        s = self._secao(pagina, "Avisos no Discord")
        linha = self._linha(s, "Mandar avisos da pesca",
                            dica="Peixes pegos, resumo a cada 30 min e alerta se travar")
        self.v_discord = tk.BooleanVar(value=bool(dcfg.get("ligado", True)))
        self._interruptor(linha, self.v_discord, self._salvar_discord).pack(side="right")
        self._rotulo(s, "Link do webhook do seu canal (Ctrl+V para colar):", cor="suave",
                     tamanho=9).pack(anchor="w", pady=(px(8), px(4)))
        self.v_webhook = tk.StringVar(value=dcfg.get("webhook", ""))
        e = tk.Entry(s, textvariable=self.v_webhook, show="•",
                     bg=COR["campo"], fg=COR["texto"], insertbackground=COR["texto"],
                     relief="flat", font=fonte(10), highlightthickness=1,
                     highlightbackground=COR["borda"], highlightcolor=COR["destaque"])
        e.pack(fill="x", ipady=px(5))
        e.bind("<FocusOut>", lambda _: self._salvar_discord())
        e.bind("<Return>", lambda _: self._testar_discord())
        botoes = tk.Frame(s, bg=COR["fundo"])
        botoes.pack(fill="x", pady=(px(8), 0))
        self.b_testar_discord = Botao(botoes, "Testar", self._testar_discord, estilo="chip",
                                      tamanho=9, padx=12, pady=5, raio=6)
        self.b_testar_discord.pack(side="right")
        self.lbl_discord = self._rotulo(botoes, "", cor="fraco", tamanho=8)
        self.lbl_discord.config(wraplength=px(380), justify="left")
        self.lbl_discord.pack(side="left")
        dica = self._rotulo(s, "Como pegar o link: no Discord, clique na engrenagem do canal > "
                               "Integrações > Webhooks > Novo webhook > Copiar URL do webhook. "
                               "O link fica só neste PC.", cor="fraco", tamanho=8)
        dica.config(wraplength=px(460), justify="left")
        dica.pack(anchor="w", pady=(px(6), 0))
        self._mostrar_estado_discord()

    def _salvar_discord(self):
        dcfg = discord_avisos.ler_config()
        dcfg["webhook"] = self.v_webhook.get().strip().strip('"')
        dcfg["ligado"] = bool(self.v_discord.get())
        try:
            discord_avisos.salvar_config(dcfg)
        except OSError as e:
            self._mensagem(f"Não consegui salvar o link do Discord: {e}", "erro", 8)
        self._mostrar_estado_discord()

    def _mostrar_estado_discord(self):
        url = self.v_webhook.get().strip()
        if not url:
            texto, cor = "Sem link: os avisos estão desligados.", "fraco"
        elif not discord_avisos.webhook_valido(url.strip('"')):
            texto, cor = "Esse link não parece um webhook do Discord.", "vermelho"
        elif not self.v_discord.get():
            texto, cor = "Desligado.", "fraco"
        else:
            texto, cor = "Ligado: os avisos vão para o seu canal.", "verde"
        self.lbl_discord.config(text=texto, fg=COR[cor])

    def _testar_discord(self):
        self._salvar_discord()
        url = self.v_webhook.get()
        self.lbl_discord.config(text="Enviando teste…", fg=COR["suave"])

        resultado = []      # o envio roda em outra thread; a tela só é mexida aqui na principal

        def esperar():
            if not resultado:
                self.root.after(150, esperar)
                return
            ok, texto = resultado[0]
            self.lbl_discord.config(text=texto, fg=COR["verde" if ok else "vermelho"])
            self._mensagem(texto, "ok" if ok else "erro", 8)

        threading.Thread(target=lambda: resultado.append(discord_avisos.testar(url)),
                         daemon=True).start()
        esperar()

    # ------------------------------------------------- atualização da tela
    def _atualizar_tudo(self):
        self._mudou_modo()
        self._mudou_infinito()
        self._mudou_macro_infinito()
        self._mudou_posicao()
        self._mostrar_velocidade()
        self._mostrar_jitter()
        self._mostrar_teclas()
        self._atualizar_lista_gravacoes()
        self._atualizar_lista_perfis()
        self._pintar_estado()
        self._mostrar_legenda_parado()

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

    def _mudou_macro_infinito(self):
        self.cfg["macro_infinito"] = self.v_macro_inf.get()
        if self.cfg["macro_infinito"]:
            self.linha_macro_qtd.pack_forget()
        else:
            self.linha_macro_qtd.pack(fill="x", pady=(px(8), 0))
        if self.estado == "parado":
            self._mostrar_legenda_parado()

    def _mudou_posicao(self):
        self.cfg["posicao"] = self.v_posicao.get()
        self.linha_ponto.pack_forget()
        if self.cfg["posicao"] == "fixa":
            self.linha_ponto.pack(fill="x", pady=(px(8), 0))
        self._mostrar_ponto()

    def _mostrar_ponto(self):
        self.lbl_ponto.config(text=f"Ponto:  X {self.cfg['pos_x']}   Y {self.cfg['pos_y']}")
        self.lbl_dica_ponto.config(
            text=f"leve o mouse ao ponto e aperte {nome_amigavel(self.cfg['atalho_posicao'])}")

    def _mudou_topo(self):
        self.cfg["no_topo"] = self.v_topo.get()
        self.root.attributes("-topmost", self.cfg["no_topo"])

    def _mostrar_jitter(self):
        j = self.cfg["jitter"]
        self.lbl_jitter.config(text="desligada" if j == 0 else f"± {j}%")
        self.desliz_jitter.configurar(0, 50, j)

    def _jitter_movido(self, valor):
        self.cfg["jitter"] = int(round(valor / 5) * 5)
        j = self.cfg["jitter"]
        self.lbl_jitter.config(text="desligada" if j == 0 else f"± {j}%")

    def _mostrar_teclas(self):
        cap = self.capturando
        alvos = [("tecla", self.b_tecla)] + list(self.b_atalhos.items())
        for alvo, botao in alvos:
            if cap == alvo:
                botao.atualizar(texto="Aperte uma tecla…", estilo="chip_ativo")
            else:
                botao.atualizar(texto=nome_amigavel(self.cfg[alvo]), estilo="chip")
        for chave, chip in self.chips_atalho.items():
            chip.atualizar(texto=nome_amigavel(self.cfg[chave]))
        self._mostrar_ponto()

    def _pintar_estado(self):
        e = self.estado
        cor = {"parado": COR["suave"], "contando": COR["amarelo"], "rodando": COR["verde"],
               "pausado": COR["amarelo"], "gravando": COR["vermelho"]}[e]
        nome = {"parado": "Parado", "contando": "Preparando", "rodando": "Rodando",
                "pausado": "Pausado", "gravando": "Gravando"}[e]
        self.lbl_status.config(text=f"●  {nome}", fg=cor, bg=misturar(COR["painel"], cor, 0.16))

        rotulo_inicio = "Reproduzir" if self.pagina == "gravador" else "Iniciar"
        principal = {
            "parado": (f"▶   {rotulo_inicio}", "primario", True),
            "contando": ("✕   Cancelar", "secundario", True),
            "rodando": ("❚❚   Pausar", "aviso", True),
            "pausado": ("▶   Continuar", "primario", True),
            "gravando": ("●   Gravando…", "secundario", False),
        }[e]
        self.b_principal.atualizar(texto=principal[0], estilo=principal[1], habilitado=principal[2])
        self.b_parar.atualizar(texto="■   Finalizar gravação" if e == "gravando" else "■   Parar",
                               estilo="perigo", habilitado=(e != "parado"))
        if e == "gravando":
            self.b_gravar.atualizar(texto="■   Finalizar gravação", estilo="aviso", habilitado=True)
        else:
            self.b_gravar.atualizar(texto="●   Gravar novas ações", estilo="perigo",
                                    habilitado=(e == "parado"))

        m = self.mostrador
        m.estado = e
        m.habilitado = e != "gravando"
        m.rotulo_inicio = rotulo_inicio
        m.dica_inicio = f"ou aperte {nome_amigavel(self.cfg['atalho_alternar'])}"
        if e == "gravando":
            m.legenda_curta = "eventos gravados"
        else:
            m.legenda_curta = self._unidade()
        if e not in ("rodando", "pausado", "contando"):
            m.progresso = None
        m.agendar()

        livre = e == "parado"
        for w in self.controles:
            if isinstance(w, tk.Entry):
                w.config(state="normal" if livre else "disabled")
            elif isinstance(w, tk.Listbox):
                w.config(state="normal" if livre else "disabled")
            elif isinstance(w, Botao):
                w.atualizar(habilitado=livre)
            else:
                w.set_enabled(livre)
        if not livre:
            self._mostrar_teclas()  # os botões de tecla voltam ao texto normal (sem captura)

    def _texto_resumo(self):
        """Frase embaixo do mostrador dizendo o que vai acontecer ao iniciar."""
        c = self.cfg
        if self.pagina == "tarefas":
            t = self._tarefa_escolhida()
            if not t:
                return "Nenhuma tarefa encontrada na pasta tarefas."
            faltam = self._alvos_faltando(t)
            if faltam:
                return f"Ensine {len(faltam)} item(ns) abaixo antes de iniciar."
            return f"{t.nome} ({t.jogo}) pronta. Inicie e clique na janela do jogo."
        if self.pagina == "gravador":
            g = self._gravacao_escolhida()
            if not g:
                return "Grave uma ação ou escolha uma gravação na lista."
            vezes = ("sem parar" if c["macro_infinito"] else
                     "1 vez" if c["macro_repeticoes"] == 1 else f"{c['macro_repeticoes']} vezes")
            return f"Reproduz “{g['nome']}” {vezes}."
        ms = round(1000 / c["cps"]) if c["unidade"] == "cps" else c["intervalo_ms"]
        if c["modo"] == "mouse":
            alvo = "no ponto fixo" if c["posicao"] == "fixa" else "onde o mouse estiver"
            acao = f"Clique {'duplo ' if c['duplo'] else ''}{c['botao']} {alvo}"
        else:
            acao = f"Tecla {nome_amigavel(c['tecla'])}"
        fim = "até você parar" if c["infinito"] else f"{formatar_milhar(c['repeticoes'])} vezes"
        return f"{acao}, a cada {formatar_milhar(ms)} ms, {fim}."

    def _mostrar_legenda_parado(self):
        texto = self._texto_resumo()
        if texto != self._resumo or self.lbl_legenda.cget("fg") != COR["suave"]:
            self._resumo = texto
            self.lbl_legenda.config(text=texto, fg=COR["suave"])

    def _mensagem(self, texto, tipo="info", segundos=5):
        cor = {"info": COR["suave"], "erro": COR["vermelho"],
               "ok": COR["verde"], "aviso": COR["amarelo"]}[tipo]
        self.lbl_msg.config(text=texto, fg=cor)
        if self._after_msg:
            self.root.after_cancel(self._after_msg)
        self._after_msg = self.root.after(segundos * 1000, lambda: self.lbl_msg.config(text=""))

    def _som(self, tipo):
        if self.cfg["som"]:
            tocar_som(tipo)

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
            if not math.isfinite(v):
                raise ValueError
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

    def _ler_inteiro(self, var, cfg_chave, maximo, texto_erro):
        try:
            n = int(var.get().strip().replace(".", ""))
            if n < 1:
                raise ValueError
        except ValueError:
            self._mensagem(texto_erro, "erro")
            var.set(str(self.cfg[cfg_chave]))
            return False
        self.cfg[cfg_chave] = min(n, maximo)
        var.set(str(self.cfg[cfg_chave]))
        if self.estado == "parado":
            self._mostrar_legenda_parado()
        return True

    def _aplicar_repeticoes(self):
        return self._ler_inteiro(self.v_rep, "repeticoes", 10_000_000,
                                 "A quantidade precisa ser um número inteiro maior que zero.")

    def _aplicar_macro_repeticoes(self):
        return self._ler_inteiro(self.v_macro_rep, "macro_repeticoes", 1_000_000,
                                 "A quantidade precisa ser um número inteiro maior que zero.")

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
                 "atalho_parar": "atalho de parar", "atalho_gravar": "atalho de gravar",
                 "atalho_posicao": "atalho do ponto fixo"}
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

    def _definir_posicao(self):
        x, y = self.executor.mouse.position
        if self.executor.ponto_sobre_app((x, y)):
            self._mensagem("Esse ponto está em cima do AutoClicker. Leve o mouse para outro lugar.",
                           "erro")
            return
        self.cfg["pos_x"], self.cfg["pos_y"] = int(x), int(y)
        self.v_posicao.set("fixa")
        self._mudou_posicao()
        salvar_config(self.cfg)
        self._mensagem(f"Ponto fixo definido: X {int(x)}, Y {int(y)}.", "ok")

    # ------------------------------------------------- gravações salvas
    def _atualizar_lista_gravacoes(self, selecionar=None):
        self._gravacoes = listar_gravacoes()
        self.lista.config(state="normal")
        self.lista.delete(0, "end")
        for g in self._gravacoes:
            self.lista.insert("end", f"  {g['nome']}   ({g['n']} eventos, "
                                     f"{formatar_duracao(g['duracao'])})")
        if not self._gravacoes:
            self.lista.insert("end", "  Nenhuma gravação ainda. Use o botão Gravar acima.")
            self.lista.itemconfig(0, fg=COR["fraco"], selectbackground=COR["campo"],
                                  selectforeground=COR["fraco"])
        indice = 0 if self._gravacoes else None
        if selecionar is not None:
            for i, g in enumerate(self._gravacoes):
                if g["arquivo"] == selecionar:
                    indice = i
        if indice is not None:
            self.lista.selection_set(indice)
        if self.estado != "parado":
            self.lista.config(state="disabled")
        self._escolheu_gravacao()

    def _gravacao_escolhida(self):
        sel = self.lista.curselection()
        if sel and sel[0] < len(self._gravacoes):
            return self._gravacoes[sel[0]]
        return None

    def _escolheu_gravacao(self):
        g = self._gravacao_escolhida()
        self.v_nome.set(g["nome"] if g else "")

    def _renomear_gravacao(self):
        g = self._gravacao_escolhida()
        novo = self.v_nome.get().strip()[:60]
        if not g or not novo:
            self._mensagem("Escolha uma gravação e digite o novo nome.", "erro")
            return
        try:
            dados = json.loads(g["arquivo"].read_text(encoding="utf-8"))
            dados["nome"] = novo
            g["arquivo"].write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError) as e:
            self._mensagem(f"Não consegui renomear: {e}", "erro")
            return
        self._atualizar_lista_gravacoes(selecionar=g["arquivo"])
        self.root.focus_set()
        self._mensagem("Gravação renomeada.", "ok")

    def _excluir_gravacao(self):
        g = self._gravacao_escolhida()
        if not g:
            self._mensagem("Escolha uma gravação para excluir.", "erro")
            return
        try:
            g["arquivo"].unlink()
        except OSError as e:
            self._mensagem(f"Não consegui excluir: {e}", "erro")
            return
        self._atualizar_lista_gravacoes()
        self._mensagem(f"“{g['nome']}” foi excluída.", "ok")

    # ------------------------------------------------- perfis
    def _atualizar_lista_perfis(self, selecionar=None):
        self.lista_perfis.config(state="normal")
        self.lista_perfis.delete(0, "end")
        nomes = sorted(self.cfg["perfis"], key=str.lower)
        for n in nomes:
            self.lista_perfis.insert("end", n)
        if not nomes:
            self.lista_perfis.insert("end", "Nenhum perfil salvo ainda.")
            self.lista_perfis.itemconfig(0, fg=COR["fraco"], selectbackground=COR["campo"],
                                         selectforeground=COR["fraco"])
        if selecionar in nomes:
            self.lista_perfis.selection_set(nomes.index(selecionar))
        if self.estado != "parado":
            self.lista_perfis.config(state="disabled")

    def _perfil_escolhido(self):
        sel = self.lista_perfis.curselection()
        nome = self.lista_perfis.get(sel[0]) if sel else None
        return nome if nome in self.cfg["perfis"] else None

    def _salvar_perfil(self):
        nome = self.v_nome_perfil.get().strip()[:40]
        if not nome:
            self._mensagem("Dê um nome ao perfil antes de salvar.", "erro")
            return
        if not self._aplicar_velocidade() or not (self.cfg["infinito"] or self._aplicar_repeticoes()):
            return
        if nome not in self.cfg["perfis"] and len(self.cfg["perfis"]) >= 50:
            self._mensagem("Limite de 50 perfis. Exclua algum antes de salvar outro.", "erro")
            return
        self.cfg["perfis"][nome] = {k: self.cfg[k] for k in PERFIL_CHAVES}
        salvar_config(self.cfg)
        self.v_nome_perfil.set("")
        self._atualizar_lista_perfis(selecionar=nome)
        self.root.focus_set()
        self._mensagem(f"Perfil “{nome}” salvo.", "ok")

    def _carregar_perfil(self):
        nome = self._perfil_escolhido()
        if not nome:
            self._mensagem("Escolha um perfil na lista.", "erro")
            return
        novo = dict(self.cfg)
        novo.update({k: v for k, v in self.cfg["perfis"][nome].items() if k in PERFIL_CHAVES})
        novo = sanear_config(novo)
        for k in PERFIL_CHAVES:
            self.cfg[k] = novo[k]
        self.v_modo.set(self.cfg["modo"])
        self.v_botao.set(self.cfg["botao"])
        self.v_duplo.set(self.cfg["duplo"])
        self.v_unidade.set(self.cfg["unidade"])
        self.v_infinito.set(self.cfg["infinito"])
        self.v_rep.set(str(self.cfg["repeticoes"]))
        self.v_atraso.set(str(self.cfg["atraso"]))
        self.v_limite.set(str(self.cfg["limite_segundos"]))
        self.v_posicao.set(self.cfg["posicao"])
        self._mudou_modo()
        self._mudou_infinito()
        self._mudou_posicao()
        self._mostrar_velocidade()
        self._mostrar_jitter()
        self._mostrar_teclas()
        salvar_config(self.cfg)
        self._mensagem(f"Perfil “{nome}” carregado. Volte à aba Clicar para iniciar.", "ok")

    def _excluir_perfil(self):
        nome = self._perfil_escolhido()
        if not nome:
            self._mensagem("Escolha um perfil na lista.", "erro")
            return
        self.cfg["perfis"].pop(nome, None)
        salvar_config(self.cfg)
        self._atualizar_lista_perfis()
        self._mensagem(f"Perfil “{nome}” excluído.", "ok")

    # ------------------------------------------------------- gravação
    def alternar_gravacao(self):
        if self.capturando or self._ensinando:
            return
        if self.estado == "gravando":
            self._parar_gravacao()
        elif self.estado == "parado":
            self._iniciar_gravacao()

    def _iniciar_gravacao(self):
        self.abas.selecionar("gravador")
        self.root.focus_set()
        self.estado = "gravando"
        self.gravador.iniciar()
        self._pintar_estado()
        self.lbl_numero.config(text="0", fg=COR["vermelho"])
        self.lbl_legenda.config(text="ações gravadas", fg=COR["vermelho"])
        self._som("gravar")
        self._mensagem(f"Gravando! Faça o que quer repetir e aperte "
                       f"{nome_amigavel(self.cfg['atalho_gravar'])} para finalizar.", "info", 10)

    def _parar_gravacao(self, motivo=""):
        eventos = self.gravador.parar()
        self.estado = "parado"
        self._pintar_estado()
        self.lbl_numero.config(text="0", fg=COR["texto"])
        self._mostrar_legenda_parado()
        self._som("fim")
        if not eventos:
            self._mensagem("Nada foi gravado (cliques na janela do AutoClicker não contam).", "aviso")
            return
        try:
            arquivo = salvar_gravacao(eventos)
        except OSError as e:
            self._mensagem(f"Não consegui salvar a gravação: {e}", "erro", 10)
            return
        self._atualizar_lista_gravacoes(selecionar=arquivo)
        extra = " (limite de eventos atingido)" if motivo == "cheio" else ""
        self._mensagem(f"Gravação salva: {len(eventos)} eventos, "
                       f"{formatar_duracao(eventos[-1]['t'])}{extra}. "
                       f"Aperte {nome_amigavel(self.cfg['atalho_alternar'])} para reproduzir.",
                       "ok", 8)

    # ------------------------------------------------------- ações
    def alternar(self):
        if self.capturando or self._ensinando or self.estado == "gravando":
            return
        if self.estado == "parado":
            self.iniciar()
        elif self.estado == "contando":
            self._cancelar_contagem()
        elif self.estado == "rodando":
            self.executor.pausar()
            self.estado = "pausado"
            self._pintar_estado()
            self._som("fim")
            self.lbl_legenda.config(text="pausado — aperte de novo para continuar", fg=COR["amarelo"])
        elif self.estado == "pausado":
            self._comecar_contagem(retomar=True)

    def _unidade(self):
        if self.trabalho == "gravacao":
            return "repetições"
        if self.trabalho == "tarefa" and self._tarefa_rodando:
            return self._tarefa_rodando.unidade
        return "ações"

    def iniciar(self):
        if self.pagina == "tarefas":
            self._iniciar_tarefa()
            return
        if self.pagina == "gravador":
            self._iniciar_gravacao_salva()
            return
        if not (self._aplicar_velocidade() and
                (self.cfg["infinito"] or self._aplicar_repeticoes())):
            return
        if (self.cfg["modo"] == "mouse" and self.cfg["posicao"] == "fixa" and
                self.executor.ponto_sobre_app((self.cfg["pos_x"], self.cfg["pos_y"]))):
            self._mensagem("O ponto fixo está em cima da janela do AutoClicker. "
                           "Defina outro ponto na aba Opções.", "erro", 8)
            return
        self.trabalho = "clicar"
        salvar_config(self.cfg)
        self.root.focus_set()
        self._comecar_contagem(retomar=False)

    def _iniciar_gravacao_salva(self):
        g = self._gravacao_escolhida()
        if not g:
            self._mensagem("Grave algo (ou escolha uma gravação na lista) antes de reproduzir.", "erro")
            return
        if not (self.cfg["macro_infinito"] or self._aplicar_macro_repeticoes()):
            return
        try:
            _, eventos = ler_gravacao(g["arquivo"])
        except (OSError, ValueError) as e:
            self._mensagem(f"Não consegui abrir a gravação: {e}", "erro", 8)
            return
        if not eventos:
            self._mensagem("Essa gravação está vazia.", "erro")
            return
        self.trabalho = "gravacao"
        self._eventos_em_uso = eventos
        salvar_config(self.cfg)
        self.root.focus_set()
        self._comecar_contagem(retomar=False)

    def parar(self):
        if self.estado == "gravando":
            self._parar_gravacao()
            return
        if self.estado == "parado":
            return
        if self._after_contagem:
            self.root.after_cancel(self._after_contagem)
            self._after_contagem = None
        total = self.executor.contagem
        self.executor.parar()
        self.estado = "parado"
        self._pintar_estado()
        self.lbl_numero.config(text=formatar_milhar(total), fg=COR["texto"])
        self._mostrar_legenda_parado()
        self._som("fim")
        unidade = self._unidade()
        self._mensagem(f"Parado. Total: {formatar_milhar(total)} {unidade}.")

    def _comecar_contagem(self, retomar):
        self._retomando = retomar
        self._estado_antes = self.estado
        self.estado = "contando"
        self._restante = self.cfg["atraso"]
        self._pintar_estado()
        self._tique()

    def _tique(self):
        if self._restante <= 0:
            self._fim_contagem()
            return
        if self.trabalho == "tarefa":
            dica = "Clique na janela do jogo"
        elif self.trabalho == "gravacao":
            dica = "Deixe a tela pronta para a gravação"
        elif self.cfg["modo"] == "mouse":
            dica = ("Leve o mouse até o ponto fixo" if self.cfg["posicao"] == "fixa"
                    else "Posicione o cursor onde quer clicar")
        else:
            dica = "Clique na janela que deve receber a tecla"
        self.lbl_numero.config(text=str(self._restante), fg=COR["amarelo"])
        self.lbl_legenda.config(text=f"{dica}…", fg=COR["amarelo"])
        self.mostrador.progresso = self._restante / max(self.cfg["atraso"], 1)
        self._restante -= 1
        self._after_contagem = self.root.after(1000, self._tique)

    def _cancelar_contagem(self):
        if self._after_contagem:
            self.root.after_cancel(self._after_contagem)
            self._after_contagem = None
        self.estado = self._estado_antes
        self._pintar_estado()
        self.lbl_numero.config(text=formatar_milhar(self.executor.contagem), fg=COR["texto"])
        if self.estado == "parado":
            self._mostrar_legenda_parado()
        self._mensagem("Contagem cancelada.")

    def _fim_contagem(self):
        self._after_contagem = None
        self.estado = "rodando"
        self._pintar_estado()
        self.lbl_numero.config(fg=COR["verde"])
        if self._retomando:
            self.executor.continuar()
            self._som("inicio")
            return
        self._som("inicio")

        if self.trabalho == "tarefa":
            t = self._tarefa_rodando
            ajustes = self._ajustes_tarefa(t)
            if getattr(self, "_ensinar_id", None):
                ajustes["_ensinar"] = self._ensinar_id   # v48: modo Ensinar jogando
            ctx = tf.Contexto(self.executor, t, self._dados_tarefa(t)["alvos"],
                              ajustes, self.cfg["limite_segundos"])
            self.executor.iniciar_tarefa(t, ctx)
            return
        if self.trabalho == "gravacao":
            repeticoes = None if self.cfg["macro_infinito"] else self.cfg["macro_repeticoes"]
            self.executor.iniciar_gravacao(self._eventos_em_uso, repeticoes,
                                           self.cfg["macro_velocidade"])
            return

        usa_mouse = self.cfg["modo"] == "mouse"
        alvo = None
        if usa_mouse:
            botao = {"esquerdo": mouse.Button.left, "meio": mouse.Button.middle,
                     "direito": mouse.Button.right}[self.cfg["botao"]]
            vezes = 2 if self.cfg["duplo"] else 1
            if self.cfg["posicao"] == "fixa":
                alvo = (self.cfg["pos_x"], self.cfg["pos_y"])

            def acao():
                if alvo:
                    self.executor.mouse.position = alvo
                self.executor.mouse.click(botao, vezes)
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
        self.executor.iniciar(acao, intervalo, limite, usa_mouse,
                              jitter=self.cfg["jitter"], limite_s=self.cfg["limite_segundos"],
                              alvo=alvo)

    # ----------------------------------------- teclado global (outra thread)
    def _atalhos_ativos(self):
        c = self.cfg
        return {c["atalho_alternar"], c["atalho_parar"], c["atalho_gravar"], c["atalho_posicao"]}

    def _ao_pressionar(self, key):
        t = tecla_para_texto(key)
        if t is None or t in self._teclas_presas:  # ignora a repetição de tecla segurada
            return
        self._teclas_presas.add(t)
        if self.estado == "gravando" and t not in self._atalhos_ativos():
            self.gravador.tecla(t, True)
        self.fila.put(t)

    def _ao_soltar(self, key):
        t = tecla_para_texto(key)
        self._teclas_presas.discard(t)
        if t is not None and self.estado == "gravando":
            self.gravador.tecla(t, False)

    def _tratar_tecla(self, t):
        # ignora toques duplicados (a mesma tecla de novo em menos de 0,25 s)
        agora = time.perf_counter()
        if t == self._ultima_tecla[0] and agora - self._ultima_tecla[1] < 0.25:
            return
        self._ultima_tecla = (t, agora)
        c = self.cfg
        if self.capturando:
            self._finalizar_captura(t)
        elif t == c["atalho_alternar"]:
            self.alternar()
        elif t == c["atalho_parar"] and self.estado != "parado":
            self.parar()
        elif t == c["atalho_gravar"]:
            self.alternar_gravacao()
        elif t == c["atalho_posicao"] and self.estado == "parado":
            self._definir_posicao()

    # ------------------------------------------------ ciclo (a cada 30 ms)
    def _progresso(self, ex):
        """Fração concluída (0 a 1) para o mostrador, ou None quando não há fim definido."""
        if self.trabalho == "tarefa":
            return None
        if self.trabalho == "gravacao":
            if self.cfg["macro_infinito"]:
                return None
            parcial = ex.passo / ex.total_passos if ex.total_passos else 0
            return min((ex.contagem + parcial) / self.cfg["macro_repeticoes"], 1)
        if self.cfg["infinito"]:
            return None
        return min(ex.contagem / self.cfg["repeticoes"], 1)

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

        if self.estado == "gravando":
            n = len(self.gravador.eventos)
            decorrido = time.perf_counter() - self.gravador.t0
            self.lbl_numero.config(text=formatar_milhar(n))
            self.lbl_legenda.config(
                text=f"Gravando há {formatar_duracao(decorrido)}. Aperte "
                     f"{nome_amigavel(self.cfg['atalho_gravar'])} para finalizar.", fg=COR["vermelho"])
            if self.gravador.cheio:
                self._parar_gravacao("cheio")

        elif self.estado == "rodando":
            ex = self.executor
            self.lbl_numero.config(text=formatar_milhar(ex.contagem))
            self.mostrador.progresso = self._progresso(ex)
            if ex.erro:
                self.parar()
                self._mensagem(f"Erro ao executar: {ex.erro}", "erro", 10)
            elif ex.concluido:
                total = ex.contagem
                unidade = self._unidade()
                if ex.motivo == "aviso":
                    texto = ex.aviso
                elif ex.motivo == "tempo":
                    texto = f"Tempo limite atingido. {formatar_milhar(total)} {unidade}."
                    if self.trabalho == "tarefa":
                        texto = (f"Parei pelo limite de tempo da aba Opções ({formatar_milhar(total)} "
                                 f"{unidade}). Para não parar, mude \u201cParar sozinho após\u201d para \u201cSó no Esc\u201d.")
                else:
                    texto = f"Concluído! {formatar_milhar(total)} {unidade}."
                self.parar()
                if getattr(self, "_ensinar_id", None):
                    self._ensinar_id = None
                    self._mostrar_tarefa()     # mostra o que foi ensinado (✓ e o ajuste novo)
                self._mensagem(texto, "aviso" if ex.motivo == "aviso" else "ok", 12)
            elif ex.cursor_bloqueado:
                self.lbl_legenda.config(text="O cursor está sobre o AutoClicker. Leve-o até onde quer clicar.",
                                        fg=COR["amarelo"])
            elif self.trabalho == "tarefa":
                self.lbl_legenda.config(text=ex.status or "Rodando…", fg=COR["suave"])
            elif self.trabalho == "gravacao":
                alvo = ("∞" if self.cfg["macro_infinito"] else str(self.cfg["macro_repeticoes"]))
                self.lbl_legenda.config(
                    text=f"Repetição {ex.contagem + 1} de {alvo}, ação {ex.passo} de {ex.total_passos}.",
                    fg=COR["suave"])
            else:
                total = ("Rodando até você parar." if self.cfg["infinito"]
                         else f"Meta: {formatar_milhar(self.cfg['repeticoes'])} ações.")
                self.lbl_legenda.config(text=total, fg=COR["suave"])

        elif self.estado == "parado":
            self._mostrar_legenda_parado()

        agora = time.perf_counter()
        self.mostrador.tick(min(agora - self._t_ciclo, 0.1))
        self._t_ciclo = agora

        self.root.after(30, self._ciclo)

    def _fechar(self):
        self.executor.parar()
        self.gravador.parar()
        self.ouvinte.stop()
        salvar_config(self.cfg)
        self.root.destroy()


# =====================================================================
# INÍCIO DO PROGRAMA
# =====================================================================
def main():
    global ESCALA, FAMILIA_TITULO
    if sys.platform == "win32":
        try:  # deixa o texto nítido em telas com zoom (125%, 150%...)
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        try:  # 05/12: já abre com prioridade alta e sem o "modo de economia" do Windows
            from tarefas.pescar_project_slayers import prioridade_alta
            prioridade_alta(linha_da_pesca=False)
        except Exception:
            pass
    root = tk.Tk()
    ESCALA = max(1.0, root.winfo_fpixels("1i") / 96)
    if "Bahnschrift" in tkfont.families(root):   # fonte de títulos e números (vem no Windows 10/11)
        FAMILIA_TITULO = "Bahnschrift"
    app = App(root)

    # centraliza a janela na tela
    root.update_idletasks()
    w, h = root.winfo_reqwidth(), root.winfo_reqheight()
    x = (root.winfo_screenwidth() - w) // 2
    y = max((root.winfo_screenheight() - h) // 3, 0)
    root.geometry(f"+{x}+{y}")
    app._barra_titulo_escura()
    root.mainloop()


if __name__ == "__main__":
    main()
