# -*- coding: utf-8 -*-
"""
Tarefas de jogo: cada arquivo .py nesta pasta pode ter uma ou mais tarefas.

Para criar uma tarefa nova, copie `pescar_project_slayers.py`, troque o `id`,
o `nome`, os `alvos` (o que o programa precisa "ver") e escreva o `executar`.
Veja o passo a passo em LEIA-ME.md.
"""

import importlib
import json
import pkgutil
import os
import time
from pathlib import Path

import visao

PASTA_DADOS = Path.home() / ".autoclicker_tarefas"   # o que você ensinou (fica fora do Git)
# diário da última execução (o que a tarefa fez e por que parou), na pasta do programa
ARQUIVO_REGISTRO = Path(__file__).resolve().parent.parent / "registro_tarefas.txt"
TAMANHO_MAX_REGISTRO = 5 * 1024 * 1024
TOQUE_TECLA = 0.06      # quanto tempo uma tecla fica apertada num toque
TOQUE_MOUSE = 0.03      # quanto tempo o botão fica apertado num clique


class Parado(Exception):
    """Usada para encerrar a tarefa. Com texto = aviso para mostrar na tela."""

    def __init__(self, texto="", motivo="aviso"):
        super().__init__(texto)
        self.texto = texto
        self.motivo = motivo


class Tarefa:
    """Base de toda tarefa. Sobrescreva os atributos e o método executar()."""

    id = ""               # nome curto e único, sem espaços (ex.: "pescar_ps2")
    nome = ""             # o que aparece na lista
    jogo = ""             # nome do jogo
    descricao = ""        # uma ou duas frases explicando o que ela faz
    unidade = "vezes"     # o que o contador do mostrador conta (ex.: "peixes")
    janela = "Roblox"     # só age quando a janela ativa tiver esse texto no título

    # O que o programa precisa "ver". Cada alvo é ensinado na tela Ensinar:
    #   id, nome, quando (o que deve estar na tela na hora de ensinar), dica,
    #   precisa (função que recebe os ajustes e diz se o alvo é necessário).
    alvos = []

    # Ajustes mostrados na aba Tarefas:
    #   tipo "escolha": opcoes=[(valor, texto), ...]   tipo "bool": liga/desliga
    parametros = []
    # Configurações recomendadas (aba "Ideal"): {id do ajuste: (valor, por quê[, texto curto])}.
    # Um ajuste que depende de cada um (ex.: o slot da vara) fica de fora.
    recomendado = {}
    # Dicas de como deixar o jogo para a tarefa funcionar bem (lista de frases curtas).
    dicas = []

    def ajustes_padrao(self):
        return {p["id"]: p["padrao"] for p in self.parametros}

    def alvos_necessarios(self, ajustes):
        return [a for a in self.alvos if a.get("precisa", lambda _: True)(ajustes)]

    def executar(self, ctx):
        raise NotImplementedError


# ---------------------------------------------------------------- registro
def carregar_tarefas():
    """Importa todos os arquivos desta pasta e devolve ({id: tarefa}, [erros])."""
    tarefas, erros = {}, []
    for modulo in pkgutil.iter_modules(__path__):
        if modulo.name.startswith("_"):
            continue
        try:
            mod = importlib.import_module(f"{__name__}.{modulo.name}")
        except Exception as e:  # um arquivo com erro não derruba os outros
            erros.append(f"{modulo.name}.py: {e}")
            continue
        for valor in vars(mod).values():
            if (isinstance(valor, type) and issubclass(valor, Tarefa) and valor is not Tarefa
                    and valor.id):
                tarefas[valor.id] = valor()
    return tarefas, erros


# ---------------------------------------------------------------- dados ensinados
def ler_dados(tarefa_id):
    try:
        dados = json.loads((PASTA_DADOS / f"{tarefa_id}.json").read_text(encoding="utf-8"))
        if isinstance(dados, dict):
            dados.setdefault("alvos", {})
            dados.setdefault("ajustes", {})
            return dados
    except (OSError, ValueError):
        pass
    return {"alvos": {}, "ajustes": {}}


def salvar_dados(tarefa_id, dados):
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    (PASTA_DADOS / f"{tarefa_id}.json").write_text(
        json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")


def alvo_valido(info):
    if isinstance(info, dict) and "ponto" in info:
        try:
            x, y = (int(v) for v in info["ponto"])
            return True
        except (TypeError, ValueError):
            return False
    try:
        x1, y1, x2, y2 = (int(v) for v in info["regiao"])
        r, g, b = (int(v) for v in info["cor"])
        return x2 > x1 and y2 > y1 and all(0 <= c <= 255 for c in (r, g, b))
    except (KeyError, TypeError, ValueError):
        return False


# ---------------------------------------------------------------- contexto
class Contexto:
    """O que a tarefa usa para agir. Tudo aqui respeita Parar (Esc), Pausar e o limite de tempo."""

    def __init__(self, executor, tarefa, alvos, ajustes, limite_s=0):
        self.ex = executor
        self.tarefa = tarefa
        self.alvos = alvos
        self.ajustes = ajustes
        self.limite_s = limite_s
        self.inicio = time.perf_counter()
        self._botoes_presos = set()
        self._teclas_presas = set()
        self._ultimo_status = None
        try:
            # v45: guarda o diário da vez anterior (o da noite de 03/12 se perdeu ao recomeçar)
            if ARQUIVO_REGISTRO.exists() and ARQUIVO_REGISTRO.stat().st_size > 2000:
                os.replace(ARQUIVO_REGISTRO, ARQUIVO_REGISTRO.with_name("registro_anterior.txt"))
        except OSError:
            pass
        try:
            ARQUIVO_REGISTRO.write_text(
                f"{time.strftime('%d/%m/%Y %H:%M:%S')}  Início: {tarefa.nome} ({tarefa.jogo})  "
                f"ajustes={ajustes}\n", encoding="utf-8")
        except OSError:
            pass

    # ---- controle
    def _checar(self):
        if self.ex._parar.is_set():
            raise Parado("", motivo="parado")
        if self.limite_s and time.perf_counter() - self.inicio - self.ex._pausa_total >= self.limite_s:
            raise Parado("", motivo="tempo")

    def esperar(self, segundos):
        """Espera o tempo pedido. Se você pausar, solta o mouse e congela até continuar."""
        fim = time.perf_counter() + segundos
        while True:
            self._checar()
            if not self.ex._ativo.is_set():
                self.soltar_tudo()
                t0 = time.perf_counter()
                while not self.ex._ativo.is_set() and not self.ex._parar.is_set():
                    self.ex._ativo.wait(0.1)
                pausa = time.perf_counter() - t0
                self.ex._pausa_total += pausa
                fim += pausa
                continue
            resta = fim - time.perf_counter()
            if resta <= 0:
                break
            self.ex._parar.wait(min(resta, 0.05))
        self._checar()

    def status(self, texto, diario=True):
        """Mostra o texto na janela. diario=False: não escreve no registro (mensagens que
        mudam muitas vezes por segundo, como verde/vermelho do minijogo)."""
        self.ex.status = texto
        base = texto.split(" (")[0]          # ignora a contagem regressiva "(12 s)"
        if diario and base != self._ultimo_status:
            self._ultimo_status = base
            self.registrar(texto)

    def registrar(self, texto):
        """Escreve uma linha no diário (registro_tarefas.txt). Rodando a noite toda, ele não
        passa de ~5 MB: quando enche, guarda só a metade mais nova."""
        try:
            self._linhas_registro = getattr(self, "_linhas_registro", 0) + 1
            if self._linhas_registro % 2000 == 0 and ARQUIVO_REGISTRO.stat().st_size > TAMANHO_MAX_REGISTRO:
                dados = ARQUIVO_REGISTRO.read_bytes()
                metade = dados[len(dados) // 2:]
                metade = metade[metade.find(b"\n") + 1:]
                ARQUIVO_REGISTRO.write_bytes(b"(registro antigo cortado para nao ficar grande demais)\n" + metade)
            with open(ARQUIVO_REGISTRO, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%H:%M:%S')}  [{self.ex.contagem}] {texto}\n")
        except OSError:
            pass

    def contar(self, n=1):
        self.ex.contagem += n

    def parar_com_aviso(self, texto):
        raise Parado(texto, motivo="aviso")

    # ---- segurança: só age com o jogo na frente e o cursor fora do app
    def no_jogo(self):
        if not self.ajustes.get("so_no_jogo", True) or not self.tarefa.janela:
            return True
        return self.tarefa.janela.lower() in visao.janela_ativa().lower()

    def aguardar_jogo(self):
        avisado = False
        while not self.no_jogo():
            if not avisado:
                self.soltar_tudo()
                avisado = True
            self.status(f"Esperando a janela do {self.tarefa.janela} ficar na frente…")
            self.esperar(0.3)
        while self.ex.ponto_sobre_app():
            self.soltar_tudo()
            self.status("O cursor está sobre o AutoClicker. Leve-o para o jogo.")
            self.esperar(0.2)

    # ---- mouse e teclado
    def clicar(self, botao="left", vezes=1):
        """Clica como uma pessoa: o botão fica apertado um instante (TOQUE_MOUSE).
        Um clique de 0 ms às vezes o Roblox não vê."""
        for i in range(vezes):
            if i:
                self.esperar(TOQUE_MOUSE)
            self.segurar(TOQUE_MOUSE, botao)

    def apertar(self, botao="left"):
        self.aguardar_jogo()
        b = _botao(botao)
        if b not in self._botoes_presos:
            self.ex.mouse.press(b)
            self._botoes_presos.add(b)

    def soltar(self, botao="left"):
        b = _botao(botao)
        if b in self._botoes_presos:
            self.ex.mouse.release(b)
            self._botoes_presos.discard(b)

    def segurar(self, segundos, botao="left"):
        self.apertar(botao)
        try:
            self.esperar(segundos)
        finally:
            self.soltar(botao)

    def tecla(self, nome):
        """Aperta e solta uma tecla, deixando-a apertada um instante (TOQUE_TECLA).
        Um toque de 0 ms às vezes o Roblox não vê (ex.: a vara não sai ou não volta)."""
        self.segurar_tecla(nome, TOQUE_TECLA)

    def apertar_tecla(self, nome):
        """Aperta e DEIXA apertada (solte com soltar_tecla). Não mexe no mouse."""
        self.aguardar_jogo()
        k = _tecla(nome)
        if k not in self._teclas_presas:
            self.ex.teclado.press(k)
            self._teclas_presas.add(k)

    def soltar_tecla(self, nome):
        k = _tecla(nome)
        if k in self._teclas_presas:
            self._teclas_presas.discard(k)
            self.ex.teclado.release(k)

    def segurar_tecla(self, nome, segundos):
        """Segura uma tecla (ex.: "t") pelo tempo pedido. Pausar ou parar solta na hora."""
        k = _tecla(nome)
        self.aguardar_jogo()
        self.ex.teclado.press(k)
        self._teclas_presas.add(k)
        try:
            self.esperar(segundos)
        finally:
            if k in self._teclas_presas:
                self._teclas_presas.discard(k)
                self.ex.teclado.release(k)

    def soltar_tudo(self):
        for b in list(self._botoes_presos):
            try:
                self.ex.mouse.release(b)
            except Exception:
                pass
        self._botoes_presos.clear()
        for k in list(self._teclas_presas):
            try:
                self.ex.teclado.release(k)
            except Exception:
                pass
        self._teclas_presas.clear()

    # ---- visão
    def tela(self):
        """Largura e altura da tela (pixels reais)."""
        return visao.tamanho_tela()

    def foto_area(self, x1, y1, x2, y2):
        """Foto de um retângulo qualquer (cortado nas bordas da tela)."""
        w, h = self.tela()
        x1, y1 = max(0, int(x1)), max(0, int(y1))
        x2, y2 = min(w, int(x2)), min(h, int(y2))
        return visao.capturar(x1, y1, x2, y2)

    def procurar(self, img, cor, tolerancia=40, passo=1, bloco=0):
        """Veja visao.procurar: quantos pixels, onde, e o quanto estão juntos."""
        return visao.procurar(img, cor, tolerancia, passo, bloco)

    def foto(self, alvo_id):
        """Tira uma foto só da área do alvo (para analisar várias cores sem fotografar de novo)."""
        return visao.capturar(*self.alvos[alvo_id]["regiao"])

    def ver(self, alvo_id, img=None):
        """Olha a área do alvo. Devolve (fração da cor ensinada, x médio dela na tela ou None)."""
        a = self.alvos[alvo_id]
        img = img or self.foto(alvo_id)
        return visao.analisar_cor(img, a["cor"], a.get("tolerancia", 40))

    def presente(self, alvo_id, img=None):
        """True quando a cor ensinada aparece na área (pelo menos 40% do que tinha ao ensinar)."""
        a = self.alvos[alvo_id]
        fracao, _ = self.ver(alvo_id, img)
        limiar = max(0.004, a.get("fracao_ref", 0.05) * a.get("sensibilidade", 0.4))
        return fracao >= limiar

    def ver_cor(self, alvo_id, cor, tolerancia=40, img=None):
        """Como ver(), mas procura outra cor (ex.: vermelho) dentro da área do alvo."""
        img = img or self.foto(alvo_id)
        return visao.analisar_cor(img, cor, tolerancia)

    def contar_cor(self, alvo_id, cor, tolerancia=40, img=None):
        """Quantos pixels (aproximado) da área do alvo têm essa cor."""
        img = img or self.foto(alvo_id)
        return visao.contar_cor(img, cor, tolerancia)

    def ponto(self, alvo_id):
        """Posição (x, y) na tela de um alvo do tipo "ponto"."""
        x, y = self.alvos[alvo_id]["ponto"]
        return int(x), int(y)

    def clicar_em(self, x, y, botao="left"):
        """Leva o mouse até (x, y), clica e devolve o mouse para onde estava."""
        if self.ex.ponto_sobre_app((x, y)):
            self.parar_com_aviso("O ponto ensinado fica em cima do AutoClicker. "
                                 "Mova o app para o lado e ensine de novo.")
        self.aguardar_jogo()
        antes = self.ex.mouse.position
        self.ex.mouse.position = (int(x), int(y))
        self.esperar(0.05)
        self.ex.mouse.click(_botao(botao), 1)
        self.esperar(0.05)
        self.ex.mouse.position = antes

    def esperar_ate(self, condicao, tempo_max, status=None, intervalo=0.05):
        """Espera a condição virar True. Devolve False se o tempo acabar."""
        fim = time.perf_counter() + tempo_max
        while True:
            self.aguardar_jogo()
            if condicao():
                return True
            restante = fim - time.perf_counter()
            if restante <= 0:
                return False
            if status:
                self.status(f"{status} ({restante:.0f} s)")
            self.esperar(intervalo)


def _tecla(nome):
    from pynput import keyboard
    return keyboard.Key[nome] if nome in keyboard.Key.__members__ else keyboard.KeyCode.from_char(nome)


def _botao(nome):
    from pynput import mouse
    return {"left": mouse.Button.left, "right": mouse.Button.right,
            "middle": mouse.Button.middle}[nome]
