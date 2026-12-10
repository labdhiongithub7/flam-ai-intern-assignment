# A1 — The eval corpus

**Source.** FLORES-200 (`https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz`,
tarball sha256 `b8b0b76783024b85797e5cc75064eb83fc5288b41e9654dabc7be6ae944011f6`,
CC-BY-SA 4.0). Built by `corpus/prepare_corpus.py`; manifest with per-file counts in
`corpus/data/manifest.json`.

**Size.**

| split | sentences per language | languages | sentence-pairs |
|---|---|---|---|
| devtest (headline) | 1012 | 6 | 6072 |
| dev (replication) | 997 | 6 | 5982 |

Languages: `eng` (English), `hin` (Hindi), and the four major Dravidian languages
`kan` (Kannada), `tam` (Tamil), `tel` (Telugu), `mal` (Malayalam). The brief asks
for two Dravidian languages; the routing decision is about the Indic set, so I took
all four rather than the minimum.

Per-language totals on devtest (characters / UTF-8 bytes): eng 131,966 / 132,096;
hin 131,058 / 337,073; kan 138,040 / 375,380; tam 154,133 / 421,641; tel 132,470 /
353,676; mal 149,336 / 411,753. Roughly 0.84 M characters, 2.03 M bytes in total.
The byte column is already the first finding: Hindi carries 2.6× the bytes of
English for the same content, which is why "per byte" is a bad denominator (A3).

**Why FLORES.** It is line-aligned across languages, so sentence *i* is the same
content in every language. That is the only property that lets a comparison hold
content constant while varying language, which is exactly what a cost question
needs. It is also public, versioned, and used widely enough that a reviewer can
re-download it and check the numbers.

**Domain.** Wikipedia-style expository prose: short encyclopedic sentences, many
about science, health, geography and politics, professionally translated into each
language. It is not conversational and not product text.

**Preprocessing.** Strip leading/trailing whitespace per line, drop empty lines.
Nothing else — no NFC, no lowercasing, no punctuation stripping, no sentence
segmentation. The v0 script does lowercase and NFC-normalise; both are measured as
audit items (A2, E3 and E5) rather than inherited here, so the corpus is the
untouched reference text.

**Line-alignment is asserted, not assumed.** `prepare_corpus.py` refuses to write a
manifest if any language in a split has a different line count, and the analysis
scripts re-assert it.

## What this corpus cannot tell you

FLORES is expository written text, professionally translated, and that is the
biggest limit on everything in Part A. A chat product's Indic traffic is not
translated Wikipedia: it is short turns, code-mixed with English in Latin script
(Hinglish is the normal register for a lot of urban Hindi typing, and FLORES has
none of it), full of names, numbers, emoji, URLs and typos, and generated as much
as read. All of those tokenize differently from clean prose — code-mixed text in
particular tends to land in the tokenizer's byte fallback, which is the exact
failure mode this audit is about, so the real-world penalty is plausibly *worse*
than measured, not better. Second, FLORES is input text only: it says nothing about
**output** tokens, and output is where a chat product pays, because decoding is
per-token serial. Third, 1012 sentences resolves a ratio to roughly ±0.05 (see the
bootstrap CIs in A3): enough to separate "1.2×" from "7×", not enough to separate
1.14× from 1.22×, so the fine ordering of the two best tokenizers is not
established here. Fourth, it is single sentences, so it excludes the fixed
per-request overhead — system prompt, chat template, tool schemas — that dilutes
the per-language ratio in production. And the intern's own sample corpora could not
have caught any of this: they are ten sentences per language and they are not even
parallel (A2, E7).
