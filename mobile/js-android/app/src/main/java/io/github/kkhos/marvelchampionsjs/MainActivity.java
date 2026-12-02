package io.github.kkhos.marvelchampionsjs;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

public final class MainActivity extends Activity {
    private static final int PICK_ZIP = 100;
    private static final String HOST = "appassets.androidplatform.net";
    private static final String HOME = "https://" + HOST + "/game/index.html";
    private WebView web;
    private final StringBuilder bootLog = new StringBuilder();
    private boolean bootReady, bootErrorShown;
    private int localRequests, localMisses;
    private FrameLayout gamePanel;
    private TextView loading;
    private final android.os.Handler mainHandler = new android.os.Handler(android.os.Looper.getMainLooper());
    private TextView status;
    private Button importButton;
    private boolean importing;
    private final java.util.concurrent.ExecutorService executor = java.util.concurrent.Executors.newSingleThreadExecutor();
    private File gameDir() { return new File(getFilesDir(), "game"); }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        // First render a native screen. Do not construct WebView, inspect its
        // provider, or request immersive insets during Activity creation.
        android.util.Log.i("MarvelJS","Native Activity onCreate");
        installCrashRecorder();
        try {
            showInstaller();
            android.util.Log.i("MarvelJS","Native launcher content installed");
        } catch (RuntimeException | LinkageError error) {
            record("Native startup: "+android.util.Log.getStackTraceString(error));
            TextView fallback=new TextView(this);
            fallback.setText("마블 챔피언스 JS\n시작 화면 오류\n"+error.toString());
            fallback.setTextIsSelectable(true);
            fallback.setPadding(24,24,24,24);
            setContentView(fallback);
        }
    }

    private void immersive() {
        // Leave the native launcher and file picker in normal system UI.
        if (web==null || isFinishing() || isDestroyed()) return;
        try {
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                c.hide(WindowInsets.Type.systemBars());
            }
        } else getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN |
            View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE |
            View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        } catch (RuntimeException | LinkageError e) {
            record("Immersive mode unavailable: "+e.toString());
        }
    }
    @Override public void onWindowFocusChanged(boolean focus) { super.onWindowFocusChanged(focus); if (focus) immersive(); }
    @Override public void onConfigurationChanged(Configuration config) { super.onConfigurationChanged(config); immersive(); }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private void installCrashRecorder() {
        final File crash=new File(getFilesDir(),"last-startup-error.txt");
        final Thread.UncaughtExceptionHandler previous=Thread.getDefaultUncaughtExceptionHandler();
        Thread.setDefaultUncaughtExceptionHandler((thread,error)->{
            try (PrintWriter out=new PrintWriter(crash,"UTF-8")) {
                out.println("Android "+android.os.Build.VERSION.RELEASE);
                out.println(thread.getName());
                error.printStackTrace(out);
            } catch (Exception ignored) {}
            if(previous!=null)previous.uncaughtException(thread,error);
            else android.os.Process.killProcess(android.os.Process.myPid());
        });
    }
    private void copyReport(String report) {
        android.content.ClipboardManager clipboard=(android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE);
        if(clipboard!=null)clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Marvel JS startup",report));
        Toast.makeText(this,"오류 정보를 복사했습니다.",Toast.LENGTH_SHORT).show();
    }
    private void showInstaller() {
        final boolean installed=ZipInstaller.installed(gameDir());
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL); panel.setGravity(Gravity.CENTER);
        panel.setPadding(dp(24),dp(24),dp(24),dp(24));
        panel.setBackgroundColor(Color.rgb(13,17,32));
        TextView title = new TextView(this);
        title.setText("마블 챔피언스 JS"); title.setTextSize(26); title.setTextColor(0xffffd23f);
        panel.addView(title);
        status = new TextView(this);
        status.setText(installed?"원본 설치 완료 · 게임 시작 버튼을 누르세요.":"원본 0.1.8 ZIP을 한 번 설치하세요.\n설치 후에는 인터넷 없이 플레이할 수 있습니다.\n약 500MB 이상의 여유 공간을 권장합니다.");
        status.setTextColor(Color.WHITE); status.setGravity(Gravity.CENTER);
        status.setPadding(0,dp(16),0,dp(16));
        panel.addView(status);
        importButton = new Button(this);
        importButton.setText(installed?"게임 시작":"원본 ZIP 선택");
        importButton.setOnClickListener(v -> {
            if(installed) {
                importButton.setEnabled(false);
                // This runs after the native launcher has visibly opened.
                openGameSafely();
                return;
            }
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            i.setType("*/*"); i.addCategory(Intent.CATEGORY_OPENABLE);
            try { startActivityForResult(i,PICK_ZIP); }
            catch (Exception e) { status.setText("파일 선택기를 열 수 없습니다."); }
        });
        panel.addView(importButton);
        Button diagnostic = new Button(this);
        diagnostic.setText("시작 진단 복사");
        diagnostic.setOnClickListener(v->{
            String report="Marvel JS "+BuildConfig.VERSION_NAME+" / Android "+android.os.Build.VERSION.RELEASE+
                "\nNative launcher OK / ZIP installed: "+installed+"\n";
            try {
                if(android.os.Build.VERSION.SDK_INT>=26) {
                    android.content.pm.PackageInfo provider=WebView.getCurrentWebViewPackage();
                    report+="WebView: "+(provider==null?"not available":provider.packageName+" "+provider.versionName)+"\n";
                }
            } catch (RuntimeException | LinkageError e) { report+="WebView provider: "+e.toString()+"\n"; }
            File crash=new File(getFilesDir(),"last-startup-error.txt");
            if(crash.isFile()) {
                try (BufferedReader r=new BufferedReader(new InputStreamReader(new FileInputStream(crash),StandardCharsets.UTF_8))) {
                    String line;int count=0;
                    while((line=r.readLine())!=null&&count++<100)report+=line+"\n";
                } catch(IOException e){report+=e.toString();}
            }
            synchronized(this){report+=bootLog.toString();}
            copyReport(report);
        });
        panel.addView(diagnostic);
        ScrollView scroll = new ScrollView(this); scroll.setFillViewport(true); scroll.addView(panel);
        setContentView(scroll);
    }

    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if (request != PICK_ZIP || result != RESULT_OK || data == null || data.getData() == null || importing) return;
        Uri uri = data.getData();
        importing = true;
        importButton.setEnabled(false); status.setText("원본 확인 및 카드 데이터 설치 중…");
        executor.execute(() -> {
            String failure = null;
            try (InputStream in = getContentResolver().openInputStream(uri)) {
                if (in == null) throw new IOException("파일을 열 수 없습니다.");
                ZipInstaller.install(in,getFilesDir());
            } catch (Exception e) { failure = e.getMessage(); if (failure == null) failure = "설치 오류"; }
            final String error = failure;
            runOnUiThread(() -> {
                importing = false;
                if (isFinishing() || isDestroyed()) return;
                if (ZipInstaller.installed(gameDir())) showInstaller();
                else { status.setText("설치 실패: " + error); importButton.setEnabled(true); }
            });
        });
    }

    private static String mime(String path) {
        if (path.endsWith(".html")) return "text/html";
        if (path.endsWith(".js")) return "application/javascript";
        if (path.endsWith(".css")) return "text/css";
        if (path.endsWith(".json")) return "application/json";
        if (path.endsWith(".ttf")) return "font/ttf";
        if (path.endsWith(".avif")) return "image/avif";
        if (path.endsWith(".webp")) return "image/webp";
        if (path.endsWith(".png")) return "image/png";
        if (path.endsWith(".jpeg") || path.endsWith(".jpg")) return "image/jpeg";
        if (path.endsWith(".svg")) return "image/svg+xml";
        return "application/octet-stream";
    }
    private static WebResourceResponse denied() {
        return new WebResourceResponse("text/plain","UTF-8",404,"Not Found",new HashMap<>(),
            new ByteArrayInputStream(new byte[0]));
    }
    private static boolean local(Uri uri) { return "https".equals(uri.getScheme()) && HOST.equals(uri.getHost()) && uri.getPort()==-1; }
    private WebResourceResponse resource(Uri uri) {
        String path = uri.getPath();
        if (!local(uri) || path == null || !path.startsWith("/game/")) return denied();
        try {
            String rel = path.substring(6);
            File f = new File(gameDir(),rel);
            if (!f.getCanonicalPath().startsWith(gameDir().getCanonicalPath()+File.separator) || !f.isFile() || rel.startsWith(".")) return denied();
            String type = mime(rel);
            InputStream in;
            if (rel.equals("index.html")) {
                // Keep the source archive immutable; adapt the served HTML only.
                String html;
                try (InputStream input = new FileInputStream(f); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
                    byte[] b = new byte[8192]; int n;
                    while ((n=input.read(b))!=-1) output.write(b,0,n);
                    html = new String(output.toByteArray(),StandardCharsets.UTF_8);
                }
                // Google Fonts are optional; use existing Korean system fallbacks.
                // Hide remote 2P because Claude cloud storage is unavailable.
                html = html.replaceAll("(?im)^<link[^>]*(?:fonts\\.googleapis\\.com|fonts\\.gstatic\\.com)[^>]*>\\s*", "");
                html = html.replace("</head>", "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'none'; frame-src 'none'; object-src 'none'; form-action 'none'; base-uri 'none'\"><style>[data-act=modeonline]{display:none!important}</style></head>");
                in = new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8));
            } else in = new BufferedInputStream(new FileInputStream(f));
            Map<String,String> headers = new HashMap<>();
            headers.put("Cache-Control","no-store");
            return new WebResourceResponse(type, type.startsWith("text/") || type.equals("application/javascript") || type.equals("application/json") ? "UTF-8" : null,
                200,"OK",headers,in);
        } catch (IOException e) { return denied(); }
    }

    private synchronized void record(String line) {
        if (bootLog.length() < 16000) bootLog.append(line).append('\n');
        android.util.Log.i("MarvelJS",line);
    }
    private void openGameSafely() {
        try { openGame(); }
        catch (RuntimeException | LinkageError error) {
            record("WebView startup: "+android.util.Log.getStackTraceString(error));
            showBootError("게임 화면을 시작하지 못했습니다.");
        }
    }
    private void showBootError(String message) {
        if (isFinishing() || isDestroyed() || bootErrorShown) return;
        bootErrorShown=true;
        String details;
        synchronized(this) { details="Android "+android.os.Build.VERSION.RELEASE+
            "\n로컬 요청: "+localRequests+" / 누락: "+localMisses+"\n"+bootLog.toString(); }
        final String report=message+"\n"+details;
        if (loading!=null) loading.setText(message+"\n아래 오류 정보를 복사해 주세요.");
        new AlertDialog.Builder(this).setTitle("마블 챔피언스 JS 실행 오류")
            .setMessage(report)
            .setNeutralButton("오류 복사",(d,w)->{
                android.content.ClipboardManager clipboard=(android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE);
                if(clipboard!=null)clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Marvel JS boot",report));
                Toast.makeText(this,"오류 정보를 복사했습니다.",Toast.LENGTH_SHORT).show();
                bootErrorShown=false; showBootError(message);
            })
            .setPositiveButton("시작 화면",(d,w)->recreate())
            .setNegativeButton("닫기",(d,w)->finish()).setCancelable(false).show();
    }

    private void checkBoot(WebView view, int remaining) {
        if(web!=view || bootReady || bootErrorShown || isFinishing() || isDestroyed()) return;
        view.evaluateJavascript("Boolean(window.__MCUI && document.querySelector('#app') && document.querySelector('#app').childElementCount)", value -> {
            if(web!=view || bootErrorShown || isFinishing() || isDestroyed())return;
            if("true".equals(value)) {
                bootReady=true;
                if(loading!=null)loading.setVisibility(View.GONE);
                record("UI boot completed");
            } else if(remaining>0) mainHandler.postDelayed(()->checkBoot(view,remaining-1),500);
            else showBootError("게임 초기 화면이 표시되지 않았습니다.");
        });
    }

    private void openGame() {
        bootReady=false;bootErrorShown=false;
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        record("Starting local game: "+HOME);
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(13,17,32));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        // HTTPS origin is virtual and all HTTP(S) requests are intercepted locally.
        // The INTERNET manifest permission allows the WebView loader to proceed.
        settings.setBlockNetworkLoads(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        settings.setBlockNetworkImage(false);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onConsoleMessage(ConsoleMessage m) {
                if (!bootReady && (m.messageLevel()==ConsoleMessage.MessageLevel.ERROR || m.messageLevel()==ConsoleMessage.MessageLevel.WARNING))
                    record("JS "+m.messageLevel()+": "+m.message()+" ("+m.sourceId()+":"+m.lineNumber()+")");
                return true;
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r) {
                Uri uri=r.getUrl();
                // data: images and blob: resources must retain WebView's own handling.
                String scheme=uri.getScheme();
                if ("data".equals(scheme) || "blob".equals(scheme)) return null;
                WebResourceResponse response=resource(uri);
                if (local(uri)) synchronized(MainActivity.this) {
                    localRequests++;
                    if(response.getStatusCode()!=200) {
                        localMisses++;
                        if(!bootReady)record("Missing local resource: "+uri.getPath());
                    }
                }
                return response;
            }
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r) { return !local(r.getUrl()); }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError error) {
                record("Load error "+error.getErrorCode()+": "+error.getDescription()+" ("+r.getUrl().getPath()+")");
                if(r.isForMainFrame())showBootError("게임 파일을 읽지 못했습니다.");
            }
            @Override public void onReceivedHttpError(WebView v, WebResourceRequest r, WebResourceResponse error) {
                if(r.isForMainFrame()) {
                    record("Main document HTTP "+error.getStatusCode());
                    showBootError("게임 시작 문서를 읽지 못했습니다.");
                }
            }
            @Override public void onPageFinished(WebView v,String url) {
                if(HOME.equals(url))checkBoot(v,30);
            }
            @Override public boolean onRenderProcessGone(WebView v,RenderProcessGoneDetail detail) {
                if(gamePanel!=null)gamePanel.removeView(v);
                v.destroy(); web=null;
                record("WebView renderer terminated; crash="+detail.didCrash());
                showBootError("화면 프로세스가 종료되었습니다.");
                return true;
            }
        });
        gamePanel=new FrameLayout(this);
        gamePanel.addView(web,new FrameLayout.LayoutParams(-1,-1));
        loading=new TextView(this);
        loading.setText("게임 화면을 불러오는 중…");
        loading.setTextColor(Color.WHITE);loading.setTextSize(18);
        loading.setBackgroundColor(Color.rgb(13,17,32));loading.setGravity(Gravity.CENTER);
        gamePanel.addView(loading,new FrameLayout.LayoutParams(-1,-1));
        setContentView(gamePanel);
        web.loadUrl(HOME);
        final WebView started=web;
        mainHandler.postDelayed(()->{
            if(web==started && !bootReady && !bootErrorShown)showBootError("게임 시작 시간이 초과되었습니다.");
        },25000);
        immersive();
    }

    @Override public void onBackPressed() {
        if (importing) return;
        if (web == null) { super.onBackPressed(); return; }
        if (web.canGoBack()) { web.goBack(); return; }
        new AlertDialog.Builder(this).setMessage("앱을 종료할까요? 원본 앱의 저장 기능을 사용해 진행 상황을 확인하세요.")
            .setNegativeButton("계속 플레이",null).setPositiveButton("종료",(d,w)->finish()).show();
    }
    @Override protected void onPause() { if(web!=null) web.onPause(); super.onPause(); }
    @Override protected void onResume() { super.onResume(); if(web!=null) web.onResume(); immersive(); }
    @Override protected void onDestroy() {
        mainHandler.removeCallbacksAndMessages(null);
        if(web!=null){if(gamePanel!=null)gamePanel.removeView(web);web.destroy();web=null;}
        executor.shutdown();
        super.onDestroy();
    }
}
