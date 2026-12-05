"""A small nearest-example intent classifier (TF-IDF + cosine similarity), written from scratch.
Teaching it a new phrase takes effect immediately because there is nothing to retrain."""
import math
import re
from collections import Counter

TOKEN = re.compile(r"<[a-z]+>|[a-zñ0-9']+")


def features(masked):
    words = TOKEN.findall(masked.lower().replace("’", "'"))
    f = Counter()
    for w in words:
        f["w:" + w] += 1.0
    for a, b in zip(words, words[1:]):
        f[f"b:{a}_{b}"] += 1.0
    for w in words:                                  # character trigrams make it forgiving of typos
        if w.startswith("<") or len(w) < 4:
            continue
        padded = "^" + w + "$"
        for i in range(len(padded) - 2):
            f["c:" + padded[i:i + 3]] += 0.3
    return f


class Model:
    def __init__(self, examples):
        """examples: list of (intent, masked_text, weight)."""
        parsed = [(intent, features(text), weight) for intent, text, weight in examples]
        df = Counter()
        for _, f, _ in parsed:
            df.update(f.keys())
        self.n = len(parsed)
        self.idf = {k: math.log((1 + self.n) / (1 + v)) + 1 for k, v in df.items()}
        self.unseen = math.log(1 + self.n) + 1
        self.docs = [(intent, self._vector(f), weight) for intent, f, weight in parsed]

    def _vector(self, f):
        v = {k: (1 + math.log(c)) * self.idf.get(k, self.unseen) for k, c in f.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {k: x / norm for k, x in v.items()}

    def classify(self, masked):
        """Returns (best_intent, confidence 0..1, ranked [(intent, score), ...])."""
        q = self._vector(features(masked))
        best = {}
        for intent, vec, weight in self.docs:
            small, big = (q, vec) if len(q) < len(vec) else (vec, q)
            sim = min(1.0, sum(x * big.get(k, 0.0) for k, x in small.items()) * weight)
            if sim > best.get(intent, 0.0):
                best[intent] = sim
        ranked = sorted(best.items(), key=lambda kv: -kv[1])
        if not ranked:
            return None, 0.0, []
        return ranked[0][0], ranked[0][1], ranked
