package cn.counselor.hanworkbench;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.text.SimpleDateFormat;
import java.util.Arrays;
import java.util.Base64;
import java.util.Date;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

/**
 * 跨端端到端加密同步引擎（纯 JDK / Android 标准安全库，与 Python/JS 100% 字节级互通）
 * 算法：PBKDF2-HMAC-SHA256 (100,000 次) -> 64 字节密钥（前 32B AES-256-CTR + 后 32B HMAC-SHA256）
 */
public final class SyncCrypto {
    private static final int DEFAULT_ITERATIONS = 100000;
    private static final SecureRandom RNG = new SecureRandom();

    private SyncCrypto() {}

    public static String encryptSyncPackage(String jsonPayload, String password) throws Exception {
        if (password == null || password.length() < 4) {
            throw new IllegalArgumentException("同步密码长度至少为 4 位");
        }
        byte[] plaintext = jsonPayload.getBytes(StandardCharsets.UTF_8);
        byte[] salt = new byte[16];
        byte[] iv = new byte[16];
        RNG.nextBytes(salt);
        RNG.nextBytes(iv);

        byte[] material = deriveKeys(password, salt, DEFAULT_ITERATIONS);
        byte[] encKey = Arrays.copyOfRange(material, 0, 32);
        byte[] macKey = Arrays.copyOfRange(material, 32, 64);

        byte[] ciphertext = aesCtr(plaintext, encKey, iv, Cipher.ENCRYPT_MODE);
        byte[] macBytes = computeHmac(macKey, salt, iv, ciphertext);

        String exportedAt = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.CHINA).format(new Date());
        String b64Cipher = Base64.getEncoder().encodeToString(ciphertext);

        StringBuilder sb = new StringBuilder(b64Cipher.length() + 320);
        sb.append("{\n");
        sb.append("  \"magic\": \"WB_SYNC_V1\",\n");
        sb.append("  \"alg\": \"PBKDF2-SHA256+AES256-CTR+HMAC-SHA256\",\n");
        sb.append("  \"iterations\": ").append(DEFAULT_ITERATIONS).append(",\n");
        sb.append("  \"source\": \"mobile\",\n");
        sb.append("  \"exported_at\": \"").append(exportedAt).append("\",\n");
        sb.append("  \"salt\": \"").append(bytesToHex(salt)).append("\",\n");
        sb.append("  \"iv\": \"").append(bytesToHex(iv)).append("\",\n");
        sb.append("  \"mac\": \"").append(bytesToHex(macBytes)).append("\",\n");
        sb.append("  \"ciphertext\": \"").append(b64Cipher).append("\"\n");
        sb.append("}");
        return sb.toString();
    }

    public static String decryptSyncPackage(String rawText, String password) throws Exception {
        if (rawText == null || rawText.trim().isEmpty()) {
            throw new IllegalArgumentException("文件格式无效，请选择正确的 .wbpkg 同步包");
        }
        String trimmed = rawText.trim();
        if (!trimmed.startsWith("{") || !trimmed.endsWith("}")) {
            throw new IllegalArgumentException("文件格式无效，请选择正确的 .wbpkg 同步包");
        }

        String magic = extractJsonString(trimmed, "magic");
        if (!"WB_SYNC_V1".equals(magic)) {
            throw new IllegalArgumentException("不支持的同步包版本，请确认文件来源");
        }

        String saltHex = extractJsonString(trimmed, "salt");
        String ivHex = extractJsonString(trimmed, "iv");
        String macHex = extractJsonString(trimmed, "mac");
        String cipherB64 = extractJsonString(trimmed, "ciphertext");
        int iterations = extractJsonInt(trimmed, "iterations", DEFAULT_ITERATIONS);

        if (saltHex == null || ivHex == null || macHex == null || cipherB64 == null) {
            throw new IllegalArgumentException("同步包结构损坏");
        }

        byte[] salt = hexToBytes(saltHex);
        byte[] iv = hexToBytes(ivHex);
        byte[] expectedMac = hexToBytes(macHex);
        byte[] ciphertext = Base64.getDecoder().decode(cipherB64.replaceAll("\\s+", ""));

        if (salt.length != 16 || iv.length != 16 || expectedMac.length != 32) {
            throw new IllegalArgumentException("同步包参数长度异常");
        }

        byte[] material = deriveKeys(password, salt, iterations);
        byte[] encKey = Arrays.copyOfRange(material, 0, 32);
        byte[] macKey = Arrays.copyOfRange(material, 32, 64);

        byte[] calcMac = computeHmac(macKey, salt, iv, ciphertext);
        if (!MessageDigest.isEqual(calcMac, expectedMac)) {
            throw new IllegalArgumentException("同步密码不正确，或同步包文件已损坏");
        }

        byte[] plainBytes = aesCtr(ciphertext, encKey, iv, Cipher.DECRYPT_MODE);
        String payloadJson = new String(plainBytes, StandardCharsets.UTF_8);

        return "{\"envelope\":" + trimmed + ",\"payload\":" + payloadJson + "}";
    }

    private static byte[] deriveKeys(String password, byte[] salt, int iterations) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(password.toCharArray(), salt, iterations, 64 * 8);
        SecretKeyFactory skf = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
        return skf.generateSecret(spec).getEncoded();
    }

    private static byte[] aesCtr(byte[] data, byte[] key32, byte[] iv16, int mode) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/CTR/NoPadding");
        cipher.init(mode, new SecretKeySpec(key32, "AES"), new IvParameterSpec(iv16));
        return cipher.doFinal(data);
    }

    private static byte[] computeHmac(byte[] macKey, byte[] salt, byte[] iv, byte[] ciphertext) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(macKey, "HmacSHA256"));
        mac.update(salt);
        mac.update(iv);
        mac.update(ciphertext);
        return mac.doFinal();
    }

    private static String extractJsonString(String json, String key) {
        Pattern p = Pattern.compile("\"" + Pattern.quote(key) + "\"\\s*:\\s*\"([^\"]*)\"");
        Matcher m = p.matcher(json);
        return m.find() ? m.group(1) : null;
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

    private static String bytesToHex(byte[] bytes) {
        char[] hexChars = "0123456789abcdef".toCharArray();
        char[] out = new char[bytes.length * 2];
        for (int i = 0; i < bytes.length; i++) {
            int v = bytes[i] & 0xFF;
            out[i * 2] = hexChars[v >>> 4];
            out[i * 2 + 1] = hexChars[v & 0x0F];
        }
        return new String(out);
    }

    private static byte[] hexToBytes(String hex) {
        String s = hex.trim();
        if (s.length() % 2 != 0) {
            throw new IllegalArgumentException("无效的十六进制编码");
        }
        int len = s.length() / 2;
        byte[] out = new byte[len];
        for (int i = 0; i < len; i++) {
            int hi = Character.digit(s.charAt(i * 2), 16);
            int lo = Character.digit(s.charAt(i * 2 + 1), 16);
            if (hi < 0 || lo < 0) {
                throw new IllegalArgumentException("无效的十六进制字符");
            }
            out[i] = (byte) ((hi << 4) | lo);
        }
        return out;
    }
}
