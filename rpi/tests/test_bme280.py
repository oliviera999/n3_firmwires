"""Compensation BME280 : exemple de la fiche technique Bosch (BST-BMP280-DS001 § 3.12, mêmes
formules que le BME280) : T = 25,08 °C et P = 100653,27 Pa pour ces coefficients et valeurs brutes.
"""

import unittest

from n3_rpi import bme280

T = (27504, 26435, -1000)
P = (36477, -10685, 3024, 2855, 140, -7, 15500, -14600, 6000)


class TestCompensation(unittest.TestCase):
    def test_exemple_fiche_bosch(self):
        cal = bme280.Calibration(T, P, None)
        out = bme280.compensate(cal, adc_t=519888, adc_p=415148, adc_h=None)
        self.assertAlmostEqual(out["temperature"], 25.08, places=2)
        self.assertAlmostEqual(out["pressure"], 1006.5327, places=3)   # hPa
        self.assertNotIn("humidity", out)

    def test_humidite_bornee(self):
        cal = bme280.Calibration(T, P, (75, 362, 0, 312, 50, 30))
        out = bme280.compensate(cal, 519888, 415148, 0)
        self.assertGreaterEqual(out["humidity"], 0.0)
        out = bme280.compensate(cal, 519888, 415148, 65535)
        self.assertLessEqual(out["humidity"], 100.0)


class FakeBus:
    """Bus I²C simulé : registres d'un BME280 calibré avec l'exemple Bosch."""

    def __init__(self, chip=0x60, fail_reads=0):
        self.chip, self.fail_reads = chip, fail_reads
        regs = {0xD0: chip, 0xF3: 0}
        raw = []
        for v in (T[0], T[1], T[2]) + P:
            v &= 0xFFFF
            raw += [v & 0xFF, v >> 8]
        raw += [0, 75]                                   # 0xA0 (réservé), 0xA1 = H1
        for i, b in enumerate(raw):
            regs[0x88 + i] = b
        for i, b in enumerate([0x6A, 0x01, 0x00, 0x13, 0x22, 0x03, 0x1E]):   # H2..H6
            regs[0xE1 + i] = b
        # 0xF7.. : pression 415148, température 519888, humidité 0x6000
        adc_p, adc_t = 415148, 519888
        for i, b in enumerate([adc_p >> 12, (adc_p >> 4) & 0xFF, (adc_p & 0xF) << 4,
                               adc_t >> 12, (adc_t >> 4) & 0xFF, (adc_t & 0xF) << 4, 0x60, 0x00]):
            regs[0xF7 + i] = b
        self.regs = regs

    def read_byte_data(self, addr, reg):
        if addr != 0x76:
            raise OSError("pas de capteur")
        return self.regs[reg]

    def read_i2c_block_data(self, addr, reg, n):
        if addr != 0x76:
            raise OSError("pas de capteur")
        if reg == 0xF7 and self.fail_reads:
            self.fail_reads -= 1
            raise OSError("NACK")
        return [self.regs.get(reg + i, 0) for i in range(n)]

    def write_byte_data(self, addr, reg, value):
        if addr != 0x76:
            raise OSError("pas de capteur")


class TestCapteur(unittest.TestCase):
    def test_detection_et_lecture(self):
        s = bme280.find_sensor(FakeBus())
        self.assertIsNotNone(s)
        self.assertEqual((s.address, s.model), (0x76, "BME280"))
        out = s.read()
        self.assertAlmostEqual(out["temperature"], 25.08, places=2)
        self.assertIn("humidity", out)

    def test_bmp280_sans_humidite(self):
        s = bme280.find_sensor(FakeBus(chip=0x58))
        self.assertEqual(s.model, "BMP280")
        self.assertNotIn("humidity", s.read())

    def test_absent(self):
        class Vide:
            def read_byte_data(self, *a):
                raise OSError("NACK")
        self.assertIsNone(bme280.find_sensor(Vide()))


if __name__ == "__main__":
    unittest.main()
