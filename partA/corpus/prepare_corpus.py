#!/usr/bin/env python3
"""
prepare_corpus.py -- build the multilingual eval corpus for the tokenizer audit (A1).

Source: FLORES-200 (Facebook Low Resource Evaluation Suite, 200 languages),
distributed by Meta/NLLB as a single tarball of line-aligned parallel files:
    https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz

Why FLORES-200:
  * it is line-aligned across languages, so sentence i has the same meaning in
    every language. That is the only property that lets us hold content constant
    while we vary language, which is exactly what the audit needs.
  * it covers English, Hindi and all four major Dravidian languages.
  * it is public, versioned and widely used, so a reviewer can re-download it.

Splits used:
  devtest (1012 sentences) -- headline numbers
  dev     (997 sentences)  -- replication check (same pipeline, different split)

Preprocessing (deliberately minimal, see A1 write-up):
  1. strip leading/trailing whitespace per line
  2. drop empty lines
  3. NO unicode normalisation, NO lowercasing, NO punctuation stripping.
     The v0 script lowercases and NFC-normalises; we keep the raw text so the
     audit can measure those choices separately instead of baking them in.

Usage:
    python prepare_corpus.py --out data
"""
import argparse
import hashlib
import json
import os
import tarfile
import urllib.request

FLORES_URL = "https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz"

LANGS = {
    "eng_Latn": "eng",
    "hin_Deva": "hin",
    "kan_Knda": "kan",
    "tam_Taml": "tam",
    "tel_Telu": "tel",
    "mal_Mlym": "mal",
}

SPLITS = {"devtest": "devtest", "dev": "dev"}


def download(dest_dir):
    os.makedirs(dest_dir, exist_ok=True)
    tar_path = os.path.join(dest_dir, "flores200_dataset.tar.gz")
    if os.path.exists(tar_path) and os.path.getsize(tar_path) > 20_000_000:
        return tar_path
    print(f"downloading {FLORES_URL} -> {tar_path}")
    urllib.request.urlretrieve(FLORES_URL, tar_path)
    return tar_path


def extract(tar_path, dest_dir):
    root = os.path.join(dest_dir, "flores200_dataset")
    if os.path.isdir(root):
        return root
    with tarfile.open(tar_path) as tf:
        tf.extractall(dest_dir)
    return root


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--raw", default="raw")
    args = ap.parse_args()

    tar_path = download(args.raw)
    root = extract(tar_path, args.raw)

    os.makedirs(args.out, exist_ok=True)
    manifest = {
        "source": FLORES_URL,
        "source_sha256": sha256(tar_path),
        "license_note": "FLORES-200, CC-BY-SA 4.0 (see FLORES README)",
        "preprocessing": [
            "strip whitespace per line",
            "drop empty lines",
            "no NFC/NFD normalisation, no lowercasing, no punctuation stripping",
        ],
        "splits": {},
    }

    for split, subdir in SPLITS.items():
        split_info = {"languages": {}}
        for flores_code, short in LANGS.items():
            src = os.path.join(root, subdir, f"{flores_code}.{split}")
            if not os.path.exists(src):
                print(f"missing {src}")
                continue
            with open(src, encoding="utf-8") as f:
                lines = [ln.strip() for ln in f]
            lines = [ln for ln in lines if ln]
            out = os.path.join(args.out, f"{split}.{short}.txt")
            with open(out, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            split_info["languages"][short] = {
                "flores_code": flores_code,
                "file": os.path.basename(out),
                "sentences": len(lines),
                "chars": sum(len(ln) for ln in lines),
                "utf8_bytes": sum(len(ln.encode("utf-8")) for ln in lines),
            }
        manifest["splits"][split] = split_info

    # every language in a split must have the same number of lines, otherwise
    # the corpus is not parallel and per-sentence comparisons are meaningless.
    for split, info in manifest["splits"].items():
        counts = {v["sentences"] for v in info["languages"].values()}
        assert len(counts) == 1, f"{split} is not line-aligned: {counts}"

    with open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    for split, info in manifest["splits"].items():
        print(f"\n[{split}] {list(info['languages'].values())[0]['sentences']} sentences")
        for short, v in info["languages"].items():
            print(f"  {short}: {v['chars']:>7} chars  {v['utf8_bytes']:>8} bytes")


if __name__ == "__main__":
    main()
