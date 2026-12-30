# Wiser by Feller Property Setter

[English](README.md) | Deutsch

Eine Anwendung, die alle Devices und Channels holt und die aktuellen Einstellungen der Inputs in eine Tabelle (CSV) schreibt. In einem zweiten Schritt liest das Programm diese Tabelle und setzt die dort eingetragenen Werte.

## Dokumentation

- [Wiser by Feller API-Dokumentation](https://feller-ag.github.io/wiser-api/) (verwendet: Version 6.0.51)
- [GitHub-Repository der API](https://github.com/Feller-AG/wiser-api)

## Grober Ablauf

Export (Tabelle schreiben):

1. Alle Devices holen (`GET /api/devices`)
2. Je Device die Config holen (`GET /api/devices/{device_id}/config`)
3. Config wieder verwerfen (`DELETE /api/devices/config/{config_id}`)

Apply (Tabelle anwenden), je Device in der Tabelle:

1. Config holen (`GET /api/devices/{device_id}/config`)
2. Je geändertem Channel (Input) Farbe und Helligkeit setzen (`PATCH /api/devices/config/{config_id}/inputs/{channel}`)
3. Config anwenden (`PUT /api/devices/config/{config_id}`) oder, wenn nichts geändert wurde oder ein Fehler auftrat, verwerfen (`DELETE /api/devices/config/{config_id}`)

## Autorisierung

Jeder Request hat einen `Authorization`-Header. Dessen Wert besteht aus dem Text `Bearer` und der User ID. Wie diese erhältlich ist, steht im Manual.

`Authorization: Bearer {userid}`

## Alle Devices holen

Request:

`GET http://{wiser_ip}/api/devices`

Ohne Body.

Response:

```JSON
{
    "data": [
        {
            "id": "0000d025",
            "last_seen": 207,
            "a": {
                "hw_id": "0x1301",
                "fw_version": "0x10100712",
                "fw_id": "0x0300",
                "address": "0x0000d025"
            },
            "c": {
                "hw_id": "0x8443",
                "fw_version": "0x10102906",
                "fw_id": "0x8402",
                "cmd_matrix": "0x0021"
            }
        },
        {
            "id": "0000bb10",
            "last_seen": 206,
            "a": {
                "hw_id": "0x0030",
                "fw_version": "0x10100712",
                "fw_id": "0x0100",
                "address": "0x0000bb10"
            },
            "c": {
                "hw_id": "0x8443",
                "fw_version": "0x10102906",
                "fw_id": "0x8402",
                "cmd_matrix": "0x0040"
            }
        }
    ],
    "status": "success"
}
```

## Je Device die Config ID und die Channels holen

Request:

`GET http://{wiser_ip}/api/devices/{device_id}/config`

Achtung: Dieser Request versetzt das Device in den Konfigurationsmodus, bis die Config angewendet oder verworfen wird.

Response:

```JSON
{
    "data": {
        "id": 1425911962448660,
        "inputs": [
            {
                "color": "#ffffff",
                "sub_type": "toggle",
                "foreground_bri": 13,
                "type": "button",
                "background_bri": 7
            },
            {
                "color": "#000000",
                "sub_type": "toggle",
                "foreground_bri": 0,
                "type": "button",
                "background_bri": 0
            }
        ],
        "outputs": [
            {
                "sub_type": "",
                "type": "onoff",
                "load": 7,
                "delay_ms": 200,
                "delayed_off": false
            },
            {
                "sub_type": "",
                "type": "onoff",
                "load": 8,
                "delay_ms": 200,
                "delayed_off": false
            }
        ],
        "design": {
            "color": 61,
            "name": "standard_due"
        }
    },
    "status": "success"
}
```

## Je Input Channel die aktuelle Konfiguration holen

Request:

`GET http://{wiser_ip}/api/devices/config/{config_id}/inputs/{channel}`

`{channel}` ist die Position in der Liste `inputs`, beginnend bei 0.

Response:

```JSON
{
    "data": {
        "color": "#ffffff",
        "sub_type": "toggle",
        "foreground_bri": 13,
        "type": "button",
        "background_bri": 7
    },
    "status": "success"
}
```

## Je Input Channel Farbe und Helligkeit setzen

Request:

`PATCH http://{wiser_ip}/api/devices/config/{config_id}/inputs/{channel}`

Mit dem Body:

```JSON
{
    "color": "#00ff00",
    "foreground_bri": 80,
    "background_bri": 20
}
```

Die Response enthält die neue Konfiguration des Inputs, wie beim Holen.

### Farbregel

Mit der Option `--preset` werden Farbe und Helligkeit anhand des `sub_type` festgelegt:

| sub_type | Farbe | color | foreground_bri | background_bri |
|---|---|---|---|---|
| `toggle` | weiss | `#ffffff` | 80 | 20 |
| `scene` | rot | `#ff0000` | 80 | 20 |
| `up down` | grün | `#00ff00` | 80 | 20 |

## Je Device die Config abschliessen

Anwenden, ohne Body:

`PUT http://{wiser_ip}/api/devices/config/{config_id}`

Verwerfen, ohne Body:

`DELETE http://{wiser_ip}/api/devices/config/{config_id}`

## Verwendung

Benötigt Python 3, keine weiteren Pakete.

Zugangsdaten setzen:

```PowerShell
$env:WISER_HOST = "192.168.1.50"
$env:WISER_TOKEN = "{userid}"   # ohne "Bearer"
```

Tabelle schreiben, entweder mit den aktuellen Werten oder mit der Farbregel:

```PowerShell
python wiser_setter.py export            # aktuelle Werte
python wiser_setter.py export --preset   # Farbregel
```

Danach bei Bedarf in `inputs.csv` die Spalten `color`, `foreground_bri` und `background_bri` bearbeiten und die Tabelle anwenden:

```PowerShell
python wiser_setter.py apply --dry-run   # zeigt nur die Änderungen
python wiser_setter.py apply             # setzt die Werte
```

Der Export ändert keine Werte auf den Devices. Eine bestehende Tabelle überschreibt er nur mit `--force`. Mit `--file` lässt sich eine andere Datei als `inputs.csv` angeben, zum Beispiel um die aktuellen Werte vorher zu sichern.

Mit `--preset` behalten Inputs mit einem anderen `sub_type` ihre aktuellen Werte und werden gemeldet.

Leere Zellen und gelöschte Zeilen bleiben auf dem Device unverändert.

## Lizenz

[MIT](LICENSE), Copyright (c) 2026 die.internauten.ch GmbH
