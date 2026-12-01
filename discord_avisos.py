"""Avisos da pesca no Discord.

Fica de olho no diário do AutoClicker (registro_tarefas.txt) e manda mensagens num canal
do Discord por um webhook:
  - quando a pesca começa e quando termina (com o motivo e o total);
  - resumo a cada X minutos (peixes pegos, peixes por hora, quantos escaparam);
  - alerta se a pesca travar (diário parado) ou ficar muito tempo sem pegar peixe;
  - alerta se o AutoClicker der erro.

Não mexe no AutoClicker: só lê o diário. Pode abrir antes ou depois dele.
O link do webhook fica em discord_config.json (fora do GitHub). Na primeira vez, o programa
pede o link e manda uma mensagem de teste.
"""

import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PASTA = Path(__file__).resolve().parent
ARQUIVO_CONFIG = PASTA / "discord_config.json"
ARQUIVO_REGISTRO = PASTA / "registro_tarefas.txt"

PADRAO = {
    "webhook": "",
    "resumo_minutos": 30,            # 0 = sem resumo periódico
    "alerta_sem_atividade_min": 3,   # diário parado (travou, pausou ou o PC/jogo fechou)
    "alerta_sem_peixe_min": 10,      # rodando, mas sem pegar nenhum peixe
    "mencionar_id": "",              # seu ID do Discord, para ser marcado (@) nos alertas
}

LINHA = re.compile(r"^(\d\d:\d\d:\d\d)\s+\[(\d+)\]\s(.*)$")
COR_OK, COR_INFO, COR_AVISO, COR_ERRO = 0x2ECC71, 0x3498DB, 0xF1C40F, 0xE74C3C


# ---------------------------------------------------------------- config
def ler_config():
    cfg = dict(PADRAO)
    try:
        dados = json.loads(ARQUIVO_CONFIG.read_text(encoding="utf-8"))
        if isinstance(dados, dict):
            cfg.update(dados)
    except (OSError, ValueError):
        pass
    return cfg


def salvar_config(cfg):
    ARQUIVO_CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def webhook_valido(url):
    return bool(re.match(r"^https://(?:ptb\.|canary\.)?(?:discord|discordapp)\.com/api/webhooks/\d+/[\w-]+$",
                         url.strip()))


# ---------------------------------------------------------------- envio
def enviar(cfg, titulo, texto="", cor=COR_INFO, campos=None, marcar=False, tentativas=3):
    """Manda uma mensagem (embed) para o webhook. Devolve True se o Discord aceitou."""
    embed = {"title": titulo, "color": cor,
             "footer": {"text": "AutoClicker • " + time.strftime("%d/%m %H:%M")}}
    if texto:
        embed["description"] = texto
    if campos:
        embed["fields"] = [{"name": n, "value": str(v), "inline": True} for n, v in campos]
    corpo = {"username": "Pesca", "embeds": [embed]}
    mid = str(cfg.get("mencionar_id", "")).strip()
    if marcar and mid.isdigit():
        corpo["content"] = f"<@{mid}>"
        corpo["allowed_mentions"] = {"users": [mid]}
    dados = json.dumps(corpo).encode("utf-8")
    for i in range(tentativas):
        req = urllib.request.Request(
            cfg["webhook"].strip(), data=dados, method="POST",
            headers={"Content-Type": "application/json",
                     "User-Agent": "DiscordBot (autoclicker-pesca, 1.0)"})
        try:
            with urllib.request.urlopen(req, timeout=15):
                return True
        except urllib.error.HTTPError as e:
            if e.code == 429:                       # muitas mensagens: o Discord pede para esperar
                try:
                    espera = float(json.loads(e.read()).get("retry_after", 2))
                except (ValueError, AttributeError):
                    espera = 2
                time.sleep(min(espera, 30))
                continue
            if e.code in (401, 403, 404):
                log(f"O Discord recusou o webhook (erro {e.code}). O link pode ter sido apagado. "
                    f"Apague o arquivo discord_config.json e abra de novo para colar outro link.")
                return False
            log(f"Erro {e.code} ao mandar para o Discord.")
        except (urllib.error.URLError, OSError) as e:
            log(f"Sem conexão com o Discord ({e}). Tentando de novo…")
        time.sleep(3 * (i + 1))
    return False


def log(texto):
    print(time.strftime("%H:%M:%S"), texto, flush=True)


# ---------------------------------------------------------------- utilidades
def duracao(segundos):
    segundos = int(max(0, segundos))
    h, m = divmod(segundos // 60, 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def milhar(n):
    return f"{n:,}".replace(",", ".")


# ---------------------------------------------------------------- vigia do diário
class Vigia:
    def __init__(self, cfg):
        self.cfg = cfg
        self.pos = 0
        self.primeira_linha = None
        self.zerar()

    def zerar(self):
        self.rodando = False
        self.inicio = None
        self.peixes = 0
        self.peixes_base = 0           # contagem ao começar (o contador do app pode não começar do 0)
        self.fugas = 0
        self.ultima_linha_t = time.time()
        self.ultimo_peixe_t = time.time()
        self.prox_resumo = None
        self.alertou_parado = False
        self.alertou_sem_peixe = False
        self.erro = []                 # linhas do traceback, quando der ERRO

    # ---- leitura
    def ler_novas(self):
        """Devolve as linhas novas do diário. Percebe quando o app recomeça o arquivo."""
        try:
            tam = ARQUIVO_REGISTRO.stat().st_size
            with open(ARQUIVO_REGISTRO, "rb") as f:
                primeira = f.readline()
                if tam < self.pos or (self.primeira_linha is not None and primeira != self.primeira_linha):
                    self.pos = 0     # arquivo recriado (nova execução) ou cortado ao encher
                self.primeira_linha = primeira
                f.seek(self.pos)
                bruto = f.read()
        except OSError:
            return []
        fim = bruto.rfind(b"\n")
        if fim < 0:
            return []
        self.pos += fim + 1
        return bruto[:fim].decode("utf-8", errors="replace").splitlines()

    def pular_para_o_fim(self):
        """Ao abrir: não reenviar o que já aconteceu, mas saber se a pesca está rodando."""
        linhas = self.ler_novas()
        for texto in linhas:
            if "Início:" in texto[:40]:
                self.zerar()
                self.rodando = True
                self.inicio = time.time()
            elif texto.startswith(("FIM:", "ERRO:")) or "] FIM:" in texto or "] ERRO:" in texto:
                self.rodando = False
            m = LINHA.match(texto)
            if m:
                self.peixes = int(m.group(2))
        if self.rodando:
            self.peixes_base = self.peixes
            self.ultima_linha_t = self.ultimo_peixe_t = time.time()
            self._agendar_resumo()
            enviar(self.cfg, "👀 Avisos ligados", "A pesca já estava rodando. Vou avisando daqui pra frente.",
                   COR_INFO)

    def _agendar_resumo(self):
        mins = float(self.cfg.get("resumo_minutos") or 0)
        self.prox_resumo = time.time() + mins * 60 if mins > 0 else None

    # ---- eventos
    def processar(self, texto):
        agora = time.time()
        self.ultima_linha_t = agora

        if self.erro is not None and self.erro and not LINHA.match(texto):
            self.erro.append(texto)          # continuação do traceback
            return
        if self.erro:
            self._enviar_erro()

        if "Início:" in texto[:40] and not LINHA.match(texto):
            self.zerar()
            self.rodando = True
            self.inicio = agora
            nome = texto.split("Início:", 1)[1].split("ajustes=")[0].strip()
            enviar(self.cfg, "🎣 Pesca começou", nome or "A tarefa começou.", COR_OK)
            self._agendar_resumo()
            log("Pesca começou.")
            return

        m = LINHA.match(texto)
        if not m:
            return
        contagem, msg = int(m.group(2)), m.group(3)
        if not self.rodando:                 # abriu no meio de uma pesca que já estava rolando
            self.rodando, self.inicio = True, agora
            self.peixes_base = self.peixes = contagem
            self._agendar_resumo()

        if contagem > self.peixes:
            self.peixes = contagem
            self.ultimo_peixe_t = agora
            if self.alertou_sem_peixe:
                enviar(self.cfg, "✅ Voltou a pegar peixe", f"Total: {milhar(self.pescados())}.", COR_OK)
            self.alertou_sem_peixe = False
        if self.alertou_parado:
            enviar(self.cfg, "✅ A pesca voltou a andar", "", COR_OK)
            self.alertou_parado = False

        if msg.startswith("O peixe escapou"):
            self.fugas += 1
        elif msg.startswith("ERRO:"):
            self.erro = [msg]
        elif msg.startswith("FIM:"):
            self.terminar(msg[4:].strip())

    def _enviar_erro(self):
        linhas = self.erro
        self.erro = []
        resumo = "\n".join(linhas[-6:])[-900:]
        enviar(self.cfg, "❌ O AutoClicker deu erro", f"```\n{resumo}\n```", COR_ERRO, marcar=True)

    def pescados(self):
        return max(0, self.peixes - self.peixes_base)

    def campos(self):
        dur = time.time() - (self.inicio or time.time())
        n = self.pescados()
        por_hora = n / (dur / 3600) if dur >= 300 else None
        total = n + self.fugas
        campos = [("🐟 Peixes", milhar(n)), ("⏱️ Tempo", duracao(dur))]
        if por_hora is not None:
            campos.append(("📈 Por hora", f"{por_hora:.0f}"))
        campos.append(("💨 Escaparam", f"{self.fugas}" + (f" ({100 * self.fugas / total:.0f}%)" if total else "")))
        return campos

    def terminar(self, motivo):
        if self.erro:
            self._enviar_erro()
        parou_voce = "você parou" in motivo
        cor = COR_INFO if parou_voce else COR_AVISO
        enviar(self.cfg, "🛑 Pesca terminou", motivo, cor, self.campos(), marcar=not parou_voce)
        log(f"Pesca terminou: {motivo}")
        self.rodando = False
        self.prox_resumo = None

    # ---- relógio (chamado a cada volta)
    def conferir_tempo(self):
        if self.erro and time.time() - self.ultima_linha_t > 2:
            self._enviar_erro()
            self.rodando = False
        if not self.rodando:
            return
        agora = time.time()
        if self.prox_resumo and agora >= self.prox_resumo:
            enviar(self.cfg, "📊 Resumo da pesca", "", COR_INFO, self.campos())
            self._agendar_resumo()

        lim = float(self.cfg.get("alerta_sem_atividade_min") or 0) * 60
        if lim and not self.alertou_parado and agora - self.ultima_linha_t >= lim:
            self.alertou_parado = True
            enviar(self.cfg, "⚠️ A pesca parece parada",
                   f"Nada aconteceu nos últimos {duracao(agora - self.ultima_linha_t)}. O macro pode "
                   "estar pausado, travado, ou o jogo/PC pode ter fechado.", COR_AVISO, self.campos(),
                   marcar=True)
            log("Alerta: diário parado.")

        lim = float(self.cfg.get("alerta_sem_peixe_min") or 0) * 60
        if (lim and not self.alertou_sem_peixe and not self.alertou_parado
                and agora - self.ultimo_peixe_t >= lim):
            self.alertou_sem_peixe = True
            enviar(self.cfg, "⚠️ Sem pegar peixe",
                   f"O macro está rodando, mas não pega peixe há {duracao(agora - self.ultimo_peixe_t)}. "
                   "Vale dar uma olhada no jogo.", COR_AVISO, self.campos(), marcar=True)
            log("Alerta: sem peixe.")


# ---------------------------------------------------------------- primeira vez
def configurar():
    cfg = ler_config()
    if webhook_valido(cfg.get("webhook", "")):
        return cfg
    print("=" * 60)
    print(" Avisos da pesca no Discord - primeira configuração")
    print("=" * 60)
    print("Cole aqui o link do webhook do Discord (clique com o botão direito")
    print("nesta janela para colar) e aperte Enter.\n")
    while True:
        try:
            url = input("Link do webhook: ").strip().strip('"')
        except EOFError:
            sys.exit(1)
        if webhook_valido(url):
            break
        print("Esse link não parece um webhook do Discord. Ele começa com")
        print("https://discord.com/api/webhooks/ ... Tente de novo.\n")
    cfg["webhook"] = url
    if not enviar(cfg, "✅ Funcionou!", "Os avisos da pesca vão chegar neste canal.", COR_OK):
        print("\nNão consegui mandar a mensagem de teste. Confira o link e a internet.")
        input("Aperte Enter para fechar.")
        sys.exit(1)
    salvar_config(cfg)
    print("\nPronto! Olhe no Discord: deve ter chegado uma mensagem de teste.")
    print("O link ficou guardado em discord_config.json (não vai para o GitHub).\n")
    return cfg


def main():
    cfg = configurar()
    if "--teste" in sys.argv:
        ok = enviar(cfg, "🧪 Teste", "Se você está vendo isto, os avisos estão funcionando.", COR_INFO,
                    [("🐟 Peixes", "123"), ("⏱️ Tempo", "1 h 05 min")], marcar=True)
        print("Mensagem de teste enviada." if ok else "Não consegui enviar.")
        return
    vigia = Vigia(cfg)
    vigia.pular_para_o_fim()
    log("Avisos do Discord ligados. Pode deixar esta janela minimizada.")
    log("Para desligar, feche esta janela.")
    while True:
        for linha in vigia.ler_novas():
            vigia.processar(linha)
        vigia.conferir_tempo()
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
