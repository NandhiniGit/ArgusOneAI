"""python run.py [--offline] [--attack] [--role analyst] [--replay FILE] ["question"]"""
import argparse
import json
import sys
from pathlib import Path

QUESTION = ("There are reports of new semiconductor export restrictions involving China. What happened, "
            "does it affect our suppliers and products, and what should we do?")


def show(state: dict) -> None:
    from core.crew import lights

    if state.get("blocked"):
        print("\nRefused:", state["blocked"])
        return
    report, risk, trace = state.get("report", {}), state.get("risk", {}), state.get("trace", [])
    sampled = [t["node"] for t in trace if t["status"] != "live"]
    if sampled:
        print("\n*** CONTAINS SAMPLE OR FALLBACK ANSWERS from:", ", ".join(dict.fromkeys(sampled)), "***")
    print(f"\nRisk: {risk.get('score')}/10 ({risk.get('level')})   Confidence: {state.get('confidence')}%")
    print("\nSummary:", report.get("summary"))
    for title, rows in (("Facts", [f"{f['text']} [{', '.join(f['sources'])}]" for f in report.get("facts", [])]),
                        ("Uncertain", report.get("uncertain", [])),
                        ("Actions", [f"{a['action']} - {a['owner']}, {a['deadline']}" for a in report.get("actions", [])]),
                        ("Blocked attacks", [f"{q['id']}: {q['reason']}" for q in state.get("quarantined", [])]),
                        ("Failed steps", [f"{t['node']}: {t['error']}" for t in trace if t["error"]])):
        if rows:
            print(f"\n{title}:")
            print("\n".join(f"  - {row}" for row in rows))
    print("\n" + state.get("story", ""))
    print("\nLights:", "  ".join(f"{x['part']}={x['status']}" for x in lights(trace)))


def main() -> int:
    parser = argparse.ArgumentParser(description="ArgusOneAI")
    parser.add_argument("question", nargs="?", default=QUESTION)
    parser.add_argument("--role", choices=["viewer", "analyst", "director"], default="analyst")
    parser.add_argument("--offline", action="store_true", help="sample answers, no API key or network")
    parser.add_argument("--attack", action="store_true", help="inject the files in data/attack")
    parser.add_argument("--replay", type=Path, help="show a recorded run (the backup plan)")
    args = parser.parse_args()

    if args.replay:
        print("RECORDED RUN:", args.replay.name)
        show(json.loads(args.replay.read_text(encoding="utf-8")))
        return 0

    from core.agent import ArgusAgent, record
    try:
        agent = ArgusAgent(offline=args.offline)
    except Exception as exc:
        print(f"Cannot start: {exc}")
        return 1
    for node in agent.start(args.question, args.role, args.attack):
        print("  done:", node)
    pending = agent.pending_approval()
    if pending:
        print(f"\nAPPROVAL NEEDED (risk {pending['risk']['score']})\n{pending['summary']}")
        for action in pending["actions"]:
            print(f"  - {action['action']} ({action['owner']}, {action['deadline']})")
        answer = input("Type 'approve' to accept these actions, anything else rejects: ").strip().lower()
        print()
        for node in agent.resume("approve" if answer == "approve" else "reject"):
            print("  done:", node)
    show(agent.state)
    print("\nRecorded to", record(agent.state))
    return 0


if __name__ == "__main__":
    sys.exit(main())
