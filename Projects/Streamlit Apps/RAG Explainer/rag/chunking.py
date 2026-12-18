"""STEP 1 - Chunking: split a long document into pieces (5 strategies)."""
import re

import numpy as np

METHODS = {
    "fixed": "Fixed-size (characters)",
    "sentence": "Sentence-based",
    "paragraph": "Paragraph-based",
    "recursive": "Recursive (separators)",
    "semantic": "Semantic (topic shifts)",
}

_SENT = re.compile(r'(?<=[.!?])\s+(?=["\'(\[]?[A-Z0-9])|\n\s*\n')
_PARA = re.compile(r"\n\s*\n")
_SEPS = ["\n\n", "\n", ". ", " ", ""]          # recursive splitter, coarse -> fine


# ------------------------------------------------------------------ helpers
def _spans(text, pattern):
    """(start, end) of the pieces between separator matches; whitespace-only pieces are dropped."""
    out, pos = [], 0
    for m in pattern.finditer(text):
        out.append((pos, m.start()))
        pos = m.end()
    out.append((pos, len(text)))
    return [(s, e) for s, e in out if text[s:e].strip()]


_ABBR = {"dr", "mr", "mrs", "ms", "prof", "sr", "jr", "st", "vs", "fig", "cf", "approx", "e.g", "i.e"}
_SEG = None


def _get_segmenter():
    """pysbd segmenter, created once. Returns False if pysbd is not installed."""
    global _SEG
    if _SEG is None:
        try:
            import pysbd

            _SEG = pysbd.Segmenter(language="en", clean=False, char_span=True)
        except Exception as ex:
            print(f"[chunking] pysbd unavailable, using the regex sentence splitter: {ex}")
            _SEG = False
    return _SEG


def _regex_sentence_spans(text):
    """Fallback splitter: the regex, but skip a split after a known abbreviation or a single initial."""
    out, pos = [], 0
    for m in _SENT.finditer(text):
        if not re.search(r"\n\s*\n", m.group(0)):                 # a blank line is always a boundary
            tail = re.search(r"(\S+)$", text[max(0, m.start() - 12):m.start()])
            w = tail.group(1).lower().lstrip("(\"'[") if tail else ""
            if w.endswith("."):
                base = w[:-1]
                if base in _ABBR or re.fullmatch(r"[a-z]", base):  # "Dr." / "e.g." / "J."
                    continue
        out.append((pos, m.start()))
        pos = m.end()
    out.append((pos, len(text)))
    return [(s, e) for s, e in out if text[s:e].strip()]


def _sentence_spans(text):
    """Sentence (start, end) spans. Blank lines are always boundaries; inside each paragraph pysbd decides."""
    seg = _get_segmenter()
    if not seg:
        return _regex_sentence_spans(text)
    out = []
    for ps, pe in _spans(text, _PARA):
        try:
            out.extend((ps + t.start, ps + t.end) for t in seg.segment(text[ps:pe]))
        except Exception:                                          # never crash on odd text
            out.extend((ps + a, ps + b) for a, b in _regex_sentence_spans(text[ps:pe]))
    return [(s, e) for s, e in out if text[s:e].strip()]


def _split_long(text, spans, size):
    """Any span longer than `size` (e.g. a table row with no punctuation) is cut on spaces, else hard-cut."""
    out = []
    for s, e in spans:
        pos = s
        while e - pos > size:
            cut = text.rfind(" ", pos + int(size * 0.6), pos + size)
            if cut == -1:
                cut = pos + size
            out.append((pos, cut))
            pos = cut + 1 if text[cut] == " " else cut
        out.append((pos, e))
    return out


def _pack(spans, size, overlap_units=0, overlap_chars=0):
    """Greedily group consecutive spans into ranges of at most `size` chars.
    A single span longer than `size` becomes its own range.
    overlap_units: repeat the last N spans at the start of the next range.
    overlap_chars: repeat as many whole trailing spans as fit in this many chars."""
    ranges, i, n = [], 0, len(spans)
    while i < n:
        j = i
        while j + 1 < n and spans[j + 1][1] - spans[i][0] <= size:
            j += 1
        ranges.append((spans[i][0], spans[j][1]))
        if j + 1 >= n:
            break
        nxt = j + 1 - overlap_units
        if overlap_chars:
            nxt = j + 1
            while nxt - 1 > i and spans[j][1] - spans[nxt - 1][0] <= overlap_chars:
                nxt -= 1
        i = max(nxt, i + 1)                      # always make progress
    return ranges


def _build(text, ranges):
    """Ranges -> [{"id","start","end","text"}], with start/end trimmed to the stripped text."""
    chunks = []
    for s, e in ranges:
        seg = text[s:e]
        piece = seg.strip()
        if not piece:
            continue
        s += len(seg) - len(seg.lstrip())
        chunks.append({"id": len(chunks), "start": s, "end": s + len(piece), "text": piece})
    return chunks


# ------------------------------------------------------------------ strategies
def chunk_fixed(text, size, overlap):
    """Sliding window over characters, snapped to word boundaries."""
    n = len(text)
    chunks, start = [], 0
    while start < n:
        end = min(start + size, n)
        if end < n:  # don't cut a word in half: back up to the last space
            sp = text.rfind(" ", start + int(size * 0.6), end)
            if sp != -1:
                end = sp
        piece = text[start:end].strip()
        if piece:
            chunks.append({"id": len(chunks), "start": start, "end": end, "text": piece})
        if end >= n:
            break
        nxt = end - overlap
        sp = text.find(" ", nxt, end)          # start next chunk on a word boundary
        new_start = sp + 1 if sp != -1 else nxt
        start = new_start if new_start > start else end   # always make progress
    return chunks


def _sentence_ranges(text, size, sent_overlap):
    return _pack(_split_long(text, _sentence_spans(text), size), size, overlap_units=sent_overlap)


def _paragraph_ranges(text, size):
    """One paragraph = one chunk. A paragraph longer than `size` is split into sentence groups."""
    ranges = []
    for s, e in _spans(text, _PARA):
        if e - s <= size:
            ranges.append((s, e))
        else:
            sub = [(s + a, s + b) for a, b in _sentence_spans(text[s:e])]
            sub = _split_long(text, sub, size)
            ranges.extend(_pack(sub, size))
    return ranges


def _split_recursive(text, s, e, size, seps):
    if e - s <= size:
        return [(s, e)]
    sep, rest = seps[0], seps[1:]
    if sep == "":                                # last resort: hard cut
        return [(k, min(k + size, e)) for k in range(s, e, size)]
    pieces, pos = [], s
    while True:
        p = text.find(sep, pos, e)
        if p == -1:
            break
        pieces.append((pos, p + len(sep.rstrip())))   # keep the "." with its sentence
        pos = p + len(sep)
    pieces.append((pos, e))
    out = []
    for a, b in pieces:
        if text[a:b].strip():
            out.extend(_split_recursive(text, a, b, size, rest))
    return out


def _recursive_ranges(text, size, overlap):
    pieces = _split_recursive(text, 0, len(text), size, _SEPS)
    return _pack(pieces, size, overlap_chars=overlap)


def _semantic_ranges(text, size, break_pct, backend, model_name):
    """Embed every sentence, start a new chunk where neighbouring sentences are least similar."""
    spans = _split_long(text, _sentence_spans(text), size)
    if len(spans) < 3:
        return _pack(spans, size)
    try:
        from .embeddings import get_embedder

        vecs = get_embedder(backend, model_name).fit_transform([text[s:e] for s, e in spans])
    except Exception as ex:                      # tiny / uniform text: fall back to plain packing
        print(f"[chunking] semantic chunking fell back to sentence packing: {ex}")
        return _pack(spans, size)
    sims = np.sum(vecs[:-1] * vecs[1:], axis=1)  # cosine of sentence j-1 vs j (rows are L2-normalised)
    thr = np.percentile(sims, break_pct)
    ranges, i = [], 0
    for j in range(1, len(spans) + 1):
        if j == len(spans) or sims[j - 1] <= thr or spans[j][1] - spans[i][0] > size:
            ranges.append((spans[i][0], spans[j - 1][1]))
            i = j
    return ranges


# ------------------------------------------------------------------ public entry point
def chunk_text(text: str, size: int, overlap: int = 0, method: str = "fixed", sent_overlap: int = 1,
               break_pct: int = 20, backend: str = "lsa", model_name: str = "all-MiniLM-L6-v2"):
    """
    size         : max characters per chunk (all methods)
    overlap      : characters repeated between chunks (fixed, recursive)
    sent_overlap : sentences repeated between chunks (sentence)
    break_pct    : semantic - split at the lowest N% of neighbour-sentence similarities
    backend/model_name : embedder used by the semantic method
    Returns : list of {"id", "start", "end", "text"}; start/end index the normalised text.
    """
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text).strip()
    if not text:
        return []
    if method == "sentence":
        ranges = _sentence_ranges(text, size, sent_overlap)
    elif method == "paragraph":
        ranges = _paragraph_ranges(text, size)
    elif method == "recursive":
        ranges = _recursive_ranges(text, size, overlap)
    elif method == "semantic":
        ranges = _semantic_ranges(text, size, break_pct, backend, model_name)
    else:
        return chunk_fixed(text, size, overlap)
    return _build(text, ranges)