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
    private TextView status;
    private Button importButton;
    private boolean importing;
    private final java.util.concurrent.ExecutorService executor = java.util.concurrent.Executors.newSingleThreadExecutor();
    private File gameDir() { return new File(getFilesDir(), "game"); }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        immersive();
        if (ZipInstaller.installed(gameDir())) openGame(); else showInstaller();
    }

    private void immersive() {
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
    }
    @Override public void onWindowFocusChanged(boolean focus) { super.onWindowFocusChanged(focus); if (focus) immersive(); }
    @Override public void onConfigurationChanged(Configuration config) { super.onConfigurationChanged(config); immersive(); }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private void showInstaller() {
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL); panel.setGravity(Gravity.CENTER);
        panel.setPadding(dp(24),dp(24),dp(24),dp(24));
        panel.setBackgroundColor(Color.rgb(13,17,32));
        TextView title = new TextView(this);
        title.setText("마블 챔피언스 JS"); title.setTextSize(26); title.setTextColor(0xffffd23f);
        panel.addView(title);
        status = new TextView(this);
        status.setText("원본 0.1.8 ZIP을 한 번 설치하세요.\n설치 후에는 인터넷 없이 플레이할 수 있습니다.\n약 500MB 이상의 여유 공간을 권장합니다.");
        status.setTextColor(Color.WHITE); status.setGravity(Gravity.CENTER);
        status.setPadding(0,dp(16),0,dp(16));
        panel.addView(status);
        importButton = new Button(this);
        importButton.setText("원본 ZIP 선택");
        importButton.setOnClickListener(v -> {
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            i.setType("*/*"); i.addCategory(Intent.CATEGORY_OPENABLE);
            try { startActivityForResult(i,PICK_ZIP); }
            catch (Exception e) { status.setText("파일 선택기를 열 수 없습니다."); }
        });
        panel.addView(importButton);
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
                if (ZipInstaller.installed(gameDir())) openGame();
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
                html = html.replace("</head>", "<style>[data-act=modeonline]{display:none!important}</style></head>");
                in = new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8));
            } else in = new BufferedInputStream(new FileInputStream(f));
            Map<String,String> headers = new HashMap<>();
            headers.put("Cache-Control","no-store");
            return new WebResourceResponse(type, type.startsWith("text/") || type.equals("application/javascript") || type.equals("application/json") ? "UTF-8" : null,
                200,"OK",headers,in);
        } catch (IOException e) { return denied(); }
    }

    private void openGame() {
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(13,17,32));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r) {
                return resource(r.getUrl());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r) { return !local(r.getUrl()); }
            @Override public boolean onRenderProcessGone(WebView v,RenderProcessGoneDetail detail) {
                v.destroy(); web=null;
                new AlertDialog.Builder(MainActivity.this).setMessage("화면 프로세스가 종료되었습니다. 앱을 다시 실행하세요.")
                    .setPositiveButton("닫기",(d,w)->finish()).setCancelable(false).show();
                return true;
            }
        });
        setContentView(web);
        web.loadUrl(HOME);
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
        if(web!=null){web.destroy();web=null;}
        executor.shutdown();
        super.onDestroy();
    }
}
