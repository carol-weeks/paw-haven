# Stand-in for Linda's speak service (Linda: source/linuxPlatform/speakService.py).
# Same D-Bus names, paths, interfaces and answers; writes down what it is asked to say.
import sys
from gi.repository import Gio, GLib
LOG = open(sys.argv[1], "a", buffering=1)
X = """<node>
<interface name="org.gnome.Orca.Service">
 <method name="PresentMessage"><arg direction="in" type="s"/><arg direction="out" type="b"/></method>
 <method name="GetVersion"><arg direction="out" type="s"/></method>
 <method name="ListModules"><arg direction="out" type="as"/></method>
 <method name="ListCommands"><arg direction="out" type="a(ss)"/></method>
</interface>
<interface name="org.gnome.Orca1.Service">
 <method name="PresentMessage"><arg direction="in" type="s"/><arg direction="out" type="b"/></method>
 <method name="SpeakMessage"><arg direction="in" type="s"/><arg direction="out" type="b"/></method>
 <method name="GetVersion"><arg direction="out" type="s"/></method>
</interface>
<interface name="org.gnome.Orca1.SpeechManager">
 <method name="InterruptSpeech"><arg direction="in" type="b"/><arg direction="out" type="b"/></method>
</interface>
<interface name="org.gnome.Orca.Module">
 <method name="ListCommands"><arg direction="out" type="a(ss)"/></method>
 <method name="ListRuntimeGetters"><arg direction="out" type="a(ss)"/></method>
 <method name="ListRuntimeSetters"><arg direction="out" type="a(ss)"/></method>
 <method name="ExecuteCommand"><arg direction="in" type="s"/><arg direction="in" type="b"/><arg direction="out" type="b"/></method>
</interface></node>"""
node = Gio.DBusNodeInfo.new_for_xml(X)
def call(conn, sender, path, iface, method, params, inv):
    if iface == "org.gnome.Orca.Module":
        if method == "ListCommands": v = GLib.Variant("(a(ss))", ([("InterruptSpeech", "Interrupts speech.")],))
        elif method.startswith("ListRuntime"): v = GLib.Variant("(a(ss))", ([],))
        else:
            LOG.write(f"INTERRUPT\n"); v = GLib.Variant("(b)", (True,))
        return inv.return_value(v)
    if iface == "org.gnome.Orca1.SpeechManager":
        LOG.write("INTERRUPT\n"); return inv.return_value(GLib.Variant("(b)", (True,)))
    if method in ("PresentMessage", "SpeakMessage"):
        LOG.write(f"SAY: {params.unpack()[0]}\n"); return inv.return_value(GLib.Variant("(b)", (True,)))
    if method == "GetVersion": return inv.return_value(GLib.Variant("(s)", ("2026.1",)))
    if method == "ListModules": return inv.return_value(GLib.Variant("(as)", (["SpeechAndVerbosityManager"],)))
    if method == "ListCommands": return inv.return_value(GLib.Variant("(a(ss))", ([("GetVersion","v"),("PresentMessage","p")],)))
    inv.return_dbus_error("org.freedesktop.DBus.Error.NotSupported", method)
def acquired(conn, name):
    pass
def bus(conn, name):
    for path, i in (("/org/gnome/Orca/Service", "org.gnome.Orca.Service"), ("/org/gnome/Orca1/Service", "org.gnome.Orca1.Service"),
                    ("/org/gnome/Orca1/Service/SpeechManager", "org.gnome.Orca1.SpeechManager"),
                    ("/org/gnome/Orca/Service/SpeechAndVerbosityManager", "org.gnome.Orca.Module")):
        conn.register_object(path, node.lookup_interface(i), call, None, None)
Gio.bus_own_name(Gio.BusType.SESSION, "org.gnome.Orca.Service", 0, bus, acquired, None)
Gio.bus_own_name(Gio.BusType.SESSION, "org.gnome.Orca1.Service", 0, None, None, None)
GLib.MainLoop().run()
