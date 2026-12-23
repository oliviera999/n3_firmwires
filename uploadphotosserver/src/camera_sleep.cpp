#include "camera_sleep.h"

#include <Arduino.h>
#include "camera_image_settings.h"
#include "config.h"
#include "n3_log.h"
#include "n3_solar_window.h"
#include "n3_time.h"
#include <time.h>

const char* currentTargetName() {
#if defined(TARGET_MSP1)
  return "msp1";
#elif defined(TARGET_N3PP)
  return "n3pp";
#elif defined(TARGET_FFP3)
  return "ffp3";
#else
  return "unknown";
#endif
}

const char* wakeupCauseText(esp_sleep_wakeup_cause_t cause) {
  switch (cause) {
    case ESP_SLEEP_WAKEUP_EXT0: return "ext0";
    case ESP_SLEEP_WAKEUP_EXT1: return "ext1";
    case ESP_SLEEP_WAKEUP_TIMER: return "timer";
    case ESP_SLEEP_WAKEUP_TOUCHPAD: return "touchpad";
    case ESP_SLEEP_WAKEUP_ULP: return "ulp";
    default: return "non_deep_sleep";
  }
}

const char* resetReasonText(esp_reset_reason_t reason) {
  switch (reason) {
    case ESP_RST_UNKNOWN: return "unknown";
    case ESP_RST_POWERON: return "poweron";
    case ESP_RST_EXT: return "ext";
    case ESP_RST_SW: return "software";
    case ESP_RST_PANIC: return "panic";
    case ESP_RST_INT_WDT: return "int_wdt";
    case ESP_RST_TASK_WDT: return "task_wdt";
    case ESP_RST_WDT: return "wdt";
    case ESP_RST_DEEPSLEEP: return "deepsleep";
    case ESP_RST_BROWNOUT: return "brownout";
    case ESP_RST_SDIO: return "sdio";
    default: return "other";
  }
}

static int s_fixedStartHour = -1;
static int s_fixedEndHour = -1;

void cameraSetFixedPhotoWindow(int startHour, int endHour) {
  const bool valid = cameraFixedWindowValid(startHour, endHour);
  s_fixedStartHour = valid ? startHour : -1;
  s_fixedEndHour = valid ? endHour : -1;
}

CameraPhotoWindow cameraPhotoWindowFor(const struct tm& local) {
  if (s_fixedStartHour >= 0) {
    return {s_fixedStartHour * 60, s_fixedEndHour * 60};
  }
#if CAM_WINDOW_SOLAR
  const N3SolarDay d = n3SolarDay(local.tm_yday, CAM_SITE_LATITUDE, CAM_SITE_LONGITUDE, GMT_OFFSET_SEC / 60);
  return {d.sunriseMin - CAM_WINDOW_SOLAR_MARGIN_MIN, d.sunsetMin + CAM_WINDOW_SOLAR_MARGIN_MIN};
#else
  (void)local;
  return {HOUR_START * 60, HOUR_END * 60};
#endif
}

bool cameraIsInPhotoWindow(const struct tm& local) {
  const CameraPhotoWindow w = cameraPhotoWindowFor(local);
  const int minuteOfDay = local.tm_hour * 60 + local.tm_min;
  return minuteOfDay >= w.startMin && minuteOfDay < w.endMin;
}

bool inPhotoWindow() {
  if (!n3TimeHasPlausibleEpoch()) {
    N3_LOGW("[TIME] creneau ignore, horloge non fiable");
    return false;
  }
  struct tm timeinfo;
  if (!getLocalTime(&timeinfo)) {
    N3_LOGW("[TIME] creneau ignore, getLocalTime indisponible");
    return false;
  }
  return cameraIsInPhotoWindow(timeinfo);
}

#if USE_DEEP_SLEEP
void n3EnterDeepSleepSeconds(uint32_t seconds) {
  N3_LOGI("[SLEEP] Entree en deep sleep (%u s)", static_cast<unsigned int>(seconds));
  delay(200);
  Serial.flush();
  esp_sleep_enable_timer_wakeup(static_cast<uint64_t>(seconds) * uS_TO_S_FACTOR);
  esp_deep_sleep_start();
}
#endif
