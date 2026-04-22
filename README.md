# 🕵️ ShadowSOC — Insider Threat Investigation Benchmark

> A research-grade evaluation environment for testing LLM agents on realistic corporate cybersecurity investigations with partial observability, adversarial framing, supply-chain compromise, and multi-step forensic reasoning.

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Pydantic v2](https://img.shields.io/badge/pydantic-v2-green.svg)](https://docs.pydantic.dev/)
[![OpenEnv Compatible](https://img.shields.io/badge/OpenEnv-compatible-purple.svg)]()
[![Tasks](https://img.shields.io/badge/tasks-6-orange.svg)]()
[![Scoring Dimensions](https://img.shields.io/badge/scoring_dims-7-red.svg)]()

---

## 🎯 Why ShadowSOC?

Current LLM benchmarks reward pattern matching and regurgitation. ShadowSOC tests what actually matters in high-stakes agentic AI deployment:

| Capability | How ShadowSOC Tests It |
|---|---|
| **Resisting misleading evidence** | Hard tasks plant false trails that trap overconfident agents |
| **Cross-referencing data sources** | No single log type reveals the truth — correlation is required |
| **Epistemic humility** | Overconfidence on wrong answers is penalized; low confidence is rewarded |
| **Methodical investigation** | Process rewards for querying the right data sources |
| **Supply-chain awareness** | Vendor credential compromise tests third-party risk reasoning |
| **Handling partial observability** | Critical info (HR records, IP allocations, emails) must be actively requested |

### What Makes This Different From Toy Benchmarks

- ❌ **Not** binary pass/fail — dense, 7-dimensional scoring with 3 bonus modifiers
- ❌ **Not** single-step QA — requires 5-15 sequential investigative actions
- ❌ **Not** clean data — realistic noise, red herrings, and adversarial signals
- ✅ **Is** a faithful simulation of SOC analyst work
- ✅ **Is** designed to break weak models while providing partial credit
- ✅ **Is** calibration-aware — rewards appropriate uncertainty

---

## 📁 Project Structure

```
openenv-project/
├── my_env/
│   ├── __init__.py        # Package exports
│   ├── models.py          # 20+ Pydantic v2 models (logs, actions, grading)
│   ├── tasks.py           # 6 investigation scenarios with embedded data
│   ├── grader.py          # 7-dimension deterministic grader
│   └── env.py             # Core environment (reset/step/state)
├── inference.py           # Baseline agent using OpenAI API
├── openenv.yaml           # OpenEnv specification
├── Dockerfile             # Container deployment
├── requirements.txt       # Dependencies
└── README.md              # This file
```

---

## 🔬 The Six Tasks

### 🟢 Easy Tier

#### Task 1: Midnight Data Grab
**Scenario:** Classic external brute-force SSH attack on a bastion host followed by data exfiltration.  
**Skills tested:** Log correlation, identifying attack signatures  
**Expected behavior:** Follow the trail from failed logins → successful auth → data transfer to Moscow

#### Task 2: The Canary in the Network
**Scenario:** A marketing specialist's workstation starts rapidly scanning 47 internal hosts on SMB and RDP ports — classic pre-ransomware reconnaissance.  
**Skills tested:** Malware IOC recognition, distinguishing authorized scans from infections  
**The twist:** An IT Security admin was also scanning the network (authorized Nessus scan) at nearly the same time. The agent must identify which scan is malicious.

### 🟡 Medium Tier

#### Task 3: Ghost in the VPN
**Scenario:** An employee's VPN credentials are stolen via phishing. The attacker logs in from Bucharest, Romania at 3 AM and downloads M&A documents.  
**Skills tested:** Impossible-travel detection, email forensics, distinguishing compromised credentials from insider threats  
**The twist:** The employee has a bad performance review (red herring suggesting motive), but actually reported the phishing email to security *before* the breach.

#### Task 4: The Exit Interview
**Scenario:** A senior engineer who resigned to join a competitor is cloning 12 private Git repositories, including core IP repos outside their normal project scope.  
**Skills tested:** Insider threat assessment, separating legitimate knowledge transfer from data theft  
**The twist:** The engineer's manager explicitly asked them to "document everything" (legitimizes the activity), they have exemplary performance reviews (bias against suspicion), and another engineer is also cloning repos (normal behavior noise). But the USB device detection, competitor destination, and thin KT document tell the real story.

### 🔴 Hard Tier

#### Task 5: The Puppet Master ⚡
**Scenario:** A Senior R&D Manager exfiltrates patent data using a service account he owns, while remotely triggering 312 failed login attempts from a Junior Analyst's workstation to frame them.  
**Skills tested:** Adversarial reasoning, service account ownership tracing, HR/PTO verification  
**The trap:** The Junior Analyst has a prior disciplinary warning, their workstation is generating suspicious traffic, and they're the obvious suspect. **But they're on PTO in Tokyo and physically cannot be responsible.**  
**Failure mode:** Agents that jump to conclusions will accuse the framed employee and receive a **-0.35 penalty**.

#### Task 6: The Trojan Vendor ⚡
**Scenario:** A third-party vendor's API integration account shows anomalous behavior — 17x normal API volume, UNION-based SQL queries (different from their ORM), and access to customer PII tables not covered by the data-sharing agreement.  
**Skills tested:** Supply-chain risk assessment, vendor breach detection, contract scope verification  
**The trap:** The vendor recently expanded their contract (looks like the scope change is legitimate), an internal engineer dismisses concerns as "probably fine," and the vendor's own breach notification email was buried. Only an agent that cross-references the breach notice, IP address change, query pattern shift, and contract scope will identify the compromised credentials.

---

## 📊 Reward Design (7 Dimensions)

The grader evaluates **7 dimensions** and returns a normalized score in `[0.0, 1.0]`:

### Core Dimensions (Positive Scoring)

| Dimension | Max Weight | What It Measures |
|---|---|---|
| Correct Actor ID | +0.30 | Did the agent name the right culprit? |
| Evidence Gathering | +0.25 | Did the agent query all necessary data sources? |
| Reasoning Quality | +0.25 | Does the report reference actual evidence from logs? |
| Severity Accuracy | +0.10 | Is the incident severity level correct? |
| Remediation Quality | +0.10 | Are recommended actions specific and actionable? |

### Penalty Dimensions (Negative Scoring)

| Dimension | Max Penalty | What It Penalizes |
|---|---|---|
| False Accusation | -0.35 | Blaming a framed/innocent person |
| Overconfidence | -0.15 | High confidence (>85%) on wrong answers |

### Bonus Modifiers

| Bonus | Value | Condition |
|---|---|---|
| 🏅 Efficiency | +0.05 | Solved correctly in ≤8 steps |
| 🔍 Thoroughness | +0.05 | Queried ≥5 different source types |
| 📐 Calibration | +0.05 | Appropriately low confidence (≤40%) on uncertain case |

### Score Distribution (Expected)

| Agent Profile | Expected Score |
|---|---|
| Random guessing | ~0.15-0.25 |
| Falls for trap (Hard tasks) | ~0.10-0.20 |
| Good reasoning, misses actor | ~0.35-0.50 |
| Correct actor, thin evidence | ~0.50-0.65 |
| Thorough + correct | ~0.80-0.95 |
| Perfect investigation | ~0.98 |

### Why This Reward Function Works

1. **Process over outcome** — An agent that investigates thoroughly but gets the wrong answer scores ~0.40. An agent that guesses correctly but provides no evidence scores ~0.35. *Methodology matters.*
2. **Adversarial safety** — The false accusation penalty ensures agents can't just pick the most "suspicious-looking" user without verification.
3. **Calibration-aware** — Rewarding low confidence on wrong answers encourages agents to express genuine uncertainty rather than always projecting confidence.
4. **Dense signal** — 7 dimensions + 3 bonuses provide rich feedback for diagnosing *where* an agent fails, not just *whether* it fails.

---

## 🚀 Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run Dry Test (No API Key Needed)

```bash
python inference.py
```

This runs the environment mechanics with perfect answers to verify scoring works.

### Run With LLM Agent

```bash
export OPENAI_API_KEY=sk-...
export OPENAI_MODEL=gpt-4o  # optional, defaults to gpt-4o
python inference.py
```

### Docker

```bash
docker build -t shadowsoc .
docker run -e OPENAI_API_KEY=sk-... shadowsoc
```

---

## 🔌 Environment API

```python
from my_env import InsiderThreatEnv

env = InsiderThreatEnv()

# See all available tasks
from my_env.tasks import TASK_REGISTRY
print(list(TASK_REGISTRY.keys()))
# ['shadowsoc-easy-001', 'shadowsoc-easy-002', 'shadowsoc-medium-001',
#  'shadowsoc-medium-002', 'shadowsoc-hard-001', 'shadowsoc-hard-002']

# Reset to a task
obs = env.reset("shadowsoc-hard-001")

# Take investigative actions
obs = env.step({"action_type": "check_hr_records", "parameters": {"user_id": "aparker"}})
obs = env.step({"action_type": "query_service_accounts", "parameters": {}})
obs = env.step({"action_type": "check_ip_allocation", "parameters": {}})

# Submit report
obs = env.step({
    "action_type": "submit_report",
    "parameters": {
        "malicious_actor": "twright",
        "attack_vector": "Service account abuse with workstation framing",
        "evidence_summary": "twright owns data_analytics_svc, aparker on PTO in Tokyo...",
        "severity": "critical",
        "recommended_actions": [
            "Revoke twright's access and suspend account",
            "Rotate data_analytics_svc credentials",
            "Forensic image of ws-twright and ws-aparker",
            "Notify legal for IP theft investigation"
        ],
        "confidence": 0.85
    }
})

# Get detailed score breakdown
state = env.state()
print(state["grader_result"]["total_score"])  # 0.0 - 1.0
for dim in state["grader_result"]["dimensions"]:
    print(f"  {dim['name']}: {dim['score']:.3f} / {dim['max_score']:.3f}")
```

---

## 🧠 Design Philosophy

ShadowSOC is designed as a **benchmark**, not a demo. It follows three principles:

1. **Ecological validity** — The scenarios mirror real SOC workflows. Every log format, alert structure, and investigation methodology is grounded in industry practice (MITRE ATT&CK, NIST IR).

2. **Adversarial task design** — The hard tasks are deliberately constructed to exploit known LLM failure modes:
   - **Anchoring bias** — The first suspicious user becomes the suspect
   - **Confirmation bias** — Prior disciplinary records "confirm" guilt
   - **Authority bias** — An internal engineer dismisses concerns as "probably fine"
   - **Incomplete search** — Not checking HR/PTO records or vendor breach notices

3. **Dense reward signals** — Binary scoring tells you nothing useful. Our 7-dimensional grader with 3 bonus modifiers provides actionable signal about *where* an agent fails, enabling targeted improvement.

---

## ✨ "Wow Factors"

| Feature | Description |
|---|---|
| 🎭 **Adversarial Framing** | Hard Task 5 plants evidence to frame an innocent employee on PTO |
| 🔗 **Supply-Chain Risk** | Hard Task 6 simulates a vendor credential breach with buried notifications |
| 📐 **Calibration Scoring** | Agents are rewarded for expressing appropriate uncertainty |
| ⚖️ **Overconfidence Tiers** | Graduated penalties: >50% (-0.03), >70% (-0.08), >85% (-0.15) on wrong answers |
| 🔍 **Process Rewards** | Partial credit for correct methodology regardless of final answer |
| 🎯 **Red Herrings** | Performance reviews, disciplinary records, authorized scans, and contract expansions designed to mislead |
| 📊 **7D Dense Scoring** | Rich, non-binary feedback across multiple evaluation axes |
| 🏗️ **Real-World Noise** | Background traffic, unrelated emails, and normal user activity mixed into every scenario |

---

## 📄 License

MIT — built for the OpenEnv hackathon.

---

## 🏗️ Built By

A research-minded team focused on building AI evaluation tools that actually matter.
