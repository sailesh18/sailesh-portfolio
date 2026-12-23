"""Design-aware AI assistant for Medallion Architecture Studio.

The assistant sees the CURRENT design (compact JSON) and answers in a strict
protocol: {"say": str, "actions": [op, ...]} where every op is one of the
canonical design ops. Name references ("Bronze", "Landing") are resolved to
ids by normalize_reply BEFORE anything is applied, and every op is re-validated
by design.apply_op at apply time - the model can never invent structure.
"""
import json
import re
import time

try:
    from databricks.sdk import WorkspaceClient
    _HAS_SDK = True
except Exception:
    _HAS_SDK = False

import requests

CHAT_MODELS = {
    "llama-3.3-70b": "llama-3.3-70b",
    "qwen3-next-80b": "qwen3-next-80b",
    "gpt-oss-120b": "gpt-oss-120b",
    "gemma-3-12b": "gemma-3-12b",
}
DEFAULT_MODEL = "llama-3.3-70b"


class ChatClient:
    """Thin Unity Gateway chat-completions client with graceful failure."""

    def __init__(self, model_key):
        self.model = CHAT_MODELS.get(model_key, DEFAULT_MODEL)
        self.error = None
        try:
            ws = WorkspaceClient()
            self.host = ws.config.host
            self.token = ws.config.authenticate()
        except Exception as e:
            self.host, self.token, self.error = None, None, str(e)

    def chat(self, system, user, max_tokens=1400, temperature=0.2):
        if not self.host or not self.token:
            raise RuntimeError(self.error or "no gateway credentials")
        r = requests.post(
            self.host.rstrip("/") + "/ai-gateway/mlflow/v1/chat/completions",
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
            json={"model": self.model, "temperature": temperature, "max_tokens": max_tokens,
                  "messages": [{"role": "system", "content": system},
                               {"role": "user", "content": user}]},
            timeout=90)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"] or ""


# --------------------------------------------------------------------- prompting

_OP_DOC = """canonical ops (emit ONLY these, as a JSON array under "actions"):
 {"op":"add_layer","name":str,"desc":str,"insert_after":layer-id-or-name}
 {"op":"rename_layer","layer":id-or-name,"name":str,"desc":str}
 {"op":"remove_layer","layer":id-or-name}
 {"op":"add_node","layer":id-or-name,"name":str,"kind":"source|sub|report","purpose":key,"desc":str,"config":{"load":"full|append|merge|history"}}
 {"op":"rename_node","node":id-or-name,"name":str,"desc":str}
 {"op":"configure_node","node":id-or-name,"purpose":key,"desc":str,"config":{}}
 {"op":"remove_node","node":id-or-name}
 {"op":"move_node","node":id-or-name,"layer":id-or-name}
 {"op":"connect","from":id-or-name,"to":id-or-name}
 {"op":"disconnect","from":id-or-name,"to":id-or-name}
 {"op":"reorder_layer","layer":id-or-name,"index":int}
purpose keys: landing, raw, raw_trusted, cleanse, conform, enrich, model, aggregate, mart, custom, report
Rules: the flow is a DAG (never propose a connection that loops back); you may reference
existing nodes/layers BY NAME (the app resolves names to ids); connect new nodes to the
flow explicitly; keep "say" short, friendly, jargon-light and explain what the actions do."""


def system_prompt(d, purposes):
    return (
        "You are the assistant inside Medallion Architecture Studio, a visual data-engineering "
        "designer. The user draws layers (Bronze/Silver/Gold is only the default template), "
        "sub-layers inside them, sources and reports, connected by a flow. You never edit the "
        "canvas directly: you propose changes as ops, the user approves, and the canvas updates.\n\n"
        "CURRENT DESIGN (json):\n" + _design_json(d) + "\n\nPURPOSE CATALOGUE: " +
        ", ".join(p + "=" + (purposes.get(p, {}).get("hint") or "") for p in purposes) + "\n\n" + _OP_DOC +
        "\nAlways reply with ONE json object: {\"say\": string, \"actions\": [ops]} and nothing else. "
        "If the request needs no change, return an empty actions array and explain in say."
    )


def _design_json(d):
    slim = {"layers": [{"id": l["id"], "name": l["name"], "desc": l.get("desc", "")} for l in d["layers"]],
            "nodes": [{"id": n["id"], "name": n["name"], "layer": n["layer"], "kind": n["kind"],
                       "purpose": n["purpose"], "desc": n["desc"]} for n in d["nodes"]],
            "edges": [{"from": e["from"], "to": e["to"]} for e in d["edges"]]}
    return json.dumps(slim)


def user_prompt(message):
    return "User request: " + message


# --------------------------------------------------------------------- normalize

def _find_layer(d, ref):
    if not ref:
        return None
    for l in d["layers"]:
        if l["id"] == ref or l["name"].lower() == str(ref).strip().lower():
            return l
    return None


def _find_node(d, ref):
    if not ref:
        return None
    for n in d["nodes"]:
        if n["id"] == ref or n["name"].lower() == str(ref).strip().lower():
            return n
    return None


KNOWN_OPS = {"add_layer", "rename_layer", "remove_layer", "add_node", "rename_node",
             "configure_node", "remove_node", "move_node", "connect", "disconnect",
             "reorder_layer"}


def normalize_reply(raw, d, purposes):
    """Model output -> (say, actions, note). Resolves names to ids, drops junk ops,
    keeps unknown-purpose ops from slipping through. Never raises."""
    say, actions = "", []
    try:
        txt = (raw or "").strip()
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
        m = re.search(r"\{.*\}", txt, flags=re.S)
        data = json.loads(m.group(0)) if m else json.loads(txt)
        if isinstance(data, dict):
            say = str(data.get("say") or "")[:600]
            actions = data.get("actions") or []
            if not isinstance(actions, list):
                actions = []
    except Exception:
        say = (raw or "").strip()[:600] or "I could not read that reply as JSON."
        actions = []
    clean, fixed = [], 0
    for op in actions:
        if not isinstance(op, dict) or op.get("op") not in KNOWN_OPS:
            continue
        k = op.get("op")
        if "layer" in op:
            l = _find_layer(d, op.get("layer"))
            if k == "add_layer":
                pass
            elif not l:
                continue
            else:
                op["layer"] = l["id"]
        if "insert_after" in op:
            l = _find_layer(d, op.get("insert_after"))
            op["insert_after"] = l["id"] if l else None
        if "node" in op:
            n = _find_node(d, op.get("node"))
            if not n:
                continue
            op["node"] = n["id"]
        for end in ("from", "to"):
            if end in op:
                n = _find_node(d, op.get(end))
                if n:
                    op[end] = n["id"]
                # unresolved names stay: apply_op resolves them (the node may be
                # created by an earlier op in this same batch)
        if op.get("purpose") not in purposes:
            op.pop("purpose", None)
        if not isinstance(op.get("config"), dict):
            op.pop("config", None)
        clean.append(op)
        fixed += 1
    note = None
    if len(clean) < len(actions):
        note = "some proposed actions referenced unknown nodes and were dropped"
    return say or "Here is what I propose.", clean[:8], note


# --------------------------------------------------------------------- fallbacks

def fallback_reply(message, d):
    """Offline / API-failure assistant: parses a few plain-language patterns so the
    panel still feels alive without the model."""
    m = re.search(r"add (?:a )?layer(?: called| named)? \"?([\w \-]+?)\"?$", message.strip(), re.I)
    if m:
        name = m.group(1).strip().strip('"')
        return ("I will add a \u201c" + name + "\u201d layer after the last one - approve to draw it.",
                [{"op": "add_layer", "name": name, "desc": "added by request"}])
    m = re.search(r"add (?:a |an )?(source|report|sub-?layer)(?: called| named)? \"?([\w \-]+?)\"?", message, re.I)
    if m:
        kind = {"source": "source", "report": "report"}.get(m.group(1).lower().replace("-", ""), "sub")
        target = d["layers"][0] if kind == "source" else d["layers"][-1] if d["layers"] else None
        if target:
            return ("Adding a new " + kind + " \u201c" + m.group(2) + "\u201d - approve to place it.",
                    [{"op": "add_node", "layer": target["id"], "name": m.group(2), "kind": kind,
                      "desc": "added by request"}])
    return ("I am offline right now, so I can only do simple add requests - try \u201cadd a layer called Finance\u201d. "
            "Everything you draw by hand on the canvas still works.", [])


def ask_design(client, d, message, purposes):
    """Full round: prompt -> raw -> normalized. Returns (say, actions, err)."""
    t0 = time.time()
    try:
        raw = client.chat(system_prompt(d, purposes), user_prompt(message), max_tokens=1400)
        say, actions, note = normalize_reply(raw, d, purposes)
        return say, actions, ("(%.1fs)" % (time.time() - t0)) + ((" " + note) if note else "")
    except Exception as e:
        say, actions = fallback_reply(message, d)
        return say, actions, "model unavailable (" + str(e)[:90] + ") - simple requests still work"
