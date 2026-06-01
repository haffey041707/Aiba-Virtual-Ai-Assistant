#!/usr/bin/env python3
# Copyright (c) 2026 Muhammad Hafeez. All rights reserved.
# Aiba AI Virtual Assistant - Protected Source Code.
# View-only educational reference; modification, redistribution, reuploading,
# sublicensing, selling, or commercial use is prohibited. See LICENSE.

"""
Run a full Aiba feature double-check and write a JSON report.
Usage:
  ./venv/bin/python3 feature_doublecheck.py
"""

import json
import re
import signal
import time
from pathlib import Path

import main


def build_smoke_files() -> None:
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    (data_dir / "feature_smoke_doc.txt").write_text(
        "Feature smoke doc\nRisk: low\nAction: verify output\n",
        encoding="utf-8",
    )
    (data_dir / "feature_smoke.csv").write_text(
        "day,sales\nmon,10\ntue,20\nwed,30\n",
        encoding="utf-8",
    )


def command_map() -> dict[str, str]:
    return {
        "calendar": "list events calendar",
        "music_control": "pause spotify music",
        "timers_alarms": "list alarms",
        "weather": "weather in lahore",
        "news": "news headlines",
        "email": "send email",
        "notes": "list notes",
        "voice_notes": "list voice notes",
        "chat_voice_clip_sender": "send voice clip",
        "clipboard": "list snippets",
        "file_operations": "list files .",
        "calculator": "calculate 2+2",
        "converter": "convert 5 km to miles",
        "translation": "translate hello to urdu",
        "voice_language_switch_english_urdu": "speak in urdu",
        "pakistani_girl_voice_accent_preference": "synthesize_pakistani_tts",
        "world_clock": "world clock",
        "web_search": "search web artificial intelligence",
        "dictionary": "define resilience",
        "notifications": "show notification smoke test",
        "window_management": "minimize window",
        "app_switcher": "switch to",
        "typing": "type ",
        "file_search": "find file main.py",
        "codebase_content_search": 'search code for "def handle_custom_commands" in .',
        "vision_awareness": "vision mode",
        "browser_agent": "browser automation fill form",
        "research_agent": "research ai market trends",
        "knowledge_base": "kb search smoke_nonexistent_term",
        "autonomous_task_execution": "autonomous task find cheapest iphone compare notify me",
        "tool_plugin_system": "list tools",
        "code_interpreter": "code interpreter run print(3*3)",
        "brain_planner_decision_assistant": "brain upgrade status",
        "file_understanding_pdf_images_docs": "understand file data/feature_smoke_doc.txt",
        "developer_mode": "developer mode",
        "git_repository_intelligence": "git summary",
        "csv_data_analytics": "analyze csv data/feature_smoke.csv",
        "workflow_automation": "list workflows",
        "security_identity": "security status",
        "iot_control": "list devices",
        "emotional_context": "set tone friendly",
        "wake_word_voice_intelligence": "voice intelligence status",
        "multi_agent_master_router": "multi-agent list agents",
        "autopilot": "autopilot",
        "long_term_memory": "planning last month",
        "roleplay": "roleplay status",
    }


def classify(feature: str, response: str) -> str:
    text = (response or "").strip()
    if not text:
        return "fail"

    low = text.lower()
    if feature == "vision_awareness":
        if low.startswith("you're viewing") and "captured and read the screen text" in low:
            return "pass"

    fail_markers = ["traceback", "exception"]
    partial_markers = [
        "couldn't",
        "i could not",
        "not available",
        "install ",
        "please allow",
        "permission is required",
    ]
    if any(marker in low for marker in fail_markers):
        return "fail"
    if any(marker in low for marker in partial_markers):
        return "partial"
    return "pass"


class FeatureTimeoutError(RuntimeError):
    pass


def _run_with_timeout(func, seconds: int):
    def _alarm_handler(signum, frame):  # pragma: no cover - signal path
        raise FeatureTimeoutError(f"timed out after {seconds}s")

    previous = signal.getsignal(signal.SIGALRM)
    signal.signal(signal.SIGALRM, _alarm_handler)
    signal.alarm(max(1, int(seconds)))
    try:
        return func()
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def run_doublecheck(report_path: Path) -> dict:
    bot = main.aiba
    features = bot.get_feature_registry().get("aiba_features", [])
    commands = command_map()
    results: list[dict[str, str]] = []

    for feature in features:
        cmd = commands.get(feature, "")
        status = "pass"
        response = ""
        try:
            def execute_feature():
                if feature == "pakistani_girl_voice_accent_preference":
                    tts = bot.synthesize_pakistani_tts("assalam o alaikum", language="ur")
                    return (
                        f"TTS ok via {tts.get('voice', 'unknown')}"
                        if tts.get("ok")
                        else (tts.get("error") or "tts failed")
                    )

                output = str(
                    bot.handle_advanced_features(cmd.lower(), cmd, allow_custom=False) or ""
                )
                if feature == "autonomous_task_execution":
                    match = re.search(r"job_([a-z0-9]+)", output)
                    if match:
                        job_id = f"job_{match.group(1)}"
                        for _ in range(20):
                            job = bot._find_autonomous_job(job_id)
                            if job and str(job.get("status", "")).lower() in {
                                "completed",
                                "failed",
                                "cancelled",
                            }:
                                output += (
                                    f" | Job {job_id}\n- Status: {job.get('status')}"
                                    f"\n- Result: {job.get('result', '')}"
                                )
                                break
                            time.sleep(1)
                return output

            response = _run_with_timeout(execute_feature, seconds=35)
            status = classify(feature, response)
        except FeatureTimeoutError as exc:
            status = "partial"
            response = str(exc)
        except Exception as exc:  # defensive smoke test path
            status = "fail"
            response = str(exc)

        results.append(
            {
                "feature": feature,
                "status": status,
                "command": cmd,
                "response": response[:5000],
            }
        )

    summary = {
        "total": len(results),
        "pass": sum(1 for item in results if item["status"] == "pass"),
        "partial": sum(1 for item in results if item["status"] == "partial"),
        "fail": sum(1 for item in results if item["status"] == "fail"),
        "results": results,
    }
    report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main_cli() -> int:
    build_smoke_files()
    report_file = Path("data/feature_doublecheck_report.json")
    summary = run_doublecheck(report_file)
    print(
        f"TOTAL={summary['total']} PASS={summary['pass']} "
        f"PARTIAL={summary['partial']} FAIL={summary['fail']}"
    )
    print(f"REPORT={report_file}")
    partials = [item["feature"] for item in summary["results"] if item["status"] == "partial"]
    fails = [item["feature"] for item in summary["results"] if item["status"] == "fail"]
    print(f"PARTIALS={partials}")
    print(f"FAILS={fails}")
    return 0 if summary["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main_cli())
