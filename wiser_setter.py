"""Liest und setzt die Tastenbeleuchtung (inputs) aller Wiser-by-Feller-Devices.

    python wiser_setter.py export    aktuelle Werte in eine CSV-Tabelle schreiben
    python wiser_setter.py apply     Werte aus der CSV-Tabelle auf die Devices setzen
"""

import argparse
import csv
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

EDITABLE = ("color", "foreground_bri", "background_bri")
COLUMNS = ("device_id", "channel", "type", "sub_type", *EDITABLE)

# Farbregel für "export --preset": Farbe je sub_type, Helligkeit immer gleich.
PRESET_COLORS = {"toggle": "#ffffff", "scene": "#ff0000", "up down": "#00ff00"}
PRESET_BRIGHTNESS = {"foreground_bri": 80, "background_bri": 20}


class WiserError(Exception):
    pass


class WiserClient:
    def __init__(self, host, token, timeout=15):
        if "://" not in host:
            host = "http://" + host
        self.base = host.rstrip("/") + "/api"
        self.token = token
        self.timeout = timeout

    def _request(self, method, path, body=None):
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base + path, data, headers, method=method)
        where = f"{method} {path}"
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                result = json.load(response)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace").strip()
            raise WiserError(f"{where}: HTTP {e.code} {detail}") from e
        except (OSError, ValueError) as e:
            raise WiserError(f"{where}: {e}") from e
        if not isinstance(result, dict) or result.get("status") != "success":
            raise WiserError(f"{where}: {result}")
        return result.get("data")

    def devices(self):
        return self._request("GET", "/devices")

    def open_config(self, device_id):
        """Holt eine neue Config. Das Device ist danach im Konfigurationsmodus,
        bis die Config angewendet oder verworfen wird."""
        return self._request("GET", f"/devices/{device_id}/config")

    def get_input(self, config_id, channel):
        return self._request("GET", f"/devices/config/{config_id}/inputs/{channel}")

    def set_input(self, config_id, channel, values):
        return self._request("PATCH", f"/devices/config/{config_id}/inputs/{channel}", values)

    def apply_config(self, config_id):
        self._request("PUT", f"/devices/config/{config_id}")

    def discard_config(self, config_id):
        self._request("DELETE", f"/devices/config/{config_id}")


def discard_quietly(client, device_id, config_id):
    try:
        client.discard_config(config_id)
    except WiserError as e:
        print(f"{device_id}: WARNUNG, Config nicht verworfen: {e}", file=sys.stderr)


def preset_values(values):
    """Werte gemäss Farbregel, oder None bei unbekanntem sub_type."""
    color = PRESET_COLORS.get(values.get("sub_type"))
    return {"color": color, **PRESET_BRIGHTNESS} if color else None


def export_table(client, path, preset=False):
    rows, errors = [], 0
    for device in client.devices():
        device_id = device["id"]
        try:
            config = client.open_config(device_id)
        except WiserError as e:
            print(f"{device_id}: FEHLER {e}", file=sys.stderr)
            errors += 1
            continue
        discard_quietly(client, device_id, config["id"])
        inputs = config.get("inputs") or []
        for channel, values in enumerate(inputs):
            if preset:
                target = preset_values(values)
                if target:
                    values = {**values, **target}
                else:
                    print(f"{device_id} channel {channel}: keine Farbregel für sub_type "
                          f"'{values.get('sub_type')}', aktuelle Werte übernommen",
                          file=sys.stderr)
            rows.append({"device_id": device_id, "channel": channel, **values})
        print(f"{device_id}: {len(inputs)} Input(s)")

    # Strichpunkt und BOM, damit Excel (de-CH) die Datei direkt richtig öffnet.
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, COLUMNS, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} Zeile(n) nach {path} geschrieben")
    return errors


def parse_row(row):
    """Prüft eine Tabellenzeile. Leere Zellen bedeuten: Wert nicht ändern."""
    cell = {k: (row.get(k) or "").strip() for k in COLUMNS}

    # Excel entfernt führende Nullen, deshalb wieder auf 8 Stellen auffüllen.
    device_id = cell["device_id"].lower().zfill(8)
    if not re.fullmatch(r"[0-9a-f]{8}", device_id) or not cell["device_id"]:
        raise ValueError(f"ungültige device_id '{cell['device_id']}'")
    if not re.fullmatch(r"[0-9]+", cell["channel"]):
        raise ValueError(f"ungültiger channel '{cell['channel']}'")

    values = {}
    if cell["color"]:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", cell["color"]):
            raise ValueError(f"color '{cell['color']}' ist nicht im Format #rrggbb")
        values["color"] = cell["color"].lower()
    for key in ("foreground_bri", "background_bri"):
        if cell[key]:
            if not re.fullmatch(r"[0-9]+", cell[key]) or int(cell[key]) > 100:
                raise ValueError(f"{key} '{cell[key]}' ist nicht 0-100")
            values[key] = int(cell[key])
    return device_id, int(cell["channel"]), values


def read_table(path):
    """Liefert {device_id: {channel: werte}}; bricht bei jedem Fehler ganz ab."""
    table, errors = {}, []
    with open(path, newline="", encoding="utf-8-sig") as f:
        header = f.readline()
        f.seek(0)
        reader = csv.DictReader(f, delimiter=";" if ";" in header else ",")
        missing = {"device_id", "channel", *EDITABLE} - set(reader.fieldnames or ())
        if missing:
            raise WiserError(f"{path}: Spalten fehlen: {', '.join(sorted(missing))}")
        for row in reader:
            try:
                device_id, channel, values = parse_row(row)
                channels = table.setdefault(device_id, {})
                if channel in channels:
                    raise ValueError(f"{device_id} channel {channel} kommt mehrfach vor")
                channels[channel] = values
            except ValueError as e:
                errors.append(f"{path}, Zeile {reader.line_num}: {e}")
    if errors:
        raise WiserError("\n".join(errors))
    return table


def normalized(values):
    result = {k: values[k] for k in EDITABLE if values.get(k) is not None}
    if "color" in result:
        result["color"] = result["color"].lower()
    return result


def apply_device(client, device_id, channels, dry_run):
    config = client.open_config(device_id)
    config_id = config["id"]
    applied = False
    try:
        inputs = config.get("inputs") or []
        changed = False
        for channel, wanted in sorted(channels.items()):
            if channel >= len(inputs):
                raise WiserError(f"channel {channel} existiert nicht ({len(inputs)} Inputs)")
            current = normalized(inputs[channel])
            diff = {k: v for k, v in wanted.items() if current.get(k) != v}
            if not diff:
                continue
            changed = True
            text = ", ".join(f"{k} {current.get(k)} -> {v}" for k, v in diff.items())
            print(f"{device_id} channel {channel}: {text}")
            # Schutz gegen eine andere Kanalzählung als die Position in der Liste.
            if normalized(client.get_input(config_id, channel)) != current:
                raise WiserError(f"channel {channel} passt nicht zur Position in der Config")
            if dry_run:
                continue
            target = {**current, **wanted}
            result = normalized(client.set_input(config_id, channel, target) or {})
            for key in diff:
                if result.get(key) != target[key]:
                    print(f"{device_id} channel {channel}: WARNUNG, {key} ist laut Gateway "
                          f"{result.get(key)} statt {target[key]}", file=sys.stderr)
        if changed and not dry_run:
            client.apply_config(config_id)
            applied = True
            print(f"{device_id}: angewendet")
        elif not changed:
            print(f"{device_id}: unverändert")
    finally:
        if not applied:
            discard_quietly(client, device_id, config_id)


def apply_table(client, path, dry_run):
    errors = 0
    for device_id, channels in read_table(path).items():
        try:
            apply_device(client, device_id, channels, dry_run)
        except WiserError as e:
            print(f"{device_id}: FEHLER {e}", file=sys.stderr)
            errors += 1
    if dry_run:
        print("Testlauf, es wurde nichts geändert")
    return errors


def main():
    parser = argparse.ArgumentParser(
        description="Tastenbeleuchtung von Wiser-by-Feller-Devices lesen und setzen")
    parser.add_argument("command", choices=("export", "apply"))
    parser.add_argument("--host", default=os.environ.get("WISER_HOST"),
                        help="IP des Wiser Gateways (oder Umgebungsvariable WISER_HOST)")
    parser.add_argument("--token", default=os.environ.get("WISER_TOKEN"),
                        help="User ID ohne 'Bearer' (oder Umgebungsvariable WISER_TOKEN)")
    parser.add_argument("--file", type=Path, default=Path("inputs.csv"),
                        help="CSV-Tabelle (Standard: inputs.csv)")
    parser.add_argument("--dry-run", action="store_true",
                        help="apply: Änderungen nur anzeigen")
    parser.add_argument("--force", action="store_true",
                        help="export: bestehende Tabelle überschreiben")
    parser.add_argument("--preset", action="store_true",
                        help="export: statt der aktuellen Werte die Farbregel eintragen "
                             "(toggle weiss, scene rot, up down grün, Helligkeit 80/20)")
    args = parser.parse_args()
    if args.preset and args.command != "export":
        parser.error("--preset gilt nur für export")
    if not args.host or not args.token:
        parser.error("--host und --token (oder WISER_HOST und WISER_TOKEN) sind nötig")

    client = WiserClient(args.host, args.token)
    try:
        if args.command == "export":
            if args.file.exists() and not args.force:
                raise WiserError(f"{args.file} existiert bereits (--force zum Überschreiben)")
            errors = export_table(client, args.file, args.preset)
        else:
            errors = apply_table(client, args.file, args.dry_run)
    except (WiserError, OSError) as e:
        print(f"FEHLER: {e}", file=sys.stderr)
        return 1
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
