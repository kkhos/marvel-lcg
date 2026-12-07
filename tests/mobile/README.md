# Mobile UI regression
Only Android-like landscape Chromium (915 x 412 CSS px, touch). No emulator or desktop suite.
The real local game server runs in a disposable test process; deterministic synthetic artwork avoids downloading licensed cards and does not test the production artwork service.
Run from the repository root with Python 3.12, Node 22:
```sh
python -m pip install -r mobile/android/requirements-mobile.txt playwright==1.51.0
python -m playwright install --with-deps chromium
npx --yes --package typescript@5.9.3 tsc -p public/js/tsconfig.json
mkdir -p test-results/mobile
python -u tests/mobile/server.py >test-results/mobile/server.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
python tests/mobile/test_mobile.py
```
CI uploads screenshots, Playwright traces and server/browser logs even on failure.
Open a trace with `python -m playwright show-trace test-results/mobile/test_gameplay_settings_and_mulligan.zip`.
This first suite covers setup, card viewer, starting a game, settings tap-through and mulligan selection. It does not establish pixel-perfect baselines or verify native WebView, APK install, Android back or real artwork downloads. Extend with stable gameplay fixtures before adding screenshot comparisons.

## Campaign readiness: live mobile flow

The live mulligan/save/resume/end-turn regression taps real controls, checks successful game POSTs, verifies a real quick-save file, compares the resumed hero/villain and game step, and confirms deletion. It runs in the existing mobile CI gate, before APK assembly. A fresh page load is covered, not Android process death. Keep this test deterministic (seed 42); preserve existing live attack and synthetic layout tests. Next: bounded legal-action runner through multiple rounds, real victory/defeat, campaign record persistence and scenario transitions. Do not treat unsupported forced choices as successful completion.

The bounded round runner reads legal choices from the client, then taps only visible controls/cards. It uses seed 42, basic actions and optional passes, requires round 3 to be reached, and fails on a stalled/early-ended run or action/time budget. The per-action JSON trace is uploaded with existing artifacts. It is a smoke policy, not a general-purpose AI or a guarantee of victory.

## Red Skull campaign entry (mobile MVP)
The mobile home menu opens a five-scenario selector, reuses the original campaign settings endpoint and game setup, and locks the campaign ID for the chosen expansion. The regression checks the actual campaign launch payload and saved record. Rewards, completion and next-scenario selection are manual in this MVP; no automatic campaign progression is claimed.

Campaign result transition: server verifies the current game ID, campaign, real victory, and non-replay status before persisting one completion marker per stage and remaining health. The next setup reuses the current party/difficulty, opens the existing reward log and requires explicit successful save before launch. Reward choices are manual; automatic card-specific rewards are not inferred. Tests reject completion of an unfinished campaign. Native WebView and the real victory-to-next-scenario sequence still need verification.

CI timing correction: Crossbones setup reveals an experimental weapon before the initial hand, so deterministic campaign smoke tests disable the optional reveal pause. Round runner targets use live highlight classes and Playwright's stable element tap, with at most three retries on the same unchanged prompt. Stalls remain failures and print the current prompt and recent actions to CI logs.
