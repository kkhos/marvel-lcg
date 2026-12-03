"""Verify the actual APK contains the coherent damage event module set."""
import io
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[3]
paths = [
    "game/message/sender/sender_unit.py",
    "game/world/world_render.py",
    "game/render/descriptor/world.py",
    "game/render/to_descriptor.py",
    "public/js/marvel/client.js",
    "public/js/marvel/mobile-comic-hit.js"
]
apk = root / "mobile/android/app/build/outputs/apk/debug/app-debug.apk"
with zipfile.ZipFile(apk) as outer, zipfile.ZipFile(io.BytesIO(outer.read("assets/game.zip"))) as bundle:
    for path in paths:
        assert bundle.read(path) == (root / path).read_bytes(), f"Stale APK module: {path}"
print("APK damage-event source set verified")
