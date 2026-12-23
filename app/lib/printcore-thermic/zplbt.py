# -*- coding: utf-8 -*-
"""Bluetooth (SPP/RFCOMM) + TSPL para o Printcore Thermic."""
import base64, io, json, os, re, socket, subprocess, threading, time, zlib

from gi.repository import Gdk, GLib, Gtk
from PIL import Image

CONFIG = os.path.join(GLib.get_user_config_dir(), "printcore-thermic", "bluetooth.json")


def montar_tspl(png, larg_mm, alt_mm, dpmm, gap, densidade, copias, comprimir):
    img = Image.open(io.BytesIO(png)).convert("RGBA")
    img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img).convert("L")
    # bobina de 100 mm: etiqueta deitada (ex.: 150x100) sai girada
    if larg_mm > alt_mm and larg_mm > 108:
        larg_mm, alt_mm = alt_mm, larg_mm
        if img.width > img.height:
            img = img.rotate(90, expand=True)
    larg = (round(larg_mm * dpmm) + 7) // 8 * 8  # múltiplo de 8
    alt = round(alt_mm * dpmm)
    escala = min(larg / img.width, alt / img.height)
    img = img.resize((max(1, int(img.width * escala)), max(1, int(img.height * escala))), Image.LANCZOS)
    fundo = Image.new("L", (larg, alt), 255)
    fundo.paste(img, ((larg - img.width) // 2, (alt - img.height) // 2))
    preto_branco = fundo.point(lambda p: 255 if p > 160 else 0).convert("1", dither=Image.Dither.NONE if hasattr(Image, "Dither") else 0)
    dados = preto_branco.tobytes()  # no TSPL, bit 0 = preto

    cab = ("SIZE %.1f mm,%.1f mm\r\nGAP %d mm,0 mm\r\nDENSITY %d\r\nSPEED 4\r\nCLS\r\n"
           % (larg_mm, alt_mm, gap, densidade)).encode()
    if comprimir:
        comp = zlib.compress(dados)
        corpo = ("ZBITMAP 0,0,%d,%d,0,%d," % (larg // 8, alt, len(comp))).encode() + comp
    else:
        corpo = ("BITMAP 0,0,%d,%d,0," % (larg // 8, alt)).encode() + dados
    return cab + corpo + ("\r\nPRINT 1,%d\r\n" % copias).encode()


def btctl(*args, timeout=40):
    r = subprocess.run(["bluetoothctl"] + list(args), capture_output=True, text=True, timeout=timeout)
    return r.stdout + r.stderr


def dispositivos():
    return re.findall(r"^Device ([0-9A-F:]{17}) (.+)$", btctl("devices"), re.M)


def procurar():
    btctl("power", "on")
    btctl("--timeout", "10", "scan", "on")


def parear(mac):
    if "Paired: yes" not in btctl("info", mac):
        btctl("--agent", "NoInputNoOutput", "pair", mac)
        if "Paired: yes" not in btctl("info", mac):
            raise RuntimeError("Não pareou. Pareie pelas configurações de Bluetooth do sistema.")
    btctl("trust", mac)


_trava = threading.Lock()
_conexao = None  # (mac, canal, socket)
_uso = 0


def _fechar():
    global _conexao
    if _conexao:
        _conexao[2].close()
        _conexao = None


def _conectar(mac, canal):
    global _conexao
    s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
    try:
        s.settimeout(30)
        s.connect((mac, canal))
    except OSError:
        s.close()
        raise
    _conexao = (mac, canal, s)


def _fechar_se_parado(uso):
    with _trava:
        if uso == _uso:
            _fechar()


def enviar(mac, canal, trabalhos):
    """Mantém a conexão aberta por 60 s para não reconectar a cada impressão."""
    global _uso
    with _trava:
        _uso += 1
        reutilizada = bool(_conexao) and _conexao[:2] == (mac, canal)
        if not reutilizada:
            _fechar()
            _conectar(mac, canal)
        try:
            for n, t in enumerate(trabalhos):
                try:
                    _conexao[2].sendall(t)
                except OSError:
                    if not (reutilizada and n == 0):
                        raise
                    # a conexão antiga caiu (impressora desligada, etc.)
                    _fechar()
                    _conectar(mac, canal)
                    _conexao[2].sendall(t)
        except OSError:
            _fechar()
            raise
        timer = threading.Timer(60, _fechar_se_parado, (_uso,))
        timer.daemon = True
        timer.start()


def aplicar_tema(dlg, cores):
    c = {k: v for k, v in cores.items() if re.fullmatch(r"#[0-9a-fA-F]{3,6}", v)}
    if len(c) < 9:
        return
    css = """
    #btdlg, #btdlg box, #btdlg grid { background-color: %(bg)s; color: %(text)s; }
    #btdlg label { color: %(text)s; }
    #btdlg headerbar { background: %(panel)s; border-color: %(border)s; box-shadow: none; }
    #btdlg button, #btdlg entry, #btdlg spinbutton, #btdlg check {
        background-image: none; background-color: %(field-bg)s; color: %(text)s;
        border-color: %(border)s; text-shadow: none; box-shadow: none; }
    #btdlg button:hover { background-color: %(hover)s; }
    #btdlg button.principal { background-color: %(accent)s; border-color: %(accent)s; }
    #btdlg button.principal label { color: #ffffff; }
    #btdlg button.principal:hover { background-color: %(accent2)s; }
    #btdlg check:checked { background-color: %(accent)s; color: #ffffff; }
    """ % c
    provedor = Gtk.CssProvider()
    provedor.load_from_data(css.encode())
    tela = Gdk.Screen.get_default()
    Gtk.StyleContext.add_provider_for_screen(tela, provedor, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    dlg.connect("destroy", lambda *_: Gtk.StyleContext.remove_provider_for_screen(tela, provedor))


def ler_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def salvar_config(dados):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(dados, f)


def montar_trabalhos(job, cfg, copias):
    return [montar_tspl(base64.b64decode(u.split(",", 1)[1]), job["w"] * 25.4, job["h"] * 25.4,
                        job["dpmm"], cfg.get("gap", 2), cfg.get("densidade", 8), copias,
                        cfg.get("zbitmap", True))
            for u in job["images"]]


def imprimir_direto(parent, pedido, avisar):
    """Imprime na última impressora usada; sem ela, abre a configuração."""
    cfg = ler_config()
    mac = cfg.get("mac")
    if not mac:
        avisar(False, "Nenhuma impressora configurada. Escolha uma na janela.")
        abrir_dialogo(parent, pedido)
        return

    def rodar():
        try:
            enviar(mac, cfg.get("canal", 1), montar_trabalhos(json.loads(pedido), cfg, 1))
            GLib.idle_add(avisar, True, "Enviado para a impressora por Bluetooth.")
        except Exception as exc:
            GLib.idle_add(avisar, False,
                          "Falha no Bluetooth: %s. Ligue a impressora ou use Configurar BT." % exc)

    threading.Thread(target=rodar, daemon=True).start()


def abrir_dialogo(parent, pedido):
    """pedido: JSON {w, h (polegadas), dpmm, images: [dataURL]}"""
    job = json.loads(pedido)
    cfg = ler_config()

    dlg = Gtk.Dialog(title="Imprimir via Bluetooth", transient_for=parent, modal=True)
    dlg.set_default_size(440, -1)
    dlg.set_name("btdlg")
    barra = Gtk.HeaderBar(title="Imprimir via Bluetooth", show_close_button=True)
    dlg.set_titlebar(barra)
    aplicar_tema(dlg, job.get("cores", {}))
    grade = Gtk.Grid(row_spacing=8, column_spacing=8, margin=14)
    dlg.get_content_area().add(grade)

    lista = Gtk.ComboBoxText(hexpand=True)
    grade.attach(Gtk.Label(label="Impressora", xalign=0), 0, 0, 1, 1)
    grade.attach(lista, 1, 0, 1, 1)

    def numero(linha, texto, valor, minimo, maximo):
        grade.attach(Gtk.Label(label=texto, xalign=0), 0, linha, 1, 1)
        campo = Gtk.SpinButton.new_with_range(minimo, maximo, 1)
        campo.set_value(valor)
        grade.attach(campo, 1, linha, 1, 1)
        return campo

    copias = numero(1, "Cópias", 1, 1, 999)
    gap = numero(2, "Gap (mm)", cfg.get("gap", 2), 0, 20)
    densidade = numero(3, "Densidade", cfg.get("densidade", 8), 0, 15)
    canal = numero(4, "Canal RFCOMM", cfg.get("canal", 1), 1, 30)
    comprimir = Gtk.CheckButton(label="Imagem comprimida (ZBITMAP)")
    comprimir.set_active(cfg.get("zbitmap", True))
    grade.attach(comprimir, 1, 5, 1, 1)
    status = Gtk.Label(label="%d etiqueta(s)" % len(job["images"]), xalign=0, wrap=True)
    grade.attach(status, 0, 6, 2, 1)

    caixa = Gtk.Box(spacing=8)
    botoes = [Gtk.Button(label=t) for t in ("Procurar", "Parear", "Imprimir")]
    for b in botoes:
        caixa.pack_start(b, True, True, 0)
    grade.attach(caixa, 0, 7, 2, 1)

    fechado = []
    dlg.connect("destroy", lambda *_: fechado.append(True))

    def preencher(itens):
        lista.remove_all()
        for mac, nome in itens:
            lista.append(mac, "%s  (%s)" % (nome, mac))
        if not (cfg.get("mac") and lista.set_active_id(cfg["mac"])) and itens:
            lista.set_active(0)

    def em_segundo_plano(mensagem, tarefa, depois):
        status.set_text(mensagem)
        for b in botoes:
            b.set_sensitive(False)

        def fim(resultado, erro):
            if not fechado:
                for b in botoes:
                    b.set_sensitive(True)
                if erro:
                    status.set_text("Erro: %s" % erro)
                else:
                    depois(resultado)
            return False

        def rodar():
            try:
                GLib.idle_add(fim, tarefa(), None)
            except Exception as exc:
                GLib.idle_add(fim, None, str(exc))

        threading.Thread(target=rodar, daemon=True).start()

    def achar():
        procurar()
        return dispositivos()

    def ao_procurar(_):
        def pronto(itens):
            preencher(itens)
            status.set_text("%d dispositivo(s) encontrado(s)." % len(itens))
        em_segundo_plano("Procurando (10 s)…", achar, pronto)

    def ao_parear(_):
        mac = lista.get_active_id()
        if mac:
            em_segundo_plano("Pareando…", lambda: parear(mac), lambda _r: (salvar_config(dict(cfg, mac=mac)), status.set_text("Pareada.")))

    def ao_imprimir(_):
        mac = lista.get_active_id()
        if not mac:
            status.set_text("Escolha a impressora.")
            return
        o = dict(mac=mac, gap=gap.get_value_as_int(), densidade=densidade.get_value_as_int(),
                 canal=canal.get_value_as_int(), zbitmap=comprimir.get_active())
        n = copias.get_value_as_int()

        def tarefa():
            inicio = time.monotonic()
            trabalhos = montar_trabalhos(job, o, n)
            enviar(mac, o["canal"], trabalhos)
            salvar_config(o)
            return time.monotonic() - inicio

        em_segundo_plano("Enviando…", tarefa,
                         lambda seg: status.set_text("Enviado para a impressora em %.1f s." % seg))

    botoes[2].get_style_context().add_class("principal")
    for b, acao in zip(botoes, (ao_procurar, ao_parear, ao_imprimir)):
        b.connect("clicked", acao)

    dlg.show_all()
    em_segundo_plano("Carregando dispositivos…", dispositivos,
                     lambda itens: (preencher(itens), status.set_text("%d etiqueta(s)" % len(job["images"]))))
