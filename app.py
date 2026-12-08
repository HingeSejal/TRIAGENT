import hashlib
import json
from datetime import datetime
from pathlib import Path

import streamlit as st

from guardrails import Guard

RUNS = Path("runs")


def load(name):
    path = RUNS / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


st.title("TriAgent")
trace_tab, approval_tab = st.tabs(["Trace viewer", "Approval"])

with trace_tab:
    traces = sorted(RUNS.glob("trace-*.jsonl"), reverse=True)
    if not traces:
        st.info("No runs yet.")
    else:
        chosen = st.selectbox("Run", traces, format_func=lambda p: p.stem)
        steps = [json.loads(line) for line in
                 chosen.read_text(encoding="utf-8").splitlines()]

        problems = [s for s in steps if s["status"] != "ok"]
        col1, col2, col3 = st.columns(3)
        col1.metric("Steps", len(steps))
        col2.metric("Problems", len(problems))
        col3.metric("Seconds", round(sum(s["seconds"] for s in steps), 1))

        columns = ["time", "agent", "tool", "status", "seconds", "calls_used"]
        st.dataframe([{c: s[c] for c in columns} for s in steps])

        number = st.number_input("Inspect step", 1, len(steps), 1)
        step = steps[number - 1]
        st.json(step["args"], expanded=False)
        st.code(step["detail"], language=None)

with approval_tab:
    fix, data = load("fix.json"), load("data.json")
    if not fix or not data:
        st.info("No patch waiting. Run fixer.py first.")
    else:
        st.subheader(f"Issue #{fix['number']}")
        st.text(data["repo"])
        st.text(fix["summary"])
        st.code(fix["diff"], language="diff")
        st.text("Reviewer: " + fix["review"])

        digest = hashlib.sha256(
            json.dumps([data["repo"], fix], sort_keys=True).encode()
        ).hexdigest()

        previous = load("approval.json")
        if previous and previous["sha256"] == digest:
            st.success(f"Already {previous['decision']} at {previous['time']}")

        confirmed = st.checkbox("I have read the diff", key=f"read-{digest}")
        if not fix["reviewer_approved"]:
            st.warning("The reviewer REJECTED this patch.")
            override = st.checkbox("Override the reviewer", key=f"over-{digest}")
        else:
            override = True

        left, right = st.columns(2)
        decision = None
        if left.button("Approve", disabled=not (confirmed and override)):
            decision = "approved"
        if right.button("Reject"):
            decision = "rejected"

        if decision:
            record = {"decision": decision, "sha256": digest,
                      "number": fix["number"], "repo": data["repo"],
                      "time": datetime.now().isoformat(timespec="seconds")}
            (RUNS / "approval.json").write_text(
                json.dumps(record, indent=2), encoding="utf-8")
            Guard().log("human", "approval", decision, record)
            st.success(f"Patch {decision}.")