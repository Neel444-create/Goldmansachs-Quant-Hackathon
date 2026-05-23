/**
 * Regime Navigator: Adaptive Portfolio Construction
 * ==================================================
 * Goldman Sachs India Hackathon 2026  -  Quant Challenge (Java 15)
 *
 * INSTRUCTIONS
 * ------------
 * 1. Implement the init() and allocate() methods (marked YOUR CODE HERE).
 * 2. Do NOT modify the main() method or the runner helpers.
 * 3. allocate() is called once per rebalance date (~40 times per test case).
 * 4. Return a double[] of length 100  -  index matches sorted ALL_ASSETS.
 * 5. Max 50 non-zero positions, |w_i| <= 0.10 per asset. See PROBLEM_STATEMENT.pdf for all constraints.
 * 6. Include a STRATEGY EXPLANATION block comment  -  required for evaluation.
 *
 * USAGE
 * -----
 * Compile:                javac Solution.java
 *
 * Local (CSV folder):     java Solution --window-dir ../sample_test_cases/SAMPLE_A
 *
 * Local (stdin):          java Solution < ../sample_test_cases/SAMPLE_A/input.txt
 *
 * HackerRank submission:  paste this file into the IDE. HackerRank pipes input.txt
 *                         to stdin (no args), so the runner auto-detects stdin mode.
 */

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;

public class Solution {

    // ------------------------------------------------------------------
    // DATA HOLDERS  (populated by the runner before init() is called)
    // ------------------------------------------------------------------

    /** Sorted list of all 100 asset IDs, e.g. ["SEC_001", ..., "SEC_100"]. */
    static String[] ALL_ASSETS;

    /** Column names for price rows (date, asset_id, open, high, low, close, volume). */
    static String[] PRICE_COLS;

    /** Column names for fundamental rows. */
    static String[] FUND_COLS;

    /** Column names for indicator rows. */
    static String[] IND_COLS;

    static final int N = 100;

    // ------------------------------------------------------------------
    // YOUR STATE  -  add fields here to persist across allocate() calls
    // ------------------------------------------------------------------

    // Example:
    // static double[] volScore = new double[N];

    // ------------------------------------------------------------------
    // IMPLEMENT: init()
    // ------------------------------------------------------------------

    /**
     * Called ONCE with training-window data before evaluation begins.
     *
     * @param priceRows  List of price rows up to train_end_date.
     *                   Each row is a String[] with values for PRICE_COLS.
     * @param fundRows   List of fundamental rows up to train_end_date.
     * @param indRows    List of indicator rows up to train_end_date.
     */
    static void init(List<String[]> priceRows,
                     List<String[]> fundRows,
                     List<String[]> indRows) {
        // -- YOUR CODE HERE --------------------------------------------
        // Pre-compute signals, fit models, build regime detection logic.
        // -------------------------------------------------------------
    }

    // ------------------------------------------------------------------
    // IMPLEMENT: allocate()
    // ------------------------------------------------------------------

    /**
     * Called every 5 trading days. Return target portfolio weights.
     *
     * @param priceRows  All price rows available up to currentDate.
     * @param fundRows   All fundamental rows with report_date <= currentDate.
     * @param indRows    All indicator rows up to currentDate.
     * @param currentDate The rebalancing date as "YYYY-MM-DD".
     * @return double[] of length 100  -  target weight for each asset.
     *         Index i corresponds to ALL_ASSETS[i].
     *         Constraints are enforced by the scoring system; violations incur penalties.
     */
    static double[] allocate(List<String[]> priceRows,
                              List<String[]> fundRows,
                              List<String[]> indRows,
                              String currentDate) {
        // -- YOUR CODE HERE --------------------------------------------
        // See SolutionEqualWeight.java for a complete working reference.
        //
        // Equal-weight baseline (uncomment to use as a starting point):
        // int dateColIdx  = indexOf(PRICE_COLS, "date");
        // int assetColIdx = indexOf(PRICE_COLS, "asset_id");
        // Set<String> live = new HashSet<>();
        // for (String[] row : priceRows) {
        //     if (row[dateColIdx].equals(currentDate)) live.add(row[assetColIdx]);
        // }
        // double[] w = new double[N]; int count = 0;
        // for (int i = 0; i < N; i++) {
        //     if (live.contains(ALL_ASSETS[i])) { w[i] = 1.0; count++; }
        // }
        // if (count > 0) { for (int i = 0; i < N; i++) w[i] /= count; }
        // return w;
        throw new UnsupportedOperationException("Implement allocate() before submitting.");
        // -------------------------------------------------------------
    }


    // ==================================================================
    // RUNNER  -  do not modify below this line                     // @RP
    // ==================================================================

    /** Holds one window's loaded data (CSV rows + headers + config JSON). */
    static class WindowData {
        List<String[]> priceRows, fundRows, indRows;
        String[] priceCols, fundCols, indCols;
        String cfgJson;
    }

    public static void main(String[] args) throws Exception {
        WindowData wd;

        // Mode detection: `--window-dir <path>` => CSV folder;
        //                 otherwise => multi-section stdin (HackerRank flow).
        String windowDir = null;
        for (int i = 0; i < args.length - 1; i++) {
            if (args[i].equals("--window-dir")) windowDir = args[i + 1];
        }

        if (windowDir != null) {
            wd = loadFromDir(windowDir);
        } else {
            wd = loadFromStdin();
        }

        PRICE_COLS = wd.priceCols;
        FUND_COLS  = wd.fundCols;
        IND_COLS   = wd.indCols;

        String trainEnd = jsonString(wd.cfgJson, "train_end_date");
        List<String> rebalDates = jsonStringArray(wd.cfgJson, "rebalance_dates");
        List<String> assetCols  = jsonStringArray(wd.cfgJson, "asset_columns");
        ALL_ASSETS = assetCols.toArray(new String[0]);

        int priceDateIdx = indexOf(PRICE_COLS, "date");
        int fundDateIdx  = indexOf(FUND_COLS,  "report_date");
        int indDateIdx   = indexOf(IND_COLS,   "date");

        // Training slice
        List<String[]> trainPrices = wd.priceRows.stream()
            .filter(r -> r[priceDateIdx].compareTo(trainEnd) <= 0)
            .collect(Collectors.toList());
        List<String[]> trainFund = wd.fundRows.stream()
            .filter(r -> r[fundDateIdx].compareTo(trainEnd) <= 0)
            .collect(Collectors.toList());
        List<String[]> trainInd = wd.indRows.stream()
            .filter(r -> r[indDateIdx].compareTo(trainEnd) <= 0)
            .collect(Collectors.toList());

        init(trainPrices, trainFund, trainInd);

        PrintWriter pw = new PrintWriter(new BufferedWriter(
                                            new OutputStreamWriter(System.out)));
        pw.println("date," + String.join(",", ALL_ASSETS));
        pw.flush();

        for (String date : rebalDates) {
            List<String[]> p = wd.priceRows.stream()
                .filter(r -> r[priceDateIdx].compareTo(date) <= 0)
                .collect(Collectors.toList());
            List<String[]> f = wd.fundRows.stream()
                .filter(r -> r[fundDateIdx].compareTo(date) <= 0)
                .collect(Collectors.toList());
            List<String[]> ind = wd.indRows.stream()
                .filter(r -> r[indDateIdx].compareTo(date) <= 0)
                .collect(Collectors.toList());

            double[] w;
            try {
                w = allocate(p, f, ind, date);
                if (w == null || w.length != N) {
                    w = new double[N];
                    Arrays.fill(w, 1.0 / N);
                }
                for (int i = 0; i < N; i++) {
                    if (!Double.isFinite(w[i])) w[i] = 0.0;
                }
            } catch (Throwable t) {
                System.err.println("# allocate() error at " + date + ": " + t.getMessage());
                w = new double[N];
                Arrays.fill(w, 1.0 / N);
            }

            StringBuilder sb = new StringBuilder(date);
            for (double v : w) sb.append(',').append(String.format("%.8f", v));
            pw.println(sb);
            pw.flush();
        }
    }

    /** Local mode: read CSV files from a directory. */
    static WindowData loadFromDir(String dir) throws IOException {
        WindowData wd = new WindowData();
        List<String[]> price = readCsv(dir + "/asset_prices.csv");
        List<String[]> fund  = readCsv(dir + "/asset_fundamentals.csv");
        List<String[]> ind   = readCsv(dir + "/asset_indicators.csv");
        wd.priceCols = price.remove(0);
        wd.fundCols  = fund.remove(0);
        wd.indCols   = ind.remove(0);
        wd.priceRows = price;
        wd.fundRows  = fund;
        wd.indRows   = ind;
        wd.cfgJson   = new String(Files.readAllBytes(
                                    Paths.get(dir + "/window_config.json")));
        return wd;
    }

    /** HackerRank mode: parse multi-section text from stdin. */
    static WindowData loadFromStdin() throws IOException {
        StringBuilder sb = new StringBuilder();
        try (BufferedReader br = new BufferedReader(
                                    new InputStreamReader(System.in))) {
            String line;
            while ((line = br.readLine()) != null) sb.append(line).append('\n');
        }
        Map<String, String> sections = parseSections(sb.toString());

        WindowData wd = new WindowData();
        wd.cfgJson = sections.get("CONFIG");
        List<String[]> price = parseCsv(sections.get("PRICES"));
        List<String[]> fund  = parseCsv(sections.get("FUND"));
        List<String[]> ind   = parseCsv(sections.get("IND"));
        wd.priceCols = price.remove(0);
        wd.fundCols  = fund.remove(0);
        wd.indCols   = ind.remove(0);
        wd.priceRows = price;
        wd.fundRows  = fund;
        wd.indRows   = ind;
        return wd;
    }

    /** Split a multi-section text into a map keyed by ===NAME=== header. */
    static Map<String, String> parseSections(String text) {
        Map<String, String> m = new LinkedHashMap<>();
        String[] lines = text.split("\n");
        String cur = null;
        StringBuilder buf = new StringBuilder();
        for (String l : lines) {
            if (l.startsWith("===") && l.endsWith("===") && l.length() > 6) {
                if (cur != null) m.put(cur, buf.toString());
                cur = l.substring(3, l.length() - 3);
                buf.setLength(0);
            } else if (cur != null) {
                if (buf.length() > 0) buf.append('\n');
                buf.append(l);
            }
        }
        if (cur != null) m.put(cur, buf.toString());
        return m;
    }

    /** Parse CSV text into rows including header as first row. */
    static List<String[]> parseCsv(String text) {
        List<String[]> rows = new ArrayList<>();
        if (text == null || text.isEmpty()) return rows;
        for (String line : text.split("\n")) {
            if (line.isEmpty()) continue;
            rows.add(line.split(",", -1));
        }
        return rows;
    }

    static List<String[]> readCsv(String path) throws IOException {
        List<String[]> rows = new ArrayList<>();
        try (BufferedReader br = new BufferedReader(new FileReader(path))) {
            String line;
            while ((line = br.readLine()) != null) {
                rows.add(line.split(",", -1));
            }
        }
        return rows;
    }

    static int indexOf(String[] arr, String key) {
        for (int i = 0; i < arr.length; i++) if (arr[i].equals(key)) return i;
        return -1;
    }

    /** Parse a simple JSON string field (no full JSON parser needed). */
    static String jsonString(String json, String key) {
        String search = "\"" + key + "\"";
        int i = json.indexOf(search);
        if (i < 0) return null;
        i = json.indexOf('"', i + search.length() + 1);
        int j = json.indexOf('"', i + 1);
        return json.substring(i + 1, j);
    }

    /** Parse a JSON array of strings (simple, not nested). */
    static List<String> jsonStringArray(String json, String key) {
        String search = "\"" + key + "\"";
        int i = json.indexOf(search);
        if (i < 0) return Collections.emptyList();
        int lb = json.indexOf('[', i);
        int rb = json.indexOf(']', lb);
        String inner = json.substring(lb + 1, rb);
        List<String> result = new ArrayList<>();
        for (String item : inner.split(",")) {
            item = item.trim().replaceAll("\"", "");
            if (!item.isEmpty()) result.add(item);
        }
        return result;
    }
}
