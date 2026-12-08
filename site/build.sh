#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
git archive --format=zip --prefix=audiophile/ --output=site/audiophile.zip HEAD \
    audiophile tests docs assets site/index.html site/style.css site/app.js site/convert.js site/mp3-worker.js site/enhance.js site/batch.js site/catalog.js README.md requirements.txt
