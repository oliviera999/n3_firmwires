"""Client 1.1.0 : champs device et measured_at (contrat n3_serveur 6.67.0, API_RPI.md § 6)."""

import hashlib
import hmac
import os
import tempfile
import time
import unittest
import urllib.parse
from unittest import mock

from n3_rpi import __version__, main
from n3_rpi.store import Store

SECRET = "s3cr3t-de-test"


def capture_posts():
    """Remplace urlopen : renvoie (liste des requêtes capturées, faux urlopen répondant 200)."""
    sent = []

    class Resp:
        status = 200

        def read(self, n=-1):
            return b"Donnees enregistrees avec succes"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=None):
        sent.append(req)
        return Resp()
    return sent, fake_urlopen


def body_of(req) -> dict[str, str]:
    return dict(urllib.parse.parse_qsl(req.data.decode("ascii"), keep_blank_values=True))


def cfg(**kw):
    base = dict(secret=SECRET, device_field="device", device_id="raspN3-f873",
                measure_time_field="measured_at", check_clock=False)
    base.update(kw)
    return main.Config(**base)


class TestCorpsSigne(unittest.TestCase):
    def test_device_et_measured_at_dans_le_corps_signe(self):
        sent, fake = capture_posts()
        c = cfg()
        fields = main.build_fields(c, {"temperature": 21.0}, 0, None, None, None, None)
        with mock.patch("urllib.request.urlopen", fake):
            res = main.post(c, fields, measured_at=1765180000)
        self.assertTrue(res.ok)
        req = sent[0]
        q = body_of(req)
        self.assertEqual(q["device"], "raspN3-f873")
        self.assertEqual(q["measured_at"], "1765180000")
        self.assertEqual(q["version"], __version__)
        self.assertEqual(__version__, "1.1.0")
        # le HMAC des en-têtes couvre le corps EXACT, donc device et measured_at
        h = {k.lower(): v for k, v in req.header_items()}
        msg = f"{h['x-sig-timestamp']}\n{h['x-sig-nonce']}\n{req.data.decode('ascii')}"
        self.assertEqual(h["x-sig-hmac"], hmac.new(SECRET.encode(), msg.encode(), hashlib.sha256).hexdigest())

    def test_champs_absents_si_config_vide(self):
        sent, fake = capture_posts()
        c = cfg(device_field="", measure_time_field="")
        fields = main.build_fields(c, None, 0, None, None, None, None)
        with mock.patch("urllib.request.urlopen", fake):
            main.post(c, fields, measured_at=1765180000)
        q = body_of(sent[0])
        self.assertNotIn("device", q)
        self.assertNotIn("measured_at", q)
        self.assertEqual(c.validate(), [])


class TestRenvoi(unittest.TestCase):
    def test_renvoi_garde_measured_at_mais_change_de_signature(self):
        with tempfile.TemporaryDirectory() as d:
            c = cfg(queue_path=os.path.join(d, "q"))
            svc = main.Service(c)
            svc.read_bme = lambda: {"temperature": 20.0}
            t_lecture = 1765180000
            with mock.patch.object(main.time, "time", return_value=t_lecture), \
                 mock.patch.object(main, "post", return_value=main.SendResult(None, "réseau coupé")):
                svc.cycle()
            self.assertEqual(svc.store.peek()["t"], t_lecture)

            sent, fake = capture_posts()
            with mock.patch("urllib.request.urlopen", fake), \
                 mock.patch.object(main.time, "time", return_value=t_lecture + 120):
                svc.flush_queue()
            self.assertEqual(len(svc.store), 0)
            q = body_of(sent[0])
            self.assertEqual(q["measured_at"], str(t_lecture))           # heure de LECTURE gardée
            self.assertEqual(q["timestamp"], str(t_lecture + 120))       # heure du renvoi
            h = {k.lower(): v for k, v in sent[0].header_items()}
            self.assertEqual(h["x-sig-timestamp"], str(t_lecture + 120))  # signature recalculée

    def test_deux_renvois_deux_signatures(self):
        sent, fake = capture_posts()
        c = cfg()
        fields = main.build_fields(c, None, 0, None, None, None, None)
        with mock.patch("urllib.request.urlopen", fake):
            main.post(c, fields, 1765180000)
            main.post(c, fields, 1765180000)
        h1 = dict(sent[0].header_items())
        h2 = dict(sent[1].header_items())
        self.assertNotEqual(h1["X-sig-nonce"], h2["X-sig-nonce"])
        self.assertNotEqual(h1["X-sig-hmac"], h2["X-sig-hmac"])
        self.assertEqual(body_of(sent[0])["measured_at"], body_of(sent[1])["measured_at"])

    def test_pas_de_measured_at_si_horloge_non_synchronisee(self):
        with tempfile.TemporaryDirectory() as d:
            c = cfg(queue_path=os.path.join(d, "q"), check_clock=True)
            svc = main.Service(c)
            svc.read_bme = lambda: None
            with mock.patch.object(main, "clock_synchronized", return_value=False), \
                 mock.patch.object(main, "post") as p:
                svc.cycle()
            p.assert_not_called()
            self.assertFalse(svc.store.peek()["s"])
            sent, fake = capture_posts()
            with mock.patch("urllib.request.urlopen", fake):
                svc.flush_queue()
            self.assertNotIn("measured_at", body_of(sent[0]))


class TestPurge(unittest.TestCase):
    def test_purge_au_dela_de_86000_s(self):
        self.assertEqual(main.MAX_REPLAY_AGE, 86000)
        with tempfile.TemporaryDirectory() as d:
            s = Store(os.path.join(d, "q"))
            now = time.time()
            s.push({"n": "vieille"}, t=now - 86001)
            s.push({"n": "limite"}, t=now - 85990)
            s.prune(now=now)
            self.assertEqual([i["f"]["n"] for i in s.items], ["limite"])

    def test_config_ne_depasse_jamais_86000(self):
        self.assertEqual(main.Config.from_env({"QUEUE_MAX_AGE": "999999"}).queue_max_age, 86000)
        self.assertEqual(main.Config.from_env({}).queue_max_age, 86000)

    def test_purge_avant_renvoi(self):
        with tempfile.TemporaryDirectory() as d:
            c = cfg(queue_path=os.path.join(d, "q"))
            svc = main.Service(c)
            svc.store.push({"sensor": "rpi", "version": "1.1.0"}, t=time.time() - 90000)
            with mock.patch.object(main, "post") as p:
                svc.flush_queue()
            p.assert_not_called()
            self.assertEqual(len(svc.store), 0)


class TestDevice(unittest.TestCase):
    def test_nom_par_defaut_et_valide(self):
        with mock.patch("socket.gethostname", return_value="raspN3-f873"):
            c = main.Config.from_env({"DEVICE_FIELD": "device", "MEASURE_TIME_FIELD": "measured_at"})
        self.assertEqual(c.device_id, "raspN3-f873")
        self.assertEqual(c.validate(), [])

    def test_noms_invalides_refuses(self):
        for bad in ("a b", "raspN3_f873", "é", "x" * 31, "raspN3.local"):
            c = main.Config.from_env({"DEVICE_FIELD": "device", "DEVICE_ID": bad})
            self.assertTrue(c.validate(), bad)

    def test_nom_invalide_ignore_si_champ_desactive(self):
        self.assertEqual(main.Config.from_env({"DEVICE_FIELD": "", "DEVICE_ID": "a b"}).validate(), [])

    def test_service_refuse_de_demarrer(self):
        env = {"DEVICE_FIELD": "device", "DEVICE_ID": "a b", "API_SIG_SECRET": SECRET}
        with mock.patch.dict(os.environ, env, clear=False), \
             mock.patch.object(main.Service, "run") as run:
            code = main.main([])
        self.assertEqual(code, main.EX_CONFIG)
        run.assert_not_called()


class Test400(unittest.TestCase):
    def test_400_device_invalide_pas_en_file(self):
        with tempfile.TemporaryDirectory() as d:
            svc = main.Service(cfg(queue_path=os.path.join(d, "q")))
            svc.read_bme = lambda: None
            with mock.patch.object(main, "post", return_value=main.SendResult(400, "device invalide")):
                svc.cycle()
            self.assertEqual(len(svc.store), 0)


if __name__ == "__main__":
    unittest.main()
