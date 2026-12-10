"""
common.py -- shared loading and metric code for Part A.

Every metric used anywhere in Part A is defined here, once, so that the audit
experiments and the corrected analysis cannot drift apart:

  tokens(s)      tokenizer(s)                      -- what we are counting
  words_naive(s) len(s.split(" "))                 -- what v0 divides by (the bug)
  words_ws(s)    len(s.split())                    -- whitespace word, the intended unit
  codepoints(s)  len(s)                            -- what v0 calls "characters"
  graphemes(s)   number of extended grapheme clusters (UAX #29)
  utf8_bytes(s)  len(s.encode("utf-8"))

fertility       = tokens / words
tok_per_char    = tokens / codepoints     (v0's second column)
tok_per_grapheme, tok_per_byte            (corrected denominators)
tok_per_sentence                          (content-controlled denominator)
"""
from __future__ import annotations

import functools
import unicodedata

import regex
import tiktoken
from transformers import AutoTokenizer

# ---------------------------------------------------------------- tokenizers

TIKTOKEN_SPECS = {
    "gpt2": "gpt2",            # v0's choice; English-trained (50k vocab)
    "cl100k": "cl100k_base",   # GPT-3.5/4 family (100k vocab)
    "o200k": "o200k_base",     # GPT-4o family (200k vocab)
}

HF_SPECS = {
    "qwen2.5": "Qwen/Qwen2.5-1.5B",   # 151k vocab, strong multilingual coverage
    "mt5": "google/mt5-small",        # 250k sentencepiece, 101 languages
    "sarvam1": "sarvamai/sarvam-1",   # 68k vocab, Indic-focused
}


@functools.lru_cache(maxsize=None)
def load_encode(name: str):
    """Return a function str -> list[int], no special tokens added."""
    if name in TIKTOKEN_SPECS:
        enc = tiktoken.get_encoding(TIKTOKEN_SPECS[name])
        return enc.encode
    if name in HF_SPECS:
        tok = AutoTokenizer.from_pretrained(HF_SPECS[name])

        def _encode(s: str):
            return tok.encode(s, add_special_tokens=False)

        return _encode
    raise KeyError(f"unknown tokenizer {name}")


def vocab_size(name: str) -> int:
    if name in TIKTOKEN_SPECS:
        return tiktoken.get_encoding(TIKTOKEN_SPECS[name]).n_vocab
    return AutoTokenizer.from_pretrained(HF_SPECS[name]).vocab_size


def all_tokenizers() -> list[str]:
    return list(TIKTOKEN_SPECS) + list(HF_SPECS)


# ------------------------------------------------------------------- corpora

def read_lines(path: str, normalize=None) -> list[str]:
    """Read a corpus file. normalize=None keeps the text exactly as shipped."""
    out = []
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if normalize:
                line = unicodedata.normalize(normalize, line)
            out.append(line)
    return out


# ------------------------------------------------------------------- metrics

_GRAPHEME = regex.compile(r"\X")


def graphemes(s: str) -> int:
    return len(_GRAPHEME.findall(s))


def n_codepoints(s: str) -> int:
    return len(s)


def n_bytes(s: str) -> int:
    return len(s.encode("utf-8"))


def n_words_naive(s: str) -> int:
    """v0's denominator: split on a single ASCII space, empty strings included."""
    return len(s.split(" "))


def n_words_ws(s: str) -> int:
    return len(s.split())


# ---------------------------------------------------------------- aggregates

def mean_of_ratios(lines, encode) -> float:
    """v0's aggregate: unweighted mean over lines of tokens/words_naive."""
    vals = [len(encode(ln.lower())) / n_words_naive(ln.lower()) for ln in lines]
    return sum(vals) / len(vals)


def ratio_of_sums(lines, encode, words_fn=n_words_ws) -> float:
    """Corrected aggregate: total tokens / total words. Length-weighted."""
    tokens = sum(len(encode(ln)) for ln in lines)
    words = sum(words_fn(ln) for ln in lines)
    return tokens / words


def totals(lines, encode) -> dict:
    return {
        "lines": len(lines),
        "tokens": sum(len(encode(ln)) for ln in lines),
        "words_naive": sum(n_words_naive(ln) for ln in lines),
        "words_ws": sum(n_words_ws(ln) for ln in lines),
        "codepoints": sum(n_codepoints(ln) for ln in lines),
        "graphemes": sum(graphemes(ln) for ln in lines),
        "bytes": sum(n_bytes(ln) for ln in lines),
    }


def byte_fallback_fraction(lines, name: str) -> float:
    """
    Fraction of tokens that decode to exactly one raw byte.

    A tokenizer that does not know a script falls back to emitting one token
    per byte of its UTF-8 encoding. A high fraction is the signature of that
    fallback, and it is what makes tokens-per-character exceed 1.
    """
    enc = tiktoken.get_encoding(TIKTOKEN_SPECS[name])
    single = total = 0
    for ln in lines:
        for tok in enc.encode(ln):
            total += 1
            if len(enc.decode_single_token_bytes(tok)) == 1:
                single += 1
    return single / total
