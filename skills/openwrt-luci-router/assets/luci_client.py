"""Cliente minimo para routers OpenWrt/LuCI via ubus JSON-RPC.

Probado contra Comtrend GRG-4355u (Digi, DIG-1.3.22, LuCI cxt-digi).

Particularidades de estos firmwares, ya resueltas aqui:
  * `uci set` NO acepta option+value -> solo `values` como dict (si no, status 2).
  * `uci apply`/`uci revert` pueden no existir -> reload real con `/sbin/wifi reload`.
  * `file exec` esta limitado por RUTA EXACTA en el ACL (suele permitir /sbin/wifi,
    no /bin/uci). Consultar `acl()["file"]` antes de usar.
  * `iwinfo devices` suele estar denegado -> usar `iwinfo info` con phy0/phy1.
  * Secciones de radio no siempre se llaman radio0/radio1 (ej. MT7992_1_1).

Codigos de estado de uci: 0 ok | 2 argumentos invalidos | 4 config/seccion no
existe | 6 sin sesion / credenciales invalidas.

Uso:
    from luci_client import LuCI
    r = LuCI("https://192.168.1.1", "user", os.environ["ROUTER_PW"])
    r.login()
    print(r.uci_get("wireless", "MT7992_1_1", "channel"))   # -> '6'
"""
import json

import requests
import urllib3

urllib3.disable_warnings()

NULL_SID = "0" * 32
STATUS = {0: "ok", 2: "argumentos invalidos", 4: "config o seccion no existe",
          6: "sin sesion / credenciales invalidas"}


class LuCIError(RuntimeError):
    pass


class LuCI:
    def __init__(self, host="https://192.168.1.1", user="user", password="",
                 ubus_path="/cgi-bin/luci/admin/ubus", timeout=30):
        self.host = host.rstrip("/")
        self.url = f"{self.host}{ubus_path}"
        self.user = user
        self.password = password
        self.timeout = timeout
        self.sid = None

    # ---------------------------------------------------------------- core
    def call(self, obj, method, args=None, timeout=None, sid=None):
        payload = {"jsonrpc": "2.0", "id": 1, "method": "call",
                   "params": [sid or self.sid, obj, method, args or {}]}
        r = requests.post(self.url, json=payload, verify=False,
                          timeout=timeout or self.timeout)
        j = r.json()
        if "error" in j:
            raise LuCIError(f"{obj}.{method}: {j['error']['message']}")
        code = j["result"][0]
        if code != 0:
            raise LuCIError(f"{obj}.{method}: status {code} "
                            f"({STATUS.get(code, 'desconocido')})")
        return j["result"][1] if len(j["result"]) > 1 else None

    def login(self):
        res = requests.post(self.url, verify=False, timeout=self.timeout, json={
            "jsonrpc": "2.0", "id": 1, "method": "call",
            "params": [NULL_SID, "session", "login",
                       {"username": self.user, "password": self.password}]}).json()
        if res["result"][0] != 0:
            raise LuCIError(f"login rechazado (status {res['result'][0]})")
        self.sid = res["result"][1]["ubus_rpc_session"]
        return self.sid

    # ---------------------------------------------------------------- ACL
    def acl(self):
        """Devuelve {'ubus': {...}, 'uci': {...}, 'file': {...}} del usuario."""
        return self.call("session", "access", {})

    # ---------------------------------------------------------------- uci
    def uci_get(self, config, section=None, option=None):
        args = {"config": config}
        if section:
            args["section"] = section
        if option:
            args["option"] = option
        data = self.call("uci", "get", args)
        if option:
            return data.get("value")
        values = data.get("values", {})
        return {k: v for k, v in values.items() if isinstance(v, dict)}

    def uci_set(self, config, section, values: dict):
        """values = {opcion: valor}. Pasar todo junto es una sola escritura."""
        return self.call("uci", "set",
                         {"config": config, "section": section, "values": values})

    def uci_add(self, config, section_type, name=None, values=None):
        args = {"config": config, "type": section_type}
        if name:
            args["name"] = name
        if values:
            args["values"] = values
        return self.call("uci", "add", args)

    def uci_delete(self, config, section):
        return self.call("uci", "delete", {"config": config, "section": section})

    def uci_commit(self, config):
        return self.call("uci", "commit", {"config": config})

    def uci_changes(self, config):
        return self.call("uci", "changes", {"config": config})

    # ---------------------------------------------------------------- wifi
    def wifi_reload(self, timeout=150):
        """Recarga las radios. Requiere /sbin/wifi:exec en el ACL de file."""
        try:
            return self.call("file", "exec",
                             {"command": "/sbin/wifi", "params": ["reload"]},
                             timeout=timeout)
        except Exception:
            return None  # el reload puede cortar la respuesta; no es error real

    def iwinfo(self, device):
        """device: 'phy0', 'phy1', 'ra0', 'rai0'..."""
        return self.call("iwinfo", "info", {"device": device})

    def radio_channels(self, devices=("phy0", "phy1")):
        out = {}
        for d in devices:
            try:
                info = self.iwinfo(d) or {}
                out[d] = {"channel": info.get("channel"),
                          "frequency": info.get("frequency"),
                          "txpower": info.get("txpower")}
            except LuCIError:
                out[d] = None
        return out

    def radios(self):
        """Secciones wifi-device: {nombre: {band, channel, htmode, autoch...}}."""
        secs = self.uci_get("wireless")
        return {k: v for k, v in secs.items() if v.get(".type") == "wifi-device"}

    # ---------------------------------------------------------------- backup
    def snapshot(self, configs, include_board=True):
        snap = {"configs": {}}
        if include_board:
            snap["board"] = self.call("system", "board", {})
        snap["live_radios"] = self.radio_channels()
        for c in configs:
            try:
                snap["configs"][c] = self.uci_get(c)
            except LuCIError as e:
                snap["configs"][c] = {"_error": str(e)}
        return snap

    def restore(self, snap, only=None, commit=True):
        """Reescribe secciones/opciones. Crea las que falten si hay `.type`."""
        targets = [only] if only else list(snap["configs"])
        stats = {"sections": 0, "created": 0, "failed": 0}
        for cfg in targets:
            sections = snap["configs"].get(cfg) or {}
            if not isinstance(sections, dict) or "_error" in sections:
                continue
            try:
                existing = set(self.uci_get(cfg))
            except LuCIError:
                existing = set()
            for name, opts in sections.items():
                clean = {k: v for k, v in opts.items() if not k.startswith(".")}
                if not clean:
                    continue
                if name not in existing:
                    stype = opts.get(".type")
                    if not stype:
                        stats["failed"] += 1
                        continue
                    try:
                        res = self.uci_add(cfg, stype, None if name.startswith("@") else name)
                        name = res.get("section", name)
                        stats["created"] += 1
                    except LuCIError:
                        stats["failed"] += 1
                        continue
                try:
                    self.uci_set(cfg, name, clean)
                    stats["sections"] += 1
                except LuCIError:
                    ok = True
                    for k, v in clean.items():
                        try:
                            self.uci_set(cfg, name, {k: v})
                        except LuCIError:
                            ok = False
                    stats["sections" if ok else "failed"] += 1
            if commit:
                self.uci_commit(cfg)
        return stats

    # ---------------------------------------------------------------- io
    @staticmethod
    def save(snap, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(snap, f, indent=1, ensure_ascii=False, default=str)

    @staticmethod
    def load(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
