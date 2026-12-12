"""Gestion del router Digi GRG-4355u por ubus. Un solo punto de entrada.

    python digi_router.py status              # estado actual y canales
    python digi_router.py snapshot            # guarda la config
    python digi_router.py apply               # canales 6 / 36 + EHT80
    python digi_router.py revert              # vuelve a auto / EHT160
    python digi_router.py restore [wireless]  # restaura del snapshot

Contrasena: variable ROUTER_PW, o Credential Manager (target 192.168.1.1-digi).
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

TARGET = {"2.4g": {"channel": "6", "htmode": "EHT20", "autoch": "0"},
          "5g": {"channel": "36", "htmode": "EHT80", "autoch": "0"}}
ORIGINAL = {"2.4g": {"channel": "auto", "htmode": "EHT20", "autoch": "3"},
            "5g": {"channel": "auto", "htmode": "EHT160", "autoch": "3"}}


def password():
    if os.environ.get("ROUTER_PW"):
        return os.environ["ROUTER_PW"]
    try:
        out = subprocess.run(["cmdkey", "/list:192.168.1.1-digi"], capture_output=True,
                             text=True, timeout=10).stdout
        if "192.168.1.1-digi" in out:
            print("(hay credencial guardada, pero cmdkey no la expone; "
                  "define ROUTER_PW)", file=sys.stderr)
    except Exception:
        pass
    raise SystemExit("Define ROUTER_PW con la contrasena del router")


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
