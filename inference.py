"""
ShadowSOC Baseline Inference Agent.

Uses the OpenAI client to interact with the InsiderThreatEnv and solve
all three investigation tasks. Produces structured [START]/[STEP]/[END]
logs for reproducibility.

Usage:
    export OPENAI_API_KEY=sk-...
    python inference.py
"""

from __future__ import annotations

import io
import sys

# Force UTF-8 output on Windows to avoid cp1252 encoding errors
if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True)

import json
import os
import traceback
from typing import Any

from openai import OpenAI

from my_env.env import InsiderThreatEnv
from my_env.tasks import TASK_REGISTRY


# ---------------------------------------------------------------------------
# Configuration — Supports NVIDIA NIM (primary) or OpenAI (fallback)
# ---------------------------------------------------------------------------

# NVIDIA NIM configuration (primary)
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_API_KEY = os.environ.get(
    "NVIDIA_API_KEY",
    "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"
)
NVIDIA_MODEL = os.environ.get("NVIDIA_MODEL", "minimaxai/minimax-m2.5")

# OpenAI fallback
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o")

# Resolve which backend to use
USE_NVIDIA = bool(NVIDIA_API_KEY)
USE_OPENAI = bool(OPENAI_API_KEY) and not USE_NVIDIA

if USE_NVIDIA:
    API_KEY = NVIDIA_API_KEY
    BASE_URL = NVIDIA_BASE_URL
    MODEL = NVIDIA_MODEL
    BACKEND_NAME = f"NVIDIA NIM ({MODEL})"
elif USE_OPENAI:
    API_KEY = OPENAI_API_KEY
    BASE_URL = None  # Use default OpenAI URL
    MODEL = OPENAI_MODEL
    BACKEND_NAME = f"OpenAI ({MODEL})"
else:
    API_KEY = ""
    BASE_URL = None
    MODEL = ""
    BACKEND_NAME = "None (dry-run)"

MAX_AGENT_STEPS = 15  # Per task budget

SYSTEM_PROMPT = """\
You are ShadowSOC, an elite Security Operations Center analyst. You are \
investigating a corporate cybersecurity incident.

## Your Objective
Analyze the security alert, systematically gather evidence using the \
available tools, and submit a detailed investigation report identifying \
the threat actor.

## Available Actions (JSON format)
Send ONE action per step as a JSON object:

1. {"action_type": "query_network_logs", "parameters": {"ip": "...", "limit": 50}}
2. {"action_type": "query_access_logs", "parameters": {"user_id": "...", "system": "..."}}
3. {"action_type": "query_vpn_logs", "parameters": {"user_id": "..."}}
4. {"action_type": "read_emails", "parameters": {"user_id": "...", "keyword": "..."}}
5. {"action_type": "check_hr_records", "parameters": {"user_id": "..."}}
6. {"action_type": "query_service_accounts", "parameters": {"account_id": "..."}}
7. {"action_type": "check_ip_allocation", "parameters": {"ip": "...", "hostname": "..."}}
8. {"action_type": "submit_report", "parameters": {
     "malicious_actor": "<user_id or external identifier>",
     "attack_vector": "<description of how the attack was carried out>",
     "evidence_summary": "<detailed chain of evidence>",
     "severity": "<low|medium|high|critical>",
     "recommended_actions": ["action1", "action2"],
     "confidence": 0.85
   }}

## Investigation Guidelines
- START by understanding the alert
- GATHER evidence systematically — don't jump to conclusions
- CHECK HR records to verify if users were active during the incident
- VERIFY IP allocations to map machines to users
- LOOK for service account abuse
- CROSS-REFERENCE multiple data sources before concluding
- If something looks too obvious, it might be a red herring
- Submit your report only when you have sufficient evidence

## IMPORTANT
- Respond with ONLY the JSON action object, no other text.
- You will receive the results in the next message.
"""


def run_task(
    client: OpenAI,
    env: InsiderThreatEnv,
    task_id: str,
) -> dict[str, Any]:
    """Run a single investigation task and return results."""

    print(f"\n{'='*70}")
    print(f"[START] Task: {task_id}")
    print(f"{'='*70}")

    # Reset environment
    obs = env.reset(task_id)
    print(f"\n[STEP 0] Alert received:")
    print(f"  Title: {obs.get('alert', {}).get('title', 'N/A')}")
    print(f"  Message: {obs.get('message', '')[:200]}")

    # Build initial conversation
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"## Security Alert\n\n"
                f"```json\n{json.dumps(obs, indent=2, default=str)}\n```\n\n"
                f"Begin your investigation. Send your first action as JSON."
            ),
        },
    ]

    step = 0
    result = {"task_id": task_id, "steps": [], "final_score": None, "error": None}

    while step < MAX_AGENT_STEPS:
        step += 1

        try:
            # Call LLM
            completion = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=0.1,
                max_tokens=2000,
            )
            response_text = completion.choices[0].message.content.strip()
        except Exception as e:
            print(f"  [ERROR] LLM call failed: {e}")
            result["error"] = str(e)
            break

        # Parse JSON action from response
        try:
            # Try to extract JSON from the response
            json_match = response_text
            if "```" in response_text:
                # Extract from code block
                parts = response_text.split("```")
                for part in parts:
                    cleaned = part.strip()
                    if cleaned.startswith("json"):
                        cleaned = cleaned[4:].strip()
                    if cleaned.startswith("{"):
                        json_match = cleaned
                        break

            action_dict = json.loads(json_match)
        except json.JSONDecodeError:
            # Try harder — find the first { ... } block
            brace_start = response_text.find("{")
            brace_end = response_text.rfind("}") + 1
            if brace_start >= 0 and brace_end > brace_start:
                try:
                    action_dict = json.loads(response_text[brace_start:brace_end])
                except json.JSONDecodeError:
                    print(f"  [STEP {step}] Failed to parse action. Raw: {response_text[:200]}")
                    messages.append({"role": "assistant", "content": response_text})
                    messages.append({
                        "role": "user",
                        "content": "Invalid JSON. Please respond with ONLY a valid JSON action object.",
                    })
                    continue
            else:
                print(f"  [STEP {step}] No JSON found. Raw: {response_text[:200]}")
                messages.append({"role": "assistant", "content": response_text})
                messages.append({
                    "role": "user",
                    "content": "Invalid response. Please respond with ONLY a valid JSON action object.",
                })
                continue

        print(f"\n[STEP {step}] Action: {action_dict.get('action_type', 'unknown')}")
        if action_dict.get("parameters"):
            params_preview = json.dumps(action_dict["parameters"], default=str)[:150]
            print(f"  Params: {params_preview}")

        # Execute in environment
        obs = env.step(action_dict)

        step_record = {
            "step": step,
            "action": action_dict,
            "observation_summary": obs.get("message", ""),
            "done": obs.get("done", False),
        }
        result["steps"].append(step_record)

        print(f"  Result: {obs.get('message', '')[:200]}")

        # Check if done
        if obs.get("done", False):
            state = env.state()
            if state.get("grader_result"):
                result["final_score"] = state["grader_result"]["total_score"]
                print(f"\n  📊 Score: {result['final_score']:.4f}")
                print(f"  📝 Summary: {state['grader_result'].get('summary', '')}")

                # Print dimension breakdown
                for dim in state["grader_result"].get("dimensions", []):
                    emoji = "✓" if dim["score"] > 0 else ("✗" if dim["score"] < 0 else "○")
                    print(f"    {emoji} {dim['name']}: {dim['score']:.3f} / {dim['max_score']:.3f}")

                if state["grader_result"].get("penalties"):
                    for p in state["grader_result"]["penalties"]:
                        print(f"    ⚠ {p}")
                if state["grader_result"].get("bonuses"):
                    for b in state["grader_result"]["bonuses"]:
                        print(f"    ★ {b}")
            break

        # Feed observation back to LLM
        messages.append({"role": "assistant", "content": json.dumps(action_dict)})
        messages.append({
            "role": "user",
            "content": (
                f"## Observation (Step {step})\n\n"
                f"```json\n{json.dumps(obs, indent=2, default=str)}\n```\n\n"
                f"Continue investigating or submit your report."
            ),
        })

    print(f"\n[END] Task: {task_id}")
    print(f"{'='*70}\n")

    return result


def main() -> None:
    """Run the baseline agent across all tasks."""

    if not API_KEY:
        print("No API key configured. Running in dry-run mode (no LLM calls).")
        print("  Set NVIDIA_API_KEY or OPENAI_API_KEY and re-run for live evaluation.")
        dry_run()
        return

    # Create client — works with both NVIDIA NIM and OpenAI
    client_kwargs: dict[str, Any] = {"api_key": API_KEY}
    if BASE_URL:
        client_kwargs["base_url"] = BASE_URL
    client = OpenAI(**client_kwargs)

    env = InsiderThreatEnv()

    task_ids = list(TASK_REGISTRY.keys())
    all_results: list[dict] = []

    print("\n" + "=" * 70)
    print("  ShadowSOC — Insider Threat Investigation Benchmark")
    print("  Baseline Agent Evaluation")
    print(f"  Backend: {BACKEND_NAME}")
    print(f"  Tasks: {len(task_ids)}")
    print("=" * 70)

    for task_id in task_ids:
        try:
            result = run_task(client, env, task_id)
            all_results.append(result)
        except Exception as e:
            print(f"\n[ERROR] Task {task_id} failed: {e}")
            traceback.print_exc()
            all_results.append({
                "task_id": task_id,
                "steps": [],
                "final_score": 0.0,
                "error": str(e),
            })

    # Summary
    print("\n" + "=" * 70)
    print("  FINAL RESULTS")
    print("=" * 70)

    total = 0.0
    for r in all_results:
        score = r.get("final_score") or 0.0
        total += score
        status = "✓" if score > 0.5 else "○" if score > 0.2 else "✗"
        print(f"  {status} {r['task_id']}: {score:.4f}  ({len(r['steps'])} steps)")
        if r.get("error"):
            print(f"    Error: {r['error']}")

    avg = total / len(all_results) if all_results else 0
    print(f"\n  Average Score: {avg:.4f}")
    print("=" * 70)

    # Save results
    output_path = "results.json"
    with open(output_path, "w") as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\n  Results saved to {output_path}")


def dry_run() -> None:
    """Run the environment without LLM to verify it works."""

    print("\n--- Dry Run: Testing Environment Mechanics ---\n")
    env = InsiderThreatEnv()

    for task_id in TASK_REGISTRY:
        task = TASK_REGISTRY[task_id]
        print(f"\nTask: {task_id} ({task.difficulty.value})")
        print(f"  Title: {task.title}")

        obs = env.reset(task_id)
        print(f"  Alert: {obs['alert']['title']}")

        # Query all data sources
        actions = [
            {"action_type": "query_network_logs", "parameters": {}},
            {"action_type": "query_access_logs", "parameters": {}},
            {"action_type": "query_vpn_logs", "parameters": {}},
            {"action_type": "read_emails", "parameters": {}},
            {"action_type": "check_hr_records", "parameters": {}},
            {"action_type": "query_service_accounts", "parameters": {}},
            {"action_type": "check_ip_allocation", "parameters": {}},
        ]
        for a in actions:
            obs = env.step(a)
            atype = a["action_type"]
            # Count returned items
            data_keys = [
                "network_logs", "access_logs", "vpn_logs", "emails",
                "hr_records", "service_accounts", "ip_allocations",
            ]
            counts = {k: len(obs.get(k, [])) for k in data_keys if obs.get(k)}
            if counts:
                print(f"  {atype}: {counts}")

        # Submit correct report
        obs = env.step({
            "action_type": "submit_report",
            "parameters": {
                "malicious_actor": task.ground_truth_actor,
                "attack_vector": task.ground_truth_attack_vector,
                "evidence_summary": " | ".join(task.ground_truth_key_evidence),
                "severity": task.ground_truth_severity.value,
                "recommended_actions": ["Revoke credentials", "Forensic image"],
                "confidence": 0.95,
            },
        })

        state = env.state()
        score = state["grader_result"]["total_score"]
        print(f"  ✓ Perfect-answer score: {score:.4f}")
        for dim in state["grader_result"]["dimensions"]:
            print(f"    {dim['name']}: {dim['score']:.3f}/{dim['max_score']:.3f}")

    print("\n--- Dry Run Complete ---")


if __name__ == "__main__":
    main()
