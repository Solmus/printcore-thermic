#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Printcore Thermic - wrapper nativolegado (GTK 3 + WebKitGTK 4.0 / 4.1).

Usado em distribuicoes cujo GTK4 e mais antigo que 4.10 (ex.: Linux Mint 21,
Ubuntu 22.04, Debian 12) e que, por isso, nao oferecem GtkFileDialog.
Implementa a mesma ponte `window.webkit.messageHandlers.native` do binario
GTK4, de modo que o index.html funciona sem alteracoes.

Requisitos: python3-gi, python3-gi-cairo (python-cairo), gir1.2-webkit2-4.0
(ou 4.1), GTK 3.
"""

import base64
import json
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
try:
    gi.require_version("WebKit2", "4.1")
    WEBKIT_VER = "4.1"
except ValueError:
    gi.require_version("WebKit2", "4.0")
    WEBKIT_VER = "4.0"

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, WebKit2  # noqa: E402
import cairo  # noqa: E402  (pycairo, usado pelo GtkPrintOperation)

APP_ID = "com.printcore.Thermic"
DATA_DIR = os.environ.get("PRINTCORE_DATA_DIR", "/usr/share/printcore-thermic")
INDEX_FILE = os.path.join(DATA_DIR, "index.html")
CONFIG_FILE = os.path.join(GLib.get_user_config_dir(), "printcore-thermic", "downloaddir")

app = None
window = None
view = None


# ---------------------------------------------------------------- utilitarios
def js_string(value):
    """String Python -> literal de string JavaScript seguro."""
    return json.dumps(value or "", ensure_ascii=False)


def eval_js(script):
    try:
        view.evaluate_javascript(script, -1, None)
    except (AttributeError, TypeError):
        try:
            view.run_javascript(script, None, None, None)
        except TypeError:
            view.run_javascript(script)


def msg_to_string(value):
    """4.1 entrega JSCValue; 4.0 entrega JavascriptResult."""
    try:
        return value.to_string()
    except (AttributeError, TypeError):
        result = value.get_js_value()
        return result.to_string()


def notify_dir(status, path=""):
    eval_js(
        'window.__zplDirDone && window.__zplDirDone(%s, %s);'
        % (js_string(status), js_string(path))
    )


def notify_save(status, message=""):
    eval_js(
        'window.__zplSaveDone && window.__zplSaveDone(%s, %s);'
        % (js_string(status), js_string(message))
    )


def page_setup(width_in, height_in):
    """Pagina customizada, margens zero (evita a 2a folha do bug WebKit)."""
    setup = Gtk.PageSetup.new()
    paper = Gtk.PaperSize.new_custom(
        "zpl-label",
        "Etiqueta ZPL",
        float(width_in) * 25.4,
        float(height_in) * 25.4,
        Gtk.Unit.MM,
    )
    setup.set_paper_size(paper)
    setup.set_orientation(Gtk.PageOrientation.PORTRAIT)
    for setter in (
        setup.set_top_margin,
        setup.set_bottom_margin,
        setup.set_left_margin,
        setup.set_right_margin,
    ):
        try:
            setter(0.0, Gtk.Unit.MM)
        except TypeError:
            pass
    return setup


def print_pixbuf(pixbuf, width_in, height_in):
    """Imprime o PNG direto via Cairo, centralizado em uma unica folha."""
    operation = Gtk.PrintOperation.new()
    operation.set_default_page_setup(page_setup(width_in, height_in))
    operation.set_use_full_page(True)
    try:
        operation.set_embed_page_setup(True)
    except (AttributeError, TypeError):
        pass
    operation.set_n_pages(1)

    def draw_page(op, context, page_nr, data):
        cr = context.get_cairo_context()
        pw, ph = data.get_width(), data.get_height()
        if pw <= 0 or ph <= 0:
            return
        cw, ch = context.get_width(), context.get_height()
        scale = min(cw / pw, ch / ph)
        cr.translate((cw - pw * scale) / 2.0, (ch - ph * scale) / 2.0)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, data, 0, 0)
        cr.paint()

    operation.connect("draw-page", draw_page, pixbuf)
    try:
        operation.run(Gtk.PrintOperationAction.PRINT_DIALOG, window)
    except Exception as exc:  # impressora indisponivel, etc.
        print("printcore-thermic: falha na impressao: %s" % exc, file=sys.stderr)


def webkit_print(width_in, height_in):
    """Fallback: reproduz a janela de impressao do WebKit para layouts multi."""
    try:
        operation = WebKit2.PrintOperation.new(view)
        operation.set_page_setup(page_setup(width_in, height_in))
        operation.run_dialog(window)
    except Exception as exc:
        print("printcore-thermic: falha na impressao WebKit: %s" % exc, file=sys.stderr)
        eval_js("window.print();")


# ------------------------------------------------------------------ dialogs
def choose_folder():
    dialog = Gtk.FileChooserDialog(
        title="Pasta de download padrao",
        parent=window,
        action=Gtk.FileChooserAction.SELECT_FOLDER,
        buttons=(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OK,
            Gtk.ResponseType.OK,
        ),
    )
    dialog.set_modal(True)
    current = read_config()
    if current:
        dialog.set_current_folder(current)
    response = dialog.run()
    path = dialog.get_filename() if response == Gtk.ResponseType.OK else None
    dialog.destroy()

    if not path:
        notify_dir("cancelled")
        return
    write_config(path)
    notify_dir("ok", path)


def save_file(filename, payload):
    dialog = Gtk.FileChooserDialog(
        title="Salvar arquivo",
        parent=window,
        action=Gtk.FileChooserAction.SAVE,
        buttons=(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE,
            Gtk.ResponseType.OK,
        ),
    )
    dialog.set_modal(True)
    dialog.set_current_name(filename or "label.bin")
    try:
        initial = read_config()
        if initial:
            dialog.set_current_folder(initial)
    except Exception:
        pass
    response = dialog.run()
    path = dialog.get_filename() if response == Gtk.ResponseType.OK else None
    dialog.destroy()

    if not path:
        notify_save("cancelled", "Salvamento cancelado.")
        return
    try:
        with open(path, "wb") as handle:
            handle.write(payload)
        notify_save("saved", "Arquivo salvo: %s" % path)
    except OSError as exc:
        notify_save("error", "Falha ao salvar: %s" % exc)


def read_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def write_config(path):
    directory = os.path.dirname(CONFIG_FILE)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as handle:
        handle.write(path)


# ------------------------------------------------------------ ponte nativa
def handle_native(manager, value):
    try:
        command = msg_to_string(value)
    except Exception:
        return

    if command == "close":
        app.quit()
    elif command.startswith("open:"):
        url = command[5:]
        try:
            Gtk.show_uri(window, url, Gdk.CURRENT_TIME)
        except Exception:
            try:
                Gtk.show_uri_on_window(window, url, Gdk.CURRENT_TIME)
            except Exception:
                pass
    elif command == "savedir:get":
        notify_dir("ok", read_config())
    elif command == "savedir:clear":
        try:
            os.unlink(CONFIG_FILE)
        except OSError:
            pass
        notify_dir("ok", "")
    elif command == "savedir:":
        choose_folder()
    elif command.startswith("save:"):
        parts = command.split(":", 3)
        if len(parts) == 4:
            try:
                save_file(parts[2], base64.b64decode(parts[3]))
            except Exception as exc:
                notify_save("error", "Falha ao salvar: %s" % exc)
    elif command.startswith("btdirect:"):
        def avisar(ok, texto):
            eval_js("window.__btDone(%s, %s)" % ("true" if ok else "false", json.dumps(texto)))
        try:
            import zplbt
            zplbt.imprimir_direto(window, command[9:], avisar)
        except Exception as exc:
            avisar(False, "Bluetooth indisponível: %s" % exc)
    elif command.startswith("btprint:"):
        try:
            import zplbt  # carregado só quando usado
            zplbt.abrir_dialogo(window, command[8:])
        except Exception as exc:
            aviso = Gtk.MessageDialog(transient_for=window, modal=True,
                                      message_type=Gtk.MessageType.ERROR,
                                      buttons=Gtk.ButtonsType.CLOSE,
                                      text="Bluetooth indisponível: %s" % exc)
            aviso.run()
            aviso.destroy()
    elif command.startswith("printpng:"):
        parts = command.split(":", 3)
        if len(parts) != 4:
            return
        try:
            width, height = float(parts[1]), float(parts[2])
            data_url = parts[3]
            raw = base64.b64decode(data_url.split(",", 1)[-1])
            loader = GdkPixbuf.PixbufLoader.new()
            loader.write(raw)
            loader.close()
            pixbuf = loader.get_pixbuf()
            if pixbuf:
                print_pixbuf(pixbuf, width, height)
        except Exception as exc:
            print("printcore-thermic: PNG invalido: %s" % exc, file=sys.stderr)
            webkit_print(float(parts[1] or 4), float(parts[2] or 6))
    elif command.startswith("print:"):
        parts = command.split(":", 2)
        try:
            webkit_print(
                float(parts[1]) if len(parts) > 1 and parts[1] else 4.0,
                float(parts[2]) if len(parts) > 2 and parts[2] else 6.0,
            )
        except (ValueError, TypeError):
            webkit_print(4.0, 6.0)


def load_initial_file():
    """Opcional: abre um .txt/.zpl passado na linha de comando."""
    for argument in sys.argv[1:]:
        if os.path.isfile(argument):
            try:
                with open(argument, "r", encoding="utf-8", errors="replace") as handle:
                    content = handle.read()
                eval_js(
                    "(function(){var t=document.getElementById('zpl');"
                    "if(t){t.value=%s;t.dispatchEvent(new Event('input'));}})();"
                    % js_string(content)
                )
            except OSError:
                pass
            break


def activate(application):
    global window, view

    window = Gtk.ApplicationWindow(application=application)
    window.set_title("Printcore Thermic")
    window.set_default_size(1180, 760)
    try:
        window.set_icon_name("printcore-thermic")
    except Exception:
        pass

    settings = WebKit2.Settings.new()
    settings.set_allow_file_access_from_file_urls(True)
    settings.set_allow_universal_access_from_file_urls(True)
    settings.set_enable_developer_extras(False)

    try:
        view = WebKit2.WebView.new_with_settings(settings)
    except (AttributeError, TypeError):
        view = WebKit2.WebView()
        view.set_settings(settings)

    manager = view.get_user_content_manager()
    manager.connect("script-message-received::native", handle_native)
    manager.register_script_message_handler("native")

    if hasattr(Gtk.ApplicationWindow, "set_child"):
        window.set_child(view)
    else:
        window.add(view)

    window.show_all()
    uri = GLib.filename_to_uri(os.path.abspath(INDEX_FILE), None)
    def on_load_changed(web_view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            load_initial_file()

    try:
        view.connect("load-changed", on_load_changed)
    except (TypeError, AttributeError):
        view.connect("load-finished", lambda *_: load_initial_file())
    view.load_uri(uri)


def main():
    global app
    app = Gtk.Application(application_id=APP_ID, flags=0)
    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
