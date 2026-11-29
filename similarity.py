# QAYBTA 3: XISAABINTA IS-EKAANSHAHA (Similarity Algorithms)
import re
from html import escape
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from preprocess import clean_words, tokenize


def cosine_score(a, b):
    """TF-IDF + Cosine Similarity. Natiijo: 0 ilaa 1."""
    wa, wb = " ".join(clean_words(a)), " ".join(clean_words(b))
    if not wa or not wb:
        return 0.0
    matrix = TfidfVectorizer().fit_transform([wa, wb])  # qoraal -> lambaro
    return float(cosine_similarity(matrix[0], matrix[1])[0][0])


def jaccard_score(a, b):
    """Erayada wadajirka ah / dhammaan erayada kala duwan."""
    sa, sb = set(clean_words(a)), set(clean_words(b))
    union = sa | sb
    return len(sa & sb) / len(union) if union else 0.0


def iter_ngrams(words, n=3):
    for i in range(len(words) - n + 1):
        yield " ".join(words[i:i + n])


def ngrams(words, n=3):
    """Kooxo ka kooban n eray oo isku xigta (tusaale n=3)."""
    return list(iter_ngrams(words, n))


def shared_ngrams(a, b, n=3):
    """3-eray ee labada qoraal ku jira."""
    return set(iter_ngrams(tokenize(a), n)) & set(iter_ngrams(tokenize(b), n))


def overlap_score(a, b, n=3):
    """Boqolkiiba intee ka mid ah 3-erayda A ayaa ku jira B."""
    words = tokenize(a)
    ga = iter_ngrams(words, n)
    sb = set(iter_ngrams(tokenize(b), n))  # CHANGED: set mar keliya la sameeyo (hore wuxuu dib u sameyn jiray mar walba, aad buu u gaabin jiray)
    total = max(0, len(words) - n + 1)
    return sum(g in sb for g in ga) / total if total else 0.0


def highlight(text, shared, n=3):
    """Bound HTML preview; full document similarity is calculated separately."""
    limit = 100_000
    preview = text[:limit]
    if not shared:
        html = escape(preview)
    else:
        tokens = [(m.group().lower(), m.start(), m.end())
                  for m in re.finditer(r"\w+", preview)]
        flags = bytearray(len(tokens))
        for i in range(len(tokens) - n + 1):
            if " ".join(t[0] for t in tokens[i:i+n]) in shared:
                flags[i:i+n] = b"\x01" * n
        out, pos, i = [], 0, 0
        while i < len(tokens):
            if not flags[i]:
                i += 1
                continue
            j = i
            while j+1 < len(tokens) and flags[j+1]:
                j += 1
            out.extend((escape(preview[pos:tokens[i][1]]), "<mark>",
                        escape(preview[tokens[i][1]:tokens[j][2]]), "</mark>"))
            pos = tokens[j][2]
            i = j+1
        out.append(escape(preview[pos:]))
        html = "".join(out)
    if len(text) > limit:
        html += "\n\n[Preview limited to the first 100,000 characters. Similarity score uses the full extracted text; this report contains a preview only.]"
    return html


# CHANGED [Rules 70/40]: xeerarka IF-THEN ee dukumentiga (Chapter 1, 3.2)
def classify(score):
    """score waa boqolley (0 ilaa 100). >=70 High, >=40 Moderate, haddii kale Low."""
    if score >= 70:
        return "High Similarity"
    if score >= 40:
        return "Moderate Similarity"
    return "Low Similarity"


def compare_scores(a, b, n=4):
    """Compute the existing metrics while reusing tokens and n-grams."""
    from preprocess import STOP, stem_word
    wa = tokenize(a)
    same = a == b
    wb = wa if same else tokenize(b)
    ca = [stem_word(w) for w in wa if w not in STOP]
    cb = ca if same else [stem_word(w) for w in wb if w not in STOP]
    sa, sb = set(ca), set(cb)
    union = sa | sb
    jaccard = len(sa & sb) / len(union) if union else 0.0
    # Preserve TF-IDF vectorizer's default token filter.
    if same:
        cosine = float(any(len(w) >= 2 for w in ca))
    else:
        try:
            matrix = TfidfVectorizer().fit_transform([' '.join(ca), ' '.join(cb)]) if ca and cb else None
            cosine = float(cosine_similarity(matrix[0], matrix[1])[0][0]) if matrix is not None else 0.0
        except ValueError as exc:
            if 'empty vocabulary' not in str(exc):
                raise
            cosine = 0.0
    del ca, cb, sa, sb, union
    grams_b = set(iter_ngrams(wb, n))
    total = max(0, len(wa)-n+1)
    if same:
        shared = grams_b
        overlap = 1.0 if total else 0.0
    else:
        shared = set()
        hits = 0
        for gram in iter_ngrams(wa, n):
            if gram in grams_b:
                shared.add(gram)
                hits += 1
        overlap = hits / total if total else 0.0
    return cosine, jaccard, overlap, shared
