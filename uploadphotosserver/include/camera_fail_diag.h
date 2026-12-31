#ifndef CAMERA_FAIL_DIAG_H
#define CAMERA_FAIL_DIAG_H

// Cause d'un échec caméra, mise en texte pour l'alerte mail. Logique PURE (sans Arduino), testée en natif
// (shared/tests_native, test_camera_fail_diag). Les textes restent en ASCII, comme les autres mails.

#include <cstddef>
#include <cstdint>
#include <cstdio>

/** Réponse du capteur sur son bus I2C (SCCB), sondé juste avant esp_camera_init. */
enum class CameraProbeState : uint8_t {
  NotRun = 0,  // zéro : état d'une structure RTC vierge
  NoAck,       // aucune réponse à l'adresse 0x30
  AckNoId,     // répond, mais identifiant illisible
  Identified,  // répond et donne son identifiant (pid)
};

struct CameraProbeResult {
  CameraProbeState state;
  uint16_t pid;    // registres 0x0A/0x0B, valable si Identified
  uint8_t i2cErr;  // code Wire.endTransmission, valable si NoAck
};

struct CameraFailDiag {
  int32_t firstInitErr;  // esp_err_t du premier essai en échec (0 = aucun)
  int32_t lastInitErr;   // esp_err_t du dernier essai en échec (0 = aucun)
  CameraProbeResult probe;
};

/** Le premier essai (meilleure définition possible) porte la cause ; les replis peuvent échouer
 *  pour une autre raison, d'où les deux valeurs. */
inline void cameraFailDiagNoteInitError(CameraFailDiag& d, int32_t err) {
  if (d.firstInitErr == 0) d.firstInitErr = err;
  d.lastInitErr = err;
}

/** Codes esp_err.h et esp_camera.h (0x20001 à 0x20004) que esp_camera_init peut rendre. */
inline const char* cameraInitErrorText(int32_t err) {
  switch (err) {
    case -1: return "echec generique du pilote";
    case 0x101: return "memoire insuffisante";
    case 0x102: return "argument invalide";
    case 0x103: return "etat invalide";
    case 0x105:
    case 0x20001: return "capteur non detecte";
    case 0x106:
    case 0x20004: return "capteur non gere";
    case 0x107: return "delai depasse";
    case 0x20002: return "taille d'image refusee";
    case 0x20003: return "format refuse";
    default: return "erreur non repertoriee";
  }
}

constexpr size_t CAMERA_FAIL_DIAG_TEXT_LEN = 192;

inline void cameraFailDiagFormat(const CameraFailDiag& d, char* out, size_t outLen) {
  if (out == nullptr || outLen == 0) return;

  char init[112];
  if (d.firstInitErr == 0) {
    snprintf(init, sizeof init, "ok");
  } else if (d.firstInitErr == d.lastInitErr) {
    snprintf(init, sizeof init, "0x%x %s", static_cast<unsigned>(d.firstInitErr),
             cameraInitErrorText(d.firstInitErr));
  } else {
    snprintf(init, sizeof init, "0x%x %s, puis 0x%x %s", static_cast<unsigned>(d.firstInitErr),
             cameraInitErrorText(d.firstInitErr), static_cast<unsigned>(d.lastInitErr),
             cameraInitErrorText(d.lastInitErr));
  }

  char probe[48];
  switch (d.probe.state) {
    case CameraProbeState::NoAck:
      snprintf(probe, sizeof probe, "muet (i2c %u)", static_cast<unsigned>(d.probe.i2cErr));
      break;
    case CameraProbeState::AckNoId:
      snprintf(probe, sizeof probe, "repond, id illisible");
      break;
    case CameraProbeState::Identified:
      snprintf(probe, sizeof probe, "repond, id 0x%04X (%s)", static_cast<unsigned>(d.probe.pid),
               d.probe.pid == 0x2642 ? "OV2640" : "inattendu");
      break;
    default:
      snprintf(probe, sizeof probe, "non faite");
      break;
  }

  snprintf(out, outLen, "init: %s; sonde capteur: %s", init, probe);
}

#endif
