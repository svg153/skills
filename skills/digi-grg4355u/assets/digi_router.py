"""Gestion del router Digi GRG-4355u por ubus. Un solo punto de entrada.

    python digi_router.py status              # estado actual y canales
    python digi_router.py snapshot            # guarda la config
    python digi_router.py apply               # plan de canales recomendado (no DFS)
    python digi_router.py revert              # vuelve a auto / valores de fábrica
    python digi_router.py restore [wireless]  # restaura del snapshot

Contrasena: variable ROUTER_PW, o Credential Manager (target "<ip-router>-digi").
Host/usuario: ROUTER_HOST / ROUTER_USER (defectos: gateway de fábrica del router).
"""
import importlib.util
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def _load_client():
    for cand in (HERE / "luci_client.py",
                 HERE.parents[1] / "openwrt-luci-router" / "assets" / "luci_client.py"):
        if cand.exists():
            spec = importlib.util.spec_from_file_location("luci_client", cand)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise SystemExit("No encuentro luci_client.py")


lc = _load_client()

HOST = os.environ.get("ROUTER_HOST", "https://192.168.1.1")
USER = os.environ.get("ROUTER_USER", "user")
# El snapshot lleva secretos en claro: NUNCA dentro del repo de skills.
SNAP_DIR = pathlib.Path(os.environ.get("DIGI_SNAPSHOT_DIR",
                                       pathlib.Path.home() / ".digi-router"))
SNAPSHOT = SNAP_DIR / "router-config-snapshot.json"
CONFIGS = ["network", "wireless", "dhcp", "firewall", "qos", "system", "upnpd",
           "ddns", "voip", "dropbear", "fstab", "rpcd", "luci", "minidlna",
           "samba", "snmpd", "usbshare", "network_monitor", "cxt_easymesh",
           "cxt_ss"]

# Plan recomendado por defecto (no DFS): ajusta canal/ancho a tu espectro local.
TARGET = {"2.4g": {"channel": "6", "htmode": "EHT20", "autoch": "0"},
          "5g": {"channel": "36", "htmode": "EHT80", "autoch": "0"}}
# Valores de fábrica del modelo (auto / EHT160 en 5 GHz).
ORIGINAL = {"2.4g": {"channel": "auto", "htmode": "EHT20", "autoch": "3"},
            "5g": {"channel": "auto", "htmode": "EHT160", "autoch": "3"}}


def _credman_read(target):
    """Lee una credencial generica de Windows Credential Manager (DPAPI)."""
    import ctypes
    from ctypes import wintypes

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [("Flags", wintypes.DWORD),
                    ("Type", wintypes.DWORD),
                    ("TargetName", wintypes.LPWSTR),
                    ("Comment", wintypes.LPWSTR),
                    ("LastWritten", wintypes.FILETIME),
                    ("CredentialBlobSize", wintypes.DWORD),
                    ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
                    ("Persist", wintypes.DWORD),
                    ("AttributeCount", wintypes.DWORD),
                    ("Attributes", ctypes.c_void_p),
                    ("TargetAlias", wintypes.LPWSTR),
                    ("UserName", wintypes.LPWSTR)]

    ptr = ctypes.POINTER(CREDENTIAL)()
    CRED_TYPE_GENERIC = 1
    drain = ctypes.windll.advapi32
    drain.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                ctypes.POINTER(ctypes.POINTER(CREDENTIAL))]
    drain.CredReadW.restype = wintypes.BOOL
    if not drain.CredReadW(target, CRED_TYPE_GENERIC, 0, ctypes.byref(ptr)):
        return None
    try:
        cred = ptr.contents
        raw = ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
        return raw.decode("utf-16-le", "ignore")
    finally:
        drain.CredFree(ptr)


def password():
    if os.environ.get("ROUTER_PW"):
        return os.environ["ROUTER_PW"]
    # Target derivado del host configurado, no hardcodeado: "<ip>-digi" o la propia ip.
    ip = HOST.rsplit("//", 1)[-1].split(":")[0]
    for target in (f"{ip}-digi", ip):
        try:
            pw = _credman_read(target)
        except Exception:
            pw = None
        if pw:
            print(f"(contraseña leída de Credential Manager: {target})", file=sys.stderr)
            return pw
    raise SystemExit("Define ROUTER_PW, o guarda la credencial con:\n"
                     f"  cmdkey /generic:{ip}-digi /user:{USER} /pass:<contraseña>")


def connect():
    r = lc.LuCI(HOST, USER, password())
    r.login()
    return r


def cmd_status(r):
    board = r.call("system", "board", {})
    rel = board["release"]
    print(f"{rel['distribution']} · {rel['version']} ({rel['revision']}) · kernel {board['kernel']}")
    for name, dev in r.radios().items():
        print(f"  {name}: band={dev.get('band')} channel={dev.get('channel')} "
              f"htmode={dev.get('htmode')} autoch={dev.get('autoch')}")
    print("  radios:", r.radio_channels())


def cmd_snapshot(r):
    snap = r.snapshot(CONFIGS)
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    lc.LuCI.save(snap, SNAPSHOT)
    ok = sum(1 for v in snap["configs"].values() if v and "_error" not in v)
    print(f"Guardado {SNAPSHOT} · {ok}/{len(snap['configs'])} configs · "
          f"{SNAPSHOT.stat().st_size / 1024:.1f} KB")
    print("AVISO: contiene claves WiFi y credenciales en claro. No lo subas.")


def _apply(r, plan):
    for name, dev in r.radios().items():
        band = (dev.get("band") or "").lower().replace(" ", "")
        key = "2.4g" if band.startswith("2") else ("5g" if band.startswith("5") else None)
        if not key:
            print(f"  {name}: banda '{dev.get('band')}' sin cambios")
            continue
        r.uci_set("wireless", name, plan[key])
        print(f"  {name} ({key}) -> {plan[key]}")
    r.uci_commit("wireless")
    r.wifi_reload()
    import time
    time.sleep(20)
    print("  canales ahora:", r.radio_channels())


def cmd_apply(r):
    if SNAPSHOT.exists():
        print(f"snapshot previo: {SNAPSHOT}")
    else:
        cmd_snapshot(r)
    _apply(r, TARGET)


def cmd_revert(r):
    _apply(r, ORIGINAL)


def cmd_restore(r, only=None):
    snap = lc.LuCI.load(SNAPSHOT)
    stats = r.restore(snap, only=only)
    print(f"restaurado: {stats}")
    if only in (None, "wireless"):
        r.wifi_reload()
        import time
        time.sleep(20)
        print("  canales ahora:", r.radio_channels())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    client = connect()
    if cmd == "status":
        cmd_status(client)
    elif cmd == "snapshot":
        cmd_snapshot(client)
    elif cmd == "apply":
        cmd_apply(client)
    elif cmd == "revert":
        cmd_revert(client)
    elif cmd == "restore":
        cmd_restore(client, sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        raise SystemExit(f"comando desconocido: {cmd}")
