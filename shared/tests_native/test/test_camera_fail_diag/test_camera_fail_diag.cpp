// Tests Unity natifs pour uploadphotosserver/include/camera_fail_diag.h.
//   pio test -c platformio-native.ini -e native -f test_camera_fail_diag
#include <unity.h>
#include <cstring>
#include "../../../../uploadphotosserver/include/camera_fail_diag.h"

void setUp() {}
void tearDown() {}

static const char* text(const CameraFailDiag& d) {
  static char buf[CAMERA_FAIL_DIAG_TEXT_LEN];
  cameraFailDiagFormat(d, buf, sizeof buf);
  return buf;
}

void test_premiere_erreur_conservee() {
  // Le premier essai (haute definition) porte la cause ; les replis peuvent echouer autrement.
  CameraFailDiag d = {};
  cameraFailDiagNoteInitError(d, 0x105);
  cameraFailDiagNoteInitError(d, 0x101);
  TEST_ASSERT_EQUAL_INT32(0x105, d.firstInitErr);
  TEST_ASSERT_EQUAL_INT32(0x101, d.lastInitErr);
  TEST_ASSERT_EQUAL_STRING(
      "init: 0x105 capteur non detecte, puis 0x101 memoire insuffisante; "
      "sonde capteur: non faite", text(d));
}

void test_erreurs_identiques_dites_une_fois() {
  CameraFailDiag d = {};
  cameraFailDiagNoteInitError(d, 0x105);
  cameraFailDiagNoteInitError(d, 0x105);
  d.probe = {CameraProbeState::NoAck, 0, 2};
  TEST_ASSERT_EQUAL_STRING(
      "init: 0x105 capteur non detecte; sonde capteur: muet (i2c 2)", text(d));
}

void test_capteur_repond() {
  CameraFailDiag d = {};
  cameraFailDiagNoteInitError(d, -1);
  d.probe = {CameraProbeState::Identified, 0x2642, 0};
  TEST_ASSERT_EQUAL_STRING(
      "init: 0xffffffff echec generique du pilote; sonde capteur: repond, id 0x2642 (OV2640)", text(d));
  d.probe.pid = 0x1234;
  TEST_ASSERT_NOT_NULL(strstr(text(d), "id 0x1234 (inattendu)"));
  d.probe = {CameraProbeState::AckNoId, 0, 0};
  TEST_ASSERT_NOT_NULL(strstr(text(d), "sonde capteur: repond, id illisible"));
}

void test_init_reussie_capture_nulle() {
  CameraFailDiag d = {};
  d.probe = {CameraProbeState::Identified, 0x2642, 0};
  TEST_ASSERT_EQUAL_STRING("init: ok; sonde capteur: repond, id 0x2642 (OV2640)", text(d));
}

void test_codes_connus_et_inconnus() {
  TEST_ASSERT_EQUAL_STRING("capteur non detecte", cameraInitErrorText(0x105));
  TEST_ASSERT_EQUAL_STRING("capteur non detecte", cameraInitErrorText(0x20001));
  TEST_ASSERT_EQUAL_STRING("capteur non gere", cameraInitErrorText(0x106));
  TEST_ASSERT_EQUAL_STRING("capteur non gere", cameraInitErrorText(0x20004));
  TEST_ASSERT_EQUAL_STRING("erreur non repertoriee", cameraInitErrorText(0x777));
}

void test_texte_le_plus_long_non_tronque() {
  CameraFailDiag d = {};
  cameraFailDiagNoteInitError(d, -1);
  cameraFailDiagNoteInitError(d, 0x20002);
  d.probe = {CameraProbeState::Identified, 0xFFFF, 0};
  TEST_ASSERT_TRUE(strlen(text(d)) < CAMERA_FAIL_DIAG_TEXT_LEN - 1);
  TEST_ASSERT_NOT_NULL(strstr(text(d), "(inattendu)"));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_premiere_erreur_conservee);
  RUN_TEST(test_erreurs_identiques_dites_une_fois);
  RUN_TEST(test_capteur_repond);
  RUN_TEST(test_init_reussie_capture_nulle);
  RUN_TEST(test_codes_connus_et_inconnus);
  RUN_TEST(test_texte_le_plus_long_non_tronque);
  return UNITY_END();
}
