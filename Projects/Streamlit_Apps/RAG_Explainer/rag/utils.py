"""Shared helpers: tokenizing, ranking, highlighting, PDF reading."""
import re
import numpy as np

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = set(
    "a an the and or of to in on for with is are was were be by as at it its this that "
    "from into than then so such not no do does did how what why which who when where".split()
)


def tokenize(text: str, remove_stop: bool = True):
    toks = TOKEN_RE.findall(text.lower())
    return [t for t in toks if not (remove_stop and t in STOPWORDS)]


def ranks_from_scores(scores: np.ndarray) -> np.ndarray:
    """Rank 1 = best. Returns an int array aligned with `scores`."""
    order = np.argsort(-scores)
    ranks = np.empty(len(scores), dtype=int)
    ranks[order] = np.arange(1, len(scores) + 1)
    return ranks


def highlight(text: str, terms) -> str:
    """Wrap query terms in Streamlit orange markdown."""
    if not terms:
        return text
    pat = re.compile(
        r"\b(" + "|".join(re.escape(t) for t in sorted(set(terms), key=len, reverse=True)) + r")\w*",
        re.I,
    )
    return pat.sub(lambda m: f"**:orange[{m.group(0)}]**", text)


def read_pdf(file) -> str:
    from pypdf import PdfReader

    reader = PdfReader(file)
    return "\n\n".join((p.extract_text() or "") for p in reader.pages)


def highlight_html(text: str, terms) -> str:
    """HTML version of `highlight` (for the animated UI): escapes text, wraps hits in <mark>."""
    import html as _html

    if not terms:
        return _html.escape(text)
    pat = re.compile(
        r"\b(" + "|".join(re.escape(t) for t in sorted(set(terms), key=len, reverse=True)) + r")\w*", re.I
    )
    out, last, n = [], 0, 0
    for m in pat.finditer(text):
        out.append(_html.escape(text[last:m.start()]))
        out.append(f'<mark style="--d:{n * 70}ms">{_html.escape(m.group(0))}</mark>')
        last, n = m.end(), n + 1
    out.append(_html.escape(text[last:]))
    return "".join(out)
