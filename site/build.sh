#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
git archive --format=zip --prefix=audiophile/ --output=site/audiophile.zip HEAD \
    audiophile tests docs assets README.md requirements.txt
