"""Diagnostics du Raspberry Pi (champs TempCpu, ChargeCpu, Rssi, Uptime du contrat).

Chaque fonction renvoie None si la valeur n'a pas pu être mesurée : le champ est alors omis
(le contrat interdit d'envoyer un 0 par défaut).
"""

from __future__ import annotations

import os


def cpu_temperature(path: str = "/sys/class/thermal/thermal_zone0/temp") -> float | None:
    try:
        with open(path) as f:
            return int(f.read().strip()) / 1000.0
    except (OSError, ValueError):
        return None


def load_1min() -> float | None:
    try:
        return os.getloadavg()[0]
    except OSError:
        return None


def uptime_seconds(path: str = "/proc/uptime") -> int | None:
    try:
        with open(path) as f:
            return int(float(f.read().split()[0]))
    except (OSError, ValueError, IndexError):
        return None


def default_route_interface(route_text: str) -> str | None:
    """Interface de la route par défaut de plus faible métrique (contenu de /proc/net/route)."""
    best: tuple[int, str] | None = None
    for line in route_text.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 8 or parts[1] != "00000000" or parts[7] != "00000000":
            continue
        try:
            metric = int(parts[6])
        except ValueError:
            continue
        if best is None or metric < best[0]:
            best = (metric, parts[0])
    return best[1] if best else None


def wireless_levels(wireless_text: str) -> dict[str, int]:
    """{interface: niveau dBm} depuis /proc/net/wireless."""
    out: dict[str, int] = {}
    for line in wireless_text.splitlines()[2:]:
        if ":" not in line:
            continue
        name, rest = line.split(":", 1)
        parts = rest.split()
        if len(parts) >= 3:
            try:
                level = int(float(parts[2].rstrip(".")))
            except ValueError:
                continue
            if level < 0:              # dBm ; une valeur positive = format « qualité », ignorée
                out[name.strip()] = level
    return out


def wifi_rssi(route_path: str = "/proc/net/route", wireless_path: str = "/proc/net/wireless") -> int | None:
    """RSSI de l'interface qui porte réellement le trafic ; None en Ethernet (champ omis)."""
    try:
        with open(route_path) as f:
            iface = default_route_interface(f.read())
        with open(wireless_path) as f:
            levels = wireless_levels(f.read())
    except OSError:
        return None
    return levels.get(iface) if iface else None
