package cn.counselor.hanworkbench;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 零第三方依赖安卓在线更新引擎：
 * - 仅在用户主动点击「检查更新 / 下载安装」时单向 GET 公开 Release 清单与 APK
 * - 绝不发送任何本地学生信息、谈话记录或设备身份标识
 * - 内置国内多条加速镜像自动容灾，并在安装前执行严格 ZIP 头 + SHA-256 完整性校验
 */
public final class AppUpdater {
    public static final String GITHUB_REPO = "GGGG516/counselor-workbench";
    public static final String MANIFEST_FILE = "update-manifest.json";
    private static final int MAX_APK_BYTES = 30 * 1024 * 1024;

    private static final String[][] MIRRORS = {
            {"国内加速通道 1", "https://ghfast.top/"},
            {"国内加速通道 2", "https://gh-proxy.com/"},
            {"GitHub 直连", ""},
    };

    private AppUpdater() {}

    public static String checkUpdateJson(int currentCode, String currentVersion, String customManifestUrl) {
        String rawJson = null;
        String viaSource = "";
        String workingPrefix = "";

        if (customManifestUrl != null && !customManifestUrl.trim().isEmpty()) {
            try {
                byte[] body = httpGet(customManifestUrl.trim(), 7000, 8000, 512 * 1024);
                String text = new String(body, StandardCharsets.UTF_8).trim();
                if (text.startsWith("{") && extractJsonString(text, "apk_version") != null) {
                    rawJson = text;
                    viaSource = "自定义更新源";
                }
            } catch (Exception ignored) {}
        } else {
            String baseManifestUrl = "https://github.com/" + GITHUB_REPO + "/releases/latest/download/" + MANIFEST_FILE;
            for (String[] m : MIRRORS) {
                try {
                    byte[] body = httpGet(m[1] + baseManifestUrl, 6500, 7500, 512 * 1024);
                    String text = new String(body, StandardCharsets.UTF_8).trim();
                    if (text.startsWith("{") && (extractJsonString(text, "apk_version") != null || extractJsonString(text, "version") != null)) {
                        rawJson = text;
                        viaSource = m[0];
                        workingPrefix = m[1];
                        break;
                    }
                } catch (Exception ignored) {}
            }
        }

        if (rawJson == null) {
            return "{\"ok\":false,\"has_update\":false,\"current_version\":" + jsonQuote(currentVersion)
                    + ",\"current_version_code\":" + currentCode
                    + ",\"detail\":" + jsonQuote("暂未连接到在线更新源（请检查网络，或尚未发布首个在线版本）。你也可以直接接收微信发来的新版 .apk 覆盖安装。")
                    + "}";
        }

        String latestApkVer = extractJsonString(rawJson, "apk_version");
        if (latestApkVer == null || latestApkVer.trim().isEmpty()) {
            latestApkVer = extractJsonString(rawJson, "version");
        }
        if (latestApkVer == null) latestApkVer = currentVersion;
        latestApkVer = latestApkVer.trim().replaceFirst("^[vV]", "");

        int latestCode = extractJsonInt(rawJson, "apk_version_code", 0);
        String apkUrl = extractJsonString(rawJson, "apk_url");
        String apkSha = extractJsonString(rawJson, "apk_sha256");
        int apkSize = extractJsonInt(rawJson, "apk_size", 0);
        String notes = extractJsonString(rawJson, "release_notes");
        String pubAt = extractJsonString(rawJson, "published_at");

        if (apkUrl == null || apkUrl.trim().isEmpty()) {
            String pcVer = extractJsonString(rawJson, "version");
            if (pcVer != null && !pcVer.trim().isEmpty()) {
                apkUrl = "https://github.com/" + GITHUB_REPO + "/releases/download/v"
                        + pcVer.trim().replaceFirst("^[vV]", "") + "/韩老师工作台_安卓版.apk";
            } else {
                apkUrl = "";
            }
        }

        boolean hasUpdate = (latestCode > currentCode)
                || (latestCode == 0 && compareSemver(latestApkVer, currentVersion) > 0)
                || compareSemver(latestApkVer, currentVersion) > 0;

        return "{"
                + "\"ok\":true,"
                + "\"current_version\":" + jsonQuote(currentVersion) + ","
                + "\"current_version_code\":" + currentCode + ","
                + "\"has_update\":" + hasUpdate + ","
                + "\"latest_version\":" + jsonQuote(latestApkVer) + ","
                + "\"latest_version_code\":" + latestCode + ","
                + "\"apk_url\":" + jsonQuote(apkUrl) + ","
                + "\"apk_sha256\":" + jsonQuote(apkSha == null ? "" : apkSha.toLowerCase()) + ","
                + "\"apk_size\":" + apkSize + ","
                + "\"published_at\":" + jsonQuote(pubAt == null ? "" : pubAt) + ","
                + "\"release_notes\":" + jsonQuote(notes == null ? "" : notes) + ","
                + "\"via_source\":" + jsonQuote(viaSource) + ","
                + "\"mirror_prefix\":" + jsonQuote(workingPrefix)
                + "}";
    }

    public static byte[] downloadVerifiedApk(String apkUrl, String expectedSha256, String preferredPrefix) throws Exception {
        if (apkUrl == null || apkUrl.trim().isEmpty()) {
            throw new IllegalArgumentException("未找到新版安装包下载地址");
        }
        String cleanUrl = apkUrl.trim();
        Set<String> candidateUrls = new LinkedHashSet<>();
        if (cleanUrl.startsWith("https://github.com/")) {
            if (preferredPrefix != null && !preferredPrefix.isEmpty()) {
                candidateUrls.add(preferredPrefix + cleanUrl);
            }
            for (String[] m : MIRRORS) {
                candidateUrls.add(m[1] + cleanUrl);
            }
        } else {
            candidateUrls.add(cleanUrl);
        }

        String lastErr = "全部下载通道均不可用";
        for (String u : candidateUrls) {
            try {
                byte[] data = httpGet(u, 8000, 45000, MAX_APK_BYTES);
                if (data.length < 10 * 1024 || data[0] != 'P' || data[1] != 'K') {
                    lastErr = "返回的不是有效的 APK 安装包";
                    continue;
                }
                if (expectedSha256 != null && !expectedSha256.trim().isEmpty()) {
                    String calc = sha256Hex(data);
                    if (!calc.equalsIgnoreCase(expectedSha256.trim())) {
                        lastErr = "安装包 SHA-256 校验未通过，已拦截";
                        continue;
                    }
                }
                return data;
            } catch (Exception e) {
                lastErr = e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName();
            }
        }
        throw new IllegalStateException("下载新版 APK 失败（" + lastErr + "）");
    }

    private static byte[] httpGet(String urlStr, int connectTimeoutMs, int readTimeoutMs, int maxBytes) throws Exception {
        String current = urlStr;
        for (int redirect = 0; redirect < 5; redirect++) {
            URL url = new URL(current);
            boolean isLoopback = "127.0.0.1".equals(url.getHost()) || "localhost".equalsIgnoreCase(url.getHost());
            HttpURLConnection conn = (HttpURLConnection) (isLoopback
                    ? url.openConnection(Proxy.NO_PROXY)
                    : url.openConnection());
            conn.setRequestMethod("GET");
            conn.setConnectTimeout(connectTimeoutMs);
            conn.setReadTimeout(readTimeoutMs);
            conn.setInstanceFollowRedirects(false);
            conn.setRequestProperty("User-Agent", "HanCounselorWorkbench-Android");
            try {
                int code = conn.getResponseCode();
                if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                    String loc = conn.getHeaderField("Location");
                    if (loc == null || loc.isEmpty()) {
                        throw new IllegalStateException("重定向缺少目标地址");
                    }
                    current = new URL(url, loc).toString();
                    continue;
                }
                if (code != 200) {
                    throw new IllegalStateException("HTTP " + code);
                }
                try (InputStream is = conn.getInputStream();
                     ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
                    byte[] buf = new byte[8192];
                    int total = 0;
                    int n;
                    while ((n = is.read(buf)) != -1) {
                        total += n;
                        if (total > maxBytes) {
                            throw new IllegalStateException("文件体积超过安全上限");
                        }
                        bos.write(buf, 0, n);
                    }
                    return bos.toByteArray();
                }
            } finally {
                conn.disconnect();
            }
        }
        throw new IllegalStateException("重定向次数过多");
    }

    public static int compareSemver(String a, String b) {
        int[] va = parseVersionParts(a);
        int[] vb = parseVersionParts(b);
        int len = Math.max(va.length, vb.length);
        for (int i = 0; i < len; i++) {
            int pa = i < va.length ? va[i] : 0;
            int pb = i < vb.length ? vb[i] : 0;
            if (pa != pb) return Integer.compare(pa, pb);
        }
        return 0;
    }

    private static int[] parseVersionParts(String s) {
        if (s == null) return new int[]{0, 0, 0};
        String cleaned = s.trim().replaceFirst("^[vV]", "");
        String[] segs = cleaned.split("\\.");
        List<Integer> out = new ArrayList<>();
        for (String seg : segs) {
            String digits = seg.replaceAll("\\D+", "");
            out.add(digits.isEmpty() ? 0 : Integer.parseInt(digits));
        }
        while (out.size() < 3) out.add(0);
        int[] arr = new int[out.size()];
        for (int i = 0; i < out.size(); i++) arr[i] = out.get(i);
        return arr;
    }

    public static String sha256Hex(byte[] data) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] digest = md.digest(data);
        char[] hex = "0123456789abcdef".toCharArray();
        char[] out = new char[digest.length * 2];
        for (int i = 0; i < digest.length; i++) {
            int v = digest[i] & 0xFF;
            out[i * 2] = hex[v >>> 4];
            out[i * 2 + 1] = hex[v & 0x0F];
        }
        return new String(out);
    }

    private static String extractJsonString(String json, String key) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*\"((?:\\\\.|[^\"\\\\])*)\"");
        Matcher m = p.matcher(json);
        if (!m.find()) return null;
        return unescapeJson(m.group(1));
    }

    private static int extractJsonInt(String json, String key, int def) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*(\\d+)");
        Matcher m = p.matcher(json);
        if (!m.find()) return def;
        try {
            return Integer.parseInt(m.group(1));
        } catch (NumberFormatException e) {
            return def;
        }
    }

    private static String unescapeJson(String s) {
        StringBuilder sb = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '\\' && i + 1 < s.length()) {
                char n = s.charAt(++i);
                switch (n) {
                    case 'n': sb.append('\n'); break;
                    case 'r': sb.append('\r'); break;
                    case 't': sb.append('\t'); break;
                    case '"': sb.append('"'); break;
                    case '\\': sb.append('\\'); break;
                    case '/': sb.append('/'); break;
                    case 'u':
                        if (i + 4 < s.length()) {
                            String hex = s.substring(i + 1, i + 5);
                            try {
                                sb.append((char) Integer.parseInt(hex, 16));
                                i += 4;
                            } catch (NumberFormatException e) {
                                sb.append("\\u");
                            }
                        }
                        break;
                    default: sb.append(n); break;
                }
            } else {
                sb.append(c);
            }
        }
        return sb.toString();
    }

    public static String jsonQuote(String s) {
        if (s == null) return "\"\"";
        StringBuilder sb = new StringBuilder(s.length() + 8);
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '\\': sb.append("\\\\"); break;
                case '"': sb.append("\\\""); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 0x20) sb.append(String.format("\\u%04x", (int) c));
                    else sb.append(c);
                    break;
            }
        }
        sb.append('"');
        return sb.toString();
    }
}
