"""Parse uploaded knowledge files into KB docs + topics.

OKF (Open Knowledge Format) files are JSON: either a list of entries, or an object with a
docs/documents/knowledge/entries/files/records list (or a single entry). Each entry maps
flexibly onto title/name, topic/category/domain (a dotted "A.B.C" builds a hierarchy),
content/body/text/summary/instructions and links/related/refs. Markdown and plain-text
files become single docs whose topic is chosen in the sidebar.

The OKF spec is not published anywhere I could verify, so the parser is deliberately
schema-flexible; if your OKF files use different keys, extend _FIELD_ALIASES below.
"""
import json
import re

_FIELD_ALIASES = {
    "title": ("title", "name", "heading", "id"),
    "topic": ("topic", "category", "domain", "subject", "path"),
    "content": ("content", "body", "text", "summary", "instructions", "knowledge", "description"),
    "links": ("links", "related", "refs", "see_also", "references"),
}


def _pick(entry, field):
    for key in _FIELD_ALIASES[field]:
        if entry.get(key):
            return entry[key]
    return None


def _slug(text, fallback):
    s = re.sub(r"[^a-z0-9]+", "-", str(text).strip().lower()).strip("-")
    return s[:40] or fallback


def _pdf_text(data: bytes) -> str:
    """Extracted text of a PDF (empty when pypdf is missing or the file is unreadable)."""
    try:
        import io
        from pypdf import PdfReader
        return "\n".join((page.extract_text() or "") for page in PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return ""


def _docx_text(data: bytes) -> str:
    """Paragraph text of a .docx (Word) file, read straight from its XML - no extra dependency."""
    try:
        import io
        import zipfile
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("word/document.xml").decode("utf-8", "ignore")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    except Exception:
        return ""


def parse_file(name: str, data: bytes, default_topic: str = "General"):
    """One uploaded file -> list of entries {title, topic, content, links, source}.
    PDF and Word files are properly extracted; other files are read as text
    (JSON/OKF may carry many entries, md/txt are one doc each)."""
    lower = (name or "").lower()
    if lower.endswith(".pdf"):
        text = _pdf_text(data)
        return [_plain_entry(name, text, default_topic)] if text.strip() else []
    if lower.endswith(".docx"):
        text = _docx_text(data)
        return [_plain_entry(name, text, default_topic)] if text.strip() else []
    text = data.decode("utf-8", "ignore")
    if lower.endswith((".okf", ".json")):
        return _parse_structured(_load_json(text), name or "okf")
    return [_plain_entry(name, text, default_topic)]


def _load_json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def _parse_structured(obj, source):
    if obj is None:
        return []
    if isinstance(obj, dict):
        entries = []
        for key in ("docs", "documents", "knowledge", "entries", "files", "records"):
            if isinstance(obj.get(key), list):
                entries = obj[key]
                break
        if not entries and (isinstance(_pick(obj, "title"), str)):
            entries = [obj]
    elif isinstance(obj, list):
        entries = obj
    else:
        entries = []
    out = []
    for e in entries:
        if not isinstance(e, dict):
            continue
        title = str(_pick(e, "title") or "Untitled")
        topic = str(_pick(e, "topic") or "General")
        content = _pick(e, "content") or ""
        if isinstance(content, (dict, list)):
            content = json.dumps(content, indent=2)
        links = _pick(e, "links") or []
        if isinstance(links, str):
            links = [links]
        out.append({"title": title, "topic": topic, "content": str(content),
                    "links": [str(l) for l in links if l], "source": source})
    return out


def _plain_entry(name, text, topic):
    m = re.search(r"^#\s+(.+)$", text, flags=re.M)
    title = (m.group(1).strip() if m else None) or re.sub(r"\.[a-z]+$", "", (name or "doc")) or "Untitled"
    return {"title": title, "topic": topic or "General", "content": text, "links": [],
            "source": name or "text"}


# --------------------------------------------------------------------- topic tree

def ensure_topic_path(kb: dict, path, created=None):
    """Create (or reuse) the topic hierarchy for a path and return the LEAF topic id.
    `path` is a dotted string ("Sales.Refunds", "/" and ' > ' also separate) or a list
    of names. Every topic id newly created by THIS call is appended to `created` (if
    given) so the caller can embed hubs as well as leaves. Does not touch embeddings."""
    if isinstance(path, str):
        parts = [p.strip() for p in path.replace("/", ".").replace(" › ", ".").split(".") if p.strip()]
    else:
        parts = [str(p).strip() for p in path if str(p).strip()]
    if not parts:
        return "t_general"
    parent, leaf = None, None
    for part in parts:
        tid = "t_" + _slug(f"{parent[2:]}-{part}" if parent else part, "topic")
        if tid not in kb["topics"]:
            kb["topics"][tid] = {"id": tid, "name": part, "parent": parent, "desc": "", "embedding": None}
            if created is not None:
                created.append(tid)
        leaf = tid
        parent = tid
    return leaf


def topic_path_names(kb: dict, tid):
    """['Sales', 'Refunds'] from the root down to this topic."""
    names, seen = [], set()
    while tid and tid not in seen:
        seen.add(tid)
        t = kb["topics"].get(tid)
        if not t:
            break
        names.append(t["name"])
        tid = t.get("parent")
    return list(reversed(names))


def ensure_doc_subtopics(kb: dict, max_direct: int = 2):
    """Any topic holding more than `max_direct` documents (and no child topics of its own,
    i.e. the user has not organised it further) is split into one sub-topic per document,
    named after the doc. This lets the router walk down to EXACTLY the doc a query needs
    instead of pasting every sibling into the prompt, and keeps the graph readable.
    New topics get embedding=None - the caller must embed them (name\ndesc).
    Returns the list of newly created topic ids. Idempotent by construction."""
    created = []
    for tid in list(kb["topics"]):
        t = kb["topics"].get(tid)
        if t is None or t.get("kind") == "instructions":
            continue
        if any(x.get("parent") == tid for x in kb["topics"].values()):
            continue  # already organised - do not fight the user's structure
        docs = sorted([d for d in kb["docs"].values() if (d.get("topic") or "t_general") == tid],
                      key=lambda d: str(d.get("title") or "").lower())
        if len(docs) <= max_direct:
            continue
        parent_name = t.get("name") or "Topic"
        for d in docs:
            kb["seq"] = int(kb.get("seq", 0)) + 1
            nid = f"t_{kb['seq']}"
            title = str(d.get("title") or "Document")
            desc = (f"Knowledge for {parent_name}: {title}. "
                    + (d.get("content") or "").strip()[:180]).strip()
            kb["topics"][nid] = {"id": nid, "name": title[:60], "parent": tid,
                                 "desc": desc[:500], "embedding": None}
            d["topic"] = nid
            created.append(nid)
    return created


def descendants(kb: dict, tid):
    """The topic itself plus every topic below it in the tree."""
    out, stack = {tid}, [tid]
    while stack:
        cur = stack.pop()
        for t in kb["topics"].values():
            if t.get("parent") == cur and t["id"] not in out:
                out.add(t["id"])
                stack.append(t["id"])
    return out
