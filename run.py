import sys
from pathlib import Path

import fetcher
import fixer
import investigator
import triage
from guardrails import Guard

STAGES = [
    (fetcher, "data.json"),
    (triage, "triage.json"),
    (investigator, "investigation.json"),
    (fixer, "fix.json"),
]


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python run.py https://github.com/owner/repo")
    url = sys.argv[1]

    # Remove old results so a failed stage can't reuse them
    runs = Path("runs")
    for name in [output for _, output in STAGES] + [
            "patch.diff", "approval.json", "comment.md"]:
        (runs / name).unlink(missing_ok=True)

    shared = Guard(max_calls=25)
    for module in (triage, investigator, fixer):
        module.Guard = lambda *args, **kwargs: shared

    for module, output in STAGES:
        name = module.__name__
        print(f"\n=== {name} ===")
        sys.argv = [f"{name}.py"] + ([url] if module is fetcher else [])
        try:
            module.main()
        except (Exception, SystemExit) as e:
            shared.log(name, "stage", "error", {}, repr(e))
            print("Failed:", e)
            break

        if shared.stopped or not (runs / output).exists():
            reason = shared.stopped or f"{name} produced no result"
            shared.log(name, "stage", "stopped", {}, reason)
            print("Run stopped:", reason)
            break
        shared.log(name, "stage", "ok", {}, output)

    print(f"\nCalls used: {shared.calls}/{shared.max_calls}")
    print("Trace:", shared.trace_file)


if __name__ == "__main__":
    main()