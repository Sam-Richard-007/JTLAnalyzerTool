<div align="center">

# 📊 JTL Analyzer Tool

### AI-Powered JMeter Performance Test Analyzer

[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Groq AI](https://img.shields.io/badge/Groq-AI%20Powered-F55036?style=for-the-badge&logo=groq&logoColor=white)](https://console.groq.com)
[![License](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](LICENSE)
[![JMeter](https://img.shields.io/badge/Apache-JMeter-D22128?style=for-the-badge&logo=apache&logoColor=white)](https://jmeter.apache.org/)

> Automatically compare two JMeter load test runs, generate professional 4-panel charts, and receive expert AI-driven insights and recommendations — all from a single Python script.

**Author:** [Sam Richard](https://github.com/Sam-Richard-007) &nbsp;|&nbsp; **Repo:** [JTLAnalyzerTool](https://github.com/Sam-Richard-007/JTLAnalyzerTool)

</div>

---

## ✨ Features

| Feature | Description |
|---|---|
| 🤖 **Groq AI Analysis** | Expert insights powered by your choice of 6 production-grade LLMs |
| 📈 **4-Panel Chart** | Response time overview, transaction breakdown, percentile curve, throughput vs error |
| 🔄 **Side-by-Side Comparison** | Avg RT, P90/P95/P99, error rate, throughput — all with delta % |
| 🧩 **Model Selector** | Interactive menu to pick Llama, Qwen, or OpenAI OSS at runtime |
| 🔑 **.env Support** | API key auto-loaded from `.env` — no hardcoding |
| 📄 **Text Report** | Full metrics table + AI narrative saved to `.txt` |
| 🔧 **Flexible CSV Parsing** | Handles all standard JMeter Aggregate Report header variants |

---

## 🖥️ Demo Output

```
══════════════════════════════════════════════════════════════════════
  JMeter Performance Test Analyzer
  Groq AI  │  Comparative Load Test Report Generator
  github.com/Sam-Richard-007/JTLAnalyzerTool
══════════════════════════════════════════════════════════════════════

[INFO] Groq API key loaded from environment / .env file.

┌──────────────────────────────────────────────────────────────────┐
│              Select Groq AI Model for Analysis                   │
├──────────────────────────────────────────────────────────────────┤
│  [1]  Llama 3.3 70B Versatile   │ 280 t/s │ Best quality  [Production]  │
│  [2]  Llama 3.1 8B Instant       │ 560 t/s │ Fastest       [Production]  │
│  [3]  Llama 4 Scout 17B          │ 750 t/s │ Latest Meta   [Preview]     │
│  [4]  Qwen3 32B                  │ 400 t/s │ Alibaba Cloud [Preview]     │
│  [5]  OpenAI GPT-OSS 20B         │1000 t/s │ Fastest OSS   [Production]  │
│  [6]  OpenAI GPT-OSS 120B        │ 500 t/s │ Flagship OSS  [Production]  │
└──────────────────────────────────────────────────────────────────┘
  Enter choice [1-6]  (default 1) :
```

---

## 📦 Project Structure

```
JTLAnalyzerTool/
│
├── jmeter_jtl_analyzer.py      ← Main script
├── requirements.txt            ← Python dependencies
├── .env.example                ← API key template  (rename to .env)
├── sample_LoadTest_Run1.csv    ← Sample JMeter data – Run 1
├── sample_LoadTest_Run2.csv    ← Sample JMeter data – Run 2
└── README.md
```

---

## 🚀 Quick Start

### 1 · Prerequisites

| Tool | Version | Install |
|---|---|---|
| Python | 3.8+ | [python.org](https://www.python.org/downloads/) |
| pip | latest | bundled with Python |
| JMeter | 5.x+ | [jmeter.apache.org](https://jmeter.apache.org/download_jmeter.cgi) |

### 2 · Clone the repository

```bash
git clone https://github.com/Sam-Richard-007/JTLAnalyzerTool.git
cd JTLAnalyzerTool
```

### 3 · Install dependencies

```bash
pip install -r requirements.txt
```

### 4 · Configure your API key

```bash
# Copy the template
cp .env.example .env

# Open .env and replace the placeholder with your real key
# GROQ_API_KEY=gsk_your_actual_key_here
```

> 🔑 Get a free Groq API key at [console.groq.com](https://console.groq.com)

### 5 · Run the analyzer

```bash
python jmeter_jtl_analyzer.py
```

You will be prompted to:
1. Select an AI model (or press Enter for default)
2. Enter the path to **Test Run 1** CSV
3. Enter the path to **Test Run 2** CSV

---

## 📊 Preparing JMeter CSV Files

> The tool expects JMeter **Aggregate Report** data saved as CSV.

**Steps in JMeter:**

1. Run your test plan
2. Add a **Aggregate Report** listener to your test plan
3. After the test completes → right-click the listener → **Save Table Data**
4. Save as `.csv`
5. Repeat for your second test run

**Expected column headers** (JMeter standard):

```
Label, # Samples, Average, Median, 90% Line, 95% Line, 99% Line,
Min, Max, Error %, Throughput, Received KB/sec, Sent KB/sec
```

> 💡 The parser auto-detects column name variations across JMeter versions.

---

## 📈 Generated Outputs

After analysis, two files are created in the current directory:

### `jmeter_report_<timestamp>.png`
A professional 4-panel comparison chart:

| Panel | Content |
|---|---|
| Top-left | Response Time Overview — Avg, P90, P95, P99 bar comparison |
| Top-right | Per-Transaction Avg Response Times (top 10 transactions) |
| Bottom-left | Percentile Distribution curve — Avg → Median → P90 → P95 → P99 |
| Bottom-right | Throughput vs Error Rate — dual-axis bar chart |

### `jmeter_report_<timestamp>.txt`
A full plain-text report containing:
- **Metrics Comparison Table** — every metric with Δ and % change
- **Transaction Breakdown** — per-endpoint detail for both runs
- **AI Analysis** — Groq AI executive summary, findings, bottlenecks, recommendations, and pass/fail verdict

---

## 🤖 Available AI Models

| # | Model ID | Speed | Tier |
|---|---|---|---|
| 1 | `llama-3.3-70b-versatile` | 280 t/s | Production ✅ |
| 2 | `llama-3.1-8b-instant` | 560 t/s | Production ✅ |
| 3 | `meta-llama/llama-4-scout-17b-16e-instruct` | 750 t/s | Preview |
| 4 | `qwen/qwen3-32b` | 400 t/s | Preview |
| 5 | `openai/gpt-oss-20b` | 1000 t/s | Production ✅ |
| 6 | `openai/gpt-oss-120b` | 500 t/s | Production ✅ |

> All models are hosted on [Groq's LPU infrastructure](https://groq.com) for ultra-fast inference.

---

## 🛠️ Troubleshooting

<details>
<summary><strong>ImportError or ModuleNotFoundError</strong></summary>

```bash
pip install --upgrade -r requirements.txt
```
</details>

<details>
<summary><strong>GROQ_API_KEY not found</strong></summary>

Ensure `.env` exists in the same folder as the script:

```
GROQ_API_KEY=gsk_your_key_here
```

Or export it in your terminal:
```bash
# Windows
set GROQ_API_KEY=gsk_your_key_here

# Linux / macOS
export GROQ_API_KEY=gsk_your_key_here
```
</details>

<details>
<summary><strong>File not found error for CSV</strong></summary>

Use the full absolute path or place the CSV files in the same directory as the script:

```
python jmeter_jtl_analyzer.py
  Test Run 1 CSV path : C:\jmeter\results\run1.csv
  Test Run 2 CSV path : C:\jmeter\results\run2.csv
```
</details>

<details>
<summary><strong>TypeError: Cannot perform reduction with string dtype</strong></summary>

This was a known bug in earlier versions caused by the `Error %` column containing `"0.000%"` strings. It is fully resolved — the parser now handles all percentage-formatted strings correctly.
</details>

<details>
<summary><strong>Groq rate limit / 429 error</strong></summary>

Wait 30–60 seconds and retry. The free Groq developer tier has per-minute request limits. For heavy use, consider a paid Groq plan.
</details>

---

## 🔒 Security

- **Never commit your `.env` file** to version control
- The `.gitignore` below is recommended:

```gitignore
.env
*.png
*.txt
__pycache__/
*.pyc
```

---

## 📋 Sample Data

The repository includes two sample CSV files so you can test immediately without running JMeter:

```bash
python jmeter_jtl_analyzer.py
  Test Run 1 CSV path : sample_LoadTest_Run1.csv
  Test Run 2 CSV path : sample_LoadTest_Run2.csv
```

---

## 📜 License

This project is licensed under the **MIT License** — free to use, modify, and distribute.

---

## 🙌 Acknowledgements

- [Apache JMeter](https://jmeter.apache.org/) — open-source load testing
- [Groq](https://groq.com/) — ultra-fast AI inference
- [Matplotlib](https://matplotlib.org/) — Python visualisation
- [Pandas](https://pandas.pydata.org/) — data analysis

---

<div align="center">

Made with ❤️ by [Sam Richard](https://github.com/Sam-Richard-007)

⭐ **If this tool helped you, please star the repository!** ⭐

</div>
