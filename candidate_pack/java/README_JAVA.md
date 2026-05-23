# Java 15  -  Local Setup Guide

## Requirements

- Java 15 or later
- No external dependencies  -  the solution uses only the Java standard library

Check your version:
```bash
java --version
```

---

## Compile

From the `java/` directory:
```bash
javac Solution.java
javac SolutionEqualWeight.java
```

---

## Run

Each test case is a directory containing four files:
```
sample_test_cases/SAMPLE_A/
  asset_prices.csv
  asset_fundamentals.csv
  asset_indicators.csv
  window_config.json
```

Run your solution against a sample test case:
```bash
java Solution --window-dir ../sample_test_cases/SAMPLE_A
```

Run the equal-weight reference (to verify your setup):
```bash
java SolutionEqualWeight --window-dir ../sample_test_cases/SAMPLE_A
```

Both commands write CSV output to stdout:
```
date,SEC_001,SEC_002,...,SEC_100
2021-06-01,0.01020408,...
...
```

---

## Local Backtester

From the `candidate_pack/` root directory:
```bash
python local_backtester.py --java-solution java/Solution.java
python local_backtester.py --java-solution java/SolutionEqualWeight.java
```

This will compile the Java file (if needed) and run it against the bundled
sample window, then report performance metrics (return, Sharpe, drawdown,
positions, turnover).

---

## HackerRank Submission

On HackerRank, paste your entire `Solution.java` into the Java 15 editor.
The runner harness (`main()` method) is already included  -  do not remove it.

The scoring system will:
1. Compile your Java code
2. Run it with each of the 7 test case directories (3 SAMPLE + 4 hidden TEST)
3. Read the CSV output from stdout
4. Score your portfolio weights

Time and memory limits per test case are shown in the HackerRank IDE (subject to change).
