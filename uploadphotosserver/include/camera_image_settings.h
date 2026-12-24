#ifndef CAMERA_IMAGE_SETTINGS_H
#define CAMERA_IMAGE_SETTINGS_H

// Réglages d'image, créneau photo et cadence des réveils : types et décisions PURS (sans Arduino), testés en natif
// (shared/tests_native, test_camera_settings). L'écriture dans le capteur est dans camera_setup.cpp.

#include <cstdint>
#include <cstdlib>

struct CameraImageSettings {
  int8_t aeLevel;     // -2..2 : cible de l'exposition automatique (le réglage à toucher en premier)
  int8_t brightness;  // -2..2 : après capture (ne récupère pas un blanc déjà saturé)
  int8_t contrast;    // -2..2 : après capture
  int8_t wbMode;      // 0 auto, 1 soleil, 2 nuageux, 3 bureau, 4 intérieur
};

/** Entier signé d'une clé distante. Vide, « auto », illisible ou hors bornes -> defaultValue :
 *  une valeur aberrante ne doit jamais dégrader l'image, on garde le défaut de la caméra. */
inline int cameraParseBoundedInt(const char* raw, int minValue, int maxValue, int defaultValue) {
  if (raw == nullptr) return defaultValue;
  while (*raw == ' ') ++raw;
  if (*raw == '\0') return defaultValue;
  char* end = nullptr;
  const long v = strtol(raw, &end, 10);
  if (end == raw) return defaultValue;
  while (*end == ' ') ++end;
  if (*end != '\0' || v < minValue || v > maxValue) return defaultValue;
  return static_cast<int>(v);
}

/** Bande de l'exposition automatique OV2640 (registres AEW, AEB, VV de la banque capteur). */
struct CameraAeBand {
  uint8_t aew;  // luminance au-dessus de laquelle l'exposition baisse
  uint8_t aeb;  // luminance en dessous de laquelle elle monte
  uint8_t vv;   // seuils de la zone rapide (quartets haut / bas)
};

/* La table du pilote (esp32-camera, sensors/private_include/ov2640_settings.h, ae_levels_regs,
 * Apache-2.0, https://github.com/espressif/esp32-camera) convient sauf au niveau -1 : bande 0x1C-0x34,
 * trois à quatre fois plus large que les autres, et VV=0x00. L'exposition s'arrête au premier bord
 * atteint : en venant d'une image trop claire elle reste vers 0x34 (presque le niveau 0), en venant du
 * sombre vers 0x1C. On garde les valeurs du pilote pour les autres niveaux et on resserre -1 à
 * mi-chemin entre -2 (0x18-0x20) et 0 (0x38-0x3E). */
inline CameraAeBand cameraAeBandForLevel(int level) {
  switch (level) {
    case -2: return {0x20, 0x18, 0x60};
    case -1: return {0x30, 0x28, 0x71};
    case 1:  return {0x48, 0x40, 0x81};
    case 2:  return {0x58, 0x50, 0x92};
    default: return {0x3E, 0x38, 0x81};
  }
}

/** Créneau photo : heures fixes [startHour, endHour[ si les deux sont fournies et cohérentes
 *  (0 <= start < end <= 24), sinon repli sur le créneau par défaut de la caméra. */
inline bool cameraFixedWindowValid(int startHour, int endHour) {
  return startHour >= 0 && endHour <= 24 && startHour < endHour;
}

/** Sommeil après un réveil sans config serveur (WiFi ou GET en échec). Les premiers échecs gardent la
 *  dernière cadence reçue : un raté isolé ne coûte plus dix minutes de photos (repli immédiat à 600 s
 *  jusqu'à la 2.83, pour une cadence de 60 s). Au-delà, repli sur la valeur longue pour ménager
 *  l'alimentation, sauf si la SD peut encore enregistrer : la cadence est alors utile sans réseau. */
inline uint32_t cameraSleepAfterContactFailure(uint32_t lastReceivedSeconds, uint32_t fallbackSeconds,
                                               uint32_t failStreak, uint32_t maxQuickRetries,
                                               bool sdAvailable) {
  if (lastReceivedSeconds == 0) return fallbackSeconds;  // jamais reçu depuis la mise sous tension
  if (sdAvailable || failStreak <= maxQuickRetries) return lastReceivedSeconds;
  return lastReceivedSeconds > fallbackSeconds ? lastReceivedSeconds : fallbackSeconds;
}

#endif /* CAMERA_IMAGE_SETTINGS_H */
