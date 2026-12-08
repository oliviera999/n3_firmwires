"""File locale bornée des mesures non envoyées (erreur réseau, 5xx, 429).

Une ligne JSON par mesure : {"t": heure de lecture (measured_at), "f": champs de données NON
signés, "s": horloge synchronisée à la lecture}.
Les mesures sont signées au moment de chaque envoi (fenêtre serveur ±300 s).
Le fichier n'est réécrit que lorsqu'il change (pas d'usure de la carte SD en temps normal).
"""

from __future__ import annotations

import json
import os
import time


class Store:
    def __init__(self, path: str, max_age_s: int = 86000, max_items: int = 1500):
        self.path, self.max_age_s, self.max_items = path, max_age_s, max_items
        self.items: list[dict] = []
        self._load()

    def _load(self) -> None:
        try:
            with open(self.path) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        item = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(item, dict) and isinstance(item.get("f"), dict):
                        self.items.append(item)
        except FileNotFoundError:
            pass
        self.prune(save=False)

    def _save(self) -> None:
        if not self.items:
            try:
                os.remove(self.path)
            except FileNotFoundError:
                pass
            return
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            for item in self.items:
                f.write(json.dumps(item, separators=(",", ":")) + "\n")
        os.replace(tmp, self.path)

    def prune(self, now: float | None = None, save: bool = True) -> int:
        now = time.time() if now is None else now
        before = len(self.items)
        self.items = [i for i in self.items if now - i.get("t", 0) <= self.max_age_s]
        if len(self.items) > self.max_items:
            self.items = self.items[-self.max_items:]
        dropped = before - len(self.items)
        if dropped and save:
            self._save()
        return dropped

    def push(self, fields: dict[str, str], t: float | None = None, synced: bool = True) -> None:
        """t = heure de la lecture (measured_at) ; synced=False : horloge non synchronisée à la
        lecture, la mesure sera renvoyée SANS measured_at."""
        t = time.time() if t is None else t
        self.items.append({"t": int(t), "f": fields, "s": bool(synced)})
        self.prune(now=t, save=False)
        self._save()

    def peek(self) -> dict | None:
        return self.items[0] if self.items else None

    def pop(self) -> None:
        if self.items:
            self.items.pop(0)
            self._save()

    def __len__(self) -> int:
        return len(self.items)
