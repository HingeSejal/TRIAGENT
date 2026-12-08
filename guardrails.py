import json
import time
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path


class GuardrailStop(Exception):
    """Raised when a guardrail ends the run."""


class Guard:
    def __init__(self, max_calls=25, max_repeats=2):
        self.max_calls = max_calls
        self.max_repeats = max_repeats
        self.calls = 0
        self.seen = Counter()
        self.stopped = None

        run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
        Path("runs").mkdir(exist_ok=True)
        self.trace_file = Path("runs") / f"trace-{run_id}.jsonl"

    def log(self, agent, tool, status, args, detail="", seconds=0):
        entry = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "agent": agent,
            "tool": tool,
            "status": status,
            "args": args,
            "detail": str(detail)[:500],
            "seconds": round(seconds, 2),
            "calls_used": self.calls,
        }
        with self.trace_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, default=str) + "\n")

    def _block(self, agent, tool, args, reason):
        self.stopped = reason
        self.log(agent, tool, "blocked", args, reason)
        raise GuardrailStop(reason)

    def call(self, agent, fn, **args):
        tool = fn.__name__

        if self.stopped:
            self._block(agent, tool, args, self.stopped)
        if self.calls >= self.max_calls:
            self._block(agent, tool, args, f"Budget used up ({self.max_calls} calls)")

        key = tool + json.dumps(args, sort_keys=True, default=str)
        if self.seen[key] >= self.max_repeats:
            self._block(agent, tool, args, f"Loop detected: {tool} repeated with same inputs")

        self.calls += 1
        self.seen[key] += 1
        start = time.time()
        try:
            result = fn(**args)
        except Exception as e:
            self.log(agent, tool, "error", args, repr(e), time.time() - start)
            raise
        self.log(agent, tool, "ok", args, result, time.time() - start)
        return result