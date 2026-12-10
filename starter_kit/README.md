# starter_kit/ (not included)

The four input files for this assignment are Flam's material and ship with the
assignment email, so they are not republished in this repo. To re-run anything
here, drop them in this folder with exactly this layout:

```
starter_kit/
  fertility.py                  # the v0 benchmark script being audited
  REPORT_v0.md                  # the v0 report and its recommendations
  corpus_sample/eng_sample.txt  # 10 English sentences
  corpus_sample/hin_sample.txt  # 10 Hindi sentences
  bench/model_spec.md           # serving setup (FLM-4B-Instruct, 1x L4)
  bench/bench_log.csv           # 13 load-test rows
```

Then, from the repo root:

```
pip install -r requirements.txt
bash run_all.sh
```

`partA/starter_kit` is referenced by line number in `partA/results/A2_audit.md`
(`fertility.py:81`, `:87`, `:89`, `:90`, `:95`), so the audit can be checked
against the file without the file being redistributed.
