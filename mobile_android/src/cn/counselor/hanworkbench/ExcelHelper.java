package cn.counselor.hanworkbench;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;

/**
 * 零第三方依赖离线 Excel (.xlsx) & CSV 读写引擎：
 * - 生成标准 OOXML .xlsx 模板（与 Microsoft Excel、WPS、openpyxl 完全兼容）
 * - 解析标准 .xlsx 与 .csv 学生信息表格，输出统一 JSON
 */
public final class ExcelHelper {
    private static final String[][] COLUMNS = {
            {"student_no", "学号"},
            {"name", "姓名"},
            {"gender", "性别"},
            {"grade", "年级"},
            {"major", "专业"},
            {"class_name", "班级"},
            {"dorm", "宿舍"},
            {"phone", "本人电话"},
            {"hometown", "籍贯"},
            {"political_status", "政治面貌"},
            {"parent_name", "家长姓名"},
            {"parent_phone", "家长联系方式"},
            {"hobbies", "兴趣爱好"},
            {"specialties", "特长"},
            {"risk_level", "关注等级"},
            {"special_tags", "特殊标记"},
            {"notes", "备注"},
    };

    private static final Map<String, String> HEADER_MAP = new HashMap<>();
    private static final Map<String, String> RISK_MAP = new HashMap<>();

    static {
        for (String[] col : COLUMNS) {
            HEADER_MAP.put(col[1], col[0]);
        }
        HEADER_MAP.put("联系电话", "phone");
        HEADER_MAP.put("手机号", "phone");
        HEADER_MAP.put("手机", "phone");
        HEADER_MAP.put("电话", "phone");
        HEADER_MAP.put("学生电话", "phone");
        HEADER_MAP.put("宿舍号", "dorm");
        HEADER_MAP.put("寝室", "dorm");
        HEADER_MAP.put("寝室号", "dorm");
        HEADER_MAP.put("家长电话", "parent_phone");
        HEADER_MAP.put("家长手机", "parent_phone");
        HEADER_MAP.put("风险等级", "risk_level");
        HEADER_MAP.put("爱好", "hobbies");
        HEADER_MAP.put("个人特长", "specialties");

        RISK_MAP.put("正常", "normal");
        RISK_MAP.put("关注", "watch");
        RISK_MAP.put("重点", "key");
        RISK_MAP.put("高危", "high");
        RISK_MAP.put("normal", "normal");
        RISK_MAP.put("watch", "watch");
        RISK_MAP.put("key", "key");
        RISK_MAP.put("high", "high");
    }

    private ExcelHelper() {}

    public static byte[] buildStudentTemplateXlsx() throws Exception {
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        try (ZipOutputStream zos = new ZipOutputStream(bos, StandardCharsets.UTF_8)) {
            writeZipEntry(zos, "[Content_Types].xml",
                    "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n" +
                    "<Types xmlns=\"http://schemas.openxmlformats.org/package/2006/content-types\">\n" +
                    "  <Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/>\n" +
                    "  <Default Extension=\"xml\" ContentType=\"application/xml\"/>\n" +
                    "  <Override PartName=\"/xl/workbook.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml\"/>\n" +
                    "  <Override PartName=\"/xl/styles.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml\"/>\n" +
                    "  <Override PartName=\"/xl/worksheets/sheet1.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml\"/>\n" +
                    "  <Override PartName=\"/xl/worksheets/sheet2.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml\"/>\n" +
                    "</Types>");

            writeZipEntry(zos, "_rels/.rels",
                    "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n" +
                    "<Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\">\n" +
                    "  <Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"xl/workbook.xml\"/>\n" +
                    "</Relationships>");

            writeZipEntry(zos, "xl/workbook.xml",
                    "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n" +
                    "<workbook xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\" " +
                    "xmlns:r=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships\">\n" +
                    "  <sheets>\n" +
                    "    <sheet name=\"学生基本信息模板\" sheetId=\"1\" r:id=\"rId1\"/>\n" +
                    "    <sheet name=\"填写说明\" sheetId=\"2\" r:id=\"rId2\"/>\n" +
                    "  </sheets>\n" +
                    "</workbook>");

            writeZipEntry(zos, "xl/_rels/workbook.xml.rels",
                    "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n" +
                    "<Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\">\n" +
                    "  <Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet\" Target=\"worksheets/sheet1.xml\"/>\n" +
                    "  <Relationship Id=\"rId2\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet\" Target=\"worksheets/sheet2.xml\"/>\n" +
                    "  <Relationship Id=\"rId3\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles\" Target=\"styles.xml\"/>\n" +
                    "</Relationships>");

            // 样式 0: 默认, 样式 1: 深靛蓝表头白字加粗, 样式 2: 纯文本格式(@)防学号/手机号变科学计数法
            writeZipEntry(zos, "xl/styles.xml",
                    "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n" +
                    "<styleSheet xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\">\n" +
                    "  <fonts count=\"2\">\n" +
                    "    <font><sz val=\"11\"/><name val=\"Microsoft YaHei\"/></font>\n" +
                    "    <font><b/><sz val=\"11\"/><color rgb=\"FFFFFFFF\"/><name val=\"Microsoft YaHei\"/></font>\n" +
                    "  </fonts>\n" +
                    "  <fills count=\"3\">\n" +
                    "    <fill><patternFill patternType=\"none\"/></fill>\n" +
                    "    <fill><patternFill patternType=\"gray125\"/></fill>\n" +
                    "    <fill><patternFill patternType=\"solid\"><fgColor rgb=\"FF1E4E79\"/><bgColor indexed=\"64\"/></patternFill></fill>\n" +
                    "  </fills>\n" +
                    "  <borders count=\"1\"><border><left/><right/><top/><bottom/><diagonal/></border></borders>\n" +
                    "  <cellStyleXfs count=\"1\"><xf numFmtId=\"0\" fontId=\"0\" fillId=\"0\" borderId=\"0\"/></cellStyleXfs>\n" +
                    "  <cellXfs count=\"3\">\n" +
                    "    <xf numFmtId=\"0\" fontId=\"0\" fillId=\"0\" borderId=\"0\" xfId=\"0\"/>\n" +
                    "    <xf numFmtId=\"0\" fontId=\"1\" fillId=\"2\" borderId=\"0\" xfId=\"0\" applyFont=\"1\" applyFill=\"1\" applyAlignment=\"1\"><alignment horizontal=\"center\" vertical=\"center\"/></xf>\n" +
                    "    <xf numFmtId=\"49\" fontId=\"0\" fillId=\"0\" borderId=\"0\" xfId=\"0\" applyNumberFormat=\"1\"/>\n" +
                    "  </cellXfs>\n" +
                    "</styleSheet>");

            String[][] sampleRows = {
                    headersArray(),
                    {"2023010101", "张明远", "男", "2023级", "汉语言文学", "23级汉语言1班", "东区3栋402", "13800001111", "江苏南京", "共青团员", "张建国", "13900002222", "阅读、羽毛球", "公文写作、演讲", "正常", "", "班长（示例行，可直接覆盖或删除）"},
                    {"2023010102", "林清欢", "女", "2023级", "汉语言文学", "23级汉语言1班", "西区5栋218", "13800003333", "浙江杭州", "共青团员", "林女士", "13900004444", "绘画、音乐", "海报设计", "关注", "经济困难", "示例行"}
            };
            writeZipEntry(zos, "xl/worksheets/sheet1.xml", buildSheetXml(sampleRows, true));

            String[][] guideRows = {
                    {"字段 / 规则", "填写说明"},
                    {"必填列", "「学号」和「姓名」为必填项，缺任一项的行会被自动跳过。"},
                    {"重复学号处理", "若系统中已有相同学号，导入时会自动更新该生信息，不会重复建档。"},
                    {"关注等级可选值", "可填：正常、关注、重点、高危（留空默认按「正常」处理）。"},
                    {"防乱码提示", "学号、本人电话、家长联系方式列已设为文本格式，避免自动转为科学计数法。"},
                    {"双端通用", "本模板在手机端「韩老师工作台 App」与电脑端工作台完全通用。"}
            };
            writeZipEntry(zos, "xl/worksheets/sheet2.xml", buildSheetXml(guideRows, false));
        }
        return bos.toByteArray();
    }

    private static String[] headersArray() {
        String[] arr = new String[COLUMNS.length];
        for (int i = 0; i < COLUMNS.length; i++) {
            arr[i] = COLUMNS[i][1];
        }
        return arr;
    }

    private static String buildSheetXml(String[][] rows, boolean isStudentSheet) {
        StringBuilder sb = new StringBuilder();
        sb.append("<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n");
        sb.append("<worksheet xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\">\n");
        if (isStudentSheet) {
            sb.append("  <sheetViews><sheetView tabSelected=\"1\" workbookViewId=\"0\">")
              .append("<pane ySplit=\"1\" topLeftCell=\"A2\" activePane=\"bottomLeft\" state=\"frozen\"/>")
              .append("</sheetView></sheetViews>\n");
        }
        sb.append("  <cols>\n");
        if (isStudentSheet) {
            for (int c = 1; c <= COLUMNS.length; c++) {
                int w = (c == 1 || c == 6 || c == 8 || c == 12) ? 18 : (c == 17 ? 32 : 14);
                boolean textCol = (c == 1 || c == 8 || c == 12);
                sb.append("    <col min=\"").append(c).append("\" max=\"").append(c)
                  .append("\" width=\"").append(w).append("\" customWidth=\"1\"")
                  .append(textCol ? " style=\"2\"" : "")
                  .append("/>\n");
            }
        } else {
            sb.append("    <col min=\"1\" max=\"1\" width=\"22\" customWidth=\"1\"/>\n");
            sb.append("    <col min=\"2\" max=\"2\" width=\"70\" customWidth=\"1\"/>\n");
        }
        sb.append("  </cols>\n");
        sb.append("  <sheetData>\n");
        for (int r = 0; r < rows.length; r++) {
            int rowNum = r + 1;
            sb.append("    <row r=\"").append(rowNum).append(r == 0 ? "\" ht=\"24\" customHeight=\"1\">\n" : "\">\n");
            String[] row = rows[r];
            for (int c = 0; c < row.length; c++) {
                String ref = colIndexToLetters(c) + rowNum;
                int style = (r == 0) ? 1 : (isStudentSheet && (c == 0 || c == 7 || c == 11) ? 2 : 0);
                sb.append("      <c r=\"").append(ref).append("\" t=\"inlineStr\" s=\"").append(style)
                  .append("\"><is><t>").append(xmlEscape(row[c] == null ? "" : row[c])).append("</t></is></c>\n");
            }
            sb.append("    </row>\n");
        }
        // 为第 4~301 空白录入行的学号(A)、本人电话(H)、家长联系方式(L)预设纯文本格式(@)，兼容 Excel 与 WPS
        if (isStudentSheet) {
            for (int rowNum = rows.length + 1; rowNum <= 301; rowNum++) {
                sb.append("    <row r=\"").append(rowNum).append("\">\n");
                sb.append("      <c r=\"A").append(rowNum).append("\" s=\"2\"/>\n");
                sb.append("      <c r=\"H").append(rowNum).append("\" s=\"2\"/>\n");
                sb.append("      <c r=\"L").append(rowNum).append("\" s=\"2\"/>\n");
                sb.append("    </row>\n");
            }
        }
        sb.append("  </sheetData>\n");
        sb.append("</worksheet>");
        return sb.toString();
    }

    public static String parseStudentsToJson(String filename, byte[] rawBytes) throws Exception {
        if (rawBytes == null || rawBytes.length == 0) {
            throw new IllegalArgumentException("文件内容为空");
        }
        String lower = filename == null ? "" : filename.toLowerCase(Locale.ROOT);
        boolean isZip = rawBytes.length >= 2 && rawBytes[0] == 'P' && rawBytes[1] == 'K';

        List<List<String>> rows;
        if (lower.endsWith(".csv") || !isZip) {
            if (lower.endsWith(".xls")) {
                throw new IllegalArgumentException("暂不支持旧版 .xls 格式，请在 Excel/WPS 中另存为 .xlsx 后导入");
            }
            rows = parseCsv(decodeText(rawBytes));
        } else {
            rows = parseXlsxRows(rawBytes);
        }

        if (rows.size() < 2) {
            throw new IllegalArgumentException("表格中没有可导入的数据行");
        }

        List<String> headerRow = rows.get(0);
        Map<Integer, String> colMap = new LinkedHashMap<>();
        for (int i = 0; i < headerRow.size(); i++) {
            String rawH = headerRow.get(i);
            if (rawH == null) continue;
            String cleanH = rawH.trim().replaceAll("[\\*\\s（(]*必填[）)]*|\\*$", "");
            if (HEADER_MAP.containsKey(cleanH)) {
                colMap.put(i, HEADER_MAP.get(cleanH));
            }
        }
        if (!colMap.containsValue("student_no") || !colMap.containsValue("name")) {
            throw new IllegalArgumentException("表头必须至少包含「学号」和「姓名」两列");
        }

        List<Map<String, String>> students = new ArrayList<>();
        int skipped = 0;
        for (int r = 1; r < rows.size(); r++) {
            List<String> line = rows.get(r);
            Map<String, String> rec = new LinkedHashMap<>();
            for (String[] col : COLUMNS) {
                rec.put(col[0], "");
            }
            rec.put("risk_level", "normal");

            for (Map.Entry<Integer, String> entry : colMap.entrySet()) {
                int idx = entry.getKey();
                String field = entry.getValue();
                String val = (idx < line.size() && line.get(idx) != null) ? line.get(idx).trim() : "";
                if ("risk_level".equals(field)) {
                    rec.put(field, RISK_MAP.getOrDefault(val, "normal"));
                } else {
                    rec.put(field, val);
                }
            }
            if (rec.get("student_no").isEmpty() || rec.get("name").isEmpty()) {
                skipped++;
                continue;
            }
            students.add(rec);
        }

        StringBuilder sb = new StringBuilder();
        sb.append("{\"skipped\":").append(skipped).append(",\"students\":[");
        for (int i = 0; i < students.size(); i++) {
            if (i > 0) sb.append(',');
            sb.append('{');
            int k = 0;
            for (Map.Entry<String, String> kv : students.get(i).entrySet()) {
                if (k++ > 0) sb.append(',');
                sb.append('"').append(kv.getKey()).append("\":").append(jsonQuote(kv.getValue()));
            }
            sb.append('}');
        }
        sb.append("]}");
        return sb.toString();
    }

    /**
     * 通用文件解析（供手机端 AI 助手使用）：
     * 支持任意表头的 .xlsx/.xlsm/.csv/.tsv、Word (.docx 段落与表格) 以及 .txt/.md/.json。
     */
    public static String parseGenericFileToJson(String filename, byte[] rawBytes) throws Exception {
        if (rawBytes == null || rawBytes.length == 0) {
            throw new IllegalArgumentException("文件内容为空");
        }
        if (rawBytes.length > 15 * 1024 * 1024) {
            throw new IllegalArgumentException("单个文件不能超过 15 MB");
        }
        String safeName = (filename == null || filename.trim().isEmpty()) ? "未命名文件" : filename.trim();
        String lower = safeName.toLowerCase(Locale.ROOT);
        if (lower.endsWith(".xls")) {
            throw new IllegalArgumentException("暂不支持旧版 .xls 格式，请先在 WPS/Excel 中另存为 .xlsx");
        }
        if (lower.endsWith(".doc")) {
            throw new IllegalArgumentException("暂不支持旧版 .doc 格式，请先在 WPS/Word 中另存为 .docx");
        }

        String fileKind = "document";
        List<String> headers = new ArrayList<>();
        List<List<String>> dataRows = new ArrayList<>();
        String textContent = "";

        if (lower.endsWith(".xlsx") || lower.endsWith(".xlsm")) {
            List<List<String>> rawRows = parseXlsxRows(rawBytes);
            NormalizedTable nt = normalizeRawTable(rawRows);
            if (nt.headers.isEmpty() || nt.rows.isEmpty()) {
                throw new IllegalArgumentException("未在 Excel 表格中读取到有效数据行");
            }
            fileKind = "table";
            headers = nt.headers;
            dataRows = nt.rows;
        } else if (lower.endsWith(".csv") || lower.endsWith(".tsv")) {
            String txt = decodeText(rawBytes);
            List<List<String>> rawRows = lower.endsWith(".tsv") ? parseTsv(txt) : parseCsv(txt);
            NormalizedTable nt = normalizeRawTable(rawRows);
            if (nt.headers.isEmpty() || nt.rows.isEmpty()) {
                throw new IllegalArgumentException("未在表格文件中读取到有效数据行");
            }
            fileKind = "table";
            headers = nt.headers;
            dataRows = nt.rows;
        } else if (lower.endsWith(".docx")) {
            DocxParsed dp = parseDocx(rawBytes);
            textContent = dp.text;
            if (dp.table.size() >= 2) {
                NormalizedTable nt = normalizeRawTable(dp.table);
                if (!nt.headers.isEmpty() && !nt.rows.isEmpty()) {
                    fileKind = "table";
                    headers = nt.headers;
                    dataRows = nt.rows;
                }
            }
            if ("document".equals(fileKind) && textContent.trim().isEmpty()) {
                throw new IllegalArgumentException("Word 文档中未找到可提取的内容");
            }
        } else if (lower.endsWith(".txt") || lower.endsWith(".md") || lower.endsWith(".json")) {
            textContent = decodeText(rawBytes).trim();
            if (textContent.length() > 20000) textContent = textContent.substring(0, 20000);
            if (textContent.isEmpty()) {
                throw new IllegalArgumentException("文本文件内容为空");
            }
            fileKind = "document";
        } else {
            throw new IllegalArgumentException("支持 .xlsx、.xlsm、.csv、.tsv、.docx、.txt、.md 格式文件");
        }

        StringBuilder sb = new StringBuilder();
        sb.append("{\"file_kind\":").append(jsonQuote(fileKind))
          .append(",\"filename\":").append(jsonQuote(safeName))
          .append(",\"row_count\":").append(dataRows.size())
          .append(",\"text_content\":").append(jsonQuote(textContent))
          .append(",\"headers\":[");
        for (int i = 0; i < headers.size(); i++) {
            if (i > 0) sb.append(',');
            sb.append(jsonQuote(headers.get(i)));
        }
        sb.append("],\"rows\":[");
        int maxRows = Math.min(dataRows.size(), 1500);
        for (int r = 0; r < maxRows; r++) {
            if (r > 0) sb.append(',');
            sb.append('[');
            List<String> row = dataRows.get(r);
            for (int c = 0; c < headers.size(); c++) {
                if (c > 0) sb.append(',');
                sb.append(jsonQuote(c < row.size() ? row.get(c) : ""));
            }
            sb.append(']');
        }
        sb.append("]}");
        return sb.toString();
    }

    private static final class NormalizedTable {
        final List<String> headers;
        final List<List<String>> rows;
        NormalizedTable(List<String> h, List<List<String>> r) { this.headers = h; this.rows = r; }
    }

    private static final class DocxParsed {
        final String text;
        final List<List<String>> table;
        DocxParsed(String t, List<List<String>> tbl) { this.text = t; this.table = tbl; }
    }

    private static final String[] SMART_HEADER_KWS = {
            "学号", "学籍号", "姓名", "性别", "年级", "专业", "班级", "宿舍", "寝室", "电话", "手机",
            "联系", "籍贯", "家长", "政治面貌", "备注", "关注", "风险", "就业", "去向", "单位", "薪资",
            "月薪", "行业", "地区", "谈话", "日期", "主题", "方式", "跟进", "待办", "提醒", "标题", "时间", "序号"
    };

    private static NormalizedTable normalizeRawTable(List<List<String>> rawRows) {
        List<List<String>> nonEmpty = new ArrayList<>();
        for (List<String> r : rawRows) {
            boolean hasAny = false;
            List<String> clean = new ArrayList<>(r.size());
            for (String cell : r) {
                String v = cell == null ? "" : cell.trim();
                if (!v.isEmpty()) hasAny = true;
                clean.add(v);
            }
            if (hasAny) nonEmpty.add(clean);
        }
        if (nonEmpty.size() < 2) {
            return new NormalizedTable(new ArrayList<>(), new ArrayList<>());
        }

        // 在前 10 行中自动穿透合并大标题寻找真实表头行（确保其后至少有 1 行数据）
        int bestIdx = 0;
        double bestScore = -1e9;
        int scanLimit = Math.min(10, nonEmpty.size() - 1);
        for (int i = 0; i < scanLimit; i++) {
            List<String> row = nonEmpty.get(i);
            int filled = 0;
            double score = 0;
            for (String c : row) {
                if (c.isEmpty()) continue;
                filled++;
                score += 1.0;
                if (c.length() <= 10) {
                    score += 1.0;
                    for (String kw : SMART_HEADER_KWS) {
                        if (c.contains(kw)) { score += 4.0; break; }
                    }
                } else if (c.length() <= 18) {
                    score += 0.3;
                }
                if (c.matches("\\d{6,}") || c.matches(".*\\d{4}[-/年.]\\d{1,2}[-/月.]\\d{1,2}.*")) {
                    score -= 4.0;
                }
            }
            if (filled < 2) continue;
            if (score > bestScore) { bestScore = score; bestIdx = i; }
        }

        List<String> rawHeaders = nonEmpty.get(bestIdx);
        int maxCols = rawHeaders.size();
        for (int r = bestIdx + 1; r < Math.min(nonEmpty.size(), bestIdx + 30); r++) {
            if (nonEmpty.get(r).size() > maxCols) maxCols = nonEmpty.get(r).size();
        }

        List<String> allHeaders = new ArrayList<>();
        Map<String, Integer> seen = new HashMap<>();
        for (int c = 0; c < maxCols; c++) {
            String h = (c < rawHeaders.size() && !rawHeaders.get(c).isEmpty()) ? rawHeaders.get(c) : ("列" + (c + 1));
            int cnt = seen.getOrDefault(h, 0) + 1;
            seen.put(h, cnt);
            allHeaders.add(cnt > 1 ? (h + "(" + cnt + ")") : h);
        }

        List<List<String>> allData = new ArrayList<>();
        for (int r = bestIdx + 1; r < nonEmpty.size() && allData.size() < 1500; r++) {
            List<String> src = nonEmpty.get(r);
            List<String> padded = new ArrayList<>(maxCols);
            boolean hasAny = false;
            for (int c = 0; c < maxCols; c++) {
                String v = c < src.size() ? src.get(c) : "";
                if (!v.isEmpty()) hasAny = true;
                padded.add(v);
            }
            if (hasAny) allData.add(padded);
        }

        List<Integer> keepCols = new ArrayList<>();
        for (int c = 0; c < maxCols; c++) {
            boolean hasHeader = c < rawHeaders.size() && !rawHeaders.get(c).isEmpty();
            boolean hasData = false;
            for (int r = 0; r < Math.min(allData.size(), 50); r++) {
                if (!allData.get(r).get(c).isEmpty()) { hasData = true; break; }
            }
            if (hasHeader || hasData) keepCols.add(c);
        }

        List<String> finalHeaders = new ArrayList<>();
        for (int c : keepCols) finalHeaders.add(allHeaders.get(c));
        List<List<String>> finalRows = new ArrayList<>();
        for (List<String> row : allData) {
            List<String> nr = new ArrayList<>(keepCols.size());
            for (int c : keepCols) nr.add(row.get(c));
            finalRows.add(nr);
        }
        return new NormalizedTable(finalHeaders, finalRows);
    }

    private static List<List<String>> parseTsv(String text) {
        List<List<String>> rows = new ArrayList<>();
        String[] lines = text.split("\\r?\\n");
        for (String line : lines) {
            if (line.trim().isEmpty()) continue;
            String[] parts = line.split("\\t", -1);
            List<String> r = new ArrayList<>(parts.length);
            for (String p : parts) r.add(p.trim());
            rows.add(r);
        }
        return rows;
    }

    private static DocxParsed parseDocx(byte[] rawBytes) throws Exception {
        byte[] docXml = null;
        try (ZipInputStream zis = new ZipInputStream(new ByteArrayInputStream(rawBytes))) {
            ZipEntry entry;
            byte[] buf = new byte[8192];
            while ((entry = zis.getNextEntry()) != null) {
                if ("word/document.xml".equals(entry.getName().replace('\\', '/'))) {
                    ByteArrayOutputStream out = new ByteArrayOutputStream();
                    int n;
                    while ((n = zis.read(buf)) != -1) out.write(buf, 0, n);
                    docXml = out.toByteArray();
                    break;
                }
            }
        }
        if (docXml == null) throw new IllegalArgumentException("无效的 Word (.docx) 文档");
        Document doc = parseXml(docXml);

        StringBuilder sb = new StringBuilder();
        NodeList pList = doc.getElementsByTagName("w:p");
        if (pList.getLength() == 0) pList = doc.getElementsByTagName("p");
        for (int i = 0; i < pList.getLength(); i++) {
            String line = extractTextFromElement((Element) pList.item(i)).trim();
            if (!line.isEmpty()) {
                if (sb.length() > 0) sb.append('\n');
                sb.append(line);
                if (sb.length() >= 20000) break;
            }
        }

        List<List<String>> bestTable = new ArrayList<>();
        NodeList tblList = doc.getElementsByTagName("w:tbl");
        if (tblList.getLength() == 0) tblList = doc.getElementsByTagName("tbl");
        for (int t = 0; t < tblList.getLength(); t++) {
            Element tbl = (Element) tblList.item(t);
            List<List<String>> tRows = new ArrayList<>();
            NodeList children = tbl.getChildNodes();
            for (int r = 0; r < children.getLength(); r++) {
                Node cn = children.item(r);
                if (cn.getNodeType() != Node.ELEMENT_NODE) continue;
                Element tr = (Element) cn;
                if (!"tr".equals(localName(tr))) continue;
                List<String> cells = new ArrayList<>();
                boolean hasAny = false;
                NodeList trKids = tr.getChildNodes();
                for (int c = 0; c < trKids.getLength(); c++) {
                    Node tn = trKids.item(c);
                    if (tn.getNodeType() != Node.ELEMENT_NODE) continue;
                    Element tc = (Element) tn;
                    if (!"tc".equals(localName(tc))) continue;
                    String val = extractTextFromElement(tc).trim();
                    if (!val.isEmpty()) hasAny = true;
                    cells.add(val);
                }
                if (hasAny) tRows.add(cells);
            }
            if (tRows.size() >= 2 && tRows.get(0).size() >= 2 && tRows.size() > bestTable.size()) {
                bestTable = tRows;
            }
        }
        return new DocxParsed(sb.toString(), bestTable);
    }

    private static List<List<String>> parseXlsxRows(byte[] rawBytes) throws Exception {
        Map<String, byte[]> entries = new HashMap<>();
        try (ZipInputStream zis = new ZipInputStream(new ByteArrayInputStream(rawBytes))) {
            ZipEntry entry;
            byte[] buf = new byte[8192];
            while ((entry = zis.getNextEntry()) != null) {
                if (entry.isDirectory()) continue;
                String name = entry.getName().replace('\\', '/');
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                int n;
                while ((n = zis.read(buf)) != -1) {
                    out.write(buf, 0, n);
                }
                entries.put(name, out.toByteArray());
            }
        }

        List<String> sharedStrings = new ArrayList<>();
        if (entries.containsKey("xl/sharedStrings.xml")) {
            Document ssDoc = parseXml(entries.get("xl/sharedStrings.xml"));
            NodeList siList = ssDoc.getElementsByTagName("si");
            for (int i = 0; i < siList.getLength(); i++) {
                sharedStrings.add(extractTextFromElement((Element) siList.item(i)));
            }
        }

        String sheetPath = resolveFirstSheetPath(entries);
        byte[] sheetBytes = entries.get(sheetPath);
        if (sheetBytes == null) {
            throw new IllegalArgumentException("无法找到 Excel 工作表内容");
        }

        Document sheetDoc = parseXml(sheetBytes);
        NodeList rowNodes = sheetDoc.getElementsByTagName("row");
        List<List<String>> result = new ArrayList<>();
        for (int r = 0; r < rowNodes.getLength(); r++) {
            Element rowEl = (Element) rowNodes.item(r);
            List<String> rowVals = new ArrayList<>();
            NodeList children = rowEl.getChildNodes();
            for (int j = 0; j < children.getLength(); j++) {
                Node child = children.item(j);
                if (child.getNodeType() != Node.ELEMENT_NODE) continue;
                Element cEl = (Element) child;
                if (!"c".equals(localName(cEl))) continue;

                String ref = cEl.getAttribute("r");
                int colIdx = ref != null && !ref.isEmpty() ? parseColIndexFromRef(ref) : rowVals.size();
                while (rowVals.size() <= colIdx) {
                    rowVals.add("");
                }
                rowVals.set(colIdx, readCellValue(cEl, sharedStrings));
            }
            if (!rowVals.isEmpty()) {
                result.add(rowVals);
            }
        }
        return result;
    }

    private static String resolveFirstSheetPath(Map<String, byte[]> entries) {
        try {
            if (entries.containsKey("xl/workbook.xml") && entries.containsKey("xl/_rels/workbook.xml.rels")) {
                Document wbDoc = parseXml(entries.get("xl/workbook.xml"));
                NodeList sheets = wbDoc.getElementsByTagName("sheet");
                if (sheets.getLength() > 0) {
                    Element first = (Element) sheets.item(0);
                    String rId = first.getAttribute("r:id");
                    if (rId != null && !rId.isEmpty()) {
                        Document relDoc = parseXml(entries.get("xl/_rels/workbook.xml.rels"));
                        NodeList rels = relDoc.getElementsByTagName("Relationship");
                        for (int i = 0; i < rels.getLength(); i++) {
                            Element rel = (Element) rels.item(i);
                            if (rId.equals(rel.getAttribute("Id"))) {
                                String target = rel.getAttribute("Target").replace('\\', '/');
                                if (target.startsWith("/")) target = target.substring(1);
                                if (!target.startsWith("xl/")) target = "xl/" + target;
                                if (entries.containsKey(target)) return target;
                            }
                        }
                    }
                }
            }
        } catch (Exception ignored) {}

        if (entries.containsKey("xl/worksheets/sheet1.xml")) return "xl/worksheets/sheet1.xml";
        for (String key : entries.keySet()) {
            if (key.startsWith("xl/worksheets/sheet") && key.endsWith(".xml")) return key;
        }
        return "xl/worksheets/sheet1.xml";
    }

    private static String readCellValue(Element cEl, List<String> sharedStrings) {
        String type = cEl.getAttribute("t");
        if ("inlineStr".equals(type)) {
            NodeList isList = cEl.getElementsByTagName("is");
            if (isList.getLength() > 0) {
                return extractTextFromElement((Element) isList.item(0)).trim();
            }
            return "";
        }
        String rawV = "";
        NodeList vList = cEl.getElementsByTagName("v");
        if (vList.getLength() > 0) {
            rawV = vList.item(0).getTextContent();
            if (rawV == null) rawV = "";
        }
        if ("s".equals(type)) {
            try {
                int idx = Integer.parseInt(rawV.trim());
                return (idx >= 0 && idx < sharedStrings.size()) ? sharedStrings.get(idx).trim() : "";
            } catch (NumberFormatException e) {
                return "";
            }
        }
        if ("str".equals(type) || "e".equals(type)) {
            return rawV.trim();
        }
        if ("b".equals(type)) {
            return "1".equals(rawV.trim()) ? "是" : "否";
        }
        return normalizeNumericString(rawV.trim());
    }

    private static String normalizeNumericString(String s) {
        if (s.isEmpty()) return "";
        try {
            BigDecimal bd = new BigDecimal(s);
            bd = bd.stripTrailingZeros();
            if (bd.scale() <= 0) {
                return bd.toPlainString();
            }
            return bd.toPlainString();
        } catch (NumberFormatException e) {
            return s;
        }
    }

    private static String extractTextFromElement(Element el) {
        NodeList tList = el.getElementsByTagName("w:t");
        if (tList.getLength() == 0) tList = el.getElementsByTagName("t");
        if (tList.getLength() == 0) {
            return el.getTextContent() == null ? "" : el.getTextContent();
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < tList.getLength(); i++) {
            String txt = tList.item(i).getTextContent();
            if (txt != null) sb.append(txt);
        }
        return sb.toString();
    }

    private static Document parseXml(byte[] xmlBytes) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(false);
        DocumentBuilder builder = factory.newDocumentBuilder();
        return builder.parse(new ByteArrayInputStream(xmlBytes));
    }

    private static String localName(Element el) {
        String name = el.getTagName();
        int colon = name.indexOf(':');
        return colon >= 0 ? name.substring(colon + 1) : name;
    }

    private static int parseColIndexFromRef(String ref) {
        int col = 0;
        for (int i = 0; i < ref.length(); i++) {
            char ch = ref.charAt(i);
            if (ch >= 'A' && ch <= 'Z') {
                col = col * 26 + (ch - 'A' + 1);
            } else if (ch >= 'a' && ch <= 'z') {
                col = col * 26 + (ch - 'a' + 1);
            } else {
                break;
            }
        }
        return Math.max(0, col - 1);
    }

    private static String colIndexToLetters(int index) {
        StringBuilder sb = new StringBuilder();
        int n = index + 1;
        while (n > 0) {
            int rem = (n - 1) % 26;
            sb.insert(0, (char) ('A' + rem));
            n = (n - 1) / 26;
        }
        return sb.toString();
    }

    private static String decodeText(byte[] rawBytes) {
        int offset = 0;
        if (rawBytes.length >= 3 && (rawBytes[0] & 0xFF) == 0xEF
                && (rawBytes[1] & 0xFF) == 0xBB && (rawBytes[2] & 0xFF) == 0xBF) {
            offset = 3;
        }
        try {
            CharsetDecoder dec = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);
            return dec.decode(ByteBuffer.wrap(rawBytes, offset, rawBytes.length - offset)).toString();
        } catch (CharacterCodingException e) {
            return new String(rawBytes, offset, rawBytes.length - offset, Charset.forName("GB18030"));
        }
    }

    private static List<List<String>> parseCsv(String text) {
        List<List<String>> rows = new ArrayList<>();
        List<String> row = new ArrayList<>();
        StringBuilder cell = new StringBuilder();
        boolean inQuotes = false;
        for (int i = 0; i < text.length(); i++) {
            char ch = text.charAt(i);
            if (inQuotes) {
                if (ch == '"' && i + 1 < text.length() && text.charAt(i + 1) == '"') {
                    cell.append('"');
                    i++;
                } else if (ch == '"') {
                    inQuotes = false;
                } else {
                    cell.append(ch);
                }
            } else {
                if (ch == '"') {
                    inQuotes = true;
                } else if (ch == ',') {
                    row.add(cell.toString());
                    cell.setLength(0);
                } else if (ch == '\r') {
                    if (i + 1 < text.length() && text.charAt(i + 1) == '\n') i++;
                    row.add(cell.toString());
                    rows.add(row);
                    row = new ArrayList<>();
                    cell.setLength(0);
                } else if (ch == '\n') {
                    row.add(cell.toString());
                    rows.add(row);
                    row = new ArrayList<>();
                    cell.setLength(0);
                } else {
                    cell.append(ch);
                }
            }
        }
        if (cell.length() > 0 || !row.isEmpty()) {
            row.add(cell.toString());
            rows.add(row);
        }
        return rows;
    }

    private static void writeZipEntry(ZipOutputStream zos, String path, String content) throws Exception {
        ZipEntry entry = new ZipEntry(path);
        zos.putNextEntry(entry);
        zos.write(content.getBytes(StandardCharsets.UTF_8));
        zos.closeEntry();
    }

    private static String xmlEscape(String s) {
        return s.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;");
    }

    private static String jsonQuote(String s) {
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
