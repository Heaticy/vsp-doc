#!/bin/bash
# Build showcase.md with every slide theme into build/showcase/ and write the
# preview contact sheets Skills/hypodoc/assets/themes/slides-<theme>.jpg (cover, section page,
# a block slide, the Q&A slide). Needs hypodoc, poppler-utils and ImageMagick.
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
OUT=$REPO/build/showcase
mkdir -p "$OUT" "$REPO/Skills/hypodoc/assets/themes"
cp "$REPO/Examples/slides-showcase/pm25-week.pdf" "$OUT/"
for theme in school academic lecture pitch simple nature ink dark; do
  sed "s/^theme: simple/theme: $theme/" "$REPO/Examples/slides-showcase/showcase.md" > "$OUT/showcase-$theme.md"
  (cd "$OUT" && hypodoc build "showcase-$theme.md" --strict)
  rm "$OUT/showcase-$theme.md"
  pages=$(mktemp -d)
  pdftoppm -r 110 -png "$OUT/showcase-$theme.pdf" "$pages/p"
  montage "$pages"/p-{01,02,03,12}.png -tile 2x -geometry 600x338+6+6 -background '#D9DCE0' "$pages/sheet.png"
  convert "$pages/sheet.png" -strip -quality 80 "$REPO/Skills/hypodoc/assets/themes/slides-$theme.jpg"
  rm -rf "$pages"
done
