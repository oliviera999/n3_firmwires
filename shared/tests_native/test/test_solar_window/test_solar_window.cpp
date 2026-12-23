// Tests Unity natifs pour n3_time/n3_solar_window.h (lever / coucher du soleil).
//   pio test -c platformio-native.ini -e native -f test_solar_window
#include <unity.h>
#include "n3_solar_window.h"

void setUp() {}
void tearDown() {}

// Casablanca, UTC+1. Références d'almanach arrondies ; tolérance 6 min.
static N3SolarDay casa(int yday) { return n3SolarDay(yday, 33.57, -7.59, 60); }

void test_solstice_hiver() {
  const N3SolarDay d = casa(354);  // 21 décembre : ~08:28 - 18:26
  TEST_ASSERT_INT_WITHIN(6, 8 * 60 + 28, d.sunriseMin);
  TEST_ASSERT_INT_WITHIN(6, 18 * 60 + 26, d.sunsetMin);
}

void test_solstice_ete() {
  const N3SolarDay d = casa(171);  // 21 juin : ~06:21 - 20:44
  TEST_ASSERT_INT_WITHIN(6, 6 * 60 + 21, d.sunriseMin);
  TEST_ASSERT_INT_WITHIN(6, 20 * 60 + 44, d.sunsetMin);
}

void test_equinoxe_dure_environ_12h() {
  const N3SolarDay d = casa(79);
  TEST_ASSERT_INT_WITHIN(12, 12 * 60, d.sunsetMin - d.sunriseMin);
}

void test_marge() {
  const N3SolarDay d = {500, 1100};
  TEST_ASSERT_FALSE(n3SolarIsDaylight(d, 479, 20));
  TEST_ASSERT_TRUE(n3SolarIsDaylight(d, 480, 20));
  TEST_ASSERT_TRUE(n3SolarIsDaylight(d, 1119, 20));
  TEST_ASSERT_FALSE(n3SolarIsDaylight(d, 1120, 20));
}

void test_latitude_polaire_ne_produit_pas_nan() {
  const N3SolarDay hiver = n3SolarDay(354, 80.0, 0.0, 0);
  TEST_ASSERT_INT_WITHIN(1, hiver.sunriseMin, hiver.sunsetMin);
  const N3SolarDay ete = n3SolarDay(171, 80.0, 0.0, 0);
  TEST_ASSERT_INT_WITHIN(1, 1440, ete.sunsetMin - ete.sunriseMin);
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_solstice_hiver);
  RUN_TEST(test_solstice_ete);
  RUN_TEST(test_equinoxe_dure_environ_12h);
  RUN_TEST(test_marge);
  RUN_TEST(test_latitude_polaire_ne_produit_pas_nan);
  return UNITY_END();
}
