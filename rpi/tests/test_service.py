"""Champs envoyés, moyenne des lectures, diagnostics, file locale, configuration."""

import os
import tempfile
import unittest
from unittest import mock

from n3_rpi import __version__, diag, main
from n3_rpi.store import Store


class TestFields(unittest.TestCase):
    cfg = main.Config()

    def test_champs_complets(self):
        f = main.build_fields(self.cfg, {"temperature": 21.456, "humidity": 55.55, "pressure": 1013.257},
                              0, 48.73, 0.123, -58, 86400)
        self.assertEqual(f, {"sensor": "rpi", "version": __version__, "TempAir": "21.46", "Humidite": "55.5",
                             "Pression": "1013.26", "TempCpu": "48.7", "ChargeCpu": "0.12", "Rssi": "-58",
                             "I2cErreurs": "0", "Uptime": "86400"})

    def test_capteur_absent_champs_omis_jamais_zero(self):
        f = main.build_fields(self.cfg, None, 3, None, None, None, None)
        self.assertEqual(f, {"sensor": "rpi", "version": __version__, "I2cErreurs": "3"})

    def test_ethernet_pas_de_rssi(self):
        f = main.build_fields(self.cfg, None, 0, 40.0, 0.1, None, 10)
        self.assertNotIn("Rssi", f)

    def test_identifiant_appareil_optionnel(self):
        cfg = main.Config(device_field="device", device_id="raspN3-f873")
        self.assertEqual(main.build_fields(cfg, None, 0, None, None, None, None)["device"], "raspN3-f873")


class TestMoyenne(unittest.TestCase):
    def test_moyenne_et_echecs(self):
        seq = iter([{"temperature": 20.0}, OSError("x"), {"temperature": 22.0}])

        def read():
            v = next(seq)
            if isinstance(v, Exception):
                raise v
            return v
        avg, err = main.average_readings(read, 3, pause=0)
        self.assertEqual((avg, err), ({"temperature": 21.0}, 1))

    def test_tout_en_echec(self):
        def read():
            raise OSError("NACK")
        self.assertEqual(main.average_readings(read, 3, pause=0), (None, 3))


class TestDiag(unittest.TestCase):
    ROUTE = ("Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\n"
             "eth0\t00000000\t0189A8C0\t0003\t0\t0\t1002\t00000000\n"
             "wlan0\t00000000\t0100A8C0\t0003\t0\t0\t3003\t00000000\n"
             "wlan0\t0000A8C0\t00000000\t0001\t0\t0\t3003\t00FFFFFF\n")
    WIRELESS = ("Inter-| sta-|   Quality        |   Discarded packets\n"
                " face | tus | link level noise |  nwid  crypt   frag\n"
                " wlan0: 0000   52.  -58.  -256        0      0      0\n")

    def test_route_par_defaut(self):
        self.assertEqual(diag.default_route_interface(self.ROUTE), "eth0")

    def test_niveaux_wifi(self):
        self.assertEqual(diag.wireless_levels(self.WIRELESS), {"wlan0": -58})

    def test_rssi_omis_si_trafic_en_ethernet(self):
        with tempfile.TemporaryDirectory() as d:
            r, w = os.path.join(d, "route"), os.path.join(d, "wireless")

            def write(path, text):
                with open(path, "w") as f:
                    f.write(text)
            write(r, self.ROUTE)
            write(w, self.WIRELESS)
            self.assertIsNone(diag.wifi_rssi(r, w))
            write(r, self.ROUTE.replace("1002", "9999"))
            self.assertEqual(diag.wifi_rssi(r, w), -58)


class TestStore(unittest.TestCase):
    def test_file_bornee_et_persistante(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "q.jsonl")
            s = Store(p, max_age_s=100, max_items=3)
            self.assertFalse(os.path.exists(p))          # rien écrit tant que la file est vide
            for i in range(5):
                s.push({"n": str(i)}, t=1000 + i)
            self.assertEqual([i["f"]["n"] for i in s.items], ["2", "3", "4"])
            self.assertEqual(len(Store(p, max_age_s=10**10)), 3)          # rechargée
            self.assertEqual(s.prune(now=1103.5), 2)                      # trop vieilles
            s.pop()
            self.assertEqual(len(s), 0)
            self.assertFalse(os.path.exists(p))


class TestConfig(unittest.TestCase):
    def test_defauts_et_secret_absent(self):
        c = main.Config.from_env({"API_SIG_SECRET": "A_REMPLACER"})
        self.assertEqual((c.url, c.interval, c.sensor, c.nonce_required),
                         ("https://iot.olution.info/rpi-test/post-data", 60, "rpi", False))
        self.assertFalse(c.secret_ok)
        self.assertNotIn("A_REMPLACER", repr(c))                       # jamais affiché

    def test_secret_jamais_dans_repr(self):
        c = main.Config.from_env({"API_SIG_SECRET": "s3cr3t-tres-long", "NONCE_REQUIRED": "true",
                                  "BME_ADDRESS": "0x77"})
        self.assertTrue(c.secret_ok and c.nonce_required)
        self.assertEqual(c.bme_address, 0x77)
        self.assertNotIn("s3cr3t", repr(c))


class TestEnvoi(unittest.TestCase):
    def test_codes(self):
        self.assertTrue(main.SendResult(200, "Donnees enregistrees avec succes").ok)
        for code in (None, 429, 500, 503):
            self.assertTrue(main.SendResult(code, "").retry, code)
        for code in (400, 401, 405):
            self.assertFalse(main.SendResult(code, "").retry, code)

    def test_401_pas_de_mise_en_file(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = main.Config(secret="s3cr3t", queue_path=os.path.join(d, "q"), check_clock=False)
            svc = main.Service(cfg)
            svc.read_bme = lambda: None
            with mock.patch.object(main, "post", return_value=main.SendResult(401, "Signature incorrecte")):
                svc.cycle()
            self.assertEqual(len(svc.store), 0)

    def test_erreur_reseau_mise_en_file_puis_vidage(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = main.Config(secret="s3cr3t", queue_path=os.path.join(d, "q"), check_clock=False)
            svc = main.Service(cfg)
            svc.read_bme = lambda: None
            with mock.patch.object(main, "post", return_value=main.SendResult(None, "timeout")):
                svc.cycle()
                svc.cycle()
            self.assertEqual(len(svc.store), 2)
            with mock.patch.object(main, "post", return_value=main.SendResult(200, "ok")) as p:
                svc.cycle()
            self.assertEqual(len(svc.store), 0)
            self.assertEqual(p.call_count, 3)                    # mesure courante + 2 en file

    def test_sans_secret_aucun_envoi(self):
        with tempfile.TemporaryDirectory() as d:
            svc = main.Service(main.Config(secret="A_REMPLACER", queue_path=os.path.join(d, "q")))
            svc.read_bme = lambda: None
            with mock.patch.object(main, "post") as p:
                svc.cycle()
            p.assert_not_called()
            self.assertEqual(len(svc.store), 0)


if __name__ == "__main__":
    unittest.main()
