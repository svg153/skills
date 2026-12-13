# ubus quirks — notas de campo (GRG-4355u, LuCI cxt-digi, DIG-1.3.22)

## Endpoint

`POST https://<ip>/cgi-bin/luci/admin/ubus` con JSON-RPC 2.0:

```json
{"jsonrpc":"2.0","id":1,"method":"call",
 "params":["<sid>","uci","get",{"config":"wireless"}]}
```

SID anónima para el login: 32 ceros.

## Códigos de estado

| Código | Significado | Qué hacer |
|---|---|---|
| 0 | ok | — |
| 2 | argumentos inválidos | En `uci set`, usar `values` dict |
| 4 | config/sección no existe | Comprobar el nombre; **no** es permiso |
| 5 | comando falló / no soportado | `uci apply` no funciona aquí |
| 6 | sin sesión o credenciales malas | Reautenticar |

## Forma correcta de `uci set`

```json
{"config":"wireless","section":"MT7992_1_1","values":{"channel":"6"}}
```

Formas que fallan con status 2: `option`+`value`, `value` como lista, `type` junto a `option`, `config` como ruta `/etc/config/wireless`, `section` como `@wifi-device[0]`.

## Forma de `uci get`

Devuelve `{"values": {seccion: {opcion: valor, ".type": ..., ".name": ..., ".anonymous": ...}}}`.
Las secciones anónimas aparecen con nombre `@tipo[índice]`.

## ACL (`session.access`)

Devuelve tres mapas relevantes:

- `ubus`: objeto → métodos permitidos (`uci`, `iwinfo`, `file`, `system`, `luci-rpc`…).
- `uci`: config → `["read","write"]`.
- `file`: **ruta exacta** → operaciones (`exec`, `read`, `write`, `list`).

Ejemplo real: `"/sbin/wifi": ["exec"]` permitido, `/bin/uci` denegado. Por eso el reload se hace con `/sbin/wifi reload` y no con `uci commit` por shell.

## Reload de WiFi

`uci apply` con `rollback` devuelve 5 y no aplica. Secuencia fiable:

1. `uci set` (una llamada por sección)
2. `uci commit {"config":"wireless"}`
3. `file exec {"command":"/sbin/wifi","params":["reload"]}` (timeout ≥150 s; la respuesta puede tardar o cortarse)
4. Esperar ~20 s y verificar con `iwinfo info`

## Verificación

`iwinfo devices` suele estar fuera del ACL. `iwinfo info` sí está:

```json
{"device":"phy1"} → {"channel":36,"frequency":5180,"mode":"Master","txpower":0}
```

`txpower: 0` es normal: la lectura no está soportada en este driver.

## Radios en MediaTek/Airoha

Las secciones no se llaman `radio0`/`radio1`. Se descubren por `.type == "wifi-device"` y traen `band` (`2.4G`/`5G`), `channel`, `htmode`, `autoch`.

- `autoch: 3` = selección automática de canal (ignora `channel`).
- Para fijar canal: `channel` numérico **y** `autoch: 0`.
- `htmode` con familia `EHT`/`HE`/`VHT`/`HT`; conservar la familia al cambiar el ancho.

## Quirks confirmados en campo (sesión 2026-12)

- **La ACL cambia tras cada reboot**: `/bin/cat`, `/bin/netstat` y `/bin/logread` pasan a
  estar bloqueados (status 6/4). Reconsultar `session.access` tras reinicios; no dar por
  válida una ACL de una sesión anterior.
- `/usr/sbin/logread -e ^` figura como permitido pero con argumentos devuelve status 4;
  `iwinfo` puede listar pero no dar info fiable (canal erróneo).
- **`uci_changes()` no es fiable**: devuelve `{"changes": []}` incluso tras un commit con
  cambios. Verificar siempre con `uci get`.
- Recargar dnsmasq: `luci.getProcessList` para el PID → `file exec /bin/kill <pid>` →
  procd lo respawnea (~10 s). Funciona aunque `/bin/kill` esté en la ACL como `exec`.
- **TR-069/ACS de Digi**: tras cada *Inform* (boot, o el ACS cuando quiere) puede
  reescribir secciones de `network`. En este router `iphost_0.dns` se revierte a los
  DNS CGNAT del operador, mientras `ieee80211r`, `wps_*` y `dhcp server` sobreviven.
  Comprobar tras cualquier reinicio que tus cambios en `network` siguen ahí.
- `uci set` con listas de strings funciona para opciones tipo `dns`
  (`"dns": ["1.1.1.1","8.8.8.8"]`).
- Tráfico originado por el router puede estar filtrado por el operador aunque el NAT de
  clientes funcione: probar antes con `nslookup`/`traceroute` desde el router antes de
  diagnosticar dnsmasq.
