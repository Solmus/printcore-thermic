#!/bin/sh
#==============================================================================
# Printcore Thermic 1.5 — instalador universal (offline)
#
# Uso:
#   ./install.sh                  destino automático:
#                                   • root  -> /usr
#                                   • usuário normal -> ~/.local (sem sudo)
#   ./install.sh --user           força ~/.local
#   sudo ./install.sh             força /usr
#   ./install.sh --prefix /opt/printcore-thermic
#   ./install.sh --with-deps      instala GTK/WebKit (opcional;rede necessária)
#   ./install.sh --browser-only   só interface + navegador (sem binários GTK)
#   ./install.sh --remove         desinstala
#   ./install.sh -y               não pergunta nada
#==============================================================================
set -u

VERSION="1.5"
APP="printcore-thermic"
SRC_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_DIR="$SRC_DIR/app"

PREFIX=""
USER_MODE=0
WITH_DEPS=0
BROWSER_ONLY=0
REMOVE=0
ASSUME_YES=0

log()  { printf '\033[1;34m[printcore-thermic]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[printcore-thermic]\033[0m %s\n' "$*" >&2; }
err()  { printf '\033[1;31m[printcore-thermic]\033[0m %s\n' "$*" >&2; }

while [ "$#" -gt 0 ]; do
    case "$1" in
        --prefix)       PREFIX="$2"; shift 2 ;;
        --user)         USER_MODE=1; shift ;;
        --with-deps)    WITH_DEPS=1; shift ;;
        --no-deps)      WITH_DEPS=0; shift ;;
        --browser-only) BROWSER_ONLY=1; shift ;;
        --remove)       REMOVE=1; shift ;;
        --yes|-y)       ASSUME_YES=1; shift ;;
        -h|--help)      sed -n '2,14p' "$0"; exit 0 ;;
        *) err "Opção desconhecida: $1"; exit 2 ;;
    esac
done

#---------------------------------------------------------------- destino
if [ -z "$PREFIX" ]; then
    if [ "$USER_MODE" -eq 1 ] || [ "$(id -u)" -ne 0 ]; then
        PREFIX="${HOME}/.local"
        USER_MODE=1
    else
        PREFIX="/usr"
    fi
fi
case "$PREFIX" in /*) ;; *) err "Use um caminho absoluto em --prefix."; exit 2 ;; esac

BIN_DIR="$PREFIX/bin"
DATA_DIR="$PREFIX/share/$APP"
LIB_DIR="$PREFIX/lib/$APP"
DESKTOP_DIR="$PREFIX/share/applications"
ICON_DIR="$PREFIX/share/icons/hicolor/256x256/apps"
PIXMAP_DIR="$PREFIX/share/pixmaps"
DESKTOP_FILE="$DESKTOP_DIR/com.printcore.Thermic.desktop"

need_root() {
    [ "$USER_MODE" -eq 1 ] && return 0
    [ "$(id -u)" -eq 0 ] && return 0
    err "Execute sem sudo (instala em ~/.local) ou com sudo para /usr."
    exit 1
}

confirm() {
    [ "$ASSUME_YES" -eq 1 ] && return 0
    printf '%s [s/N] ' "$1"
    read -r answer
    case "$answer" in s|S|sim|Sim|SIM|y|Y|yes) return 0 ;; *) return 1 ;; esac
}

#---------------------------------------------------------------- remover
remove_path_line() {
    [ "$USER_MODE" -eq 1 ] || return 0
    file="$1"
    [ -f "$file" ] || return 0
    if grep -q '# >>> printcore-thermic >>>' "$file" 2>/dev/null; then
        tmp="${file}.zpl-tmp"
        awk '
          /# >>> printcore-thermic >>>/ { skip=1; next }
          /# <<< printcore-thermic <<</ { skip=0; next }
          !skip { print }
        ' "$file" > "$tmp" && cat "$tmp" > "$file"
        rm -f "$tmp"
        log "Removida a linha de PATH de $file"
    fi
}

remove_app() {
    need_root
    log "Removendo Printcore Thermic de $PREFIX ..."
    rm -f "$BIN_DIR/$APP" "$DESKTOP_FILE" \
          "$ICON_DIR/printcore-thermic.png" "$PIXMAP_DIR/printcore-thermic.png" \
          "$DATA_DIR/renderer/zpl-renderer.js"
    rm -rf "$DATA_DIR" "$LIB_DIR"
    rmdir "$ICON_DIR" 2>/dev/null || true
    remove_path_line "${HOME}/.profile"
    [ -f "${HOME}/.zshrc" ] && remove_path_line "${HOME}/.zshrc"
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
    fi
    if command -v gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache -q "$PREFIX/share/icons/hicolor" 2>/dev/null || true
    fi
    log "Desinstalado."
    exit 0
}

[ "$REMOVE" -eq 1 ] && remove_app

#---------------------------------------------------------------- validação
for f in "$APP_DIR/index.html" "$APP_DIR/printcore-thermic.png" \
         "$APP_DIR/renderer/zpl-renderer.js" \
         "$APP_DIR/bin/printcore-thermic" \
         "$APP_DIR/lib/printcore-thermic/printcore-thermic-gtk3.py" \
         "$APP_DIR/share/applications/com.printcore.Thermic.desktop"; do
    [ -f "$f" ] || { err "Arquivo ausente no pacote: ${f#$SRC_DIR/}"; exit 1; }
done
[ -x "$APP_DIR/bin/printcore-thermic" ] || chmod +x "$APP_DIR/bin/printcore-thermic"

need_root

#---------------------------------------------------------------- dependências
# O app NÃO precisa de internet para funcionar. GTK/WebKit só melhoram
# diálogos/impressão nativos; por isso são opcionais (--with-deps).
if [ "$WITH_DEPS" -eq 1 ]; then
    if command -v apt-get >/dev/null 2>&1; then
        set -- libgtk-3-0 python3 python3-gi \
               python3-gi-cairo xdg-utils python3-pil bluez
        if apt-cache show gir1.2-webkit2-4.1 >/dev/null 2>&1; then
            set -- "$@" gir1.2-webkit2-4.1
        else
            set -- "$@" gir1.2-webkit2-4.0
        fi
        log "Debian/Ubuntu/Mint: $*"
        confirm "Instalar dependências com apt-get?" && {
            apt-get update -qq || warn "apt-get update falhou; continuando."
            apt-get install -y "$@" || warn "Alguns pacotes falharam; o navegador ainda funciona."
        }
    elif command -v dnf >/dev/null 2>&1; then
        set -- gtk3 webkit2gtk4.1 python3-gobject python3-cairo xdg-utils python3-pillow bluez
        log "Fedora/RHEL: $*"
        if confirm "Instalar dependências com dnf?"; then
            dnf install -y "$@" || warn "Continuando sem dependências nativas."
        fi
    elif command -v zypper >/dev/null 2>&1; then
        set -- gtk3 webkit2gtk-4.1 python3-gobject python3-cairo xdg-utils python3-pillow bluez
        if confirm "Instalar dependências com zypper?"; then
            zypper --non-interactive install "$@" || warn "Continuando."
        fi
    elif command -v pacman >/dev/null 2>&1; then
        set -- gtk3 webkit2gtk-4.1 python-gobject python-cairo xdg-utils python-pillow bluez bluez-utils
        log "Arch: $*"
        if confirm "Instalar dependências com pacman?"; then
            pacman -S --needed --noconfirm "$@" || warn "Continuando."
        fi
    elif command -v apk >/dev/null 2>&1; then
        set -- gtk3 py3-gobject3 py3-cairo xdg-utils py3-pillow bluez
        if confirm "Instalar dependências com apk?"; then
            apk add "$@" || warn "Continuando."
        fi
    else
        warn "Gerenciador não reconhecido; use o modo navegador."
    fi
else
    log "Pulando dependências do sistema (renderização é local; use --with-deps se quiser diálogos nativos)."
fi

#---------------------------------------------------------------- instalação
log "Destino automático: $PREFIX"
mkdir -p "$BIN_DIR" "$DATA_DIR/renderer" "$LIB_DIR" \
         "$DESKTOP_DIR" "$ICON_DIR" "$PIXMAP_DIR" || {
    err "Não foi possível criar os diretórios em $PREFIX"; exit 1;
}

install -m 0644 "$APP_DIR/index.html"               "$DATA_DIR/index.html"
install -m 0644 "$APP_DIR/printcore-thermic.png"                  "$DATA_DIR/printcore-thermic.png"
install -m 0644 "$APP_DIR/renderer/zpl-renderer.js" "$DATA_DIR/renderer/zpl-renderer.js"
install -m 0644 "$APP_DIR/share/applications/com.printcore.Thermic.desktop" "$DESKTOP_FILE.tmp"

if [ "$BROWSER_ONLY" -eq 0 ]; then
    install -m 0755 "$APP_DIR/lib/printcore-thermic/printcore-thermic-gtk3.py" "$LIB_DIR/printcore-thermic-gtk3.py"
    install -m 0644 "$APP_DIR/lib/printcore-thermic/zplbt.py" "$LIB_DIR/zplbt.py"
    install -d "$DATA_DIR/pdfjs"
    install -m 0644 "$APP_DIR"/pdfjs/* "$DATA_DIR/pdfjs/"
    install -m 0644 "$APP_DIR/docs-import.js" "$DATA_DIR/docs-import.js"
fi
install -m 0755 "$APP_DIR/bin/printcore-thermic" "$BIN_DIR/$APP"

# Desktop entry com caminhos absolutos (funciona em /usr e em ~/.local).
sed -e "s|^Exec=.*|Exec=$BIN_DIR/$APP %f|" \
    -e "s|^Icon=.*|Icon=$DATA_DIR/printcore-thermic.png|" \
    "$DESKTOP_FILE.tmp" > "$DESKTOP_FILE"
rm -f "$DESKTOP_FILE.tmp"
chmod 0644 "$DESKTOP_FILE"

install -m 0644 "$APP_DIR/printcore-thermic.png" "$ICON_DIR/printcore-thermic.png"
install -m 0644 "$APP_DIR/printcore-thermic.png" "$PIXMAP_DIR/printcore-thermic.png"

# PATH: em modo usuário, ~/.local/bin pode não estar no PATH.
if [ "$USER_MODE" -eq 1 ]; then
    case ":$PATH:" in
        *":$HOME/.local/bin:"*) log "~/.local/bin já está no PATH." ;;
        *)
            for rc in "${HOME}/.profile" "${HOME}/.zshrc"; do
                [ -e "$rc" ] || touch "$rc" 2>/dev/null || continue
                grep -q '# >>> printcore-thermic >>>' "$rc" 2>/dev/null && continue
                printf '\n# >>> printcore-thermic >>>\ncase ":$PATH:" in\n  *":$HOME/.local/bin:"*) ;;\n  *) export PATH="$HOME/.local/bin:$PATH" ;;\nesac\n# <<< printcore-thermic <<<\n' >> "$rc"
                log "PATH automático adicionado em $rc"
            done
            ;;
    esac
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q "$PREFIX/share/icons/hicolor" 2>/dev/null || true
fi

#---------------------------------------------------------------- resumo
log "Concluído — Printcore Thermic $VERSION (100% offline)"
printf '  Comando : %s\n  Interface: %s/index.html\n  Renderizador: %s/renderer/zpl-renderer.js\n  Backends : %s\n' \
       "$BIN_DIR/$APP" "$DATA_DIR" "$DATA_DIR" "$LIB_DIR"
log "Abra pelo menu do sistema ou execute: $BIN_DIR/$APP"
log "Dica: clique em «Exemplo» — a prévia da etiqueta aparece na hora."
[ "$USER_MODE" -eq 1 ] && log "Se o comando não for encontrado, abra um terminal novo (PATH já configurado)."
exit 0
