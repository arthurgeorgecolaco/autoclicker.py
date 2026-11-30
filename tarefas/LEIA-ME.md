# Tarefas de jogo

Cada arquivo `.py` desta pasta é uma tarefa que aparece na aba **Tarefas** do AutoClicker.
O programa encontra os arquivos sozinho: basta criar um novo e abrir o app de novo.

## Como o programa "vê" o jogo

Ele não usa inteligência artificial: tira fotos de pedacinhos da tela e procura uma **cor**
numa **área**. Você ensina as duas coisas na aba Tarefas (botão **Ensinar**):

1. O app some e conta 5 segundos. Nesse tempo, abra o jogo com o que deve ser vigiado aparecendo.
2. Ele tira uma foto da tela e mostra ela parada.
3. Você arrasta para marcar a área e depois clica na cor.

Uma tarefa também pode não ter alvos e achar tudo sozinha pelas cores (como a pesca):
deixe `alvos = []` e use `ctx.procurar`.

Alvos com `"tipo": "ponto"` (ex.: a ponta da vara) pedem só um clique no lugar exato.

O que você ensinou fica em `C:\Users\SEU_USUARIO\.autoclicker_tarefas\` (fora do Git).

## Criar uma tarefa nova

1. Copie `pescar_project_slayers.py` com outro nome, por exemplo `minerar_jogo_x.py`.
2. Troque `id` (único, sem espaços), `nome`, `jogo`, `descricao` e `unidade`.
3. Em `alvos`, liste o que o programa precisa ver (cada um vira uma linha "Ensinar").
4. Em `parametros`, liste os ajustes (tipo `"escolha"` ou `"bool"`).
5. Escreva os passos em `executar(self, ctx)`.

## O que dá para usar dentro de `executar`

| Comando | O que faz |
|---|---|
| `ctx.clicar()` | clica onde o mouse está |
| `ctx.segurar(1.0)` | segura o clique por 1 segundo |
| `ctx.apertar()` / `ctx.soltar()` | aperta ou solta o botão do mouse |
| `ctx.tecla("e")` | aperta uma tecla (`"space"`, `"enter"`, `"e"`…) |
| `ctx.segurar_tecla("t", 3)` | segura uma tecla por 3 segundos |
| `ctx.esperar(0.5)` | espera meio segundo |
| `ctx.presente("alvo")` | `True` se a cor ensinada aparece na área do alvo |
| `ctx.ver("alvo")` | `(fração, x)`: quanto da área tem a cor e onde (horizontal) |
| `ctx.tela()` | largura e altura da tela |
| `ctx.foto_area(x1, y1, x2, y2)` | foto de qualquer retângulo da tela |
| `ctx.procurar(img, (r, g, b), 40, passo=3, bloco=24)` | quantos pixels da cor, onde (`x`, `y`) e o quanto estão juntos (`dens`); serve para achar coisas sozinho, sem ensinar (veja a pesca) |
| `ctx.foto("alvo")` | tira uma foto da área (passe como `img=` nos comandos abaixo para não fotografar de novo) |
| `ctx.ver_cor("alvo", (r, g, b), 40)` | como `ver`, mas procura outra cor na área do alvo |
| `ctx.contar_cor("alvo", (r, g, b), 40)` | quantos pixels daquela cor há na área |
| `ctx.ponto("alvo")` | posição `(x, y)` de um alvo do tipo ponto |
| `ctx.clicar_em(x, y)` | leva o mouse até lá, clica e devolve o mouse |
| `ctx.esperar_ate(funcao, 10, status="…")` | espera algo ficar `True` (até 10 s) |
| `ctx.status("texto")` | mostra o texto embaixo do mostrador |
| `ctx.contar()` | soma 1 no contador |
| `ctx.parar_com_aviso("texto")` | para tudo e mostra o aviso |

Segurança já embutida: **Esc** para na hora, **F6** pausa (e solta o mouse),
o limite de tempo da aba Opções vale para as tarefas, e nada é clicado se a janela do
jogo não estiver na frente ou se o cursor estiver em cima do AutoClicker.
