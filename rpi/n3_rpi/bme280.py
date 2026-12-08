"""Lecture d'un BME280 (ou BMP280) en I²C, mode forcé, suréchantillonnage x1.

Formules de compensation en virgule flottante : fiche technique Bosch BST-BME280-DS002,
§ 8.1 « Compensation formulas in double precision floating point ». Réécrites ici (pas de
dépendance à une bibliothèque tierce) ; même calcul que le service bme2mqtt historique du Pi.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

CHIP_BME280 = 0x60
CHIP_BMP280 = 0x58
ADDRESSES = (0x76, 0x77)


def _s16(v: int) -> int:
    return v - 65536 if v > 32767 else v


def _s8(v: int) -> int:
    return v - 256 if v > 127 else v


@dataclass(frozen=True)
class Calibration:
    T: tuple[int, int, int]
    P: tuple[int, ...]           # P1..P9
    H: tuple[int, int, int, int, int, int] | None  # H1..H6, None pour un BMP280


def parse_calibration(block_88: list[int], block_e1: list[int] | None) -> Calibration:
    """block_88 : 26 octets lus à partir de 0x88 ; block_e1 : 7 octets à partir de 0xE1 (BME280)."""
    c = block_88
    w = lambda i: c[i] | (c[i + 1] << 8)  # noqa: E731
    T = (w(0), _s16(w(2)), _s16(w(4)))
    P = (w(6),) + tuple(_s16(w(i)) for i in range(8, 24, 2))
    H = None
    if block_e1 is not None:
        e = block_e1
        H = (
            c[25],
            _s16(e[0] | (e[1] << 8)),
            e[2],
            (_s8(e[3]) << 4) | (e[4] & 0x0F),
            (_s8(e[5]) << 4) | (e[4] >> 4),
            _s8(e[6]),
        )
    return Calibration(T, P, H)


def compensate(cal: Calibration, adc_t: int, adc_p: int, adc_h: int | None) -> dict[str, float]:
    """Renvoie {'temperature' °C, 'pressure' hPa, ['humidity' %]} à partir des valeurs brutes."""
    T1, T2, T3 = cal.T
    v1 = (adc_t / 16384.0 - T1 / 1024.0) * T2
    v2 = ((adc_t / 131072.0 - T1 / 8192.0) ** 2) * T3
    t_fine = v1 + v2
    out: dict[str, float] = {"temperature": t_fine / 5120.0}

    P1, P2, P3, P4, P5, P6, P7, P8, P9 = cal.P
    v1 = t_fine / 2.0 - 64000.0
    v2 = v1 * v1 * P6 / 32768.0 + v1 * P5 * 2.0
    v2 = v2 / 4.0 + P4 * 65536.0
    v1 = (P3 * v1 * v1 / 524288.0 + P2 * v1) / 524288.0
    v1 = (1.0 + v1 / 32768.0) * P1
    if v1 != 0:
        p = 1048576.0 - adc_p
        p = (p - v2 / 4096.0) * 6250.0 / v1
        p += (P9 * p * p / 2147483648.0 + p * P8 / 32768.0 + P7) / 16.0
        out["pressure"] = p / 100.0

    if cal.H is not None and adc_h is not None:
        H1, H2, H3, H4, H5, H6 = cal.H
        h = t_fine - 76800.0
        h = (adc_h - (H4 * 64.0 + H5 / 16384.0 * h)) * (
            H2 / 65536.0 * (1.0 + H6 / 67108864.0 * h * (1.0 + H3 / 67108864.0 * h)))
        h *= 1.0 - H1 * h / 524288.0
        out["humidity"] = min(max(h, 0.0), 100.0)
    return out


class BME280:
    """Capteur sur un bus I²C ouvert (objet type smbus2.SMBus)."""

    def __init__(self, bus, address: int):
        self.bus, self.address = bus, address
        self.chip = bus.read_byte_data(address, 0xD0)
        if self.chip not in (CHIP_BME280, CHIP_BMP280):
            raise OSError(f"puce inconnue 0x{self.chip:02x} en 0x{address:02x}")
        self.has_humidity = self.chip == CHIP_BME280
        block_e1 = bus.read_i2c_block_data(address, 0xE1, 7) if self.has_humidity else None
        self.cal = parse_calibration(bus.read_i2c_block_data(address, 0x88, 26), block_e1)

    @property
    def model(self) -> str:
        return "BME280" if self.has_humidity else "BMP280"

    def read(self) -> dict[str, float]:
        b, a = self.bus, self.address
        if self.has_humidity:
            b.write_byte_data(a, 0xF2, 0x01)          # humidité x1 (avant ctrl_meas)
        b.write_byte_data(a, 0xF4, 0x25)              # T x1, P x1, mode forcé
        for _ in range(50):                           # mesure ≈ 10 ms
            time.sleep(0.01)
            if not b.read_byte_data(a, 0xF3) & 0x08:
                break
        else:
            raise OSError("mesure BME280 jamais terminée")
        d = b.read_i2c_block_data(a, 0xF7, 8)
        adc_p = (d[0] << 12) | (d[1] << 4) | (d[2] >> 4)
        adc_t = (d[3] << 12) | (d[4] << 4) | (d[5] >> 4)
        adc_h = (d[6] << 8) | d[7] if self.has_humidity else None
        if adc_t == 0x80000 or adc_p == 0x80000:      # valeur « pas de mesure » du capteur
            raise OSError("BME280 : valeur brute invalide (0x80000)")
        return compensate(self.cal, adc_t, adc_p, adc_h)


def find_sensor(bus, address: int | None = None) -> BME280 | None:
    for addr in ((address,) if address else ADDRESSES):
        try:
            return BME280(bus, addr)
        except OSError:
            continue
    return None
