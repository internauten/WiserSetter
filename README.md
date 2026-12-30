# Wiser by Feller Property Setter

English | [Deutsch](README.de.md)

An application that fetches all devices and channels and writes the current input settings to a table (CSV). In a second step, it reads this table and applies the values it contains.

## Documentation

- [Wiser by Feller API documentation](https://feller-ag.github.io/wiser-api/) (version used: 6.0.51)
- [API repository on GitHub](https://github.com/Feller-AG/wiser-api)

## How it works

Export (write the table):

1. Get all devices (`GET /api/devices`)
2. For each device, get the config (`GET /api/devices/{device_id}/config`)
3. Discard the config again (`DELETE /api/devices/config/{config_id}`)

Apply (apply the table), for each device in the table:

1. Get the config (`GET /api/devices/{device_id}/config`)
2. For each changed channel (input), set color and brightness (`PATCH /api/devices/config/{config_id}/inputs/{channel}`)
3. Apply the config (`PUT /api/devices/config/{config_id}`) or, if nothing changed or an error occurred, discard it (`DELETE /api/devices/config/{config_id}`)

## Authorization

Every request has an `Authorization` header. Its value consists of the text `Bearer` and the user ID. The manual explains how to obtain the user ID.

`Authorization: Bearer {userid}`

## Get all devices

Request:

`GET http://{wiser_ip}/api/devices`

No body.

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

## Get the config ID and channels of a device

Request:

`GET http://{wiser_ip}/api/devices/{device_id}/config`

Note: This request puts the device into configuration mode until the config is applied or discarded.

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

## Get the current configuration of an input channel

Request:

`GET http://{wiser_ip}/api/devices/config/{config_id}/inputs/{channel}`

`{channel}` is the position in the `inputs` list, starting at 0.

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

## Set color and brightness of an input channel

Request:

`PATCH http://{wiser_ip}/api/devices/config/{config_id}/inputs/{channel}`

With the body:

```JSON
{
    "color": "#00ff00",
    "foreground_bri": 80,
    "background_bri": 20
}
```

The response contains the new configuration of the input, in the same format as when getting it.

### Color rule

With the `--preset` option, color and brightness are determined by the `sub_type`:

| sub_type | Color name | color | foreground_bri | background_bri |
|---|---|---|---|---|
| `toggle` | white | `#ffffff` | 80 | 20 |
| `scene` | red | `#ff0000` | 80 | 20 |
| `up down` | green | `#00ff00` | 80 | 20 |

## Finish the config of a device

Apply, no body:

`PUT http://{wiser_ip}/api/devices/config/{config_id}`

Discard, no body:

`DELETE http://{wiser_ip}/api/devices/config/{config_id}`

## Usage

Requires Python 3, no additional packages.

Set the credentials:

```PowerShell
$env:WISER_HOST = "192.168.1.50"
$env:WISER_TOKEN = "{userid}"   # without "Bearer"
```

Write the table, either with the current values or with the color rule:

```PowerShell
python wiser_setter.py export            # current values
python wiser_setter.py export --preset   # color rule
```

Then, if needed, edit the `color`, `foreground_bri` and `background_bri` columns in `inputs.csv` and apply the table:

```PowerShell
python wiser_setter.py apply --dry-run   # only shows the changes
python wiser_setter.py apply             # sets the values
```

The export does not change any values on the devices. It only overwrites an existing table with `--force`. Use `--file` to specify a file other than `inputs.csv`, for example to back up the current values first.

With `--preset`, inputs with any other `sub_type` keep their current values and are reported.

Empty cells and deleted rows leave the values on the device unchanged. The program's messages are in German.

## License

[MIT](LICENSE), Copyright (c) 2026 die.internauten.ch GmbH
