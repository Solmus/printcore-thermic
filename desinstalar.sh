#!/bin/sh
# Desinstalação rápida: chama install.sh --remove com o mesmo destino automático.
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "$DIR/install.sh" --remove "$@"
