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
- **No tocar** el SSID oculto de gestión de Digi (secciones `ra5`/`rai5`, `mwds=1`;
  su valor está solo en el snapshot local `~\.digi-router\`, no en este repo público).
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

## Config ya alineada con buenas prácticas (no tocar)

Verificado en `wireless`: `ieee80211w=1` (PMF), `ieee80211k=1`, `ieee80211r=0`
(**apagado a propósito**: bug 802.11r+SAE con iPad, OpenWrt #22200 — ver abajo),
`bss_transition=1` (roaming rápido), `dfs_enable=1` en 5 GHz, `country=ES`,
`beacon_int=100`, `vow_airtime_fairness_en=1`, MLO activo, band steering **desactivado**
(`cxt_easymesh.bs20`), UPnP desactivado, WAN PPPoE con `mtu=1492`.

Recomendaciones de la industria para WiFi 7 que ya se cumplen: 80 MHz en 5 GHz,
20 MHz y canal 1/6/11 en 2,4 GHz, PMF obligatorio, MLO encendido, band steering apagado.

## WPS desactivado

`ra0` y `rai0` tenían `wps_state=2` y `wps_pushbutton=1`. Puesto a `0`/`0` y commiteado;
**aplicado de verdad y verificado tras reboot** (2026-12-13). Motivo: WPS es superficie
de ataque (PIN de 8 dígitos, reaver) y no se usa si emparejas con contraseña.

## Pendiente de aplicar en un reinicio

1. ~~`network.iphost_0` ya no tiene `dns`~~ — obsoleto: Digi lo revierte tras cada
   *Inform* TR-069 y además el router no puede resolver (ver «DNS bloqueado»).
2. WPS desactivado en `ra0`/`rai0` — **ya aplicado y sobrevive reboots**.
3. `ieee80211r=0` en `ra0`/`rai0` y `ra6`/`rai6` (fix bug Apple/iPad, OpenWrt #22200) —
   **ya aplicado en las 4 APs y sobrevive reboots** (MLO añadido 2026-12-13: el fix
   original solo cubría `ra0`/`rai0` y el SSID DIGIFIBRA-MLO seguía con `ieee80211r=1`,
   reproduciendo el bucle de conexión del iPad).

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
- ~~WPS sigue activado~~: ya desactivado (`wps_state=0`), verificado que sobrevive reboots.
- Un reinicio fuerza el *Inform* TR-069, que es cuando el ACS empuja actualizaciones.

## Fallo conocido 1: iPad no conecta en 2,4 GHz (802.11r + SAE)

Síntoma: iPad (iOS 17.x, p. ej. MR7K2TY/A) dice «no se pudo conectar» sin mensaje de
error en la red de 2,4 GHz. Causa: bug de interoperabilidad 802.11r (Fast
Transition) + SAE/WPA3 en hostapd — OpenWrt issue #22200.

Arreglo (ya aplicado, sobrevive reboots): `uci set wireless.ra0.ieee80211r=0` y el
equivalente en `rai0`, `ra6` y `rai6` (MLO), commit `wireless` + reload. Tras reboots el
valor se mantiene; TR-069 **no** lo revierte. Ojo: las secciones se llaman
`ra0`/`rai0`/`ra6`/`rai6` (minúsculas, directamente en `wireless`, sin subsección
`.radio0`); si `uci get wireless.RA0...` da status 4, es nombre equivocado, no permisos.

## Fallo conocido 2: DNS del router a 12 s / clientes sin DNS

Síntoma: cliente con DNS = `192.168.1.1` tarda ~11-12 s en resolver (o «sin internet»),
mientras HTTP por IP funciona (200 OK en 0,1 s). Ping y velocidad normales.

**Diagnóstico completo (2026-12): Digi bloquea TODO el tráfico DNS/ICMP que origina el
router mismo.** Evidencia: dnsmasq sí escucha y funciona (`nslookup router.lan
127.0.0.1` → NXDOMAIN instantáneo), pero `nslookup google.com 1.1.1.1` desde el router
→ timeout siempre; `traceroute 8.8.8.8` → todas las hops `* * *`; ping bloqueado. El NAT
de clientes sí funciona. Los servidores CGNAT de Digi (`100.100.1.1`/`100.90.1.1` en
`network.iphost_0.dns`) tampoco son alcanzables desde el router.

Consecuencias:

- **El proxy DNS del router NO es arreglable** desde este equipo. Olvídate de
  `uci delete network.iphost_0.dns` o de re-aplicar `dns=[1.1.1.1,8.8.8.8]` a `iphost_0`:
  además de inútil, TR-069 revierte `iphost_0.dns` a los CGNAT tras cada *Inform*.
- Hay una **ventana de ~2 min tras cada reboot** en que el DNS del router funciona
  (antes de que el ACS re-imponga restricciones). No es una solución.
- El DHCP LAN SÍ anuncia DNS v4 desde P2 (2026-12-13): `dhcp.lan.dhcp_option='6,
  192.168.1.10,1.1.1.1'` (AdGuard Home + fallback), **sobrevive reboots** (verificado).
  El resolver de la casa es AGH en 192.168.1.10; el router nunca como resolver.

**RDNSS (IPv6) — causa de "móviles/iPad sin DNS" con el PC bien (fix 2026-12-13):**
iOS/Android/iPadOS **priorizan el RDNSS del RA por encima del DNS del DHCP v4**. El
router anunciaba `fdea:e111:ce6b::1` (su ULA, muertos: ni ping6 ni ND responden), así
que esos dispositivos ignoraban el option 6 y se quedaban sin resolver (odhcpd anuncia
el RA también en puertos cableados: afecta al PC si no tiene DNS estático).
Fix aplicado y persistente en overlay:

```python
r.uci_set("dhcp", "lan", {"dns": ["192.168.1.10"]})   # RDNSS -> AdGuard Home
r.uci_commit("dhcp")
# reiniciar odhcpd para que reanuncie al instante (RA unsolicited):
# PID via luci.getProcessList -> /bin/kill <pid> (procd respawn)
```

Reversión: `uci delete dhcp.lan.dns` + commit + kill odhcpd (<1 min). Verificar con
`uci get dhcp.lan.dns`.

**Comportamiento DNS en los clientes (aprendido 2026-12-13, tarde):**

- **El DNS manual manda sobre DHCP**: si un dispositivo muestra `192.168.1.1` como DNS
  aunque el option 6 anuncia `.10,1.1.1.1`, es porque tiene **DNS manual** (iOS/Android
  ignoran el option 6 si hay servidores configurados a mano) o un lease viejo de antes
  de P2. Diagnóstico en el dispositivo: Ajustes → Wi-Fi → (i) → Configurar DNS. Si está
  en Manual con `.1`, poner **Automático** (recoge option 6 + RDNSS) o manual
  `192.168.1.10, 1.1.1.1`. Nunca dejar `.1`: es el DNS muerto de 12 s.
- **Fallback si AGH (`.10`) cae**: iOS/Android esperan el timeout de cada servidor
  (~2–5 s) y pasan al secundario `1.1.1.1`; lo ya cacheado resuelve al instante hasta
  caducar. El dnsmasq del router **no** es fallback para los clientes (no lo usan como
  resolver). Tabla: `.10` vivo → <100 ms; `.10` caído → ~2–5 s vía `1.1.1.1`; ambos
  caídos → sin DNS (navegar por IP seguiría funcionando). Mejora opcional: tercer
  servidor (`6,192.168.1.10,1.1.1.1,8.8.8.8`), aunque iOS solo usa de forma fiable el
  primero.
- **La MAC randomizada de iOS rota entre conexiones**: el mismo iPad presentó
  `8E:44:F5` (.147) y luego `52:D3:F3` (.250; antes ya había estado en .129). El bit
  *locally administered* (bit 1 del 1er octeto) lo delata: `0x8E`/`0x52`/`0xFA` →
  randomizada; `0x20`/`0x98` → real. Rompe las reservas DHCP. Para identificación
  estable: desactivar «Dirección Wi‑Fi privada» en esa red o pedir la MAC real al
  usuario. (Android «Usar MAC aleatoria» sí es estable por red.)
- **La tabla DHCP del router no es legible** (ACL bloquea `ubus dhcp/odhcpd leases` y
  `file.read/exec`): identificar dispositivos vía ARP desde el PC (`arp -a`) + OUI
  (macvendors.com; responde 429 si aprietas rápido → esperar 4–5 s entre llamadas). Con
  ≥2 dispositivos del mismo vendor en la casa (aquí: Xiaomi), la OUI no basta para
  desambiguar → **pedir la MAC al usuario** (Ajustes → Wi-Fi → red → Detalles).

Arreglo (cliente, funciona de inmediato): DNS públicos en la interfaz.

```powershell
# Requiere admin: Set-DnsClientServerAddress falla con CIM error sin elevación.
Set-DnsClientServerAddress -InterfaceAlias 'Ethernet' -ServerAddresses 1.1.1.1,1.0.0.1,8.8.8.8
# Alternativa elevada via netsh (lanzar con Start-Process -Verb RunAs):
netsh interface ip set dns name="Ethernet" static 1.1.1.1
netsh interface ip add dns name="Ethernet" 1.0.0.1 index=2
netsh interface ip add dns name="Ethernet" 8.8.8.8 index=3
```

El parámetro es `-ServerAddresses`, NO `-Value`. Verificar con 3×
`Resolve-DnsName github.com -Server 1.1.1.1 -Type A -DnsOnly` (debe ser <1 s).

**No hacer**: poner `noresolv=1` + `server=[...]` en dnsmasq deja el router **sin resolver**
en este firmware (probado; se revirtió). El `kill` de dnsmasq sí sirve para recargarlo:
`/bin/kill <pid>` (procd lo respawnea) usando el PID de `luci.getProcessList`.

## Quirks de la ACL ubus (post-reboot)

Tras un reinicio la ACL de uhttpd cambia: `/bin/cat`, `/bin/netstat` y `/bin/logread`
quedan **bloqueados** (status 6/4). Siguen permitidos: `/usr/bin/nslookup`, `/bin/kill`,
`/sbin/ifup`, `/sbin/ifdown`, `/bin/traceroute`, `/sbin/reboot`, `/sbin/ip route show`,
`/sbin/ip neigh show`, `luci.getProcessList`, `uci.*`. `/usr/sbin/logread -e` devuelve
status 4 aunque pase el filtro. Para leer ficheros usar `nslookup`/`uci` y no fiarse de
`cat`.

## TR-069: qué sobrevive y qué se revierte tras cada reboot/Inform

| Cambio | Sobrevive |
|---|---|
| `ieee80211r=0`, `wps_state=0`, `wps_pushbutton=0` | ✅ Sí |
| `dhcp.cfg01411c.server=[1.1.1.1,8.8.8.8]` | ✅ Sí |
| `network.ppp1.peerdns=0`, `_ppp1_6_.peerdns=0` | ✅ Sí |
| `dhcp.lan.dhcp_option='6,192.168.1.10,1.1.1.1'` y `dhcp.lan.dns='192.168.1.10'` | ✅ Sí |
| `network.iphost_0.dns` | ❌ Revirtido a `[100.100.1.1,100.90.1.1]` |
| Canales WiFi en `auto` si Digi actualiza firmware | ❌ Reejecutar `apply` |

Nota: `uci_changes()` devuelve `[]` incluso tras commit con cambios (no fiable para
verificar; verificar con `uci get`).

## References

- Skill `openwrt-luci-router` → `assets/luci_client.py` (cliente) y `references/ubus-quirks.md`.
- `assets/digi_router.py` — punto de entrada único de este caso.
- Estado vivo de esta instalación e inventario de dispositivos: notas locales
  privadas fuera de este repo (estado del router, inventario de dispositivos y
  AdGuard Home como resolver en `192.168.1.10`).
