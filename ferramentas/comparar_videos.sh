#!/bin/bash
# Roda a pesca nos 5 vídeos de referência e mostra o resumo de cada minijogo e os peixes.
# Uso: [JEITO=icone|antigo] [APP=pasta] bash ferramentas/comparar_videos.sh [pasta_dos_quadros]
# Esperado (v23/v24): video6 1 peixe | video4 1 (A=5 D=0) | video3 0 (A=4 D=4) | video2 3 | video 2
Q=${1:-/tmp/quadros}; AQUI=$(dirname "$0")
for v in video6 video4 video3 video2 video; do
  fmt='{:04d}'; [ $v = video ] && fmt='{:03d}'
  AJ='{"coleta":"t","slot":"0","espera_max":"15","segundos_t":"0"}' timeout 900 \
    python3 "$AQUI/replay.py" "$Q/$v/f" "$fmt" "$(ls "$Q/$v/f" | wc -l)" 2>&1 | tail -3 \
    | tr '|' '\n' | grep "Minijogo: [0-9]\|peixes\|Traceback\|Error" | sed "s/^/$v /"
done
