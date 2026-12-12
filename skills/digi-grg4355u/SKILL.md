---
name: digi-grg4355u
description: "Trigger: router Digi, GRG-4355u, Comtrend WiFi 7, 192.168.1.1 digi.home, canales WiFi casa, snapshot router Digi. Perfil concreto del router Digi GRG-4355u: canales 6/36, snapshot y restore."
license: Apache-2.0
metadata:
  author: "svg153"
  version: "1.0"
---

# Router Digi GRG-4355u — perfil del caso

Aplica la skill genérica `openwrt-luci-router` con estos datos concretos.

## Hard Rules

- Acceso: `https://192.168.1.1` (`digi.home`), usuario `user`. Contraseña en Credential Manager, target `192.168.1.1-digi`; el script la lee por `CredReadW` y no se le pasa por parámetro.
- Firmware **DIG-1.3.22** (`r0-b62c1086`), target `airoha/grg4355u`, board `econet,en7581`, kernel 5.4.55.
- **No tocar** el SSID oculto `1di0abuh9O` (secciones `ra5`/`rai5`, `mwds=1`): es la red de gestión de Digi.
- Las redes `GUEST-*` (`ra1`–`ra4`, `rai1`–`rai4`) están desactivadas a propósito.
- Snapshot **fuera del repo**: `%USERPROFILE%\.digi-router\`. Contiene claves WiFi en claro.
- No flashear firmware: la ONT XGS-PON va integrada y el aprovisionamiento es de Digi (TR-069/ACS).

## Estado objetivo

| Radio | Sección | Objetivo | Original |
|---|---|---|---|
| 2,4 GHz | `MT7992_1_1` | canal **6**, `EHT20`, `autoch=0` | `auto` (caía en 13), `autoch=3` |
| 5 GHz | `MT7992_1_2` | canal **36**, `EHT80`, `autoch=0` | `auto` (caía en 56 DFS), `EHT160` |

Solo hay dos radios; no existe 6 GHz. MLO (`apmld1`) enlaza `ra6` (2,4) + `rai6` (5).

Además, en el PC: MTU `1492` en la interfaz Ethernet (la línea es PPPoE).

## Execution Steps

```powershell
# La contraseña sale de Credential Manager (target 192.168.1.1-digi).
# Solo si no está guardada: $env:ROUTER_PW = '<contraseña>'
python digi_router.py status      # versión, canales y radios reales
python digi_router.py snapshot    # copia a ~/.digi-router/
python digi_router.py apply       # canales 6 / 36
python digi_router.py revert      # vuelve a auto / EHT160
python digi_router.py restore wireless   # tras una actualización de Digi
```

Tras `apply`/`restore`, verificar los canales con `radio_channels()` y, si hay un cliente a mano, con un escaneo WiFi. El reload tarda ~20 s.

## Salvedades

- Si Digi actualiza el firmware, `wireless` puede volver a `auto`: reejecutar `apply`.
- `ssTimeControl` y `ssUrlFilter` **no existen** en este equipo (status 4 = no encontrada, no permiso): no hay nada que respaldar ahí.
- WPS sigue activado (`wps_state=2`): candidato a desactivar por seguridad.
- Un reinicio fuerza el *Inform* TR-069, que es cuando el ACS empuja actualizaciones.

## Fallo conocido: DNS del router a 12 s

Síntoma: un cliente con DNS = `192.168.1.1` tarda **12 s** en resolver (o parece que no hay internet), mientras HTTP por IP funciona (200 OK). El ping y la velocidad son normales.

Causa: la sección `network.iphost_0` (enlace estático de Digi, `10.23.208.133`) declara
`dns = 100.100.1.1, 100.90.1.1`, que **no responden a ping** (0/2, tampoco HTTPS). netifd los
escribe en `/tmp/resolv.conf.d/resolv.conf.auto` y dnsmasq los intenta primero → ~5 s por
consulta en el router, ~12 s desde un cliente.

Arreglo inmediato (cliente): poner DNS públicos en la interfaz y listo.

```powershell
Set-DnsClientServerAddress -InterfaceAlias 'Ethernet' -Value 1.1.1.1,1.0.0.1,8.8.8.8
```

Arreglo en el router (afecta a toda la casa): `uci delete network.iphost_0.dns` + commit, y
aplicarlo con un reinicio o `ifup iphost_0`.

**No hacer**: poner `noresolv=1` + `server=[...]` en dnsmasq deja el router **sin resolver**
en este firmware (probado; se revirtió). El `kill` de dnsmasq sí sirve para recargarlo:
`/bin/kill <pid>` (procd lo respawnea) usando el PID de `luci.getProcessList`.

## References

- Skill `openwrt-luci-router` → `assets/luci_client.py` (cliente) y `references/ubus-quirks.md`.
- `assets/digi_router.py` — punto de entrada único de este caso.
