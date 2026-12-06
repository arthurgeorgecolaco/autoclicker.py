# Ferramentas de diagnóstico e teste da pesca

Nada desta pasta roda no PC do jogo. São ferramentas para conferir uma versão nova
da pesca (`tarefas/pescar_project_slayers.py`) antes de entregar, e para ler o diário.

| Arquivo | Para que serve |
|---|---|
| `analisar_registro.py` | Resumo do `registro_tarefas.txt`: peixes por hora, fugas com e sem A/D, maior sequência sem mordida, erros da vara, A/D depois do dourado, como cada sessão terminou |
| `replay.py` | Roda a pesca de verdade em cima dos quadros de um vídeo gravado (tempo falso, resultado sempre igual) |
| `comparar_videos.sh` | Roda o replay nos 5 vídeos de referência |
| `extrair_quadros.sh` | Recria os quadros dos vídeos (10 por segundo) a partir dos vídeos dos arquivos do projeto |
| `sim_noite.py` | Simula 8 horas com um jogo falso cheio de problemas (tecla ignorada, clique ignorado...) |
| `teste_aprendizado.py` | Testa a escolha automática do jeito de puxar e o arquivo `aprendizado_pesca.json` |
| `teste_dourado.py` | Testa o detector do peixe dourado nas fotos da caixa-preta (`diagnostico` do PC) |
| `teste_teclas.py` | Testa o filtro de tecla de verdade (amarelo em volta) nas fotos de teclas do PC |
| `teste_bolinhas.py` | Testa a leitura das bolinhas do A/D (etapas que faltam) nas fotos de teclas do PC |
| `teste_tarefas.py`, `teste_gui.py` | Testam a aba Tarefas e as abas do aplicativo (precisam de tela: `xvfb-run`) |

## Como rodar (na nuvem, a partir da pasta do repositório)

```bash
python3 ferramentas/analisar_registro.py registro_tarefas.txt
bash ferramentas/extrair_quadros.sh /tmp/quadros
JEITO=icone bash ferramentas/comparar_videos.sh /tmp/quadros
JEITO=antigo bash ferramentas/comparar_videos.sh /tmp/quadros
python3 ferramentas/teste_aprendizado.py
python3 ferramentas/sim_noite.py 1
IGNORA=0.3 python3 ferramentas/sim_noite.py 1
NOITE=1 python3 ferramentas/sim_noite.py 1
CEGO=1 python3 ferramentas/sim_noite.py 1
xvfb-run -a -s "-screen 0 1280x1000x24" python3 ferramentas/teste_tarefas.py
xvfb-run -a -s "-screen 0 1280x1000x24" python3 ferramentas/teste_gui.py
```

`APP=/outra/pasta` roda qualquer ferramenta em outra cópia do programa (para comparar
duas versões lado a lado).

## Resultados de referência (v24, 01/12/2026)

- Vídeos: video6 1 peixe, video4 1 (A=5 D=0), video3 0 (A=4 D=4), video2 3, video 2.
  Igual à v23 com os dois jeitos de puxar (o vídeo não reage ao mouse, então o número
  de peixes só muda se a leitura da tela mudar).
- Simulação de 8 h (semente 1): 1240 peixes, maior tempo sem peixe 90 s;
  IGNORA=0.3: 1229; NOITE=1: 1088; CEGO=1: 999.
- Diário real da noite de 01/12 (v22): 83% dos minijogos viraram peixe, 161 por hora,
  fugas com A/D 23% e sem A/D 9%.

## v27 (01/12/2026)

- Vídeos: os mesmos peixes da v24, com bem menos apertos de A/D (video4 A=1, video2 A=3 D=2)
  e os mesmos "A/D certos": um aperto por tecla acesa.
- Medidor sumindo com fundo vermelho atrás (tapete): o minijogo acaba em 6 s (antes 20-45 s).
- Simulação de 8 h igual à v24 (1240 / 1229 / 1088 / 999).

## v28 (01/12/2026)

- Jeito antigo solta ANTES do vermelho: no lado direito, se o ícone do jogo manda soltar ou se o
  ponteiro, na velocidade atual, vai passar do fim do verde em 0,15 s. Nas fugas do vídeo do OBS
  (17h) ele segurava com o ponteiro subindo +22 → +60 em 0,3 s e a linha arrebentava no vermelho.
- Vídeos: mesmos peixes. O "discordou" sobe no replay porque o vídeo pula 10 quadros/s e a
  velocidade fica exagerada; no jogo de verdade a regra só soltaria 5-14 olhadas a mais por minijogo
  (conferido nos CSV das fugas).

## v29 (01/12/2026)

- Rodada 17:20-18:05 (v28): 124 de 150 (83%), 166/h, fugas com A/D 16%. O boneco acabou na água:
  ~90 apertos de A/D sem ✓ (tecla vista "acesa" por 2-3 s, 3 apertos, nenhum aceito). Cada um anda.
- Agora: no máximo 2 apertos por vez que a tecla acende e, depois de 3 apertos seguidos sem ✓,
  para de apertar até ver um ✓. Vídeos e simulações iguais à v28.

## v30 (02/12/2026)

- Item pescado: depois de guardar a vara, foto do aviso "Nome / x1" ao lado do boneco
  (`diagnostico/itens/`, últimas 60) e leitura com o OCR do próprio Windows (PowerShell, nada
  para instalar). Cada item vira "ITEM: nome xN" no diário (formato combinado com o aviso do
  Discord). Se o OCR falhar 3 vezes seguidas, desliga e avisa uma vez; a pesca não muda.

## v31 (02/12/2026)

- Noite 01/12 (v29, 18:49-22:44): 923 peixes (94%), 236/h. Às 22:40:24 pescava normal (sem A/D
  nos últimos minijogos) e às 22:40:30 a tecla da vara parou de funcionar: o boneco caiu na água
  de repente. Ficou 4 min tentando até o "25 voltas sem mordida".
- Agora: 2 vezes seguidas "não consegui deixar a vara..." sem minijogo no meio = ALERTA + foto +
  para (~30 s). Isso só aconteceu nas duas vezes que o boneco foi para a água.

## v32 (02/12/2026)

- Coleta com T (pedido do arthur): 3 etapas, T segurado 2,5 s em cada, solto 0,5 s entre elas.
  O ajuste "Coletar com T" agora tem "Não coletar" ou "3 etapas de 2,5 s". O replay usa
  segundos_t=0 (o vídeo não reage ao T). Vídeos e simulação iguais.

## v33 (02/12/2026)

- Noite 02/12 01:35-09:05 (v32, coleta T, outro lugar com câmera bem perto): 458 de 1400 (33%),
  61/h. Cada olhada do minijogo levava ~0,45 s (normal ~0,06 s): o macro reagia tarde.
  Resumo do minijogo ganhou "olhadas/s" e um ALERTA (no máx. a cada 30 min) abaixo de 6/s.

## v34 (02/12/2026)

- Volta ao jeito de pescar da rodada boa de 01/12 (18:49-22:44, 94%): leitura do item desligada
  (LER_ITEM = False) e coleta recomendada "Guardar a vara" (ajuste do usuário).
- Novo ajuste "A cada 30 min, recuar um passo (S)" (ligado): segura S 0,3 s antes de lançar,
  a cada 30 min (ideia do arthur contra a queda na água).

## v35 (02/12/2026) = v29 + S

- Pedido do arthur: exatamente a versão da rodada de 94-96% (v29, 6739a45) e só o S a cada
  30 min por cima. v30-v34 (leitura do item, parar com a vara, T em 3 etapas, alerta de lento)
  ficam no histórico do git. Ajuste no PC: coleta = "Guardar a vara e pegar de novo".

- **v36 (02/12):** v35 + fotos LARGAS do desafio A/D na caixa-preta (`fuga_*/teclas/`, nome = o que o programa achou: `viu-a/d/nada`, densidade e anel de cada lado). Só diagnóstico, a pesca não muda. Motivo: a leitura troca A com D (fugas de 02/12 manhã).
- **v37 (02/12):** v36 + toque do S mais leve (0,3 s → 0,08 s), pedido do arthur: andava demais.
- **v38 (02/12):** A/D: espera 0,3 s com a tecla acesa antes do 1º aperto (aperto com anel cheio o jogo ignora) e aperta de novo quando a MESMA tecla volta com o anel cheio (etapa nova D, D). Visto nas fotos fuga_*/teclas da rodada 10:49-12:11.
- **v39 (02/12, revisão geral):** (1) peixe dourado também procurado num quadrado em volta do centro do anel (`peixe_dourado`, OURO_MINIMO 1200 px): a tela de raridade (estrelas + diamantes) fazia peixe pego contar como fuga (~8 na rodada 10:49); (2) leitura do ponteiro e da zona verde só no pedaço da foto que importa: mesmo resultado (0 diferenças em 3447 olhadas dos 5 vídeos, também perto das bordas), 9 → 3,5 ms por olhada; (3) `salvar_png` por fatias (mesmos bytes, metade do tempo); (4) caixa-preta guarda fotos espalhadas até o FIM do minijogo (antes só as 12 primeiras). Replay dos 5 vídeos nos dois jeitos: todos os eventos iguais à v38. `teste_dourado.py <pasta diagnostico>` testa o detector nas fotos do PC.
- **v40 (02/12):** A/D lê as **bolinhas** embaixo da tecla (amarela = etapa que falta). Rodada da v39 (13:17–15:19, 96%): em 4 das 6 fugas com fotos de teclas o desafio era a MESMA tecla 3 vezes (A, A, A); o anel quase não "pulava" entre etapas, o programa apertava 2 vezes (1 + 1 repetição) e a 3ª etapa ficava sem aperto até o tempo acabar. Agora: bolinha a menos (2 olhadas seguidas) = etapa nova → aperta de novo; com bolinha lida, até 2 repetições se a etapa não andou. `teste_bolinhas.py`: 15 de 15 fotos certas (3/2/1).
- **v41 (03/12):** (1) noite 03/12 (v40, 01:37–08:30): das 06:00 em diante o minijogo foi ficando LENTO (0,35–0,39 s por olhada, o normal é ~0,08) em todos os jeitos; os ✓ do A/D caíram a 0 e depois das 07:30 as teclas eram vistas mas NUNCA apertadas (a regra "medidor visto há < 0,4 s" nunca valia com olhadas de 0,37 s). Agora a regra acompanha o tempo da olhada, o resumo do minijogo mostra "olhadas/s (foto N ms)" e 5 minijogos seguidos abaixo de 5 olhadas/s = ALERTA (Discord) pedindo para reabrir o Roblox. (2) Janela reduzida: escala, área de busca, barra de itens, vida e foto da tela medidas na janela do Roblox (GetClientRect); em tela cheia dá o mesmo de antes; se a janela mudar, reaprende o slot; espera o cursor ficar dentro da janela. Sim e replay dos 5 vídeos iguais à v40.
- **v42 (03/12):** janela reduzida 12:42–14:48: o PERSONAGEM ficava na área da tecla A (roupa branca + brilhos amarelos) e virava "A acesa"; ~4 apertos por desafio, só 20% aceitos, o boneco andou até o caminho de pedra e a pesca parou (25 voltas sem mordida). Agora tecla só vale com amarelo em volta dela em ≥ 6 de 12 setores de 30° (centro da tecla pelo bloco mais cheio). `teste_teclas.py`: 20 teclas reais aceitas, 15 falsas recusadas. Bolinhas > 3 = leitura inválida. Sim e 5 vídeos iguais à v41.
- **v43 (04/12):** vídeo do **Astro Macro** (enviado pelo arthur, 03/12 22:31, 30 quadros/s): a tecla D ficou na tela só ~2 quadros (0,07 s) e já virou ✓, duas vezes seguidas, com o anel ainda cheio. Ou seja, o jogo aceita aperto logo que a tecla acende (a conclusão da v38 "anel cheio o jogo ignora" não vale sempre). Agora o 1º aperto sai 0,1 s depois de a tecla acender (antes 0,3 s) e, sem ✓ em 0,3 s, repete (antes 0,6 s); as outras repetições seguem 0,6 s. Pior caso: um aperto ignorado a mais, com mais tentativas antes do anel (~1,4 s) acabar. O resumo do minijogo ganhou "1º aperto valeu X/Y" para medir na próxima rodada (se ficar perto de 0, voltar ESPERA_TECLA para 0,3). Sim e vídeos: mesmos peixes da v42.
  - Também na v43: o resumo do minijogo mostra "ms por olhada: teclas / medidor / barra / espera / resto" para achar onde está a lentidão (rodada 03/12 19:03–22:27: 14,5 → 8,7 → 6,7 → 5,4 olhadas/s por hora, foto sempre 6 ms; fugas com A/D 20%, sem A/D 1%).
  - Achado no vídeo do Astro e nos CSV das fugas: o ícone do mouse embaixo do medidor mostra o BOTÃO APERTADO (de quem está jogando), não uma ordem do jogo: o ponteiro inverte 1–2 quadros depois de o ícone trocar, e no CSV o ícone segue o "segurando" do próprio programa. As setas vermelhas << / verdes >> mostram para onde o ponteiro está indo. O clique do Astro (solta em ~+5..+20°, segura em ~-15..-22°, blocos de 0,3–0,6 s) é quase igual ao jeito antigo.
- **v44 (04/12):** jeito **Astro** no lugar do "ícone" (o ícone só mostra o próprio botão). Solta quando o ponteiro (previsto meia olhada à frente) passa de +12° e volta a segurar abaixo de −14° (zona estreita: 10° das pontas ou o meio dela); entre os dois mantém; no puxão segue segurando. Limites ajustados ao vídeo do Astro: 75% dos quadros iguais ao botão dele (o resto é ele segurando direto até o fim da zona no começo do peixe). O aprendizado compara Astro × antigo (o Astro começa do zero, 8 peixes, depois fica com o melhor; 5 fugas seguidas troca). A/D: com olhada de 0,1 s ou mais, aperta já na 1ª olhada (filtro de amarelo em volta da v42). Replay no vídeo do Astro: 2 de 2 peixes. 5 vídeos: mesmos peixes nos dois jeitos; jeito antigo idêntico à v43. Sim 8 h: 1240 / 1229 / 999.
- **v45 (04/12):** lentidão. Noite 03/12: o Roblox desconectou às 23:49 (Error 277, foto `tela_..._parou`) e a pesca parou às 23:53. Manhã 04/12 11:18–11:25: todas as fugas com ~1 olhada por segundo (CSV das fugas), na rodada de 03/12 a foto ficou sempre em 6 ms enquanto as olhadas caíam de 14,5 para 5,4/s: a parte lenta é a conta do Python, que fica sem CPU. Agora, ao começar: prioridade acima do normal (processo) e linha da pesca na frente, sem "modo de economia" do Windows (EcoQoS) e relógio de 1 ms; linha "Velocidade: ..." no diário. Resumo do minijogo ganha "CPU N ms por olhada" (CPU baixa com olhada lenta = outro programa tomando o PC; o ALERTA diz isso). O diário da vez anterior fica em `registro_anterior.txt` (antes era apagado ao recomeçar). Vídeos (2 jeitos), sim e aprendizado iguais à v44.
- **v46 (04/12):** ajuste novo "Desligar o PC se a pesca parar sozinha" (desligado por padrão, pedido do arthur). Quando a pesca para por conta própria (sem mordida/Roblox desconectado, vara, dano, erro), roda `shutdown /s /t 60` (o Windows mostra o aviso) e escreve um ALERTA no diário (vai para o Discord) com como cancelar (Windows+R, `shutdown /a`). Esc, botão Parar e limite de tempo não desligam. Teste do embrulho: 5 casos certos; sim e vídeo iguais.
- **v47 (05/12):** rodada 05/12 03:15–09:06 (v46): 88%, 1101 peixes; a **CPU por olhada** cresceu sem parar, 21 → 252 ms em 6 h (todas as partes juntas: medidor 14 → 178 ms), com a foto em 6 ms: a mesma conta foi ficando ~12x mais cara. E a prioridade da v45 **não pegou** (diário: "Velocidade: relógio de 1 ms" só): sem `argtypes`, o "ponteiro" -1 do processo não cabia no int do ctypes e o bloco todo falhava calado. Agora: tipos certos, cada passo separado, prioridade **ALTA** (cai para acima do normal se negar) já ao **abrir o app** e de novo ao começar a pesca. Resumo do minijogo mostra 1x/min "memória do PC N% (macro M MB)" para confirmar a suspeita (Roblox enchendo a memória com as horas); o ALERTA de lentidão cita a memória quando passa de 90%. Vídeos (2 jeitos) e sim iguais.
- v48 (06/12): "Fisgar no !" (Clique rápido = o de sempre / Segurar N s / Como ensinei), "Pegar o peixe" ganhou "Segurar clique" e "Como ensinei", e seção "Ensinar jogando" na aba Tarefas: a pessoa pesca 3 peixes do começo ao fim, o programa só olha (ouve mouse e T) e grava a fisgada no "!" e o que segura no final (Claim). Teste: `python3 ferramentas/teste_fisgar.py`.
