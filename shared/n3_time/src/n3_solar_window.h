#pragma once
// Lever / coucher du soleil en minutes d'heure locale (logique pure, testée en natif : test_solar_window).
//
// Sert à ne photographier que lorsqu'il fait jour, été comme hiver, sans réglage saisonnier.
// Formules approchées usuelles (déclinaison en cosinus, équation du temps de Spencer simplifiée) :
// précision de quelques minutes, très inférieure à la marge appliquée par l'appelant.
// Source : NOAA Global Monitoring Laboratory, « Solar Calculator / General Solar Position
// Calculations », https://gml.noaa.gov/grad/solcalc/solareqns.PDF (domaine public).

#include <math.h>

struct N3SolarDay {
  int sunriseMin;  // minutes depuis minuit, heure locale
  int sunsetMin;
};

// dayOfYear : 0..365 (tm_yday). longitude : est positif. utcOffsetMin : +60 pour UTC+1.
inline N3SolarDay n3SolarDay(int dayOfYear, double latitudeDeg, double longitudeDeg, int utcOffsetMin) {
  constexpr double kPi = 3.14159265358979323846;
  constexpr double kRad = kPi / 180.0;
  const double g = 2.0 * kPi / 365.0 * dayOfYear;
  const double eqTimeMin = 229.18 * (0.000075 + 0.001868 * cos(g) - 0.032077 * sin(g)
                                     - 0.014615 * cos(2 * g) - 0.040849 * sin(2 * g));
  const double decl = 0.006918 - 0.399912 * cos(g) + 0.070257 * sin(g) - 0.006758 * cos(2 * g)
                      + 0.000907 * sin(2 * g) - 0.002697 * cos(3 * g) + 0.00148 * sin(3 * g);
  const double lat = latitudeDeg * kRad;
  double c = (cos(90.833 * kRad) - sin(lat) * sin(decl)) / (cos(lat) * cos(decl));
  if (c > 1.0) c = 1.0;    // nuit polaire : durée nulle
  if (c < -1.0) c = -1.0;  // jour polaire : 24 h
  const double halfDayMin = acos(c) / kRad * 4.0;
  const double noonMin = 720.0 - 4.0 * longitudeDeg - eqTimeMin + utcOffsetMin;
  N3SolarDay d;
  d.sunriseMin = static_cast<int>(lround(noonMin - halfDayMin));
  d.sunsetMin = static_cast<int>(lround(noonMin + halfDayMin));
  return d;
}

// Vrai si minuteOfDay est entre lever - marge et coucher + marge.
inline bool n3SolarIsDaylight(const N3SolarDay& d, int minuteOfDay, int marginMin) {
  return minuteOfDay >= d.sunriseMin - marginMin && minuteOfDay < d.sunsetMin + marginMin;
}
