package cn.counselor.hanworkbench;

import android.app.Activity;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.provider.Settings;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class MainActivity extends Activity {
    private static final int REQ_PICK_FILE = 1001;
    private static final int REQ_INSTALL_PERM = 1002;
    private static final String STATE_FILE_NAME = "workbench_state.json";
    private static final String AI_CONFIG_FILE_NAME = "ai_config.json";
    private static final String UPDATE_APK_CACHE_NAME = "han_workbench_update.apk";
    private static final int MAX_SYNC_FILE_BYTES = 20 * 1024 * 1024;

    private FrameLayout rootContainer;
    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private boolean pageReady = false;
    private String pendingIncomingName = null;
    private String pendingIncomingContent = null;
    private boolean pendingInstallAfterPerm = false;
    private long lastBackPressMs = 0L;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // 根容器背景与顶栏/底栏默认衔接苹果极简白 #F5F5F7，运行时随 JS 黑白主题动态切换
        rootContainer = new FrameLayout(this);
        rootContainer.setBackgroundColor(Color.parseColor("#F5F5F7"));
        rootContainer.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
        ));

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#F5F5F7"));
        webView.setLayoutParams(new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
        ));
        rootContainer.addView(webView);
        setContentView(rootContainer);

        // 原生安全区适配：
        // - Android 11+ (API 30+)：显式开启 Edge-to-Edge 并由单一 WindowInsets 监听器统一内缩，
        //   避免 Android 11~14 默认 decorFitsSystemWindows=true 产生双倍状态栏/键盘内边距。
        // - Android 8~10 (API 26~29)：保持系统默认非沉浸布局与 adjustResize，原生自动避开状态栏与导航栏。
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            rootContainer.setOnApplyWindowInsetsListener((v, insets) -> {
                Insets bars = insets.getInsets(
                        WindowInsets.Type.systemBars()
                                | WindowInsets.Type.displayCutout()
                                | WindowInsets.Type.ime()
                );
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                return WindowInsets.CONSUMED;
            });
            rootContainer.requestApplyInsets();
        }

        // 初始化浅色状态栏/导航栏深色图标（兼容 Android 8 ~ Android 16，随后可由 JS setSystemBarDark 动态切换）
        applySystemBarAppearance(false);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setTextZoom(100);

        webView.addJavascriptInterface(new AndroidBridge(), "AndroidBridge");

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (uri == null) return false;
                String scheme = uri.getScheme() != null ? uri.getScheme().toLowerCase() : "";
                if ("tel".equals(scheme)) {
                    try {
                        startActivity(new Intent(Intent.ACTION_DIAL, uri));
                    } catch (Exception e) {
                        Toast.makeText(MainActivity.this, "无法打开拨号盘", Toast.LENGTH_SHORT).show();
                    }
                    return true;
                }
                if ("http".equals(scheme) || "https".equals(scheme)) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, uri));
                    } catch (Exception e) {
                        Toast.makeText(MainActivity.this, "无法打开外部链接", Toast.LENGTH_SHORT).show();
                    }
                    return true;
                }
                return false;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                pageReady = true;
                deliverPendingIncomingFile();
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(
                    WebView webView,
                    ValueCallback<Uri[]> callback,
                    FileChooserParams fileChooserParams
            ) {
                if (filePathCallback != null) {
                    filePathCallback.onReceiveValue(null);
                    filePathCallback = null;
                }
                filePathCallback = callback;
                boolean pickImages = false;
                boolean allowMultiple = false;
                if (fileChooserParams != null) {
                    allowMultiple = fileChooserParams.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE;
                    String[] accepts = fileChooserParams.getAcceptTypes();
                    if (accepts != null) {
                        for (String a : accepts) {
                            if (a != null && a.toLowerCase().startsWith("image/")) {
                                pickImages = true;
                                break;
                            }
                        }
                    }
                }
                Intent intent;
                if (pickImages) {
                    intent = new Intent(Intent.ACTION_GET_CONTENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType("image/*");
                    if (allowMultiple) {
                        intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                    }
                    intent = Intent.createChooser(intent, "选择照片或聊天截图");
                } else {
                    intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    intent.setType("*/*");
                    if (allowMultiple) {
                        intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                    }
                }
                try {
                    startActivityForResult(intent, REQ_PICK_FILE);
                    return true;
                } catch (Exception e) {
                    filePathCallback = null;
                    Toast.makeText(MainActivity.this, "无法打开文件选择器", Toast.LENGTH_SHORT).show();
                    return false;
                }
            }
        });

        handleIncomingIntent(getIntent());
        webView.loadUrl("file:///android_asset/mobile_workbench.html");
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIncomingIntent(intent);
    }

    private void handleIncomingIntent(Intent intent) {
        if (intent == null) return;
        String action = intent.getAction();
        Uri uri = null;
        if (Intent.ACTION_VIEW.equals(action)) {
            uri = intent.getData();
        } else if (Intent.ACTION_SEND.equals(action)) {
            uri = intent.getParcelableExtra(Intent.EXTRA_STREAM);
        }
        if (uri == null) return;

        try {
            String displayName = queryDisplayName(uri);
            String content = readTextFromUri(uri);
            if (content != null && !content.trim().isEmpty()) {
                pendingIncomingName = displayName != null ? displayName : "同步包.wbpkg";
                pendingIncomingContent = content;
                deliverPendingIncomingFile();
            }
        } catch (Exception e) {
            Toast.makeText(this, "读取同步包失败：" + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    private void deliverPendingIncomingFile() {
        if (!pageReady || pendingIncomingContent == null || webView == null) return;
        final String name = pendingIncomingName != null ? pendingIncomingName : "同步包.wbpkg";
        final String content = pendingIncomingContent;
        pendingIncomingName = null;
        pendingIncomingContent = null;
        runOnUiThread(() -> {
            String js = "if (window.onNativeIncomingSyncFile) { window.onNativeIncomingSyncFile("
                    + jsQuote(name) + "," + jsQuote(content) + "); }";
            webView.evaluateJavascript(js, null);
        });
    }

    private String queryDisplayName(Uri uri) {
        if ("content".equals(uri.getScheme())) {
            try (Cursor c = getContentResolver().query(
                    uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
                if (c != null && c.moveToFirst()) {
                    return c.getString(0);
                }
            } catch (Exception ignored) {}
        }
        String last = uri.getLastPathSegment();
        return last != null ? last : "同步包.wbpkg";
    }

    private String readTextFromUri(Uri uri) throws Exception {
        try (InputStream is = getContentResolver().openInputStream(uri)) {
            if (is == null) return null;
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int total = 0;
            int n;
            while ((n = is.read(buf)) != -1) {
                total += n;
                if (total > MAX_SYNC_FILE_BYTES) {
                    throw new IllegalArgumentException("文件体积超过 20MB 上限");
                }
                bos.write(buf, 0, n);
            }
            return new String(bos.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    private static String jsQuote(String s) {
        if (s == null) return "\"\"";
        StringBuilder sb = new StringBuilder(s.length() + 16);
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '\\': sb.append("\\\\"); break;
                case '"': sb.append("\\\""); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                case '\u2028': sb.append("\\u2028"); break;
                case '\u2029': sb.append("\\u2029"); break;
                default: sb.append(c); break;
            }
        }
        sb.append('"');
        return sb.toString();
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_PICK_FILE) {
            if (filePathCallback == null) return;
            Uri[] result = null;
            if (resultCode == Activity.RESULT_OK && data != null) {
                ClipData clip = data.getClipData();
                if (clip != null && clip.getItemCount() > 0) {
                    int cnt = Math.min(clip.getItemCount(), 3);
                    result = new Uri[cnt];
                    for (int i = 0; i < cnt; i++) {
                        result[i] = clip.getItemAt(i).getUri();
                    }
                } else {
                    Uri uri = data.getData();
                    if (uri != null) {
                        result = new Uri[]{uri};
                    }
                }
            }
            filePathCallback.onReceiveValue(result);
            filePathCallback = null;
        } else if (requestCode == REQ_INSTALL_PERM) {
            if (pendingInstallAfterPerm) {
                pendingInstallAfterPerm = false;
                if (Build.VERSION.SDK_INT < 26 || getPackageManager().canRequestPackageInstalls()) {
                    launchApkInstaller();
                } else {
                    emitJsCallback("onNativeUpdateInstallStatus",
                            "{\"state\":\"error\",\"message\":\"未开启「允许安装未知应用」权限，请开启后再次点击安装\"}");
                }
            }
        }
    }

    private void emitJsCallback(String fnName, String jsonLiteral) {
        if (webView == null) return;
        runOnUiThread(() -> webView.evaluateJavascript(
                "if (window." + fnName + ") { window." + fnName + "(" + jsonLiteral + "); }",
                null
        ));
    }

    private void launchApkInstaller() {
        try {
            File apkFile = new File(new File(getCacheDir(), "sync"), UPDATE_APK_CACHE_NAME);
            if (!apkFile.exists()) {
                emitJsCallback("onNativeUpdateInstallStatus",
                        "{\"state\":\"error\",\"message\":\"安装包缓存不存在，请重新点击下载安装\"}");
                return;
            }
            Uri apkUri = new Uri.Builder()
                    .scheme("content")
                    .authority(SyncFileProvider.AUTHORITY)
                    .appendPath(UPDATE_APK_CACHE_NAME)
                    .build();

            Intent intent = new Intent(Intent.ACTION_VIEW);
            intent.setDataAndType(apkUri, "application/vnd.android.package-archive");
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent);
            emitJsCallback("onNativeUpdateInstallStatus",
                    "{\"state\":\"installing\",\"message\":\"已打开安卓系统安装界面，请点击「更新 / 安装」完成覆盖升级\"}");
        } catch (Exception e) {
            emitJsCallback("onNativeUpdateInstallStatus",
                    "{\"state\":\"error\",\"message\":" + AppUpdater.jsonQuote("调起系统安装器失败：" + e.getMessage()) + "}");
        }
    }

    @Override
    public void onBackPressed() {
        if (webView != null) {
            webView.evaluateJavascript(
                    "window.handleAndroidBack ? window.handleAndroidBack() : false",
                    val -> {
                        if ("true".equals(val)) return;
                        long now = System.currentTimeMillis();
                        if (now - lastBackPressMs < 2000L) {
                            finish();
                        } else {
                            lastBackPressMs = now;
                            Toast.makeText(MainActivity.this, "再按一次返回键退出工作台", Toast.LENGTH_SHORT).show();
                        }
                    }
            );
        } else {
            super.onBackPressed();
        }
    }

    private void applySystemBarAppearance(final boolean isDark) {
        int bgColor = isDark ? Color.BLACK : Color.parseColor("#F5F5F7");
        getWindow().setStatusBarColor(bgColor);
        getWindow().setNavigationBarColor(bgColor);
        if (rootContainer != null) {
            rootContainer.setBackgroundColor(bgColor);
        }
        if (webView != null) {
            webView.setBackgroundColor(bgColor);
        }
        View target = rootContainer != null ? rootContainer : getWindow().getDecorView();
        target.post(() -> {
            if (Build.VERSION.SDK_INT >= 30) {
                WindowInsetsController controller = getWindow().getInsetsController();
                if (controller != null) {
                    int mask = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                            | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                    controller.setSystemBarsAppearance(isDark ? 0 : mask, mask);
                }
            } else if (Build.VERSION.SDK_INT >= 27) {
                View decor = getWindow().getDecorView();
                int flags = decor.getSystemUiVisibility();
                int lightMask = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
                decor.setSystemUiVisibility(isDark ? (flags & ~lightMask) : (flags | lightMask));
            }
        });
    }

    private final class AndroidBridge {
        @JavascriptInterface
        public void setSystemBarDark(final boolean isDark) {
            runOnUiThread(() -> applySystemBarAppearance(isDark));
        }

        @JavascriptInterface
        public void saveState(String json) {
            if (json == null) return;
            try {
                byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
                File tmp = new File(getFilesDir(), STATE_FILE_NAME + ".tmp");
                File target = new File(getFilesDir(), STATE_FILE_NAME);
                try (FileOutputStream fos = new FileOutputStream(tmp)) {
                    fos.write(bytes);
                    fos.flush();
                    fos.getFD().sync();
                }
                // Linux/Android 同目录 renameTo 原子替换目标文件，避免先 delete 导致意外断电丢数据
                if (!tmp.renameTo(target)) {
                    try (FileOutputStream fos = new FileOutputStream(target)) {
                        fos.write(bytes);
                        fos.flush();
                        fos.getFD().sync();
                    }
                    //noinspection ResultOfMethodCallIgnored
                    tmp.delete();
                }
            } catch (Exception ignored) {}
        }

        @JavascriptInterface
        public String loadState() {
            return readInternalTextFile(STATE_FILE_NAME);
        }

        @JavascriptInterface
        public void saveAiConfig(String json) {
            writeInternalTextFile(AI_CONFIG_FILE_NAME, json);
        }

        @JavascriptInterface
        public String loadAiConfig() {
            return readInternalTextFile(AI_CONFIG_FILE_NAME);
        }

        @JavascriptInterface
        public void callAiApiAsync(String reqId, String urlStr, String apiKey, String bodyJson) {
            new Thread(() -> {
                String resJson;
                HttpURLConnection conn = null;
                try {
                    if (urlStr == null || (!urlStr.startsWith("https://") && !urlStr.startsWith("http://"))) {
                        throw new IllegalArgumentException("无效的大模型接口地址");
                    }
                    URL url = new URL(urlStr);
                    String host = url.getHost() != null ? url.getHost().toLowerCase() : "";
                    if ("127.0.0.1".equals(host) || "localhost".equals(host)) {
                        conn = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
                    } else {
                        conn = (HttpURLConnection) url.openConnection();
                    }
                    conn.setRequestMethod("POST");
                    conn.setConnectTimeout(20000);
                    conn.setReadTimeout(90000);
                    conn.setDoOutput(true);
                    conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
                    conn.setRequestProperty("Accept", "application/json");
                    if (apiKey != null && !apiKey.trim().isEmpty()) {
                        conn.setRequestProperty("Authorization", "Bearer " + apiKey.trim());
                    }
                    byte[] payload = (bodyJson != null ? bodyJson : "{}").getBytes(StandardCharsets.UTF_8);
                    try (OutputStream os = conn.getOutputStream()) {
                        os.write(payload);
                        os.flush();
                    }

                    int code = conn.getResponseCode();
                    InputStream is = code < 400 ? conn.getInputStream() : conn.getErrorStream();
                    String respBody = "";
                    if (is != null) {
                        try (InputStream stream = is; ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
                            byte[] buf = new byte[8192];
                            int n;
                            while ((n = stream.read(buf)) != -1) {
                                bos.write(buf, 0, n);
                            }
                            respBody = new String(bos.toByteArray(), StandardCharsets.UTF_8);
                        }
                    }
                    if (code < 400) {
                        resJson = "{\"ok\":true,\"status\":" + code + ",\"body\":" + AppUpdater.jsonQuote(respBody) + "}";
                    } else {
                        String snippet = respBody.length() > 260 ? respBody.substring(0, 260) : respBody;
                        resJson = "{\"ok\":false,\"status\":" + code + ",\"error\":" + AppUpdater.jsonQuote("大模型接口返回错误 (" + code + ")：" + snippet) + "}";
                    }
                } catch (Exception e) {
                    String msg = e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName();
                    resJson = "{\"ok\":false,\"status\":0,\"error\":" + AppUpdater.jsonQuote("网络请求失败：" + msg) + "}";
                } finally {
                    if (conn != null) conn.disconnect();
                }
                emitJsCallback("onNativeAiResponse", "{\"reqId\":" + AppUpdater.jsonQuote(reqId) + ",\"result\":" + resJson + "}");
            }).start();
        }

        private void writeInternalTextFile(String fileName, String content) {
            if (content == null) return;
            try {
                byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
                File tmp = new File(getFilesDir(), fileName + ".tmp");
                File target = new File(getFilesDir(), fileName);
                try (FileOutputStream fos = new FileOutputStream(tmp)) {
                    fos.write(bytes);
                    fos.flush();
                    fos.getFD().sync();
                }
                if (!tmp.renameTo(target)) {
                    try (FileOutputStream fos = new FileOutputStream(target)) {
                        fos.write(bytes);
                        fos.flush();
                        fos.getFD().sync();
                    }
                    //noinspection ResultOfMethodCallIgnored
                    tmp.delete();
                }
            } catch (Exception ignored) {}
        }

        private String readInternalTextFile(String fileName) {
            File target = new File(getFilesDir(), fileName);
            if (!target.exists()) return "";
            try (FileInputStream fis = new FileInputStream(target);
                 ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
                byte[] buf = new byte[8192];
                int n;
                while ((n = fis.read(buf)) != -1) {
                    bos.write(buf, 0, n);
                }
                return new String(bos.toByteArray(), StandardCharsets.UTF_8);
            } catch (Exception e) {
                return "";
            }
        }

        @JavascriptInterface
        public String encryptSyncPackage(String jsonStr, String password) {
            try {
                return SyncCrypto.encryptSyncPackage(jsonStr, password);
            } catch (Exception e) {
                return "ERR:" + (e.getMessage() != null ? e.getMessage() : "加密失败");
            }
        }

        @JavascriptInterface
        public String decryptSyncPackage(String rawText, String password) {
            try {
                return SyncCrypto.decryptSyncPackage(rawText, password);
            } catch (Exception e) {
                return "ERR:" + (e.getMessage() != null ? e.getMessage() : "解密失败");
            }
        }

        @JavascriptInterface
        public String exportSyncFile(String filename, String content, boolean share) {
            try {
                String safeName = sanitizeFilename(filename);
                byte[] data = content.getBytes(StandardCharsets.UTF_8);

                // 1. 尝试保存一份到手机「下载」目录（即使部分定制系统 MediaStore 异常，也不阻断后续微信分享）
                String savedHint = "";
                try {
                    savedHint = saveToDownloads(safeName, data, "application/octet-stream");
                } catch (Exception dlErr) {
                    if (!share) {
                        throw dlErr;
                    }
                }

                if (!share) {
                    return "已保存到手机下载目录：" + savedHint;
                }

                shareCachedFile(safeName, data, "application/octet-stream", "发送加密同步包（推荐发到微信文件传输助手）");
                return "已加密保存至下载，正在打开分享菜单";
            } catch (Exception e) {
                return "ERR:导出失败（" + e.getMessage() + "）";
            }
        }

        @JavascriptInterface
        public String exportStudentTemplate(boolean share) {
            try {
                String safeName = "学生信息导入模板.xlsx";
                String mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
                byte[] data = ExcelHelper.buildStudentTemplateXlsx();

                String savedHint = "";
                try {
                    savedHint = saveToDownloads(safeName, data, mime);
                } catch (Exception dlErr) {
                    if (!share) {
                        throw dlErr;
                    }
                }
                if (!share) {
                    return "模板已保存到下载目录：" + savedHint;
                }
                shareCachedFile(safeName, data, mime, "分享或使用 WPS / Excel 打开学生信息导入模板");
                return "已生成 Excel 模板并打开分享菜单";
            } catch (Exception e) {
                return "ERR:生成模板失败（" + e.getMessage() + "）";
            }
        }

        @JavascriptInterface
        public String parseStudentSpreadsheet(String filename, String base64Data) {
            try {
                byte[] raw = Base64.getDecoder().decode(base64Data.replaceAll("\\s+", ""));
                return ExcelHelper.parseStudentsToJson(filename, raw);
            } catch (Exception e) {
                return "ERR:" + (e.getMessage() != null ? e.getMessage() : "表格解析失败");
            }
        }

        @JavascriptInterface
        public String parseGenericFile(String filename, String base64Data) {
            try {
                byte[] raw = Base64.getDecoder().decode(base64Data.replaceAll("\\s+", ""));
                return ExcelHelper.parseGenericFileToJson(filename, raw);
            } catch (Exception e) {
                return "ERR:" + (e.getMessage() != null ? e.getMessage() : "文件解析失败");
            }
        }

        @JavascriptInterface
        public String exportTextFile(String filename, String content, String mimeType, boolean share) {
            try {
                String safeName = (filename == null ? "" : filename).replaceAll("[\\\\/:*?\"<>|]", "_").trim();
                if (safeName.isEmpty()) safeName = "工作台导出.txt";
                String mime = (mimeType == null || mimeType.trim().isEmpty()) ? "text/plain;charset=utf-8" : mimeType.trim();
                byte[] data = (content == null ? "" : content).getBytes(StandardCharsets.UTF_8);
                String savedHint = "";
                try {
                    savedHint = saveToDownloads(safeName, data, mime);
                } catch (Exception dlErr) {
                    if (!share) throw dlErr;
                }
                if (!share) {
                    return "已保存到手机下载目录：" + savedHint;
                }
                shareCachedFile(safeName, data, mime, "分享或使用其他应用打开 " + safeName);
                return "已保存并打开分享菜单";
            } catch (Exception e) {
                return "ERR:导出失败（" + e.getMessage() + "）";
            }
        }

        @JavascriptInterface
        public String getAppVersionInfo() {
            String vName = "1.5.0";
            int vCode = 9;
            try {
                PackageInfo pi = getPackageManager().getPackageInfo(getPackageName(), 0);
                if (pi.versionName != null) vName = pi.versionName;
                if (Build.VERSION.SDK_INT >= 28) {
                    vCode = (int) pi.getLongVersionCode();
                } else {
                    //noinspection deprecation
                    vCode = pi.versionCode;
                }
            } catch (Exception ignored) {}
            return "{\"versionName\":" + AppUpdater.jsonQuote(vName) + ",\"versionCode\":" + vCode + "}";
        }

        @JavascriptInterface
        public void checkAppUpdateAsync() {
            new Thread(() -> {
                String vName = "1.5.0";
                int vCode = 9;
                try {
                    PackageInfo pi = getPackageManager().getPackageInfo(getPackageName(), 0);
                    if (pi.versionName != null) vName = pi.versionName;
                    if (Build.VERSION.SDK_INT >= 28) {
                        vCode = (int) pi.getLongVersionCode();
                    } else {
                        //noinspection deprecation
                        vCode = pi.versionCode;
                    }
                } catch (Exception ignored) {}
                String resJson = AppUpdater.checkUpdateJson(vCode, vName, "");
                emitJsCallback("onNativeUpdateCheckResult", resJson);
            }).start();
        }

        @JavascriptInterface
        public void downloadAndInstallApkAsync(String apkUrl, String expectedSha256, String mirrorPrefix) {
            emitJsCallback("onNativeUpdateInstallStatus",
                    "{\"state\":\"downloading\",\"message\":\"正在下载并校验新版安装包...\"}");
            new Thread(() -> {
                try {
                    byte[] apkBytes = AppUpdater.downloadVerifiedApk(apkUrl, expectedSha256, mirrorPrefix);
                    File syncDir = new File(getCacheDir(), "sync");
                    if (!syncDir.exists()) {
                        //noinspection ResultOfMethodCallIgnored
                        syncDir.mkdirs();
                    }
                    File outApk = new File(syncDir, UPDATE_APK_CACHE_NAME);
                    try (FileOutputStream fos = new FileOutputStream(outApk)) {
                        fos.write(apkBytes);
                        fos.flush();
                    }

                    runOnUiThread(() -> {
                        if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
                            pendingInstallAfterPerm = true;
                            emitJsCallback("onNativeUpdateInstallStatus",
                                    "{\"state\":\"need_permission\",\"message\":\"请在跳转页开启「允许安装未知应用」，返回后自动继续安装\"}");
                            Intent permIntent = new Intent(
                                    Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                    Uri.parse("package:" + getPackageName())
                            );
                            startActivityForResult(permIntent, REQ_INSTALL_PERM);
                        } else {
                            launchApkInstaller();
                        }
                    });
                } catch (Exception e) {
                    emitJsCallback("onNativeUpdateInstallStatus",
                            "{\"state\":\"error\",\"message\":" + AppUpdater.jsonQuote(e.getMessage() != null ? e.getMessage() : "更新失败") + "}");
                }
            }).start();
        }

        private void shareCachedFile(String safeName, byte[] data, String mimeType, String chooserTitle) throws Exception {
            File shareDir = new File(getCacheDir(), "sync");
            if (!shareDir.exists()) {
                //noinspection ResultOfMethodCallIgnored
                shareDir.mkdirs();
            }
            File shareFile = new File(shareDir, safeName);
            try (FileOutputStream fos = new FileOutputStream(shareFile)) {
                fos.write(data);
                fos.flush();
            }

            Uri contentUri = new Uri.Builder()
                    .scheme("content")
                    .authority(SyncFileProvider.AUTHORITY)
                    .appendPath(safeName)
                    .build();

            runOnUiThread(() -> {
                Intent sendIntent = new Intent(Intent.ACTION_SEND);
                sendIntent.setType(mimeType);
                sendIntent.putExtra(Intent.EXTRA_STREAM, contentUri);
                sendIntent.putExtra(Intent.EXTRA_SUBJECT, safeName);
                sendIntent.setClipData(ClipData.newRawUri(safeName, contentUri));
                sendIntent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                Intent chooser = Intent.createChooser(sendIntent, chooserTitle);
                startActivity(chooser);
            });
        }

        private String sanitizeFilename(String name) {
            String base = (name == null ? "" : name).replaceAll("[\\\\/:*?\"<>|]", "_").trim();
            if (base.isEmpty()) base = "韩老师手机回传.wbpkg";
            if (!base.endsWith(".wbpkg")) base = base + ".wbpkg";
            return base;
        }

        private String saveToDownloads(String safeName, byte[] data, String mimeType) throws Exception {
            if (Build.VERSION.SDK_INT >= 29) {
                try {
                    ContentResolver resolver = getContentResolver();
                    ContentValues values = new ContentValues();
                    values.put(MediaStore.MediaColumns.DISPLAY_NAME, safeName);
                    values.put(MediaStore.MediaColumns.MIME_TYPE, mimeType);
                    values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
                    Uri uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                    if (uri != null) {
                        try (OutputStream os = resolver.openOutputStream(uri)) {
                            if (os != null) {
                                os.write(data);
                                os.flush();
                                return "Download/" + safeName;
                            }
                        }
                    }
                } catch (Exception ignored) {
                    // 回退到应用专属下载目录
                }
            }
            File dir = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
            if (dir == null) dir = getFilesDir();
            if (!dir.exists()) {
                //noinspection ResultOfMethodCallIgnored
                dir.mkdirs();
            }
            File out = new File(dir, safeName);
            try (FileOutputStream fos = new FileOutputStream(out)) {
                fos.write(data);
                fos.flush();
            }
            return out.getName();
        }
    }
}
