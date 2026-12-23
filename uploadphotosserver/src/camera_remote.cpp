#include "camera_remote.h"

#include <ArduinoJson.h>
#include <ctime>

#include "config.h"
#include "credentials.h"
#include "n3_log.h"
#include "n3_data.h"

static bool readBoolValue(JsonVariantConst value, bool defaultValue) {
  if (value.isNull()) return defaultValue;
  if (value.is<bool>()) return value.as<bool>();
  if (value.is<int>()) return value.as<int>() == 1;
  if (value.is<const char*>()) {
    const char* raw = value.as<const char*>();
    if (!raw) return defaultValue;
    String s(raw);
    s.toLowerCase();
    return (s == "1" || s == "true" || s == "checked" || s == "on" || s == "oui");
  }
  return defaultValue;
}

static uint32_t readU32Value(JsonVariantConst value, uint32_t defaultValue) {
  if (value.isNull()) return defaultValue;
  if (value.is<unsigned int>()) return value.as<unsigned int>();
  if (value.is<int>()) {
    int v = value.as<int>();
    return v > 0 ? static_cast<uint32_t>(v) : defaultValue;
  }
  if (value.is<const char*>()) {
    const char* raw = value.as<const char*>();
    if (!raw || raw[0] == '\0') return defaultValue;
    long v = atol(raw);
    return v > 0 ? static_cast<uint32_t>(v) : defaultValue;
  }
  return defaultValue;
}

/* Valeur JSON (nombre ou chaîne) -> entier signé borné ; sinon défaut. */
static int readBoundedInt(JsonVariantConst value, int minValue, int maxValue, int defaultValue) {
  if (value.isNull()) return defaultValue;
  const String raw = value.as<String>();
  return cameraParseBoundedInt(raw.c_str(), minValue, maxValue, defaultValue);
}

CameraImageSettings cameraDefaultImageSettings() {
  return {CAM_DEFAULT_AE_LEVEL, CAM_DEFAULT_BRIGHTNESS, CAM_DEFAULT_CONTRAST, CAM_DEFAULT_WB_MODE};
}

bool cameraRemoteFetchConfig(CameraRemoteConfig& outConfig, unsigned int* outHttpCode) {
  outConfig.mail = "";
  outConfig.mailNotif = false;
  outConfig.forceWakeUp = false;
  outConfig.sleepTimeSeconds = TIME_TO_SLEEP;
  outConfig.resetMode = false;
  outConfig.image = cameraDefaultImageSettings();
  outConfig.photoStartHour = -1;
  outConfig.photoEndHour = -1;

  N3_LOGI("[REMOTE][GET] URL=%s", REMOTE_OUTPUTS_STATE_URL);
  String payload = n3DataGet(REMOTE_OUTPUTS_STATE_URL, outHttpCode, API_KEY);
  if (outHttpCode) {
    N3_LOGI("[REMOTE][GET] HTTP=%u", *outHttpCode);
  }
#if CAM_DIAG_VERBOSE
  N3_LOGD("[REMOTE][GET][BODY] %s", payload.c_str());
#else
  N3_LOGD("[REMOTE][GET][BODY] len=%u", static_cast<unsigned int>(payload.length()));
#endif
  if (outHttpCode && *outHttpCode != 200U) {
    return false;
  }
  if (payload.length() == 0) {
    return false;
  }

  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload);
  if (err) {
    N3_LOGW("[REMOTE] JSON invalide: %s", err.c_str());
    return false;
  }

  JsonVariantConst mailVal = doc["102"];
  if (!mailVal.isNull()) {
    if (mailVal.is<const char*>()) {
      const char* raw = mailVal.as<const char*>();
      if (raw) outConfig.mail = raw;
    } else {
      outConfig.mail = String(mailVal.as<int>());
    }
  }

  // Phase 3 arbitrage : la cle 103 devient un mode gradue (taxonomie n3_notify),
  // retro-compatible avec l'ancien booleen (bool/1/checked -> Full ; 0 -> None).
  {
    JsonVariantConst notifVal = doc["103"];
    if (notifVal.isNull()) {
      outConfig.notifMode = N3NotifMode::None;
    } else if (notifVal.is<bool>()) {
      outConfig.notifMode = notifVal.as<bool>() ? N3NotifMode::Full : N3NotifMode::None;
    } else if (notifVal.is<int>()) {
      outConfig.notifMode = (notifVal.as<int>() == 1) ? N3NotifMode::Full : N3NotifMode::None;
    } else if (notifVal.is<const char*>()) {
      const char* raw = notifVal.as<const char*>();
      // "1"/"true"/"on"/"oui" legacy -> Full ; sinon parse none/important/partial/full
      // (n3NotifModeFromString gere deja checked/unchecked/none/0 ; fallback None
      // pour rester conservateur sur une valeur inconnue, comme l'ancien bool).
      if (raw && readBoolValue(notifVal, false)) {
        outConfig.notifMode = n3NotifModeFromString(raw, N3NotifMode::Full);
      } else {
        outConfig.notifMode = n3NotifModeFromString(raw, N3NotifMode::None);
      }
    } else {
      outConfig.notifMode = N3NotifMode::None;
    }
  }
  outConfig.mailNotif = (outConfig.notifMode != N3NotifMode::None);
  outConfig.forceWakeUp = readBoolValue(doc["104"], false);
  outConfig.sleepTimeSeconds = readU32Value(doc["105"], TIME_TO_SLEEP);
  if (outConfig.sleepTimeSeconds < REMOTE_SLEEP_MIN_SECONDS) outConfig.sleepTimeSeconds = REMOTE_SLEEP_MIN_SECONDS;
  if (outConfig.sleepTimeSeconds > REMOTE_SLEEP_MAX_SECONDS) outConfig.sleepTimeSeconds = REMOTE_SLEEP_MAX_SECONDS;
  outConfig.resetMode = readBoolValue(doc["106"], false);

  const CameraImageSettings def = cameraDefaultImageSettings();
  outConfig.image.aeLevel = readBoundedInt(doc["109"], -2, 2, def.aeLevel);
  outConfig.image.brightness = readBoundedInt(doc["110"], -2, 2, def.brightness);
  outConfig.image.contrast = readBoundedInt(doc["111"], -2, 2, def.contrast);
  outConfig.image.wbMode = readBoundedInt(doc["112"], 0, 4, def.wbMode);
  outConfig.photoStartHour = readBoundedInt(doc["113"], 0, 23, -1);
  outConfig.photoEndHour = readBoundedInt(doc["114"], 1, 24, -1);

  return true;
}

int cameraRemotePostFirmwareVersion(const char* targetName, const CameraRemoteDiag& diag) {
  N3DataField fields[] = {
    {"api_key", API_KEY},
    {"version", FIRMWARE_VERSION},
    {"board", String(REMOTE_BOARD_ID)},
    {"sensor", String(targetName ? targetName : "cam")},
    {"sd", String(diag.sdState)},
    {"lost", String(diag.photosLost)},
    {"camfail", String(diag.camFailStreak)},
    {"rssi", String(diag.rssi)},
    {"reset", String(diag.resetReason ? diag.resetReason : "unknown")},
    {"ae", String(diag.image.aeLevel)},
    {"wb", String(diag.image.wbMode)},
  };

  N3PostConfig cfg = {};
  cfg.url = REMOTE_VERSION_POST_URL;
  cfg.apiKey = API_KEY;
  cfg.fields = fields;
  cfg.fieldCount = sizeof(fields) / sizeof(fields[0]);
  cfg.onSending = nullptr;
  cfg.onResult = nullptr;
  /* A4 : signature HMAC additive (X-Sig-*) si CAM_DEVICE_HMAC=1 + API_SIG_SECRET + horloge fiable ;
     sinon 0 => auth clé API seule (rétro-compatible). */
  cfg.sigSecret = CAM_DEVICE_SIG_SECRET;
  {
    const unsigned long epoch = static_cast<unsigned long>(time(nullptr));
    cfg.currentEpochSeconds = (epoch >= 1600000000UL) ? epoch : 0UL;
  }
  String postPreview =
      "api_key=<masque>&version=" + String(FIRMWARE_VERSION) +
      "&board=" + String(REMOTE_BOARD_ID) +
      "&sensor=" + String(targetName ? targetName : "cam") +
      "&sd=" + String(diag.sdState) + "&lost=" + String(diag.photosLost) +
      "&camfail=" + String(diag.camFailStreak) + "&rssi=" + String(diag.rssi);
  N3_LOGI("[REMOTE][POST] URL=%s", REMOTE_VERSION_POST_URL);
  N3_LOGD("[REMOTE][POST][PAYLOAD] %s", postPreview.c_str());

  int code = n3DataPost(cfg);
  N3_LOGI("[REMOTE][POST] HTTP=%d", code);
  return code;
}

