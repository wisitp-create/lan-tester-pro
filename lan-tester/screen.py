import sys
import os
import gi

gi.require_version("Gtk", "3.0")

webkit_loaded = False

for ver in ["4.1", "4.0"]:
    try:
        gi.require_version("WebKit2", ver)
        webkit_loaded = True
        break
    except ValueError:
        continue

if not webkit_loaded:
    sys.exit(1)

from gi.repository import Gtk, Gdk, WebKit2, GLib

# ขนาดที่หน้าเว็บออกแบบไว้ (จอ KeDei 3.5")
BASE_W = 480
BASE_H = 320


class KioskWindow(Gtk.Window):

    def __init__(self):

        Gtk.Window.__init__(self)

        self.exiting = False

        # =====================================================
        # WINDOW
        # =====================================================

        self.set_decorated(False)
        self.fullscreen()
        self.set_keep_above(True)

        # =====================================================
        # WEBVIEW
        # =====================================================

        self.webview = WebKit2.WebView()

        self.webview.set_can_focus(True)
        self.webview.set_hexpand(True)
        self.webview.set_vexpand(True)

        # =====================================================
        # AUTO SCALE (HDMI / จอใหญ่กว่า 480x320)
        # =====================================================

        screen = Gdk.Screen.get_default()
        mon = screen.get_monitor_geometry(screen.get_primary_monitor())

        zoom = min(mon.width / float(BASE_W), mon.height / float(BASE_H))

        if zoom > 1.05:
            self.webview.set_zoom_level(zoom)
            self.webview.set_size_request(int(BASE_W * zoom), int(BASE_H * zoom))
            self.webview.set_hexpand(False)
            self.webview.set_vexpand(False)
            self.webview.set_halign(Gtk.Align.CENTER)
            self.webview.set_valign(Gtk.Align.CENTER)
            self.override_background_color(
                Gtk.StateFlags.NORMAL, Gdk.RGBA(0.008, 0.035, 0.075, 1)
            )

        settings = self.webview.get_settings()

        settings.set_enable_javascript(True)

        try:
            settings.set_enable_developer_extras(False)
        except:
            pass

        # =====================================================
        # LOAD EVENT
        # =====================================================

        self.webview.connect(
            "load-changed",
            self.on_load_changed
        )

        # =====================================================
        # WINDOW DESTROY
        # =====================================================

        self.connect(
            "destroy",
            Gtk.main_quit
        )

        # =====================================================
        # ADD WEBVIEW
        # =====================================================

        self.add(self.webview)

        # =====================================================
        # SHOW
        # =====================================================

        self.show_all()

        self.webview.grab_focus()

        # =====================================================
        # LOAD DASHBOARD
        # =====================================================

        self.webview.load_uri(
            "http://127.0.0.1:5000/?v=9000"
        )

    # =========================================================
    # WEBKIT LOAD EVENT
    # =========================================================

    def on_load_changed(self, webview, event):

        try:
            uri = webview.get_uri()
        except:
            uri = None

        if not uri:
            return

        # -----------------------------------------------------
        # EXIT DETECTION
        # -----------------------------------------------------

        if "/app-exit" in uri:

            if not self.exiting:

                self.exiting = True

                # ไม่รอให้หน้า Exiting ค้าง
                GLib.idle_add(self.do_exit)

    # =========================================================
    # EXIT
    # =========================================================

    def do_exit(self):

        try:
            # ปิด Flask
            os.system(
                "pkill -9 -f '/home/pi/lan-tester/app.py' "
                ">/dev/null 2>&1"
            )
        except:
            pass

        try:
            self.destroy()
        except:
            pass

        # ปิด screen.py ทันที
        os._exit(0)

        return False


# =============================================================
# MAIN
# =============================================================

if __name__ == "__main__":

    win = KioskWindow()

    Gtk.main()
