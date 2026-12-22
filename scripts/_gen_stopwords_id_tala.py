"""One-off generator for src/stopwords_id_tala.py (requires nltk locally)."""

from __future__ import annotations

from pathlib import Path

import nltk
from nltk.corpus import stopwords

nltk.download("stopwords", quiet=True)

words = sorted(set(stopwords.words("indonesian")))
header = '''"""Vendored Indonesian stopwords (NLTK corpus stopwords.words("indonesian")).

Runtime does not depend on nltk; list copied once for RCA TF-IDF.
"""

from __future__ import annotations

TALA_INDONESIAN_STOPWORDS: frozenset[str] = frozenset(
    {
'''
body = "".join(f'        "{w}",\n' for w in words)
footer = "    }\n)\n"
out = Path(__file__).resolve().parents[1] / "src" / "stopwords_id_tala.py"
out.write_text(header + body + footer, encoding="utf-8")
print(f"Wrote {out} ({len(words)} words)")