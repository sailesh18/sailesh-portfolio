"""Project persistence for Medallion Architecture Studio.

Each project is one design document stored as JSON in a Unity Catalog volume
(workspace.default.medallion_arch_store when available). When the volume is
unreachable the store degrades to an in-memory dict so the app still works -
the design doc is small by construction.
"""
import json

VOLUME = "workspace.default.medallion_arch_store"
VOL_PATH = "/Volumes/workspace/default/medallion_arch_store"
MANIFEST_PATH = VOL_PATH + "/projects.json"


class ProjectStore:
    def __init__(self):
        self.offline = False
        self.offline_reason = ""
        self._mem = {}
        try:
            with open(MANIFEST_PATH) as f:
                json.load(f)
        except Exception as e:
            # first run (no manifest yet) is fine as long as the volume exists
            try:
                with open(VOL_PATH + "/.probe", "w") as f:
                    f.write("ok")
            except Exception as e2:
                self.offline = True
                self.offline_reason = str(e2)[:120]

    def list_projects(self):
        if self.offline:
            return sorted(self._mem)
        try:
            with open(MANIFEST_PATH) as f:
                return sorted(json.load(f).get("projects", []))
        except Exception:
            return []

    def _proj_path(self, pid):
        return VOL_PATH + "/" + pid + ".json"

    def load_snapshot(self, pid):
        if self.offline:
            doc = self._mem.get(pid)
            return json.loads(doc) if isinstance(doc, str) else doc
        try:
            with open(self._proj_path(pid)) as f:
                return json.load(f)
        except Exception:
            return None

    def save_snapshot(self, pid, design):
        if self.offline:
            self._mem[pid] = json.dumps(design)
            return True
        try:
            with open(self._proj_path(pid), "w") as f:
                f.write(json.dumps(design))
            names = self.list_projects()
            if pid not in names:
                names.append(pid)
                with open(MANIFEST_PATH, "w") as f:
                    f.write(json.dumps({"projects": names}))
            return True
        except Exception:
            self._mem[pid] = json.dumps(design)
            return False

    def save_upload(self, node_id, fname, content):
        """Store an uploaded data file under uploads/<node>__<name>; returns its path.
        Falls back to an in-memory store when the volume is unreachable."""
        safe = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in fname)[:80] or "data.csv"
        rel = "uploads/" + node_id + "__" + safe
        try:
            import os
            d = VOL_PATH + "/uploads"
            os.makedirs(d, exist_ok=True)
            with open(VOL_PATH + "/" + rel, "w") as f:
                f.write(content)
            return VOL_PATH + "/" + rel
        except Exception:
            self._mem["upload:" + rel] = content
            return "mem://" + rel

    def read_upload(self, path):
        if path.startswith("mem://"):
            return self._mem.get("upload:" + path[6:], "")
        try:
            with open(path) as f:
                return f.read()
        except Exception:
            return ""

    def create_project(self, name):
        slug = "".join(ch if ch.isalnum() else "_" for ch in name.lower().strip())[:24] or "project"
        base, i, pid = slug, 1, slug
        while pid in self.list_projects():
            i += 1
            pid = base + "_" + str(i)
        return pid
