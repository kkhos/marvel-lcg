#!/usr/bin/env bash
set -euo pipefail
pkg=io.github.kkhos.marvelchampionsjs
activity="$pkg/.MainActivity"
out=mobile/js-android/test-results
mkdir -p "$out"
collect() {
  adb logcat -d > "$out/logcat.txt" || true
  adb shell dumpsys activity activities > "$out/activities.txt" || true
  adb exec-out screencap -p > "$out/screen.png" || true
}
trap collect EXIT
adb install -r mobile/js-android/app/build/outputs/apk/debug/app-debug.apk
adb logcat -c
adb shell am start -W -n "$activity"
wait_text() {
  local needle="$1"
  for attempt in $(seq 1 20); do
    adb shell uiautomator dump /sdcard/marvel-window.xml >/dev/null 2>&1 || true
    adb shell cat /sdcard/marvel-window.xml > "$out/window.xml" || true
    if grep -Fq "$needle" "$out/window.xml" && adb shell pidof "$pkg" | grep -q '[0-9]'; then return 0; fi
    sleep 1
  done
  echo "Expected UI not shown: $needle" >&2
  return 1
}
wait_text '원본 ZIP 선택'
adb exec-out screencap -p > "$out/native-launch.png"
# Synthetic game files test only the actual Android launch and WebView loader.
# No original card assets are copied or distributed.
adb shell am force-stop "$pkg"
adb shell run-as "$pkg" mkdir -p files/game/packs files/game/fonts
for name in engine.js deck.js campaigns.js fx.js online.js ui.js packs/index.js packs/core.data.js packs/core.js fonts/ChampionsIcons.ttf .installed; do
  adb shell run-as "$pkg" touch "files/game/$name"
done
printf '%s' '<!doctype html><html><head><meta charset="utf-8"></head><body><div id="app"><h1>MARVEL_JS_SMOKE_OK</h1></div><script>window.__MCUI={};</script></body></html>' | adb shell "run-as $pkg sh -c 'cat > files/game/index.html'"
adb shell am start -W -n "$activity"
wait_text '게임 시작'
# Read the native button bounds instead of assuming the emulator resolution.
python - "$out/window.xml" <<'PY' > "$out/tap.txt"
import re,sys,xml.etree.ElementTree as ET
for n in ET.parse(sys.argv[1]).iter("node"):
    if n.get("text")=="게임 시작":
        x1,y1,x2,y2=map(int,re.findall(r"\d+",n.get("bounds")))
        print((x1+x2)//2,(y1+y2)//2)
        break
else: raise SystemExit("start button not found")
PY
read -r x y < "$out/tap.txt"
adb shell input tap "$x" "$y"
for attempt in $(seq 1 30); do
  if adb logcat -d -s MarvelJS:I | grep -Fq "UI boot completed"; then
    adb shell pidof "$pkg" | grep -q '[0-9]'
    adb exec-out screencap -p > "$out/webview-launch.png"
    echo "Native and WebView startup passed"
    exit 0
  fi
  sleep 1
done
echo "WebView did not reach ready state" >&2
exit 1
