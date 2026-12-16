# Sahil Lab Data AI

Data AI Studio's own model. An open model ([Qwen2.5](https://huggingface.co/Qwen), Apache 2.0) that Sahil Lab fine-tunes to do
the studio's job: read a visitor's table through the studio's tools and answer with figures it can back up. It runs **inside the
visitor's browser** (WebLLM on WebGPU), so their file never leaves their device, and it costs nothing to run.

It trains itself on a schedule, sits an exam after every run, and the studio only trusts it with the kinds of question it passed.

## How it works

```
make_data.py ──► train.py ──► evaluate.py ──► export_webllm.py ──► collect.py ──► docs/data-ai-studio/model/scorecard.json ──► the studio
 made-up tables   LoRA on a     the exam:       4-bit, for the     publishes the        which skills it passed,                own-model.js
 + questions      free Kaggle   new tables,     browser            model if a skill     and where its weights are
 + right answers  GPU           new wordings                       passed
```

1. **Training data, computed, never guessed.** `tables.py` makes realistic tables (sales, farm yields, clinic visits, air quality,
   countries, energy use, school scores, program outcomes). `make_data.py` asks questions of them the way people ask
   ("average revenue by region", "is wait time related to satisfaction?") and works out the right answer **in code**: the right tool
   call, the tool's real result, and an answer that copies its figures. No visitor data and no other company's AI output is used.
2. **The same protocol as the browser.** `protocol.py` is a Python copy of the studio's on-device prompt, the table brief and the four
   tools (`aggregate`, `get_rows`, `run_test`, `show_chart`). `check_protocol.py` opens made-up tables in the real studio and checks every
   brief and tool result against it; it runs on GitHub whenever the studio changes, so training data cannot drift from what the model sees.
3. **Training.** `train.py`: LoRA on every layer for the 1.5B model, QLoRA (4-bit base) for the 7B, on a free Kaggle T4. The loss counts only
   the model's own turns. Each run uses fresh tables.
4. **The exam.** `evaluate.py` plays every test question through the studio's own turn loop, including its figure check and two
   corrections. A question passes when the model called the right tool with the right columns **and** its answer states the right figures.
   The exam uses tables and wordings training never saw; a third of it uses *kinds* of table training never saw (ride-share trips, river samples).
   The untrained base model sits the same exam, for comparison.
5. **Graduation** (`config.json`): a skill graduates when the trained model passes at least **90%** of at least 20 questions of that skill
   **and** beats the untrained model. Only graduated skills are answered by Sahil Lab Data AI; everything else still goes to the hosted AI.
   A new version replaces the old one only if it scores at least as well overall.
6. **In the studio** (`docs/data-ai-studio/assets/own-model.js`): in Data AI mode, a table chat offers to download Sahil Lab Data AI and shows
   its exam. Once it is on, a question in a graduated skill is answered on the device; if any figure in its answer cannot be matched to your
   file, the hosted AI answers instead and says so. Research and Deep questions always go to the hosted AI.

The skills: single figures, figures by group, counting rows, top and bottom rows, relationships between columns, group comparisons
(t-test, ANOVA), trends over time, charts, two-step questions, and saying when a column is not there.

| | 1.5B | 7B |
|---|---|---|
| Base | Qwen2.5-1.5B-Instruct | Qwen2.5-7B-Instruct |
| Download for visitors | about 1 GB | about 4.3 GB |
| Graphics memory | about 2 GB | about 5 GB |
| Training on Kaggle | about 4 hours, Sundays | about 7 hours, Wednesdays |

Kaggle gives about 30 free GPU hours a week; the two runs use about 11.

## Setting it up (once)

The code is all here; three free accounts connect it. Nothing is paid.

1. **Kaggle** (free GPU). Sign up at kaggle.com and **verify your phone number** (Kaggle only allows GPU and internet for verified accounts).
   Then *Settings → API → Create New Token*. It downloads `kaggle.json` with your `username` and `key`.
2. **Hugging Face** (where the model is published). Sign up at huggingface.co, then *Settings → Access Tokens → New token*, type **Write**.
3. **GitHub**: in this repository, *Settings → Secrets and variables → Actions → New repository secret*, add three secrets:
   - `KAGGLE_USERNAME`: the username from `kaggle.json`
   - `KAGGLE_KEY`: the key from `kaggle.json`
   - `HF_TOKEN`: the Hugging Face write token
4. Start the first run: *Actions → Sahil Lab Data AI · train → Run workflow* (choose 1.5b). From then on it runs by itself every week.
   *Sahil Lab Data AI · collect* checks every three hours; when a run has finished it publishes the model (if a skill graduated) and
   commits the new scorecard, and the studio starts using it.

Never put these tokens anywhere else (not in code, not in a chat). If one leaks, delete it on the site that issued it and make a new one.

Kaggle may refuse to run notebooks for a brand-new account for a while ("Your account is too new"); the schedule simply tries again.

## Training on Google Colab instead

[Open colab_train.ipynb in Colab](https://colab.research.google.com/github/sahiljangra12/sahiljangra12.github.io/blob/main/tools/sahil-lab-data-ai/colab_train.ipynb).
Choose *Runtime → Change runtime type → T4 GPU*, then *Runtime → Run all*, paste your Hugging Face write token when asked, and keep the tab
open for about four hours. It runs the same job as Kaggle (`kaggle_job.py`), then `colab_finish.py` publishes the model if it graduated and
leaves the results in `runs/<version>/` of the model's Hugging Face repository. The collector reads them from there and updates the scorecard.

## Running it by hand

```bash
pip install numpy scipy torch transformers peft accelerate
python make_data.py --out data                     # 8,000 training, 400 validation, 900 exam questions (about a minute)
python evaluate.py --model answer-key --data data --out /tmp/k.json   # the exam marks its own answer key 100%
python train.py --model 1.5b --data data --out runs/1.5b              # needs a GPU
python evaluate.py --model runs/1.5b/merged --data data --out runs/1.5b/exam.json
python check_protocol.py                          # from the repository root; needs playwright with chromium
```

`python train.py --model tiny` trains a tiny random model for a few steps on a CPU, to check the code end to end.

## Files

| File | What |
|---|---|
| `config.json` | The models, training settings and the graduation rule |
| `protocol.py` | The studio's on-device prompt, table brief and tools, in Python |
| `tables.py` | The made-up tables (training kinds and test-only kinds) |
| `make_data.py` | Questions, right tool calls and right answers |
| `train.py` | LoRA / QLoRA fine-tuning, then merging |
| `evaluate.py` | The exam, through the studio's own turn loop |
| `scorecard.py` | The graduation rule, and the studio's scorecard |
| `export_webllm.py` | Conversion to WebLLM's 4-bit format: WebLLM's own package for the base model, with the trained weights compressed into it (checked byte for byte against the official weights on GitHub) |
| `kaggle_job.py`, `requirements-train.txt` | One training run on Kaggle |
| `collect.py` | Collects a finished run (Kaggle, or Colab via Hugging Face), publishes, updates the scorecard |
| `colab_train.ipynb`, `colab_finish.py` | The same training run on Google Colab, by hand |
| `check_protocol.py` | The training protocol against the real studio, in a browser |
| `results/` | The exams of the published versions (written by the collector) |
