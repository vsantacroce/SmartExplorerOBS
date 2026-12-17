#!/bin/sh
# Active les hooks du dépôt (outils/hooks) dans ce clone. À lancer une fois par clone.
cd "$(git rev-parse --show-toplevel)" && chmod +x outils/hooks/* && git config core.hooksPath outils/hooks && echo "hooks actifs : $(git config core.hooksPath)"
