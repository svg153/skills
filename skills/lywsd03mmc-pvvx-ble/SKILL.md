---
name: lywsd03mmc-pvvx-ble
description: "Trigger: flashear un LYWSD03MMC o clon ATC con firmware PVVX por Bluetooth OTA; recuperar el histórico de un sensor Xiaomi con firmware original o PVVX; configurar BTHome v2 y log autónomo del sensor para Home Assistant; diagnosticar por qué Windows no ve o no conecta con el sensor BLE. Flashear, configurar y leer sensores BLE Xiaomi LYWSD03MMC/ATC con firmware PVVX vía Bluetooth: OTA sin abrir el dispositivo, histórico, BTHome v2, diagnóstico del stack Windows y puente móvil Android."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# LYWSD03MMC PVVX BLE

Playbook reproducible para flashear, configurar y leer sensores BLE Xiaomi de temperatura y humedad (Mi Temperature and Humidity Monitor 2, LYWSD03MMC y clones ATC) con firmware personalizado PVVX/ATC MiThermometer usando solo Bluetooth: flasheo OTA sin abrir el dispositivo, recuperación de histórico, configuración BTHome v2 con log autónomo, diagnóstico del stack Bluetooth de Windows y puente de emergencia vía móvil Android.

## Activation Contract

Usar cuando el usuario quiera flashear un LYWSD03MMC o clon ATC con firmware PVVX, recuperar históricos (antes o después del flash), configurar el sensor como registrador autónomo con BTHome, integrarlo con Home Assistant por Bluetooth, o diagnosticar por qué un PC con Windows no ve o no conecta con el sensor. No usar para sensores BLE que no pertenezcan a esta familia, para dispositivos Wi-Fi/Xiaomi Home convencionales sin flash, ni para desarrollo BLE genérico sin relación con este dispositivo.

## Hard Rules

- Backup antes de cualquier flash: binario de firmware original descargable, histórico interno exportado y configuración actual. Sin backup no se flashea.
- No flashear con batería baja (<30%) ni durante publicidad inestable; cambiar pila CR2032 antes si procede.
- Desvincular el sensor de Mi Home / Xiaomi Home antes del flasheo: una central emparejada retiene al sensor y este deja de anunciar.
- El flasheo OTA requiere scan BLE activo; el scan pasivo a menudo no ve el dispositivo. Tras el flash esperar ~25-30 s a que vuelva a anunciar.
- Confirmar la revisión de hardware (B1.4, B2, etc.) antes de elegir binario; los pasos de activación Mi+OTA difieren por revisión.
- Verificar el orden de los campos numéricos de configuración antes de escribir offsets; un error de índice corrompe la configuración (p.ej. escribir en tempOffset creyendo que es logEvery).
- Al publicar cualquier escrito o issue sobre el caso: no publicar la MAC del sensor ni su nombre derivado (ATC_xxxxxx), ni nº de serie, ni modelo exacto del adaptador BT, ni modelo del móvil usado como puente, ni tokens de nube Xiaomi, ni datos de la vivienda. Temperaturas solo como ejemplo ilustrativo.
- Preferir reutilizar implementaciones existentes (TelinkMiFlasher, atc-toolkit, atc-mi-interface, bleak) antes que escribir herramientas propias.

## Requisitos

- PC Windows con adaptador BLE funcional, o móvil Android como puente (ver Sección 6).
- Python 3.12 en venv: `pip install bleak atc-mi-interface` (incluye ble_ota.py y atc_mi_config).
- Navegador Chromium (Chrome/Edge) para Web Bluetooth si se usa TelinkMiFlasher o atc-toolkit web.
- Home Assistant opcional para la integración pasiva BTHome.

## Flujo del playbook

1. **Auditoría del entorno**: versión de Windows, adaptador BLE y drivers (Administrador de dispositivos), disponibilidad de Python/Bleak, conflictos con otras apps que usen el adaptador (Home Assistant en Docker no usa BT por defecto; decidir si la integración pasiva corre en el host o en la NAS).
2. **Descubrimiento e inventario**: escaneo Bleak no destructivo; el firmware original anuncia MiBeacon (servicio FE95) con nombre tipo `lywsd03mmc-xxxx`. Registrar MAC, RSSI, temperatura, humedad, batería, servicios GATT. Crear inventario persistente (`devices.json`) para poder añadir más sensores: habitación, rol, MAC, offset de corrección.
3. **Backup previo**: histórico interno con `lywsd03mmc2csv` (keks51) o `uduncanu/lywsd03mmc` sobre Bleak; binario de firmware original y backup del nuevo tras el flash; export de configuración.
4. **Flasheo OTA PVVX**: opción A (recomendada) TelinkMiFlasher (Web Bluetooth, https://pvvx.github.io/ATC_MiThermometer/TelinkMiFlasher.html); opción B `ble_ota.py --stock --file ATC_vXX.bin` del paquete atc-mi-interface. Activación Mi+OTA en el dispositivo según revisión de hardware; el dispositivo deja de anunciar hasta completar (CRC + reinicio). Si el scan por nombre falla, parch/ar usar conexión directa por MAC. Verificar versión resultante y que anuncia de nuevo.
5. **Configuración**: vía `atc_mi_config` o la web app atc-toolkit (https://adam-nemeth.github.io/atc-toolkit/): protocolo BTHome v2, `logEvery` (intervalo de log interno, p.ej. 30 ≈ 5 min), offsets de temperatura/humedad, broadcast. Sincronizar reloj con la opción de fecha/hora del flag correcto (`-D` / `--set_date`; sin sensor anunciante el CLI reintenta en silencio y parece colgado).
6. **Lectura de históricos PVVX**: dump interno desde atc-toolkit web (botón de dump) o GraphMemo (https://pvvx.github.io/ATC_MiThermometer/GraphMemo.html). En Android el share sheet nativo bloquea la descarga: extraer directamente de IndexedDB (base `atc_history`, object store `history`) vía CDP y convertir a CSV.
7. **Captura de publicidad BTHome y Home Assistant**: monitor BLE que escanee el FCD2 (servicio BTHome) y escriba JSON atómico; en HA, integración Bluetooth/BTHome pasiva o sensores REST sobre ese JSON. Planificar la migración (HA en NAS) y el consumo futuro (p.ej. análisis de energía).
8. **Recuperación**: el binario original descargado permite reflashear con el mismo procedimiento OTA; mantenerlo en backups con checksum.

## Diagnóstico del stack Bluetooth en Windows (lecciones reales)

- **Entrada zombi de emparejamiento**: una entrada BLE fantasma en "Añadir un dispositivo" puede bloquear la detección de un sensor ya flasheado. Reparación: Configuración > Bluetooth > tres puntos de la entrada > Quitar dispositivo (sin admin, sin reiniciar). Ciclar el adaptador BT por sí solo NO lo resuelve.
- **Test discriminante**: si el móvil ve la publicidad (ADV) del sensor y el PC no, el fallo está en el stack/adaptador del PC, no en el sensor.
- **Descartar pila débil** cambiando la pila antes de culpar al hardware.
- **Watcher WinRT** (`winsdk` BluetoothLEAdvertisementWatcher): distingue "el adaptador no escanea nada" (problema de driver/adaptador) de "escanea pero no conecta" (problema de conexión GATT).
- **TimeoutError sistemático en conexiones GATT** con ADV visible por terceros: sospechar el adaptador USB (dongles baratos). Pruebas de limpieza: `pnputil`, claves BTHLE/BTHPORT. Opciones: dongle BLE alternativo (~10 €), habilitar el BT interno si está deshabilitado (ProblemCode 22), o puente móvil.
- **Issue upstream**: pvvx/ATC_MiThermometer#547, #559, #290 recogen fallos similares de conectividad en Windows; comprobar antes de inventar diagnóstico.

## Puente de emergencia: móvil Android + adb + CDP

Cuando el PC no puede conectarse al sensor, un móvil con Chrome puede actuar como puente Web Bluetooth controlado por script:

1. Activar depuración USB en el móvil y permitir la depuración de este equipo.
2. `adb forward tcp:9222 localabstract:chrome_devtools_remote` (Chrome expone su socket DevTools sin flag extra).
3. Abrir atc-toolkit o TelinkMiFlasher en el móvil vía `adb shell am start` con la URL.
4. Controlar la página por CDP (`websocket.create_connection(..., suppress_origin=True)`; `PYTHONIOENCODING=utf-8` en Windows).
5. Exportar datos leyendo IndexedDB directamente (evita el share sheet de Android).

Límites: el móvil debe estar junto al sensor durante la operación; no sustituye a un adaptador fijo si se quiere automatización continua (evaluar proxy ESP32 con bluetooth_proxy de ESPHome en el futuro).

## Consumo de batería y publicidad

El firmware PVVX con BTHome announce periódico consume más que el firmware original pero permite log autónomo de ~60 días con `logEvery=30`. Compromiso: frecuencia de anuncio vs autonomía. La pila CR2032 dura meses con configuraciones conservadoras; cambiarla al primer aviso de batería baja y antes de cualquier flasheo.

## Referencias

- Firmware y flasheo: https://github.com/pvvx/ATC_MiThermometer (releases, utils/ble_ota.py), https://pvvx.github.io/ATC_MiThermometer/TelinkMiFlasher.html, https://pvvx.github.io/ATC_MiThermometer/GraphMemo.html, fork https://github.com/atc1441/ATC_MiThermometer
- Gestión y CLI: https://github.com/adam-nemeth/atc-toolkit (web app y CLI), paquete PyPI atc-mi-interface
- Histórico con firmware original: https://github.com/keks51/lywsd03mmc-client (`lywsd03mmc2csv`), https://github.com/uduncanu/lywsd03mmc
- BLE en Python: https://github.com/hbldh/bleak
- Integración: https://bthome.io/, integración BTHome y Bluetooth de Home Assistant, https://esphome.io/components/bluetooth_proxy/
- Nube Xiaomi (si se requiere histórico en la nube): PiotrMachowski/Xiaomi-cloud-tokens-extractor, XiaoMi/ha_xiaomi_home
