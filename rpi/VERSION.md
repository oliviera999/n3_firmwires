# rpi — historique des versions

| Version | Date | Changements |
|---|---|---|
| 1.1.0 | 2026-12-08 | Serveur 6.67.0 (API_RPI.md § 6) : champ `device` (DEVICE_FIELD=device par défaut, nom de machine vérifié `^[A-Za-z0-9-]{1,30}$` au démarrage, arrêt code 78 sinon) et `measured_at` (heure de lecture, gardée dans la file et lors des renvois re-signés, omis si l'horloge n'était pas synchronisée). File plafonnée à 86000 s, purge avant renvoi. Option `--replay-test N`. 13 tests ajoutés (42). |
| 1.0.0 | 2026-12-08 | Première version : BME280 (moyenne de 3 lectures, BMP280 toléré), diagnostics (TempCpu, ChargeCpu, Rssi hors Ethernet, I2cErreurs, Uptime), double signature HMAC (corps + en-têtes X-Sig-*, nonce optionnel), file locale 24 h re-signée, MQTT + découverte Home Assistant optionnels, service systemd non root, `install.sh`. Contrat n3_serveur `docs/API_RPI.md` (≥ 6.66.0). |
