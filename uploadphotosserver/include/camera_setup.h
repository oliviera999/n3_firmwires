#ifndef CAMERA_SETUP_H
#define CAMERA_SETUP_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "config.h"
#include "camera_fail_diag.h"
#include "camera_image_settings.h"
#include "esp_camera.h"
#include "esp_err.h"

bool n3CameraSpiramHeapPresent(void);
bool n3CameraUseHighResBuffers(void);
void n3LogHardwareDiagnostics(void);
/** Sonde SCCB (GPIO26/27) avant esp_camera_init : bus I2C, PID OV2640 attendu 0x2642. */
CameraProbeResult n3LogCameraSccbDiagnostics(void);
/** Essaie SXGA/CIF en PSRAM puis SVGA/CIF/QQVGA en DRAM ; deinit entre chaque tentative.
 *  Si tout échoue, rend l'erreur du premier essai ; outDiag reçoit la première et la dernière. */
esp_err_t n3CameraInitWithFallback(camera_config_t* config, char* activeModeLabel,
                                   size_t activeModeLabelLen, uint8_t* outAttemptCount = nullptr,
                                   CameraFailDiag* outDiag = nullptr);
/** Coupe le capteur (deinit + PWDN) avant tout trafic réseau ; sans effet si déjà coupé. */
void n3CameraPowerDown(void);
/** Capture une trame JPEG ; si fb_get rend nul, retente en dégradant la qualité
 *  (CAM_CAPTURE_MAX_ATTEMPTS essais). nullptr si tous échouent : failReason décrit l'échec. */
camera_fb_t* n3CameraCaptureJpeg(char* failReason, size_t failReasonLen);
#if USE_DEEP_SLEEP
void warmupCamera();
/** Réglages d'image + convergence de l'exposition automatique ; à rappeler après chaque
 *  esp_camera_init (le capteur est remis à zéro et le pilote réimpose ses propres valeurs). */
void initializeCamera(const CameraImageSettings& settings);
#endif

#endif
