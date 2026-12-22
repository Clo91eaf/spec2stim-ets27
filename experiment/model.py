"""The LLM of the experiment, replayed: every round returns the archived reply (no model is called)."""
import json


def query(folder, prompt):
    """Write the regenerated prompt next to the archived reply and return that reply and its token usage."""
    reply, usage = folder / "answer.txt", folder / "usage.json"
    if not (reply.exists() and usage.exists()):
        raise RuntimeError(f"no archived reply at {folder}")
    (folder / "prompt.txt").write_text(prompt)
    return reply.read_text(), json.loads(usage.read_text())
