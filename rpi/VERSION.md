# rpi — historique des versions

| Version | Date | Changements |
|---|---|---|
| 1.0.0 | 2026-12-08 | Première version : BME280 (moyenne de 3 lectures, BMP280 toléré), diagnostics (TempCpu, ChargeCpu, Rssi hors Ethernet, I2cErreurs, Uptime), double signature HMAC (corps + en-têtes X-Sig-*, nonce optionnel), file locale 24 h re-signée, MQTT + découverte Home Assistant optionnels, service systemd non root, `install.sh`. Contrat n3_serveur `docs/API_RPI.md` (≥ 6.66.0). |
