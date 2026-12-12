---
name: openwrt-luci-router
description: "Trigger: router config, LuCI, OpenWrt, ubus, uci, WiFi channel, router backup, restore router config, CPE ISP. Drive OpenWrt/LuCI routers over ubus JSON-RPC: ACL discovery, uci writes, WiFi reload, snapshot/restore."
license: Apache-2.0
metadata:
  author: "svg153"
  version: "1.0"
---

# OpenWrt / LuCI router over ubus

## Activation Contract

Use when configuring, backing up or restoring an ISP CPE or OpenWrt/LuCI router and you can reach it at `https://<ip>/cgi-bin/luci/`. Typical asks: change WiFi channel, snapshot config before a firmware update, restore after a reset, audit what is enabled.

Do not use for routers without LuCI (Sagem/Huawei vendor CGI) or when SSH is the available path.

## Hard Rules

- Authenticate first; never guess or brute-force passwords. Ask the user or read a credential store they approved.
- Probe `acl()` before writing. Write access is per config (`uci`), and `file exec` is per **exact path**.
- `uci set` must use `values` as a dict. `option`+`value` returns status 2.
- Always snapshot before changing, and tell the user where the file is.
- Never flash firmware images from outside the ISP: these CPEs carry the PON/ACS provisioning and a generic image bricks them.
- Snapshots contain plaintext WiFi keys and credentials. Say so; never upload them.
- Do not touch hidden management SSIDs or ACS objects owned by the operator.

## Decision Gates

| Situation | Action |
|---|---|
| Need current config | `uci_get(config)`; radios are `wifi-device` sections |
| Need to know what is writable | `acl()` → `uci` map and `file` path map |
| `uci apply` fails (status 5) | Commit, then `/sbin/wifi reload` via `file exec` |
| `iwinfo devices` denied | Query `iwinfo info` with `phy0`/`phy1` |
| Status 2 on a set | Wrong argument shape: wrap in `values` |
| Status 4 | Config/section does not exist — verify before assuming a permission problem |
| Section missing on restore | `uci add` with its `.type`, then set |

## Execution Steps

1. `LuCI(host, user, password).login()`, then `acl()`.
2. `snapshot([...configs])` → save JSON; report path and secret warning.
3. Change with `uci_set(config, section, {opt: val})`; one call per section.
4. `uci_commit(config)` then `wifi_reload()`; wait ~20 s.
5. Verify with `radio_channels()` and, if possible, a scan from a client device.
6. On failure, `restore()` from the snapshot.
7. Report before/after values as a table, not prose.

## Output Contract

Return: config file paths created, the ACL findings that shaped the approach, before/after table, verification evidence (router-side and client-side), and the exact restore command.

## References

- `assets/luci_client.py` — client with every quirk above already handled.
- `references/ubus-quirks.md` — status codes, ACL shape, worked examples.
