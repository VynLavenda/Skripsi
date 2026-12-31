from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


ASPECT_LABELS = {
    "produk": "Produk",
    "harga": "Harga",
    "pengiriman": "Pengiriman",
    "seller": "Seller",
    "kemasan": "Kemasan",
}

_ASPECT_PATTERNS: dict[str, tuple[str, ...]] = {
    "produk": (
        r"\bproduknya\b",
        r"\bproduk\b",
        r"\bbarangnya\b",
        r"\bbarang\b",
        r"\bitem\b",
        r"\bkualitas\b",
        r"\bkwalitas\b",
        r"\bbahan\b",
        r"\bawet\b",
        r"\brusak\b",
        r"\bcacat\b",
        r"\bfungsi\b",
        r"\bukuran\b",
        r"\bwarna\b",
        r"\bsesuai\b",
        r"\btidak sesuai\b",
    ),
    "harga": (
        r"\bharga(?: produk)?\b",
        r"\bmurah\b",
        r"\bmahal\b",
        r"\bterjangkau\b",
        r"\bworth\s+it\b",
        r"\bsesuai harga\b",
        r"\bkemahalan\b",
        r"\bdiskon\b",
        r"\bongkir\b",
    ),
    "pengiriman": (
        r"\bpengiriman\b",
        r"\bpengirimannya\b",
        r"\bmengirim\b",
        r"\bkirim(?:an|nya)?\b",
        r"\bdikirim\b",
        r"\bkurir\b",
        r"\bp paket\b",
        r"\bpaket\b",
        r"\bsampai\b",
        r"\btiba\b",
        r"\bterlambat\b",
        r"\btelat\b",
        r"\bestimasi\b",
        r"\bongkir\b",
    ),
    "seller": (
        r"\bseller\b",
        r"\bpenjual\b",
        r"\btoko\b",
        r"\badmin\b",
        r"\bpelayanan penjual\b",
        r"\brespons(?:if)?\b",
        r"\brespon(?:sif)?\b",
        r"\bramah\b",
        r"\bchat\b",
        r"\bkomunikasi\b",
        r"\btanggung jawab\b",
    ),
    "kemasan": (
        r"\bkemasan\b",
        r"\bpacking\b",
        r"\bbungkus\b",
        r"\bkardus\b",
        r"\bbubble\s*wrap\b",
        r"\bplastik\b",
        r"\bpelindung\b",
        r"\bbocor\b",
        r"\bpenyok\b",
    ),
}

_CLAUSE_SPLIT = re.compile(
    r"(?:[.!?;,\n]+|\b(?:tetapi|namun|sedangkan|tapi|dan|serta)\b)", re.IGNORECASE
)
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)
_POSITIVE = {
    "bagus", "baik", "mantap", "puas", "memuaskan", "berkualitas", "awet",
    "sesuai", "murah", "terjangkau", "cepat", "tepat", "aman", "rapi",
    "utuh", "ramah", "responsif", "respons", "komunikatif", "membantu", "worth", "recommended",
}
_NEGATIVE = {
    "buruk", "jelek", "parah", "kecewa", "mengecewakan", "rusak", "cacat",
    "mahal", "kemahalan", "lambat", "telat", "terlambat",
    "lama", "kurang", "bocor", "penyok", "robek", "tidak aman", "kasar",
    "menipu", "palsu",
}
_NEGATORS = {"tidak", "tak", "bukan", "belum", "kurang", "gak", "nggak", "enggak"}
_INTENSIFIERS = {"sangat": 1.5, "banget": 1.5, "sekali": 1.35, "terlalu": 1.25}
_DOWNTONERS = {"agak": 0.6, "cukup": 0.8, "lumayan": 0.8, "sedikit": 0.5}


@dataclass(frozen=True)
class AspectResult:
    aspect: str
    label: str
    context: str
    score: float
    method: str = "lexicon_baseline"


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = normalized.replace("’", "'")
    return re.sub(r"\s+", " ", normalized).strip()


def _sentiment_score(text: str) -> float:
    normalized = normalize_text(text)
    tokens = [match.group(0) for match in _WORD.finditer(normalized)]
    score = 0.0
    for index, token in enumerate(tokens):
        phrase = " ".join(tokens[max(0, index - 1): index + 1])
        polarity = 0
        if token in _POSITIVE or phrase in _POSITIVE:
            polarity = 1
        elif token in _NEGATIVE or phrase in _NEGATIVE:
            polarity = -1
        if not polarity:
            continue

        prefix = tokens[max(0, index - 3):index]
        if any(word in _NEGATORS for word in prefix):
            polarity *= -1
        strength = 1.0
        if any(word in _INTENSIFIERS for word in prefix):
            strength = max(_INTENSIFIERS[word] for word in prefix if word in _INTENSIFIERS)
        if any(word in _DOWNTONERS for word in prefix):
            strength *= min(_DOWNTONERS[word] for word in prefix if word in _DOWNTONERS)
        score += polarity * strength
    return score


def _label_for(score: float) -> str:
    if score > 0.15:
        return "positive"
    if score < -0.15:
        return "negative"
    return "neutral"


def _contains(pattern: str, text: str) -> bool:
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _matches_aspect(aspect: str, clause: str) -> bool:
    patterns = _ASPECT_PATTERNS[aspect]
    if not any(_contains(pattern, clause) for pattern in patterns):
        return False

    if aspect == "produk":
        product_anchor = _contains(r"\b(?:produk|produknya|barang|barangnya|item)\b", clause)
        ambiguous_condition = _contains(r"\b(?:rusak|cacat|sesuai)\b", clause)
        packaging_anchor = _contains(
            r"\b(?:kemasan|packing|bungkus|kardus|bubble\s*wrap|plastik|pelindung)\b",
            clause,
        )
        if ambiguous_condition and not product_anchor:
            return False
        if _contains(r"\b(?:barang|item)\b", clause):
            descriptive = (
                r"\b(?:bagus|baik|jelek|buruk|rusak|cacat|awet|kualitas|bahan|"
                r"fungsi|ukuran|warna|sesuai|tidak sesuai)\b"
            )
            if not _contains(descriptive, clause):
                return False
        if packaging_anchor and not product_anchor:
            return False

    if aspect == "pengiriman":
        specific_delivery_anchor = _contains(
            r"\b(?:pengiriman|pengirimannya|mengirim|kirim(?:an|nya)?|dikirim|kurir|paket|estimasi|ongkir)\b",
            clause,
        )
        if not specific_delivery_anchor and _contains(r"\b(?:sampai|tiba)\b", clause):
            return False

    if aspect == "seller" and _contains(r"\bpelayanan\b", clause):
        if not _contains(r"\b(?:seller|penjual|toko|admin)\b", clause):
            return False

    if aspect == "kemasan" and _contains(r"\b(?:rapi|bocor|penyok)\b", clause):
        if not _contains(
            r"\b(?:kemasan|packing|bungkus|kardus|bubble\s*wrap|plastik|pelindung)\b",
            clause,
        ):
            return False

    return True


def analyze_aspects(text: str) -> list[AspectResult]:
    if not isinstance(text, str):
        raise TypeError("Review text must be a string.")
    normalized = normalize_text(text)
    if not normalized:
        raise ValueError("Review text must not be empty.")

    results: dict[str, list[tuple[str, float]]] = {}
    for raw_clause in _CLAUSE_SPLIT.split(normalized):
        clause = raw_clause.strip()
        if not clause:
            continue
        for aspect in ASPECT_LABELS:
            if _matches_aspect(aspect, clause):
                results.setdefault(aspect, []).append((clause, _sentiment_score(clause)))

    return [
        AspectResult(
            aspect=aspect,
            label=_label_for(sum(score for _, score in contexts) / len(contexts)),
            context=" ... ".join(dict.fromkeys(context for context, _ in contexts)),
            score=round(sum(score for _, score in contexts) / len(contexts), 3),
        )
        for aspect, contexts in results.items()
    ]


def classify_lexicon(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("Review text must be a string.")
    if not normalize_text(text):
        raise ValueError("Review text must not be empty.")
    return _label_for(_sentiment_score(text))
