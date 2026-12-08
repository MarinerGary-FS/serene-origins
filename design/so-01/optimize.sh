#!/bin/sh
# Web GLB from the master: meshopt geometry, label texture as 2048 px WebP. Needs @gltf-transform/cli 4.
set -e
cd "$(dirname "$0")"
npx --yes @gltf-transform/cli@4 optimize exports/jar-master.glb exports/jar-web.glb \
  --compress meshopt --texture-compress webp --texture-size 2048 \
  --flatten false --join false --instance false --palette false
