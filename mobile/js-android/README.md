# Marvel Champions JS — Android PoC

별도 앱: `io.github.kkhos.marvelchampionsjs`, versionName `0.1.8-android-poc`.
기존 `mobile/android-poc` 및 Python 엔진은 변경하지 않는다.

## 설치

1. 이 브랜치의 **JS Android APK** Actions 결과에서 APK를 받아 설치한다.
2. 앱을 실행하고 원본 `marvel-champions-mobile-final.zip` (183875182 bytes, 0.1.8)을 선택한다. ZIP을 풀 필요 없다.
3. 최초 설치 이후 오프라인으로 실행한다. 원본의 localStorage 저장소는 별도 패키지 내부에 유지된다.
4. 원본 ZIP을 잘못 선택하면 SHA-256 검증에서 차단한다. 다른 버전 지원은 별도 검토한다.

## 설계

- 공개 저장소에는 제3자 원본/이미지/폰트를 커밋하거나 APK에 내장하지 않는다. 제작자의 포팅 허락은 사용자가 확인했다. 개별 카드 이미지와 폰트의 재배포 권한은 별도 확인 대상이다.
- SAF 선택, 전용 내부 저장소, 검증된 ZIP의 안전한 압축 해제와 원자적 설치.
- 고정 HTTPS 가상 origin을 WebView에서 로컬 제공하여 상대 경로 스크립트/이미지/폰트와 localStorage를 지원.
- WebView HTTPS 가상 origin 로딩을 위해 INTERNET 권한을 선언하지만 외부 요청은 가로채기와 CSP로 차단한다. 외부 스토리지 권한 없음. Google Fonts 외부 요청을 제거하고 시스템 폰트 대체. 원본 온라인 2인 버튼을 숨긴다. 로컬 1인/투핸드 및 캠페인 기능 자체는 원본을 유지한다.
- 전체 화면, 세로/가로 회전, 뒤로가기 종료 확인. 기존 앱과 데이터/패키지 분리.
- 기존 Actions 서명 키를 재사용해 업데이트 시 서명 유지. 원본 ZIP은 앱 설치 후 사용자가 직접 가져온다.
- ZIP 파서 단위 테스트 및 Gradle APK 빌드가 CI에 포함된다. 실제 원본 설치/게임 시작/이미지 표시/저장·복구/회전/투핸드/캠페인은 실기기 확인 필요.
- 현재 원본의 게임 규칙/카드 효과를 변경하거나 정확성을 보증하지 않는다.

## poc2 시작 오류 대응

원본 ZIP SHA-256 및 구조를 재확인했다. HTTPS 가상 origin을 로드할 수 있게 WebView 설정을 명시하고 data/blob 이미지를 WebView 자체 처리로 돌린다. 로컬 JS 시작 확인, 로딩 화면, 오류 복사 및 재실행 기능을 추가했다. 실기기에서 보고된 시작 실패의 정확한 원인은 아직 로그가 없으므로 미확정이다. 패키지 ID와 저장 origin은 유지한다.

## poc3 native launcher

Always display a native launcher before constructing WebView. ZIP installation returns to the launcher, and game start is an explicit button. Keep system bars on the launcher; defer immersive mode to gameplay. Copyable native startup diagnostics include the WebView provider and previously recorded Java crash stack. Existing ZIP and game storage are preserved. CI now gates APK upload on a fresh install and launch plus a synthetic installed-game WebView startup on an API 35 emulator. The actual device-specific crash is not established until runtime evidence is available; fixture assets are not original game assets.
