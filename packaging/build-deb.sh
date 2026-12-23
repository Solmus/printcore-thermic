#!/usr/bin/env bash
#==============================================================================
# Printcore Thermic — gera o instalador .deb assinado (Debian/Ubuntu/Mint)
#
# Uso:
#   ./packaging/build-deb.sh                 # detecta a chave secreta do gpg
#   GPG_KEY=KEYID ./packaging/build-deb.sh   # escolhe a chave
#   ./packaging/build-deb.sh --no-sign       # pacote de teste, sem assinatura
#   ./packaging/build-deb.sh --help
#
# Saída em dist/:
#   printcore-thermic_<versão>_all.deb        (assinatura embutida debsigs)
#   printcore-thermic_<versão>_all.deb.asc    (assinatura GPG destacada)
#   SHA256SUMS / SHA256SUMS.asc
#   printcore-thermic-signing-key.asc         (chave pública)
#
# Requisitos: dpkg-deb, gpg, python3 (com Pillow para redimensionar o ícone;
# sem Pillow o ícone original é usado).
#==============================================================================
set -euo pipefail
umask 022

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SRC_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)
APP_DIR="$SRC_DIR/app"
VERSION=$(sed -n 's/^VERSION="\([^"]*\)".*/\1/p' "$SRC_DIR/install.sh" | head -n1)
VERSION=${VERSION:-1.5}
PKG="printcore-thermic"
ARCH="all"
DEB_NAME="${PKG}_${VERSION}_${ARCH}.deb"
DIST_DIR="$SRC_DIR/dist"
SIGN=1
KEY="${GPG_KEY:-}"

log()  { printf '\033[1;34m[printcore-thermic]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[printcore-thermic]\033[0m %s\n' "$*" >&2; }
err()  { printf '\033[1;31m[printcore-thermic]\033[0m %s\n' "$*" >&2; }

while [ "$#" -gt 0 ]; do
    case "$1" in
        --key)
            [ "$#" -ge 2 ] || { err "Falta o KEYID após --key."; exit 2; }
            KEY="$2"; shift 2 ;;
        --no-sign) SIGN=0; shift ;;
        -h|--help)
            sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
            exit 0 ;;
        *) err "Opção desconhecida: $1"; exit 2 ;;
    esac
done

for cmd in dpkg-deb gpg python3; do
    command -v "$cmd" >/dev/null 2>&1 || { err "Comando obrigatório ausente: $cmd"; exit 1; }
done

if [ "$SIGN" -eq 1 ] && [ -z "$KEY" ]; then
    # Fingerprint completo fica na linha "fpr" logo após a linha "sec".
    KEY=$(gpg --list-secret-keys --with-colons 2>/dev/null | awk -F: '
        $1=="sec" { want=1; next }
        want && $1=="fpr" { print $10; exit }
    ')
    [ -n "$KEY" ] || { err "Nenhuma chave secreta encontrada no gpg. Use GPG_KEY=... ou --no-sign."; exit 1; }
fi

REQUIRED=(
    "$APP_DIR/index.html"
    "$APP_DIR/printcore-thermic.png"
    "$APP_DIR/docs-import.js"
    "$APP_DIR/renderer/zpl-renderer.js"
    "$APP_DIR/bin/printcore-thermic"
    "$APP_DIR/lib/printcore-thermic/printcore-thermic-gtk3.py"
    "$APP_DIR/lib/printcore-thermic/zplbt.py"
    "$APP_DIR/pdfjs/pdf.min.js"
    "$APP_DIR/pdfjs/pdf.worker.min.js"
    "$APP_DIR/pdfjs/LICENSE"
    "$APP_DIR/share/applications/com.printcore.Thermic.desktop"
    "$SCRIPT_DIR/deb/control.in"
    "$SCRIPT_DIR/deb/postinst"
    "$SCRIPT_DIR/deb/postrm"
    "$SRC_DIR/Orientações de pareamento Bluetooth.txt"
)
for f in "${REQUIRED[@]}"; do
    [ -f "$f" ] || { err "Arquivo ausente: $f"; exit 1; }
done

WORK=$(mktemp -d "${TMPDIR:-/tmp}/printcore-deb.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
ROOT="$WORK/root"
DEBIAN="$ROOT/DEBIAN"
mkdir -p "$DIST_DIR" \
         "$DEBIAN" \
         "$ROOT/usr/bin" \
         "$ROOT/usr/lib/$PKG" \
         "$ROOT/usr/share/$PKG/renderer" \
         "$ROOT/usr/share/$PKG/pdfjs" \
         "$ROOT/usr/share/applications" \
         "$ROOT/usr/share/icons/hicolor/256x256/apps" \
         "$ROOT/usr/share/pixmaps" \
         "$ROOT/usr/share/doc/$PKG"

log "Montando Printcore Thermic $VERSION em $ROOT ..."

# ---------------------------------------------------------------- aplicativo
install -m 0755 "$APP_DIR/bin/printcore-thermic" "$ROOT/usr/bin/$PKG"
install -m 0755 "$APP_DIR/lib/printcore-thermic/printcore-thermic-gtk3.py" \
        "$ROOT/usr/lib/$PKG/printcore-thermic-gtk3.py"
install -m 0644 "$APP_DIR/lib/printcore-thermic/zplbt.py" \
        "$ROOT/usr/lib/$PKG/zplbt.py"
install -m 0644 "$APP_DIR/index.html" "$ROOT/usr/share/$PKG/index.html"
install -m 0644 "$APP_DIR/printcore-thermic.png" "$ROOT/usr/share/$PKG/printcore-thermic.png"
install -m 0644 "$APP_DIR/docs-import.js" "$ROOT/usr/share/$PKG/docs-import.js"
install -m 0644 "$APP_DIR/renderer/zpl-renderer.js" \
        "$ROOT/usr/share/$PKG/renderer/zpl-renderer.js"
install -m 0644 "$APP_DIR"/pdfjs/* "$ROOT/usr/share/$PKG/pdfjs/"

# ------------------------------------------------------- atalho, ícone, docs
install -m 0644 "$APP_DIR/share/applications/com.printcore.Thermic.desktop" \
        "$ROOT/usr/share/applications/com.printcore.Thermic.desktop"

ICON_DST="$ROOT/usr/share/icons/hicolor/256x256/apps/$PKG.png"
if python3 - "$APP_DIR/printcore-thermic.png" "$ICON_DST" <<'PY' 2>/dev/null
import sys
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGBA")
im = im.resize((256, 256), Image.LANCZOS)
im.save(dst, "PNG")
PY
then
    :
else
    cp "$APP_DIR/printcore-thermic.png" "$ICON_DST"
fi
chmod 0644 "$ICON_DST"
install -m 0644 "$APP_DIR/printcore-thermic.png" "$ROOT/usr/share/pixmaps/$PKG.png"

DOC_DIR="$ROOT/usr/share/doc/$PKG"
install -m 0644 "$SCRIPT_DIR/deb/copyright" "$DOC_DIR/copyright"
install -m 0644 "$SRC_DIR/README.md" "$DOC_DIR/README.md"
install -m 0644 "$SRC_DIR/LICENSES.txt" "$DOC_DIR/LICENSES.txt"
install -m 0644 "$SRC_DIR/Orientações de pareamento Bluetooth.txt" \
        "$DOC_DIR/pareamento-bluetooth.txt"

cat > "$WORK/changelog" <<EOF
$PKG ($VERSION) unstable; urgency=medium

  * Printcore Thermic $VERSION.
  * Conversão local de ZPL, importação de PDF/NF-e e impressão USB/Bluetooth.

 -- Flavio Tiago Solai <solai_music@hotmail.com>  $(date -R)
EOF
gzip -9nc "$WORK/changelog" > "$DOC_DIR/changelog.gz"
chmod 0644 "$DOC_DIR/changelog.gz"

# ------------------------------------------------------- metadados Debian
INSTALLED_SIZE=$(du -sk "$ROOT" | cut -f1)
sed -e "s/@VERSION@/$VERSION/g" \
    -e "s/@INSTALLED_SIZE@/$INSTALLED_SIZE/g" \
    "$SCRIPT_DIR/deb/control.in" > "$DEBIAN/control"
install -m 0755 "$SCRIPT_DIR/deb/postinst" "$DEBIAN/postinst"
install -m 0755 "$SCRIPT_DIR/deb/postrm" "$DEBIAN/postrm"
chmod 0644 "$DEBIAN/control"

# ---------------------------------------------------------------- empacotar
OUT_DEB="$DIST_DIR/$DEB_NAME"
log "Empacotando $DEB_NAME (Installed-Size: ${INSTALLED_SIZE} KB) ..."
dpkg-deb --root-owner-group -Zxz --build "$ROOT" "$OUT_DEB" >/dev/null

# ---------------------------------------------------------------- assinatura
if [ "$SIGN" -eq 1 ]; then
    log "Assinando com a chave GPG $KEY ..."
    python3 "$SCRIPT_DIR/debsigs_embed.py" sign "$OUT_DEB" --key "$KEY"
    gpg --batch --yes --armor --detach-sign --default-key "$KEY" \
        -o "$OUT_DEB.asc" "$OUT_DEB"
    (
        cd "$DIST_DIR"
        sha256sum "$DEB_NAME" "$DEB_NAME.asc" > SHA256SUMS
    )
    gpg --batch --yes --armor --detach-sign --default-key "$KEY" \
        -o "$DIST_DIR/SHA256SUMS.asc" "$DIST_DIR/SHA256SUMS"
    gpg --batch --yes --armor --export "$KEY" \
        > "$DIST_DIR/printcore-thermic-signing-key.asc"
    log "Assinaturas geradas: .deb (embutida), .deb.asc, SHA256SUMS.asc e chave pública."
else
    warn "Pacote gerado SEM assinatura (--no-sign)."
fi

log "Concluído: $OUT_DEB"
ls -lh "$OUT_DEB"
[ "$SIGN" -eq 1 ] && ls -lh "$OUT_DEB.asc" "$DIST_DIR/SHA256SUMS" "$DIST_DIR/SHA256SUMS.asc" \
    "$DIST_DIR/printcore-thermic-signing-key.asc"
exit 0
