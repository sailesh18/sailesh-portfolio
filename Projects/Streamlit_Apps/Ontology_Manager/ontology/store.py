"""Knowledge-base store: one JSON document kept in a Unity Catalog managed volume.

KB dict shape:
  {"seq": int,
   "topics": {id: {"id", "name", "parent", "desc", "embedding"}},
   "docs":   {id: {"id", "title", "topic", "content", "links", "source", "chars", "embedding"}}}

Embeddings are L2-normalised, so cosine similarity is a dot product. Every write is a
full-file overwrite via the Databricks Files API - the file stays small (text plus one
vector per doc/topic), and uploads also keep their raw originals under raw/.
"""
import io
import json
import re

from databricks.sdk import WorkspaceClient

VOLUME = "workspace.default.ontology_store"                  # volume full name (grants, UI)
VOL_PATH = "/Volumes/workspace/default/ontology_store"      # Files API needs the SLASH form
MANIFEST_PATH = f"{VOL_PATH}/projects.json"                  # ontologies: list of {id, name}
DEFAULT_PID = "main"                                         # the original kb.json at the volume root
KB_PATH = f"{VOL_PATH}/kb.json"
RAW_DIR = f"{VOL_PATH}/raw"


def proj_kb_path(pid: str) -> str:
    """The default ontology keeps the original root kb.json; the rest get their own file."""
    return KB_PATH if pid == DEFAULT_PID else f"{VOL_PATH}/kb_{pid}.json"


def proj_raw_dir(pid: str) -> str:
    return RAW_DIR if pid == DEFAULT_PID else f"{VOL_PATH}/raw_{pid}"

EMPTY_KB = {
    "seq": 0,
    "topics": {"t_general": {"id": "t_general", "name": "General", "parent": None, "desc": "", "embedding": None}},
    "docs": {},
}


class KBStore:
    """Read/write the knowledge base through the Databricks Files API (app SP OAuth)."""

    def __init__(self):
        self._w = WorkspaceClient()  # Apps runtime provides host + OAuth client credentials

    def _download(self, path):
        try:
            with self._w.files.download(path) as resp:  # context-manager form (newer SDKs)
                return resp.contents.read()
        except (AttributeError, TypeError):
            resp = self._w.files.download(path)          # plain form (older SDKs)
            return resp.contents.read()

    # ---------------------------------------------------- ontologies (projects)
    def _download_json(self, path):
        try:
            return json.loads(self._download(path).decode("utf-8"))
        except Exception:
            return None

    def _write_manifest(self, manifest):
        self._w.files.upload(MANIFEST_PATH, io.BytesIO(json.dumps(manifest).encode("utf-8")), overwrite=True)

    def list_projects(self):
        """[{id, name}] - bootstrapped from the existing root kb.json on first run."""
        manifest = self._download_json(MANIFEST_PATH)
        if not isinstance(manifest, list) or not manifest:
            root = self._download_json(KB_PATH) or {}
            name = ((root.get("topics") or {}).get("t_general") or {}).get("name") or "Main ontology"
            manifest = [{"id": DEFAULT_PID, "name": str(name)[:80]}]
            self._write_manifest(manifest)
        return manifest

    def create_project(self, name: str) -> dict:
        """Register a new ontology and return its {id, name}. Its kb starts empty on first load."""
        clean = str(name).strip()[:80]
        slug = re.sub(r"[^a-z0-9]+", "-", clean.lower()).strip("-")[:32] or "onto"
        manifest = self.list_projects()
        taken = {p["id"] for p in manifest}
        pid, n = f"p_{slug}", 2
        while pid in taken:
            pid, n = f"p_{slug}-{n}", n + 1
        manifest.append({"id": pid, "name": clean})
        self._write_manifest(manifest)
        return {"id": pid, "name": clean}

    # ---------------------------------------------------- kb read/write
    def load(self, pid: str = DEFAULT_PID, root_name: str = None) -> dict:
        """The KB of one ontology, or a fresh empty one when nothing is stored yet."""
        try:
            kb = json.loads(self._download(proj_kb_path(pid)).decode("utf-8"))
        except Exception:
            kb = json.loads(json.dumps(EMPTY_KB))
            if root_name:
                kb["topics"]["t_general"]["name"] = str(root_name)[:80]
        kb.setdefault("seq", 0)
        kb.setdefault("topics", {})
        kb.setdefault("docs", {})
        kb.setdefault("groups", [])
        if "t_general" not in kb["topics"]:
            kb["topics"]["t_general"] = dict(EMPTY_KB["topics"]["t_general"])
        return kb

    def save(self, kb: dict, pid: str = DEFAULT_PID) -> None:
        self._w.files.upload(proj_kb_path(pid), io.BytesIO(json.dumps(kb).encode("utf-8")), overwrite=True)

    def save_raw(self, filename: str, data: bytes, pid: str = DEFAULT_PID) -> None:
        """Best-effort copy of the original upload (name may repeat - last write wins)."""
        self._w.files.upload(f"{proj_raw_dir(pid)}/{filename}", io.BytesIO(data), overwrite=True)
