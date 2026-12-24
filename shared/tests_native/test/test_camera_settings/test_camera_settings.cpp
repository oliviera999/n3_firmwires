// Tests Unity natifs pour uploadphotosserver/include/camera_image_settings.h.
//   pio test -c platformio-native.ini -e native -f test_camera_settings
#include <unity.h>
#include "../../../../uploadphotosserver/include/camera_image_settings.h"

void setUp() {}
void tearDown() {}

void test_valeurs_valides() {
  TEST_ASSERT_EQUAL_INT(-2, cameraParseBoundedInt("-2", -2, 2, 0));
  TEST_ASSERT_EQUAL_INT(2, cameraParseBoundedInt(" 2 ", -2, 2, 0));
  TEST_ASSERT_EQUAL_INT(0, cameraParseBoundedInt("0", -2, 2, -1));  // 0 est une valeur, pas une absence
}

void test_repli_sur_defaut() {
  const char* invalides[] = {nullptr, "", "  ", "auto", "3", "-3", "1.5", "2x", "99999999999"};
  for (const char* raw : invalides) {
    TEST_ASSERT_EQUAL_INT(-1, cameraParseBoundedInt(raw, -2, 2, -1));
  }
}

void test_bandes_exposition_ordonnees_et_etroites() {
  for (int level = -2; level <= 2; ++level) {
    const CameraAeBand b = cameraAeBandForLevel(level);
    TEST_ASSERT_TRUE(b.aeb < b.aew);
    TEST_ASSERT_TRUE(b.aew - b.aeb <= 8);  // la bande large du pilote au niveau -1 ne doit pas revenir
    if (level > -2) {
      const CameraAeBand darker = cameraAeBandForLevel(level - 1);
      TEST_ASSERT_TRUE(darker.aew <= b.aeb || darker.aew < b.aew);
      TEST_ASSERT_TRUE(darker.aeb < b.aeb);
    }
  }
}

void test_creneau_fixe() {
  TEST_ASSERT_TRUE(cameraFixedWindowValid(6, 22));
  TEST_ASSERT_TRUE(cameraFixedWindowValid(0, 24));
  TEST_ASSERT_FALSE(cameraFixedWindowValid(-1, 22));
  TEST_ASSERT_FALSE(cameraFixedWindowValid(22, 6));
  TEST_ASSERT_FALSE(cameraFixedWindowValid(8, 8));
  TEST_ASSERT_FALSE(cameraFixedWindowValid(8, 25));
}

void test_cadence_apres_echec_contact() {
  // Raté isolé : cadence reçue gardée (60 s), y compris au dernier essai rapide.
  TEST_ASSERT_EQUAL_UINT32(60, cameraSleepAfterContactFailure(60, 600, 1, 5, false));
  TEST_ASSERT_EQUAL_UINT32(60, cameraSleepAfterContactFailure(60, 600, 5, 5, false));
  // Panne qui dure : repli long, sauf si la SD enregistre.
  TEST_ASSERT_EQUAL_UINT32(600, cameraSleepAfterContactFailure(60, 600, 6, 5, false));
  TEST_ASSERT_EQUAL_UINT32(60, cameraSleepAfterContactFailure(60, 600, 50, 5, true));
  // Jamais de réveil plus fréquent que demandé, et défaut si rien n'a été reçu.
  TEST_ASSERT_EQUAL_UINT32(3600, cameraSleepAfterContactFailure(3600, 600, 6, 5, false));
  TEST_ASSERT_EQUAL_UINT32(600, cameraSleepAfterContactFailure(0, 600, 1, 5, true));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_valeurs_valides);
  RUN_TEST(test_repli_sur_defaut);
  RUN_TEST(test_bandes_exposition_ordonnees_et_etroites);
  RUN_TEST(test_creneau_fixe);
  RUN_TEST(test_cadence_apres_echec_contact);
  return UNITY_END();
}
