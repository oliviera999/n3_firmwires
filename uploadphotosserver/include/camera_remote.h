#ifndef CAMERA_REMOTE_H
#define CAMERA_REMOTE_H

#include <Arduino.h>
#include "camera_image_settings.h"
#include "n3_notify.h"  // Phase 3 : taxonomie N3Severity/N3NotifMode (lib n3_mail)

struct CameraRemoteConfig {
  String mail;
  /* Retro-compat : true si mode != None (anciens consommateurs booleen). */
  bool mailNotif;
  /* Phase 3 arbitrage : mode de notification gradue derive de la cle 103.
   * Retro-compatible : bool/"1"/"checked" -> Full ; "0"/"unchecked" -> None ;
   * nouvelles valeurs none|important|partial|full acceptees. */
  N3NotifMode notifMode;
  bool forceWakeUp;
  uint32_t sleepTimeSeconds;
  bool resetMode;
  /* Clés 109-112 ; absente, vide ou « auto » -> défaut de la caméra (CAM_DEFAULT_* de config.h). */
  CameraImageSettings image;
  /* Clés 113-114 : créneau photo imposé [début, fin[ en heures ; -1 = créneau par défaut. */
  int photoStartHour;
  int photoEndHour;
};

/** État de la carte SD au dernier réveil (`sd` ; 2 affiché par le serveur >= 6.72.0, ramené à 1 avant). */
enum CameraSdState {
  CAMERA_SD_UNKNOWN = -1,
  CAMERA_SD_ABSENT = 0,        // absente ou illisible
  CAMERA_SD_MOUNTED = 1,
  CAMERA_SD_WRITE_FAILED = 2,  // montée, mais la dernière photo n'a pas été enregistrée
};

/** Diagnostic joint au POST version (serveur >= 6.71.0 ; ignoré par les versions antérieures). */
struct CameraRemoteDiag {
  int sdState;              // CameraSdState, dernier réveil avec montage SD
  uint32_t photosLost;      // photos prises mais non livrées depuis la mise sous tension
  uint16_t camFailStreak;   // échecs caméra consécutifs
  int rssi;
  const char* resetReason;
  CameraImageSettings image;
};

bool cameraRemoteFetchConfig(CameraRemoteConfig& outConfig, unsigned int* outHttpCode);
int cameraRemotePostFirmwareVersion(const char* targetName, const CameraRemoteDiag& diag);
CameraImageSettings cameraDefaultImageSettings();

#endif /* CAMERA_REMOTE_H */

