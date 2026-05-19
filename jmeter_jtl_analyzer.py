"""
=============================================================================
  JMeter Performance Test Analyzer  |  Groq AI-Powered Insights
=============================================================================
  Description : Reads two JMeter Aggregate Report CSV files, computes
                comparative metrics, generates a professional 4-panel
                chart, and delivers AI-driven insights & recommendations.

  Author      : Sam Richard
  GitHub      : https://github.com/Sam-Richard-007/JTLAnalyzerTool

  AI Provider : Groq  (https://console.groq.com)
  API Key     : Loaded from .env  →  GROQ_API_KEY=<your_key>
                Falls back to interactive prompt if .env is absent.

  Usage       : python jmeter_jtl_analyzer.py
  Output      : jmeter_report_<timestamp>.png
                jmeter_report_<timestamp>.txt
=============================================================================
"""

# ── Standard library ──────────────────────────────────────────────────────────
import os
import sys
import json
import requests
from pathlib import Path
from datetime import datetime

# ── Third-party ───────────────────────────────────────────────────────────────
import pandas as pd
import numpy  as np

import matplotlib
matplotlib.use("Agg")                        # non-interactive / server-safe
import matplotlib.pyplot   as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches  as mpatches


# =============================================================================
# 0.  ENVIRONMENT  ─  auto-load .env
# =============================================================================

def _load_env_file(path: Path) -> None:
    """Parse a .env file and inject values into os.environ (no dotenv needed)."""
    try:
        with open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, val = line.partition("=")
                os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))
        print(f"[INFO] Environment loaded from {path}")
    except OSError:
        pass


_ENV = Path(__file__).parent / ".env"
if _ENV.exists():
    _load_env_file(_ENV)
else:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


# =============================================================================
# 1.  GROQ AI CLIENT
# =============================================================================

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_TIMEOUT = 90

# Available Groq models for user selection
GROQ_MODELS: dict[str, dict] = {
    "1": {
        "id":    "llama-3.3-70b-versatile",
        "label": "Llama 3.3 70B Versatile   │ 280 t/s │ Best quality  [Production]",
    },
    "2": {
        "id":    "llama-3.1-8b-instant",
        "label": "Llama 3.1 8B Instant       │ 560 t/s │ Fastest       [Production]",
    },
    "3": {
        "id":    "meta-llama/llama-4-scout-17b-16e-instruct",
        "label": "Llama 4 Scout 17B          │ 750 t/s │ Latest Meta   [Preview]",
    },
    "4": {
        "id":    "qwen/qwen3-32b",
        "label": "Qwen3 32B                  │ 400 t/s │ Alibaba Cloud [Preview]",
    },
    "5": {
        "id":    "openai/gpt-oss-20b",
        "label": "OpenAI GPT-OSS 20B         │1000 t/s │ Fastest OSS   [Production]",
    },
    "6": {
        "id":    "openai/gpt-oss-120b",
        "label": "OpenAI GPT-OSS 120B        │ 500 t/s │ Flagship OSS  [Production]",
    },
}


def select_model() -> str:
    """Interactive model selection menu. Returns the chosen model ID string."""
    W = 68
    print()
    print("┌" + "─" * (W - 2) + "┐")
    print("│" + "  Select Groq AI Model for Analysis".center(W - 2) + "│")
    print("├" + "─" * (W - 2) + "┤")
    for key, info in GROQ_MODELS.items():
        print(f"│  [{key}]  {info['label']:<{W - 9}}│")
    print("└" + "─" * (W - 2) + "┘")

    while True:
        choice = input("  Enter choice [1-6]  (default 1) : ").strip()
        if choice == "":
            choice = "1"
        if choice in GROQ_MODELS:
            selected = GROQ_MODELS[choice]
            print(f"  ✔  Selected → {selected['id']}\n")
            return selected["id"]
        print("  [!] Invalid choice. Enter a number between 1 and 6.")


def call_groq(prompt: str, api_key: str, model: str, system: str = "") -> str:
    """POST to Groq REST API. Returns the reply text or an error string."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type":  "application/json",
    }
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    body = {
        "model":       model,
        "messages":    messages,
        "temperature": 0.2,
        "max_tokens":  2048,
    }
    try:
        resp = requests.post(
            GROQ_API_URL,
            headers=headers,
            data=json.dumps(body),
            timeout=GROQ_TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()

    except requests.exceptions.HTTPError as exc:
        return (f"[Groq HTTP {exc.response.status_code}] "
                f"{exc.response.text[:300]}")
    except requests.exceptions.Timeout:
        return "[Groq Error] Request timed out – check your internet connection."
    except Exception as exc:          # pylint: disable=broad-except
        return f"[Groq Error] {exc}"


# =============================================================================
# 2.  TOOL 1  ─  JTL / CSV Parser
# =============================================================================

# Flexible JMeter header → canonical key mapping
_HEADER_MAP: dict[str, list[str]] = {
    "label":     ["label"],
    "samples":   ["# samples", "samples", "sample count"],
    "average":   ["average", "avg"],
    "median":    ["median", "50th pct", "50th percentile"],
    "p90":       ["90% line", "90th pct",  "90th percentile", "90%ile"],
    "p95":       ["95% line", "95th pct",  "95th percentile", "95%ile"],
    "p99":       ["99% line", "99th pct",  "99th percentile", "99%ile"],
    "min":       ["min", "minimum"],
    "max":       ["max", "maximum"],
    "error_pct": ["error %", "error%", "% error", "error rate"],
    "throughput":["throughput", "throughput/sec"],
    "recv_kb":   ["received kb/sec", "recv kb/sec"],
    "sent_kb":   ["sent kb/sec"],
}


def _to_float(value) -> float:
    """
    Safely coerce any cell value to float.
    Handles:  '0.000%'  ·  '1.290%'  ·  '.08578'  ·  NaN  ·  numeric
    """
    if pd.isna(value):
        return 0.0
    try:
        return float(str(value).strip().rstrip("%").strip())
    except ValueError:
        return 0.0


def _find_columns(df: pd.DataFrame) -> dict[str, str]:
    """Map canonical keys → actual column names found in this DataFrame."""
    lower_map = {col: col.lower().strip() for col in df.columns}
    result: dict[str, str] = {}
    for key, aliases in _HEADER_MAP.items():
        for actual, lower in lower_map.items():
            if lower in aliases:
                result[key] = actual
                break
    return result


def _parse_csv(path: str, run_label: str) -> dict:
    """
    Parse one JMeter Aggregate Report CSV into a structured metrics dict.
    All numeric fields are converted via _to_float() to avoid dtype errors.
    """
    df = pd.read_csv(path)

    # ── Pre-clean every column that looks like it contains percentages ────
    for col in df.columns:
        if "error" in col.lower() or "%" in col:
            df[col] = df[col].apply(_to_float)

    cols = _find_columns(df)

    def series(key: str) -> pd.Series:
        if key not in cols:
            return pd.Series([0.0] * len(df), dtype=float)
        return df[cols[key]].apply(_to_float)

    metrics = {
        "run_label":      run_label,
        "total_samples":  series("samples").sum(),
        "avg_response":   series("average").mean(),
        "median":         series("median").mean(),
        "p90":            series("p90").mean(),
        "p95":            series("p95").mean(),
        "p99":            series("p99").mean(),
        "min_response":   series("min").min(),
        "max_response":   series("max").max(),
        "error_rate":     series("error_pct").mean(),
        "throughput":     series("throughput").sum(),
        "recv_kb":        series("recv_kb").sum(),
        "sent_kb":        series("sent_kb").sum(),
    }

    # ── Per-transaction detail ─────────────────────────────────────────────
    transactions: list[dict] = []
    if "label" in cols:
        for _, row in df.iterrows():
            label = str(row[cols["label"]])
            if label.upper() in ("TOTAL", "OVERALL"):
                continue
            transactions.append({
                "name":       label,
                "samples":    _to_float(row[cols["samples"]])    if "samples"    in cols else 0,
                "average":    _to_float(row[cols["average"]])    if "average"    in cols else 0,
                "p90":        _to_float(row[cols["p90"]])         if "p90"        in cols else 0,
                "p95":        _to_float(row[cols["p95"]])         if "p95"        in cols else 0,
                "p99":        _to_float(row[cols["p99"]])         if "p99"        in cols else 0,
                "min":        _to_float(row[cols["min"]])         if "min"        in cols else 0,
                "max":        _to_float(row[cols["max"]])         if "max"        in cols else 0,
                "error_pct":  _to_float(row[cols["error_pct"]])  if "error_pct"  in cols else 0,
                "throughput": _to_float(row[cols["throughput"]]) if "throughput" in cols else 0,
            })

    metrics["transactions"] = transactions
    return metrics


def tool_jtl_analyzer(file1: str, file2: str) -> dict:
    """
    TOOL 1  ─  Parse both CSVs and compute side-by-side comparison deltas.
    Returns a unified data dict consumed by all downstream tools.
    """
    r1 = _parse_csv(file1, "Test Run 1")
    r2 = _parse_csv(file2, "Test Run 2")

    def pct(new, old):
        return ((new - old) / old * 100) if old else 0.0

    cmp = {
        "rt_diff":  r2["avg_response"] - r1["avg_response"],
        "rt_pct":   pct(r2["avg_response"],  r1["avg_response"]),
        "p95_diff": r2["p95"]           - r1["p95"],
        "p95_pct":  pct(r2["p95"],           r1["p95"]),
        "tp_diff":  r2["throughput"]    - r1["throughput"],
        "tp_pct":   pct(r2["throughput"],     r1["throughput"]),
        "err_diff": r2["error_rate"]    - r1["error_rate"],
        "status": (
            "IMPROVED"
            if (r2["avg_response"] < r1["avg_response"] and
                r2["error_rate"]   <= r1["error_rate"])
            else "DEGRADED"
            if (r2["avg_response"] > r1["avg_response"] * 1.05 or
                r2["error_rate"]   > r1["error_rate"] + 0.5)
            else "STABLE"
        ),
    }
    return {"run1": r1, "run2": r2, "comparison": cmp}


# =============================================================================
# 3.  TOOL 2  ─  4-Panel Graph Generator
# =============================================================================

_C = {
    "run1":  "#2563EB",
    "run2":  "#DC2626",
    "bg":    "#F8FAFC",
    "panel": "#FFFFFF",
    "grid":  "#E2E8F0",
    "text":  "#1E293B",
    "status": {"IMPROVED": "#16A34A", "DEGRADED": "#DC2626", "STABLE": "#D97706"},
}


def _style_ax(ax):
    ax.set_facecolor(_C["panel"])
    ax.tick_params(colors=_C["text"], labelsize=8)
    ax.title.set_color(_C["text"])
    ax.title.set_fontsize(10)
    ax.title.set_fontweight("bold")
    for spine in ax.spines.values():
        spine.set_edgecolor(_C["grid"])


def tool_graph_generator(data: dict, ts: str) -> str:
    """
    TOOL 2  ─  Render a professional 4-panel PNG comparison report.
    Returns the saved filename.
    """
    r1, r2, cmp = data["run1"], data["run2"], data["comparison"]
    C1, C2, BW = _C["run1"], _C["run2"], 0.36

    fig = plt.figure(figsize=(20, 13))
    fig.patch.set_facecolor(_C["bg"])
    gs  = gridspec.GridSpec(2, 2, figure=fig,
                            hspace=0.50, wspace=0.38,
                            left=0.07, right=0.97, top=0.88, bottom=0.09)

    sc = _C["status"][cmp["status"]]
    fig.text(0.5, 0.955, "JMeter Performance Comparison Report",
             ha="center", fontsize=15, fontweight="bold", color=_C["text"])
    fig.text(0.5, 0.924,
             (f"Status: {cmp['status']}   │   Avg RT: {cmp['rt_pct']:+.1f}%"
              f"   │   P95: {cmp['p95_pct']:+.1f}%"
              f"   │   Throughput: {cmp['tp_pct']:+.1f}%"
              f"   │   Error Δ: {cmp['err_diff']:+.3f}%"),
             ha="center", fontsize=9.5, fontweight="bold", color=sc)

    legend_handles = [
        mpatches.Patch(color=C1, label=r1["run_label"]),
        mpatches.Patch(color=C2, label=r2["run_label"]),
    ]
    fig.legend(handles=legend_handles, loc="upper right",
               fontsize=9, framealpha=0.9, bbox_to_anchor=(0.985, 0.975))

    # ── Panel 1  Response Time Overview ───────────────────────────────────
    ax1 = fig.add_subplot(gs[0, 0])
    _style_ax(ax1)
    labels = ["Avg", "P90", "P95", "P99"]
    v1 = [r1["avg_response"], r1["p90"], r1["p95"], r1["p99"]]
    v2 = [r2["avg_response"], r2["p90"], r2["p95"], r2["p99"]]
    x  = np.arange(4)
    b1 = ax1.bar(x - BW/2, v1, BW, color=C1, zorder=3, alpha=0.90)
    b2 = ax1.bar(x + BW/2, v2, BW, color=C2, zorder=3, alpha=0.90)
    ax1.bar_label(b1, fmt="%.0f", fontsize=7.5, padding=2)
    ax1.bar_label(b2, fmt="%.0f", fontsize=7.5, padding=2)
    ax1.set_title("Response Time Overview (ms)")
    ax1.set_xticks(x); ax1.set_xticklabels(labels)
    ax1.set_ylabel("ms", fontsize=8)
    ax1.yaxis.grid(True, color=_C["grid"], zorder=0)
    ax1.set_axisbelow(True)

    # ── Panel 2  Top Transactions – Avg Response Time ─────────────────────
    ax2 = fig.add_subplot(gs[0, 1])
    _style_ax(ax2)
    names1 = {t["name"]: t for t in r1["transactions"]}
    names2 = {t["name"]: t for t in r2["transactions"]}
    common = [n for n in names1 if n in names2][:10]
    if common:
        short = [n.split("_", 2)[-1][:22] if "_" in n else n[:22] for n in common]
        av1 = [names1[n]["average"] for n in common]
        av2 = [names2[n]["average"] for n in common]
        x2  = np.arange(len(common))
        ax2.bar(x2 - BW/2, av1, BW, color=C1, zorder=3, alpha=0.90)
        ax2.bar(x2 + BW/2, av2, BW, color=C2, zorder=3, alpha=0.90)
        ax2.set_xticks(x2)
        ax2.set_xticklabels(short, rotation=38, ha="right", fontsize=7)
    ax2.set_title("Transaction Avg Response Times (ms)")
    ax2.set_ylabel("ms", fontsize=8)
    ax2.yaxis.grid(True, color=_C["grid"], zorder=0)
    ax2.set_axisbelow(True)

    # ── Panel 3  Percentile Distribution (line) ───────────────────────────
    ax3 = fig.add_subplot(gs[1, 0])
    _style_ax(ax3)
    plabels = ["Avg", "Median", "P90", "P95", "P99"]
    pv1 = [r1["avg_response"], r1["median"], r1["p90"], r1["p95"], r1["p99"]]
    pv2 = [r2["avg_response"], r2["median"], r2["p90"], r2["p95"], r2["p99"]]
    x3  = np.arange(5)
    ax3.plot(x3, pv1, marker="o", lw=2.5, ms=8, color=C1, zorder=3)
    ax3.plot(x3, pv2, marker="s", lw=2.5, ms=8, color=C2, zorder=3)
    for xi, y1, y2 in zip(x3, pv1, pv2):
        ax3.annotate(f"{y1:.0f}", (xi, y1), xytext=(-22, 7),
                     textcoords="offset points", fontsize=7.5, color=C1)
        ax3.annotate(f"{y2:.0f}", (xi, y2), xytext=(4,  7),
                     textcoords="offset points", fontsize=7.5, color=C2)
    ax3.set_title("Response Time Distribution (ms)")
    ax3.set_xticks(x3); ax3.set_xticklabels(plabels)
    ax3.set_ylabel("ms", fontsize=8)
    ax3.yaxis.grid(True, color=_C["grid"], zorder=0)
    ax3.set_axisbelow(True)

    # ── Panel 4  Throughput vs Error Rate ─────────────────────────────────
    ax4  = fig.add_subplot(gs[1, 1])
    _style_ax(ax4)
    ax4r = ax4.twinx()
    xb   = np.arange(2)
    tput = [r1["throughput"], r2["throughput"]]
    errs = [r1["error_rate"], r2["error_rate"]]
    b_tp = ax4.bar( xb - BW/2, tput, BW, color=[C1, C2], zorder=3, alpha=0.88)
    b_er = ax4r.bar(xb + BW/2, errs, BW, color=[C1, C2], zorder=3, alpha=0.50,
                    hatch="//")
    ax4.bar_label( b_tp, fmt="%.4f",  fontsize=7.5, padding=2)
    ax4r.bar_label(b_er, fmt="%.3f%%", fontsize=7.5, padding=2)
    ax4.set_ylabel("Throughput (req/s)", fontsize=8)
    ax4r.set_ylabel("Error Rate (%)",    fontsize=8)
    ax4.set_title("Throughput vs Error Rate")
    ax4.set_xticks(xb)
    ax4.set_xticklabels([r1["run_label"], r2["run_label"]], fontsize=8)
    ax4.yaxis.grid(True, color=_C["grid"], zorder=0)
    ax4.set_axisbelow(True)
    ax4.legend(
        handles=[
            mpatches.Patch(color=_C["run1"], alpha=0.88, label="Throughput (solid)"),
            mpatches.Patch(color=_C["run2"], alpha=0.50, hatch="//", label="Error % (hatch)"),
        ],
        fontsize=7.5, loc="upper right",
    )

    fname = f"jmeter_report_{ts}.png"
    fig.savefig(fname, dpi=150, bbox_inches="tight", facecolor=_C["bg"])
    plt.close(fig)
    print(f"  [OK] Graph saved    →  {fname}")
    return fname


# =============================================================================
# 4.  TOOL 3  ─  Groq AI Insights
# =============================================================================

def tool_ai_insights(data: dict, api_key: str, model: str) -> str:
    """
    TOOL 3  ─  Build a structured metrics prompt and query Groq AI.
    Returns the expert analysis as a formatted string.
    """
    r1, r2, cmp = data["run1"], data["run2"], data["comparison"]

    def fmt_trans(run: dict) -> str:
        rows = ""
        for t in run["transactions"][:12]:
            rows += (
                f"  {t['name'][:42]:<42}  "
                f"n={t['samples']:.0f}  "
                f"avg={t['average']:.0f}ms  "
                f"p95={t['p95']:.0f}ms  "
                f"err={t['error_pct']:.3f}%\n"
            )
        return rows

    metrics_block = f"""
=== TEST RUN 1  ({r1['run_label']}) ===
  Total Requests   : {r1['total_samples']:.0f}
  Avg Response Time: {r1['avg_response']:.1f} ms
  Median           : {r1['median']:.1f} ms
  P90 / P95 / P99  : {r1['p90']:.0f} / {r1['p95']:.0f} / {r1['p99']:.0f} ms
  Min / Max        : {r1['min_response']:.0f} / {r1['max_response']:.0f} ms
  Error Rate       : {r1['error_rate']:.3f}%
  Throughput       : {r1['throughput']:.5f} req/s
  Recv / Sent KB/s : {r1['recv_kb']:.2f} / {r1['sent_kb']:.2f}

=== TEST RUN 2  ({r2['run_label']}) ===
  Total Requests   : {r2['total_samples']:.0f}
  Avg Response Time: {r2['avg_response']:.1f} ms
  Median           : {r2['median']:.1f} ms
  P90 / P95 / P99  : {r2['p90']:.0f} / {r2['p95']:.0f} / {r2['p99']:.0f} ms
  Min / Max        : {r2['min_response']:.0f} / {r2['max_response']:.0f} ms
  Error Rate       : {r2['error_rate']:.3f}%
  Throughput       : {r2['throughput']:.5f} req/s
  Recv / Sent KB/s : {r2['recv_kb']:.2f} / {r2['sent_kb']:.2f}

=== COMPARISON ===
  Avg RT Change    : {cmp['rt_diff']:+.1f} ms  ({cmp['rt_pct']:+.2f}%)
  P95 Change       : {cmp['p95_diff']:+.1f} ms  ({cmp['p95_pct']:+.2f}%)
  Throughput Change: {cmp['tp_diff']:+.5f} req/s  ({cmp['tp_pct']:+.2f}%)
  Error Rate Change: {cmp['err_diff']:+.3f}%
  Overall Status   : {cmp['status']}

=== TRANSACTION DETAIL – Run 1 ===
{fmt_trans(r1)}
=== TRANSACTION DETAIL – Run 2 ===
{fmt_trans(r2)}"""

    system_msg = (
        "You are a Senior Performance Engineering Consultant specialising in "
        "JMeter, load testing, and web application performance. "
        "Provide precise, data-driven analysis using the exact numbers supplied. "
        "Be direct, concise, and actionable."
    )
    prompt = f"""Analyse the following JMeter load test comparison data and produce a structured report:

1. EXECUTIVE SUMMARY
   Summarise overall performance health in 3-4 sentences citing key numbers.

2. KEY FINDINGS
   Bullet list of the most significant observations (positive and negative).

3. BOTTLENECK ANALYSIS
   Identify which transactions, percentiles, or metrics are the primary concerns.

4. ROOT CAUSE HYPOTHESES
   Explain likely reasons for any regressions or improvements observed.

5. PRIORITISED RECOMMENDATIONS
   Numbered list ordered by urgency and impact – concrete, actionable items.

6. PASS / FAIL VERDICT
   State clearly whether Run 2 passes or fails compared to Run 1, with justification.

--- METRICS DATA ---
{metrics_block}
"""
    print(f"  [  ] Querying Groq AI  ({model}) ...", end="", flush=True)
    result = call_groq(prompt, api_key, model, system_msg)
    print("\r  [OK] Groq AI analysis complete.          ")
    return result


# =============================================================================
# 5.  TOOL 4  ─  Report Writer
# =============================================================================

def tool_report_writer(data: dict, ai_text: str,
                       graph_file: str, model: str, ts: str) -> str:
    """
    TOOL 4  ─  Assemble and write the final plain-text report to disk.
    Returns the filename.
    """
    r1, r2, cmp = data["run1"], data["run2"], data["comparison"]
    W = 84
    lines: list[str] = []

    def rule():      lines.append("=" * W)
    def rule2():     lines.append("-" * W)
    def section(t):  lines.extend(["", f"  {t}"]); rule2()

    rule()
    lines.append("  JMeter Performance Analysis Report".center(W))
    rule()
    lines += [
        f"  Generated   :  {datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}",
        f"  AI Model    :  Groq  /  {model}",
        f"  Graph File  :  {graph_file}",
        f"  Tool        :  https://github.com/Sam-Richard-007/JTLAnalyzerTool",
    ]
    rule()

    # ── Metrics table ──────────────────────────────────────────────────────
    section("1.  METRICS COMPARISON")
    CW = 26
    lines.append(f"  {'Metric':<{CW}} {'Run 1':>14}  {'Run 2':>14}  {'Change':>18}")
    rule2()

    def mrow(label, v1, v2, unit="ms", fmt=".1f"):
        diff  = v2 - v1
        pct   = (diff / v1 * 100) if v1 else 0.0
        arrow = "▲" if diff > 0 else ("▼" if diff < 0 else "─")
        lines.append(
            f"  {label:<{CW}} {v1:>12{fmt}}{unit}  {v2:>12{fmt}}{unit}"
            f"  {arrow} {abs(diff):>7{fmt}} ({pct:+.1f}%)"
        )

    mrow("Avg Response Time",  r1["avg_response"],  r2["avg_response"])
    mrow("Median",             r1["median"],         r2["median"])
    mrow("P90",                r1["p90"],            r2["p90"])
    mrow("P95",                r1["p95"],            r2["p95"])
    mrow("P99",                r1["p99"],            r2["p99"])
    mrow("Min Response Time",  r1["min_response"],   r2["min_response"])
    mrow("Max Response Time",  r1["max_response"],   r2["max_response"])
    mrow("Error Rate",         r1["error_rate"],     r2["error_rate"],
         unit="%", fmt=".3f")
    mrow("Throughput",         r1["throughput"],     r2["throughput"],
         unit=" rps", fmt=".5f")
    mrow("Total Samples",      r1["total_samples"],  r2["total_samples"],
         unit="", fmt=".0f")
    rule2()
    lines.append(f"\n  Overall Status : {cmp['status']}\n")

    # ── Transaction table ──────────────────────────────────────────────────
    section("2.  TRANSACTION BREAKDOWN")
    hdr = (f"  {'Transaction':<38} {'n':>6} "
           f"{'Avg':>7} {'P90':>7} {'P95':>7} {'P99':>7} {'Err%':>8}")
    for run in (r1, r2):
        lines.append(f"\n  ── {run['run_label']} ──")
        lines.append(hdr); rule2()
        for t in run["transactions"]:
            lines.append(
                f"  {t['name'][:38]:<38} {t['samples']:>6.0f} "
                f"{t['average']:>7.0f} {t['p90']:>7.0f} {t['p95']:>7.0f} "
                f"{t['p99']:>7.0f} {t['error_pct']:>7.3f}%"
            )

    # ── AI analysis ────────────────────────────────────────────────────────
    section(f"3.  AI-POWERED ANALYSIS  (Groq / {model})")
    for line in ai_text.splitlines():
        lines.append(f"  {line}")

    lines += ["", "=" * W, "  END OF REPORT".center(W), "=" * W]
    lines += [
        "",
        f"  Generated by JTL Analyzer Tool",
        f"  https://github.com/Sam-Richard-007/JTLAnalyzerTool",
    ]

    content  = "\n".join(lines)
    filename = f"jmeter_report_{ts}.txt"
    with open(filename, "w", encoding="utf-8") as fh:
        fh.write(content)

    print(f"  [OK] Report saved   →  {filename}")
    return filename


# =============================================================================
# 6.  AGENT  ─  Orchestrates all four tools
# =============================================================================

class JMeterAnalyzerAgent:
    """
    Lightweight AI agent that sequentially invokes four specialist tools:

      Tool 1  tool_jtl_analyzer     ─  parse & compare JMeter CSVs
      Tool 2  tool_graph_generator  ─  4-panel professional PNG
      Tool 3  tool_ai_insights      ─  Groq AI expert analysis
      Tool 4  tool_report_writer    ─  consolidated .txt report

    Author  : Sam Richard
    GitHub  : https://github.com/Sam-Richard-007/JTLAnalyzerTool
    """

    TOOLS = [
        ("tool_jtl_analyzer",    "Parse and compare two JMeter Aggregate CSV files"),
        ("tool_graph_generator", "Generate 4-panel visual comparison report (PNG)"),
        ("tool_ai_insights",     "Query Groq AI for expert performance analysis"),
        ("tool_report_writer",   "Write consolidated metrics + AI report to disk"),
    ]

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key   = api_key
        self.model     = model
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    def _banner(self) -> None:
        W = 68
        print("\n" + "═" * W)
        print("  JMeter Analyzer Agent  –  Execution Plan".center(W))
        print("═" * W)
        for i, (name, desc) in enumerate(self.TOOLS, 1):
            print(f"  Step {i}  │  {name:<28} {desc}")
        print(f"  Model   │  {self.model}")
        print("═" * W + "\n")

    def run(self, file1: str, file2: str) -> dict:
        self._banner()

        print("[AGENT]  Step 1  →  tool_jtl_analyzer")
        data = tool_jtl_analyzer(file1, file2)
        r1, r2, cmp = data["run1"], data["run2"], data["comparison"]
        print(f"  [OK] Run 1 : {r1['total_samples']:.0f} samples  "
              f"│  Avg RT {r1['avg_response']:.0f} ms  "
              f"│  Error {r1['error_rate']:.3f}%")
        print(f"  [OK] Run 2 : {r2['total_samples']:.0f} samples  "
              f"│  Avg RT {r2['avg_response']:.0f} ms  "
              f"│  Error {r2['error_rate']:.3f}%")
        print(f"  [OK] Status: {cmp['status']}  "
              f"│  RT {cmp['rt_pct']:+.1f}%  "
              f"│  Error Δ {cmp['err_diff']:+.3f}%\n")

        print("[AGENT]  Step 2  →  tool_graph_generator")
        graph_file = tool_graph_generator(data, self.timestamp)
        print()

        print("[AGENT]  Step 3  →  tool_ai_insights")
        ai_text = tool_ai_insights(data, self.api_key, self.model)
        print()

        print("[AGENT]  Step 4  →  tool_report_writer")
        report_file = tool_report_writer(
            data, ai_text, graph_file, self.model, self.timestamp
        )
        print()

        W = 68
        print("═" * W)
        print("  ANALYSIS COMPLETE".center(W))
        print("═" * W)
        print(f"  📊  Graph        →  {graph_file}")
        print(f"  📄  Report       →  {report_file}")
        print(f"\n  Performance Status  :  {cmp['status']}")
        print(f"  Avg RT Change       :  {cmp['rt_pct']:+.2f}%")
        print(f"  P95 Change          :  {cmp['p95_pct']:+.2f}%")
        print(f"  Throughput Change   :  {cmp['tp_pct']:+.2f}%")
        print(f"  Error Rate Change   :  {cmp['err_diff']:+.3f}%")
        print("═" * W)

        print("\n── AI Analysis Preview (first 25 lines) " + "─" * 26)
        for line in ai_text.splitlines()[:25]:
            print(f"  {line}")
        print("  ...")
        print("─" * 66)

        return {"graph": graph_file, "report": report_file, "data": data}


# =============================================================================
# 7.  ENTRY POINT
# =============================================================================

def _get_api_key() -> str:
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if key:
        print("[INFO] Groq API key loaded from environment / .env file.")
        return key
    print("[INFO] GROQ_API_KEY not found in environment.")
    print("       Tip: create a .env file  →  GROQ_API_KEY=<your_key>\n")
    key = input("  Enter Groq API Key : ").strip()
    if not key:
        print("\n[ERROR] No API key provided. Exiting.")
        sys.exit(1)
    return key


def main() -> None:
    W = 68
    print("═" * W)
    print("  JMeter Performance Test Analyzer".center(W))
    print("  Groq AI  │  Comparative Load Test Report Generator".center(W))
    print("  github.com/Sam-Richard-007/JTLAnalyzerTool".center(W))
    print("═" * W)
    print()

    api_key = _get_api_key()
    model   = select_model()

    print()
    file1 = input("  Test Run 1 CSV path : ").strip().strip('"').strip("'")
    file2 = input("  Test Run 2 CSV path : ").strip().strip('"').strip("'")
    print()

    for label, path in (("Test Run 1", file1), ("Test Run 2", file2)):
        if not os.path.isfile(path):
            print(f"[ERROR] {label} file not found : {path}")
            sys.exit(1)

    agent = JMeterAnalyzerAgent(api_key, model)
    agent.run(file1, file2)


if __name__ == "__main__":
    main()
