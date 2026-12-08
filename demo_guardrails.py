from guardrails import Guard, GuardrailStop


def read_file(path):
    return f"contents of {path}"


print("Test 1: loop")
guard = Guard(max_calls=10, max_repeats=2)
try:
    while True:
        guard.call("investigator", read_file, path="app.py")
except GuardrailStop as e:
    print("  Stopped:", e)
print("  Trace:", guard.trace_file)

print("Test 2: budget")
guard = Guard(max_calls=3)
try:
    for i in range(100):
        guard.call("investigator", read_file, path=f"file{i}.py")
except GuardrailStop as e:
    print("  Stopped:", e)
print("  Trace:", guard.trace_file)