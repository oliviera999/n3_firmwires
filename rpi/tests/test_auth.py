"""Signature HMAC : vecteurs calculés indépendamment avec openssl, + RFC 4231 cas 2.

    printf '%s' "1700000000" | openssl dgst -sha256 -hmac ma_cle_de_test
"""

import hashlib
import hmac
import unittest
import urllib.parse

from n3_rpi import auth

SECRET = "ma_cle_de_test"


class TestHmacVectors(unittest.TestCase):
    def test_rfc4231_cas2(self):
        self.assertEqual(auth.hmac_hex("Jefe", "what do ya want for nothing?"),
                         "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843")

    def test_legacy_ts(self):  # "ts"
        self.assertEqual(auth.hmac_hex(SECRET, auth.legacy_message(1700000000)),
                         "94db3ce44e6b506a1a3d535fb738266a734aac17ae4d78ddb16dd72cf749a3d7")

    def test_legacy_ts_post_id(self):  # "ts|post_id"
        self.assertEqual(auth.legacy_message(1700000000, "abc123"), "1700000000|abc123")
        self.assertEqual(auth.hmac_hex(SECRET, auth.legacy_message(1700000000, "abc123")),
                         "f1c130c933578228e8f2f760052ab28ceded14b86ec83c4fa17122e3ee45a258")

    def test_body_signing(self):  # "ts\nnonce\ncorps"
        body = "sensor=rpi&version=1.0.0&TempAir=21.50&timestamp=1700000000&signature=x"
        self.assertEqual(auth.body_message(1700000000, "n0nce", body), f"1700000000\nn0nce\n{body}")
        self.assertEqual(auth.hmac_hex(SECRET, auth.body_message(1700000000, "n0nce", body)),
                         "84bce91984d3c72053052ded41fec864154af7c3712d315bd98fd9cb05a469c7")


class TestSignRequest(unittest.TestCase):
    FIELDS = {"sensor": "rpi", "version": "1.0.0", "TempAir": "21.50"}

    def test_mode_sans_nonce(self):
        body, h = auth.sign_request(self.FIELDS, SECRET, 1700000000, header_nonce="n0nce")
        q = dict(urllib.parse.parse_qsl(body))
        self.assertEqual(q["timestamp"], "1700000000")
        self.assertEqual(q["signature"], "94db3ce44e6b506a1a3d535fb738266a734aac17ae4d78ddb16dd72cf749a3d7")
        self.assertNotIn("post_id", q)
        self.assertNotIn("api_key", q)
        # en-têtes calculés sur le corps EXACT envoyé
        self.assertEqual(h["X-Sig-Timestamp"], "1700000000")
        self.assertEqual(h["X-Sig-Nonce"], "n0nce")
        expected = hmac.new(SECRET.encode(), f"1700000000\nn0nce\n{body}".encode(), hashlib.sha256).hexdigest()
        self.assertEqual(h["X-Sig-Hmac"], expected)
        self.assertEqual(h["Content-Type"], "application/x-www-form-urlencoded")

    def test_mode_nonce(self):
        body, _ = auth.sign_request(self.FIELDS, SECRET, 1700000000, nonce_required=True, post_id="abc123")
        q = dict(urllib.parse.parse_qsl(body))
        self.assertEqual(q["post_id"], "abc123")
        self.assertEqual(q["signature"], "f1c130c933578228e8f2f760052ab28ceded14b86ec83c4fa17122e3ee45a258")

    def test_nonces_aleatoires(self):
        _, h1 = auth.sign_request(self.FIELDS, SECRET, 1)
        _, h2 = auth.sign_request(self.FIELDS, SECRET, 1)
        self.assertNotEqual(h1["X-Sig-Nonce"], h2["X-Sig-Nonce"])
        self.assertRegex(h1["X-Sig-Nonce"], r"^[0-9a-f]{16}$")

    def test_champs_non_modifies(self):
        fields = dict(self.FIELDS)
        auth.sign_request(fields, SECRET, 1)
        self.assertEqual(fields, self.FIELDS)


if __name__ == "__main__":
    unittest.main()
