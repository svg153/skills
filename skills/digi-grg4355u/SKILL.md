---
name: digi-grg4355u
description: "Trigger: router Digi, GRG-4355u, Comtrend WiFi 7, BE7200, ONT XGS-PON, snapshot router Digi, restore router Digi, canales WiFi Digi. Operativa generica del router Digi GRG-4355u: ubus/LuCI, snapshot y restore, canales y fallos conocidos del firmware. Sin datos personales."
license: Apache-2.0
metadata:
  author: "svg153"
  version: "2.0"
---

# Router Digi GRG-4355u — operativa genérica

Aplica la skill genérica `openwrt-luci-router` (cliente ubus/LuCI) a este modelo concreto.

**Esta skill NO contiene datos personales.** Los valores propios de cada instalación
(IP LAN, hostname, SSID, credenciales, reservas DHCP) viven en un perfil privado fuera
de este repo (p. ej. una nota local en el repo privado de tu infraestructura). Aquí solo
hay datos de fábrica y operativa válida para cualquier usuario del modelo.

## El equipo (de fábrica)

- Comtrend GRG-4355u: WiFi 7 BE7200 con **ONT XGS-PON integrada**, SoC Airoha
  (`econet,en7581`), kernel 5.4.x.
- Administración por defecto: `https://192.168.1.1` (LuCI/ubus), usuario `user`,
  contraseña en la etiqueta del router.
- **Dos radios** (2,4 y 5 GHz); no existe 6 GHz. MLO (`apmld1`) enlaza 2,4 + 5.
- Firmware gestionado por **TR-069/ACS** del operador: actualizaciones automáticas;
  un reinicio fuerza el *Inform* por el que el ACS puede empujar cambios.
- WAN PPPoE: MTU **1492**.

## Hard Rules

- **No flashear firmware**: la ONT XGS-PON va integrada y el aprovisionamiento
  (TR-069) lo gestiona el operador.
- **No tocar** la SSID oculta de gestión del operador (secciones `ra5`/`rai5`,
  `mwds=1`) ni las radios `GUEST-*` que el firmware deja desactivadas.
- Snapshots **fuera del repo** (`%USERPROFILE%\.digi-router\` por defecto): contienen
  claves WiFi y credenciales en claro.
- Credenciales por variable `ROUTER_PW` o Windows Credential Manager
  (`cmdkey /generic:<ip-router>-digi /user:user /pass:<contraseña>`); nunca por
  argumento de línea de comandos.
- WPS: desactivable con `wps_state=0` + `wps_pushbutton=0` en `ra0`/`rai0` (es
  superficie de ataque: PIN de 8 dígitos, reaver). Aplica en el siguiente reinicio.

## Canales recomendados (no DFS)

| Radio | Objetivo | Motivo |
|---|---|---|
| 2,4 GHz | canal fijo 1/6/11, 20 MHz (`autoch=0`) | el `auto` puede caer en 13, incompatible con IoT antiguo |
| 5 GHz | canal fijo 36 (u 40–48), 80 MHz (`autoch=0`) | 160 MHz en la UE obliga a DFS; el `auto` puede caer en DFS compartido |

Ajusta canal y ancho a tu espectro local; el script aplica un plan recomendado por
defecto y `revert` vuelve a los valores de fábrica (`auto`).

## Execution Steps

```powershell
# Env: ROUTER_HOST (defecto https://192.168.1.1), ROUTER_USER (defecto user),
# ROUTER_PW o Credential Manager, DIGI_SNAPSHOT_DIR (defecto ~/.digi-router).
python digi_router.py status              # versión, canales y radios reales
python digi_router.py snapshot            # copia de todas las configs uci
python digi_router.py apply               # aplica el plan de canales recomendado
python digi_router.py revert              # vuelve a auto / valores de fábrica
python digi_router.py restore wireless    # restaura del snapshot (típico tras update del operador)
```

Tras `apply`/`restore`, verificar canales con `radio_channels()`; el reload de WiFi
tarda ~20 s.

## Fallos conocidos del firmware (verificados en DIG-1.3.x)

### 1. DNS muertos en `network.iphost_0` → ~12 s de resolución

La sección estática del enlace del operador (`network.iphost_0`) puede declarar DNS
CGNAT del operador (p. ej. `100.100.1.1`, `100.90.1.1`) que **no responden**. netifd los
escribe en `resolv.conf.auto` y dnsmasq los intenta primero: clientes con DNS = el router
tardan ~12 s en resolver mientras HTTP por IP funciona.

- Arreglo: `uci delete network.iphost_0.dns` + commit; aplicar con reinicio o
  `ifup iphost_0`. Mitigación por cliente: DNS públicos en la interfaz.
- **No hacer**: `noresolv=1` + `server=[...]` en dnsmasq deja el router **sin resolver**
  en este firmware (probado; se revirtió).
- Recargar dnsmasq sin reinicio: matar su PID (`/bin/kill <pid>`, procd lo respawnea);
  el PID sale de `luci.getProcessList`.

### 2. odhcpd se anuncia como RDNSS muerto (RA/IPv6)

Aunque el DHCPv4 no anuncie DNS (`dns_service=0`), odhcpd anuncia su propia ULA como
**RDNSS** en los Router Advertisements. Si el router no resuelve (fallo 1), clientes que
priorizan ese RDNSS se quedan «sin conexión» mientras el acceso por IP funciona.

- `uci set dhcp.lan.ra_dns=0` + commit es necesario pero **NO basta** en DIG-1.3.22:
  según OpenWrt #8723, odhcpd anuncia siempre su propia dirección si no hay resolver IPv6
  en la LAN, y `ra_dns=0` no lo impide en este firmware. El residual se borra con un
  reinicio.
- Aplicar sin reinicio: matar odhcpd vía ubus `file.exec` — **la clave de argumentos es
  `params`** (con `arguments`/`args` da «kill: you need to specify whom to kill»):
  `r.call('file', 'exec', {'command': '/bin/kill', 'params': ['<odhcpd-pid>']})`.
- Mitigación en Windows (persistente, requiere elevación):
  `netsh interface ipv6 set interface "<iface>" routerdiscovery=disabled store=persistent`.
- Verificar con `Get-DnsClientServerAddress -AddressFamily 23` + resolución real
  (`Resolve-DnsName`). **No usar sniff de RA desde Windows**: los raw sockets ICMPv6 no
  capturaron ningún RA en pruebas (incluso elevado).
- Alternativa de fondo (corta IPv6 en toda la LAN): `network.lan.ip6assign=0` +
  `dhcp.lan.ra=disabled` + `dhcp.lan.dhcpv6=disabled`.

### 3. 802.11r + SAE con iPad (OpenWrt #22200)

El fix del bug 802.11r+SAE (iPad en bucle al conectar) debe aplicarse en **todas** las
APs: `ieee80211r=0` también en las secciones MLO (`ra6`/`rai6`), no solo en las principales.

## Salvedades

- Si el operador actualiza el firmware, `wireless` puede volver a `auto`: reejecutar
  `apply` (o `restore` del snapshot previo).
- Opciones como `ssTimeControl`/`ssUrlFilter` pueden no existir en el equipo (ubus
  devuelve status 4 = no encontrada, no permiso): no hay nada que respaldar ahí.

## References

- Skill `openwrt-luci-router` → `assets/luci_client.py` (cliente) y `references/ubus-quirks.md`.
- `assets/digi_router.py` — punto de entrada único de este modelo.