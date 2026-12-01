#!/bin/bash
# Recria os quadros (10 por segundo) dos vídeos de referência, que ficam nos arquivos do projeto.
# Uso: bash ferramentas/extrair_quadros.sh [pasta_destino]   (padrão: /tmp/quadros)
DEST=${1:-/tmp/quadros}; V=/mnt/project-files
declare -A VIDEOS=(
  [video]="$V/Roblox-2026-11-30T01_26_18.825Z.mp4"     # noite, 2 peixes
  [video2]="$V/Roblox-2026-11-30T01_56_52.456Z.mp4"    # neve, 3 peixes, A/D
  [video3]="$V/Roblox-2026-11-30T02_58_42.483Z.mp4"    # fuga com A/D
  [video4]="$V/Roblox-2026-11-30T03_11_21.217Z.mp4"    # A/D, pega
  [video6]="$V/Roblox-2026-11-30T03_45_21.717Z.mp4"    # peixe simples
  [video9]="$V/Roblox-2026-12-01T03_15_56.310Z.mp4"    # dia, A/D com ✓
  [video10]="$V/Roblox-2026-12-01T03_18_40.678Z.mp4"   # noite, fase azul, A/D com ✓
)
for n in "${!VIDEOS[@]}"; do
  [ -d "$DEST/$n/f" ] && continue
  mkdir -p "$DEST/$n/f"
  fmt='%04d'; [ "$n" = video ] && fmt='%03d'
  ffmpeg -loglevel error -i "${VIDEOS[$n]}" -vf fps=10 "$DEST/$n/f/$fmt.png" && echo "$n: $(ls "$DEST/$n/f" | wc -l) quadros"
done
