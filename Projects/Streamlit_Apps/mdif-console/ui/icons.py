"""MDIF Console — Lucide 24x24 icon path data (extracted from the canvas JS).

Single stroke width; injected into the canvas JS as the `IC` object via the
__ICONS__ placeholder at doc-assembly time.
"""
import json


ICONS = {
  "home": "M3 11l9-8 9 8M5 10v10h14V10",
  "plus": "M12 5v14M5 12h14",
  "briefcase": "M4 7h16v13H4zM9 7V4h6v3",
  "bolt": "M13 2L4 14h7l-1 8 9-12h-7z",
  "branch": "M6 4v16M18 4v4c0 5-12 3-12 9",
  "help": "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18M9.5 9a2.5 2.5 0 1 1 3.5 2.5c-1 .5-1 1-1 2M12 17h.01",
  "table": "M4 4h16v16H4zM4 9h16M9 9v11",
  "clock": "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18M12 7v5l3 2",
  "ok": "M20 6L9 17l-5-5",
  "fail": "M6 6l12 12M18 6L6 18",
  "warn": "M12 3l10 18H2zM12 10v4M12 17h.01",
  "bell": "M6 16V10a6 6 0 0 1 12 0v6l2 2H4zM10 21h4",
  "play": "M6 4l14 8-14 8z",
  "refresh": "M21 12a9 9 0 1 1-3-6.7M21 3v5h-5",
  "external": "M14 4h6v6M20 4L10 14M18 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h4",
  "back": "M19 12H5M12 19l-7-7 7-7",
  "search": "M11 3a8 8 0 1 0 0 16a8 8 0 0 0 0-16M16.7 16.7L21 21",
  "terminal": "M4 4h16v16H4zM8 9l3 3-3 3M13 15h4",
  "database": "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  "sliders": "M4 8h8M16 8h4M4 16h4M12 16h8M14 5v6M8 13v6",
  "file": "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9zM14 3v6h6",
  "sparkles": "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9zM19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z",
  "layers": "M12 3L3 8l9 5 9-5zM3 12l9 5 9-5",
  "package": "M4 8l8-5 8 5v8l-8 5-8-5zM4 8l8 5 8-5M12 13v8",
  "upload": "M12 17V5M6 11l6-6 6 6M4 19h16",
  "pr": "M6 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6M18 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6M6 10v4a8 8 0 0 0 8 8",
  "pencil": "M17 3l4 4L7 21H3v-4L17 3z",
  "commit": "M9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0M3 12h6M15 12h6",
  "chev": "M9 18l6-6-6-6",
  "harddrive": "M22 12H2M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11zM6 16h.01M10 16h.01",
  "timer": "M9 2h6M12 8v4l2 2M12 22a8 8 0 1 0 0-16a8 8 0 0 0 0 16",
  "wrench": "M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-8 8l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 8-8z",
  "list": "M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01",
  "eye": "M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6",
  "send": "M22 2L11 13M22 2l-7 20-4-9-9-4z",
  "merge": "M6 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6M18 14a3 3 0 1 0 0 6 3 3 0 0 0 0-6M6 10c0 5 4 8 9 8",
  "info": "M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18M12 8h.01M12 12v5",
  "book": "M4 19.5A2.5 2.5 0 0 1 6.5 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"
}


def icons_json():
    return json.dumps(ICONS)
