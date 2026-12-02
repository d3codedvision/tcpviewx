#!/usr/bin/python3
"""tcpviewx: GTK window listing TCP/UDP endpoints."""
import csv
import json
import os
import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, GObject, Gtk

import core

HELPER = os.path.join(os.path.dirname(os.path.realpath(__file__)), "helper.py")
# pale backgrounds with black text; the "Change" column says the same in words
COLORS = {"new": "#c8f7c5", "changed": "#fff3a3", "closed": "#ffc4c4"}
TITLES = core.HEADERS[:4] + ["Change"] + core.HEADERS[4:]
CHANGE, BG, FG, PID_N, LPORT_N, RPORT_N, KEY = 4, 9, 10, 11, 12, 13, 14
SORT_BY = {1: PID_N, 6: LPORT_N, 8: RPORT_N}  # sort these as numbers
INTERVALS = [("1 second", 1), ("2 seconds", 2), ("5 seconds", 5), ("Paused", None)]


class Helper:
    """Pipe to the root helper. Calls block (password prompt): use off the GUI thread."""

    def __init__(self):
        self.lock, self.proc = threading.Lock(), None

    def request(self, **msg):
        with self.lock:
            try:
                if self.proc is None or self.proc.poll() is not None:
                    self.proc = subprocess.Popen(
                        ["pkexec", HELPER], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, text=True)
                self.proc.stdin.write(json.dumps(msg) + "\n")
                self.proc.stdin.flush()
                line = self.proc.stdout.readline()
            except BrokenPipeError:
                line = ""
            if not line:
                self.proc = None
                raise OSError("no admin rights (password prompt cancelled?)")
        reply = json.loads(line)
        if "error" in reply:
            raise OSError(reply["error"])
        return reply


class Window(Gtk.Window):
    def __init__(self):
        super().__init__(title="tcpviewx")
        self.set_default_size(1100, 600)
        self.set_icon_name("tcpviewx")
        self.helper, self.resolver = Helper(), core.Resolver()
        self.wake = threading.Event()
        self.admin, self.resolve, self.interval = False, True, 1
        self.state, self.state_admin = None, False
        self.shown, self.rows = {}, {}  # key -> (iter, values), key -> Row

        bar = Gtk.Box(spacing=8, margin=6)
        resolve = Gtk.CheckButton.new_with_mnemonic("_Resolve names")
        resolve.set_active(True)
        resolve.connect("toggled", self.on_resolve)
        self.admin_box = Gtk.CheckButton.new_with_mnemonic("All _processes (admin)")
        self.admin_box.connect("toggled", self.on_admin)
        every = Gtk.ComboBoxText()
        for label, _ in INTERVALS:
            every.append_text(label)
        every.set_active(0)
        every.connect("changed", self.on_interval)
        every_label = Gtk.Label.new_with_mnemonic("Re_fresh:")
        every_label.set_mnemonic_widget(every)
        close = Gtk.Button.new_with_mnemonic("_Close connection")
        close.connect("clicked", self.on_close)
        save = Gtk.Button.new_with_mnemonic("_Save CSV…")
        save.connect("clicked", self.on_save)
        for w in (resolve, self.admin_box, every_label, every):
            bar.pack_start(w, False, False, 0)
        for w in (save, close):
            bar.pack_end(w, False, False, 0)

        self.store = Gtk.ListStore(*[str] * 11, int, int, int, GObject.TYPE_PYOBJECT)
        self.view = Gtk.TreeView(model=self.store)
        self.view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        for i, title in enumerate(TITLES):
            col = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=i,
                                     cell_background=BG, foreground=FG)
            col.set_sort_column_id(SORT_BY.get(i, i))
            col.set_resizable(True)
            self.view.append_column(col)
        self.view.connect("button-press-event", self.on_button)
        self.view.connect("popup-menu", lambda *_: self.popup(None) or True)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.add(self.view)

        self.counts = Gtk.Label(xalign=0, margin=4)
        self.message = Gtk.Label(xalign=1, margin=4, selectable=True, wrap=True)
        status = Gtk.Box(spacing=8)
        status.pack_start(self.counts, False, False, 0)
        status.pack_end(self.message, True, True, 0)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(bar, False, False, 0)
        box.pack_start(self.scroll, True, True, 0)
        box.pack_start(status, False, False, 0)
        self.add(box)
        self.connect("destroy", Gtk.main_quit)
        threading.Thread(target=self.collect, daemon=True).start()

    # worker thread: only gathers data, widgets are touched in update()
    def collect(self):
        while True:
            self.wake.clear()
            admin = self.admin
            try:
                if admin:
                    rows = [core.Row(*r) for r in self.helper.request(cmd="list")["rows"]]
                else:
                    rows = core.snapshot()
                GLib.idle_add(self.update, rows, admin)
            except Exception as e:  # never let the refresh thread die
                GLib.idle_add(self.fail, str(e), admin)
                if admin:
                    self.admin = False
                    continue
            self.wake.wait(self.interval)

    def fail(self, text, admin):
        self.message.set_text(text)
        if admin:
            self.admin_box.set_active(False)

    def update(self, rows, admin):
        if admin != self.state_admin:  # PIDs appear/vanish: don't flash every row
            self.state, self.state_admin = None, admin
        self.state, out = core.diff(self.state, rows)
        name = self.resolver.name if self.resolve else None
        self.rows = {key: row for key, row, _ in out}
        at_top = self.scroll.get_vadjustment().get_value() == 0
        for key in [k for k in self.shown if k not in self.rows]:
            self.store.remove(self.shown.pop(key)[0])
        for key, row, tag in out:
            text = core.cells(row, name)
            text.insert(CHANGE, tag.capitalize())
            values = [*text, COLORS.get(tag), "#000000" if tag else None,
                      row.pid, row.lport, row.rport, key]
            if key not in self.shown:
                # new rows go on top, where they are seen (until a column is sorted)
                add = self.store.prepend if tag == "new" else self.store.append
                self.shown[key] = (add(values), values)
            elif self.shown[key][1] != values:
                it = self.shown[key][0]
                self.store.set(it, list(range(len(values))), values)
                self.shown[key] = (it, values)
        if at_top:  # GTK anchors the old first row, hiding rows added above it
            if len(self.store):
                self.view.scroll_to_cell(Gtk.TreePath.new_first(), None, False, 0, 0)
        live = [r for _, r, tag in out if tag != "closed"]
        est = sum(r.state == "ESTABLISHED" for r in live)
        listen = sum(r.state == "LISTEN" for r in live)
        unknown = sum(not r.pid for r in live)
        self.counts.set_text(f"Endpoints: {len(live)}   Established: {est}   "
                             f"Listening: {listen}   Unknown process: {unknown}")

    def on_resolve(self, box):
        self.resolve = box.get_active()
        self.wake.set()

    def on_admin(self, box):
        self.admin = box.get_active()
        if self.admin:
            self.message.set_text("")
        self.wake.set()

    def on_interval(self, combo):
        self.interval = INTERVALS[combo.get_active()][1]
        self.wake.set()

    def selected(self):
        model, paths = self.view.get_selection().get_selected_rows()
        return [self.rows[model[p][KEY]] for p in paths if model[p][CHANGE] != "Closed"]

    def on_button(self, view, event):
        if event.button != 3:
            return False
        hit = view.get_path_at_pos(int(event.x), int(event.y))
        if hit and not view.get_selection().path_is_selected(hit[0]):
            view.get_selection().unselect_all()
            view.get_selection().select_path(hit[0])
        self.popup(event)
        return True

    def popup(self, event):
        self.menu = Gtk.Menu()
        item = Gtk.MenuItem.new_with_mnemonic("_Close connection")
        item.connect("activate", self.on_close)
        self.menu.append(item)
        self.menu.show_all()
        if event:
            self.menu.popup_at_pointer(event)
        else:  # keyboard (Shift+F10, Menu key): no pointer to anchor to
            self.menu.popup_at_widget(
                self.view, Gdk.Gravity.CENTER, Gdk.Gravity.CENTER, None)

    def on_close(self, _widget):
        rows = [r for r in self.selected()
                if r.proto.startswith("TCP") and r.state == "ESTABLISHED"]
        if not rows:
            self.message.set_text("Select an ESTABLISHED TCP connection first.")
            return
        ask = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text=f"Close {len(rows)} connection(s)?")
        ask.format_secondary_text("\n".join(
            f"{r.process or '-'}: {r.laddr}:{r.lport} → {r.raddr}:{r.rport}"
            for r in rows[:10]))
        ask.set_default_response(Gtk.ResponseType.CANCEL)
        answer = ask.run()
        ask.destroy()
        if answer == Gtk.ResponseType.OK:
            threading.Thread(target=self.close_rows, args=(rows,), daemon=True).start()

    def close_rows(self, rows):
        done, error = 0, ""
        for r in rows:
            try:
                self.helper.request(cmd="close", conn=[r.laddr, r.lport, r.raddr, r.rport])
                done += 1
            except OSError as e:
                error = f"  Error: {e}"
                if self.helper.proc is None:  # cancelled: don't prompt again
                    break
        GLib.idle_add(self.message.set_text, f"Closed {done} of {len(rows)}.{error}")
        self.wake.set()

    def on_save(self, _widget):
        # snapshot before the dialog: the table keeps refreshing behind it
        table = [TITLES] + [list(row)[:len(TITLES)] for row in self.store]
        dialog = Gtk.FileChooserNative.new(
            "Save CSV", self, Gtk.FileChooserAction.SAVE, "_Save", "_Cancel")
        dialog.set_current_name("tcpviewx.csv")
        dialog.set_do_overwrite_confirmation(True)
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            try:
                with open(dialog.get_filename(), "w", newline="") as f:
                    csv.writer(f).writerows(map(core.csv_safe, table))
                self.message.set_text(f"Saved {dialog.get_filename()}")
            except OSError as e:
                self.message.set_text(str(e))
        dialog.destroy()


def main():
    GLib.set_prgname("tcpviewx")  # matches the .desktop file on Wayland
    Window().show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
