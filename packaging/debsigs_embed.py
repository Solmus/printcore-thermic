#!/usr/bin/env python3
"""Assinatura embutida em .deb compatível com debsigs (_gpgorigin).

Uso:
    debsigs_embed.py sign ARQUIVO.deb --key KEYID
    debsigs_embed.py verify ARQUIVO.deb

O formato é o mesmo do debsigs: assinatura OpenPGP destacada (binária) sobre a
concatenação dos membros debian-binary, control.tar.* e data.tar.*, guardada no
membro ar `_gpgorigin`.
"""

import argparse
import os
import subprocess
import sys
import tempfile
import time

AR_MAGIC = b"!<arch>\n"
SIG_NAME = "_gpgorigin"


def read_ar(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if not data.startswith(AR_MAGIC):
        raise SystemExit("Arquivo não é um .deb/ar válido: %s" % path)
    pos = len(AR_MAGIC)
    members = []
    while pos + 60 <= len(data):
        header = data[pos:pos + 60]
        if header[58:60] != b"`\n":
            raise SystemExit("Cabeçalho ar inválido em %s" % path)
        raw_name = header[:16].decode("ascii").rstrip()
        name = raw_name[:-1] if raw_name.endswith("/") else raw_name
        size = int(header[48:58].decode("ascii").strip())
        body = data[pos + 60:pos + 60 + size]
        if len(body) != size:
            raise SystemExit("Arquivo truncado: %s" % path)
        members.append((name, header, body))
        pos += 60 + size + (size % 2)
    return members


def ar_header(name, size, mode="100644", mtime=None):
    if len(name) > 16:
        raise SystemExit("Nome de membro ar longo demais: %s" % name)
    mtime = int(time.time()) if mtime is None else int(mtime)
    return (
        "%-16s%-12d%-6d%-6d%-8s%-10d`\n"
        % (name, mtime, 0, 0, mode, size)
    ).encode("ascii")


def write_ar(path, members):
    with open(path, "wb") as fh:
        fh.write(AR_MAGIC)
        for name, header, body in members:
            fh.write(header)
            fh.write(body)
            if len(body) % 2:
                fh.write(b"\n")


def signed_stream(members):
    by_name = {name: body for name, _h, body in members}
    data_name = next((n for n in by_name if n.startswith("data.tar")), None)
    ctrl_name = next((n for n in by_name if n.startswith("control.tar")), None)
    if "debian-binary" not in by_name or not ctrl_name or not data_name:
        raise SystemExit("Membros debian-binary/control/data ausentes no .deb")
    return by_name["debian-binary"] + by_name[ctrl_name] + by_name[data_name]


def make_signature(stream, key):
    with tempfile.TemporaryDirectory(prefix="debsig-") as tmp:
        data_path = os.path.join(tmp, "data")
        sig_path = os.path.join(tmp, "sig")
        with open(data_path, "wb") as fh:
            fh.write(stream)
        cmd = [
            "gpg", "--batch", "--yes", "--detach-sign",
            "--default-key", key, "--output", sig_path, data_path,
        ]
        result = subprocess.run(cmd)
        if result.returncode != 0:
            raise SystemExit("Falha ao assinar com gpg (chave %s)." % key)
        with open(sig_path, "rb") as fh:
            return fh.read()


def cmd_sign(path, key):
    members = read_ar(path)
    stream = signed_stream(members)
    signature = make_signature(stream, key)
    # Remove assinatura antiga, se houver.
    members = [m for m in members if m[0] != SIG_NAME]
    members.append((SIG_NAME, ar_header(SIG_NAME, len(signature)), signature))
    tmp_path = path + ".sig-tmp"
    write_ar(tmp_path, members)
    os.replace(tmp_path, path)
    cmd_verify(path, key=key)


def cmd_verify(path, key=None):
    members = read_ar(path)
    stream = signed_stream(members)
    sig = next((body for name, _h, body in members if name == SIG_NAME), None)
    if sig is None:
        raise SystemExit("O .deb não possui assinatura embutida (_gpgorigin).")
    with tempfile.TemporaryDirectory(prefix="debverify-") as tmp:
        data_path = os.path.join(tmp, "data")
        sig_path = os.path.join(tmp, "sig")
        with open(data_path, "wb") as fh:
            fh.write(stream)
        with open(sig_path, "wb") as fh:
            fh.write(sig)
        result = subprocess.run(["gpg", "--verify", sig_path, data_path])
        if result.returncode != 0:
            raise SystemExit("Assinatura embutida inválida em %s" % path)
    print("Assinatura embutida OK: %s" % path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_sign = sub.add_parser("sign")
    p_sign.add_argument("path")
    p_sign.add_argument("--key", required=True)
    p_verify = sub.add_parser("verify")
    p_verify.add_argument("path")
    args = parser.parse_args()
    if args.cmd == "sign":
        cmd_sign(args.path, args.key)
    else:
        cmd_verify(args.path)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
