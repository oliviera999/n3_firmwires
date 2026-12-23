#ifndef CAMERA_SLEEP_H
#define CAMERA_SLEEP_H

#include <esp_sleep.h>
#include <esp_system.h>
#include <stdint.h>
#include <time.h>

const char* currentTargetName();
const char* wakeupCauseText(esp_sleep_wakeup_cause_t cause);
const char* resetReasonText(esp_reset_reason_t reason);

/** Créneau photo du jour, en minutes locales [startMin, endMin[. */
struct CameraPhotoWindow {
  int startMin;
  int endMin;
};
/** Impose un créneau en heures (réglage distant) ; paire invalide (-1) = créneau par défaut :
 *  soleil +/- marge si CAM_WINDOW_SOLAR, sinon HOUR_START-HOUR_END. */
void cameraSetFixedPhotoWindow(int startHour, int endHour);
CameraPhotoWindow cameraPhotoWindowFor(const struct tm& local);
bool cameraIsInPhotoWindow(const struct tm& local);
bool inPhotoWindow();
#if USE_DEEP_SLEEP
void n3EnterDeepSleepSeconds(uint32_t seconds);
#endif

#endif
