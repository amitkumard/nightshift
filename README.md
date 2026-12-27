![Stop paying big-model prices for small jobs](docs/banner.png)

# nightshift

[![tests](https://github.com/amitkumard/nightshift/actions/workflows/tests.yml/badge.svg)](https://github.com/amitkumard/nightshift/actions/workflows/tests.yml)
[![licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

Most agents send every call to one expensive LLM, even when it is the same narrow question for the thousandth time. `nightshift` logs those answers, trains a small local model on them while your agent is idle, and hands over **one job at a time, only when the evidence says it is ready**. If quality slips, the job goes back automatically.

**[Read the 15-page guide (PDF)](docs/Night-Shift-LLM-Guide.pdf)** · [Try it in 30 seconds](#try-it-in-30-seconds) · [Use real models](#use-real-models)

## Why not just promote at 90%?

Because a small test can fool you. 18 out of 20 is 90%, but the true accuracy could plausibly be 70%. `nightshift` uses the lower end of the 95% Wilson interval instead:

| Exam result | Raw score | What you can defend | At a 90% floor |
|---|---|---|---|
| 18 of 20 | 90% | 69.9% | Wait |
| 34 of 34 | 100% | 89.8% | Wait |
| 35 of 35 | 100% | 90.1% | Promote |
| 184 of 200 | 92% | 87.4% | Wait |
| 465 of 500 | 93% | 90.4% | Promote |

It also lets you name the mistakes you cannot accept. One of those blocks promotion, whatever the score.

## Try it in 30 seconds

You need Python 3.10 or later. No GPU, API key or packages.

```bash
git clone https://github.com/amitkumard/nightshift
cd nightshift
python demo.py
```

```text
Day 2: 240 calls, 0% served by the small model
  job            exam    raw  lower  veto  result
  triage      30/36      83%    68%     0  not promoted
  severity    28/30      93%    79%     2  not promoted
  next_step   23/30      77%    59%     0  not promoted
Day 3: 900 calls, 0% served by the small model
  job            exam    raw  lower  veto  result
  triage     142/142    100%    97%     0  PROMOTED
  severity   132/132    100%    97%     0  PROMOTED
  next_step   94/124     76%    68%     0  not promoted
Day 4: 1000 calls, 68% served by the small model
Drift: 'severity' taken back after 424 calls
```

- **Day 2:** `severity` scored 93%. A plain 90% rule would have shipped it, along with two high-impact alerts marked "low".
- **Day 3:** two jobs earn their place. `next_step` never does, and stays on the big model.
- **Day 4:** the rules change without warning. Live checks notice, and the job is taken back.

> The demo uses synthetic alerts and stand-in models: hand-written rules play the big model, and a naive Bayes classifier that really learns plays the small one. It shows that the loop works, not how a 1.5B model will score on your data.

## How it works

![The day and night loop](docs/loop.png)

1. **Log** every answer the big model gives.
2. **Hold back** about a third of inputs as an exam. Near-duplicates always land on the same side.
3. **Fine-tune** a small model on the rest while the agent is idle. Training stops when a request arrives.
4. **Promote** it for a job only if it clears the floor, makes no vetoed mistake and is no worse than the version already serving.
5. **Keep checking** a sample of live answers, and demote the job if agreement slips.

If the small model times out, crashes or returns an invalid answer, the big model answers instead.

## Use real models

The big model can be any OpenAI-compatible endpoint that supports JSON schema output. The small one runs in [Ollama](https://ollama.com).

1. Describe your jobs in `jobs.py`:

   ```python
   Job("severity", "Rate the business impact of this alert.", "severity",
       ("low", "high"), floor=0.90, never=(("high", "low"),))
   ```

2. Route calls through it, and let the log fill up:

   ```python
   from jobs import JOBS
   from models import student, teacher
   from router import Router
   from store import Store

   agent = Router(Store(), JOBS, teacher, student)
   agent.ask("severity", "table=orders :: access denied on read")
   ```

   Set `TEACHER_URL`, `TEACHER_MODEL` and `TEACHER_KEY` first.

3. Train and load the small model (needs an NVIDIA GPU and `pip install unsloth`):

   ```bash
   python export.py train.jsonl
   python train.py train.jsonl v1
   # from the folder where Unsloth wrote the Modelfile:
   ollama create nightshift:v1 -f Modelfile
   ```

4. Run the exam:

   ```python
   from night import grade_and_promote
   print(grade_and_promote(Store(), JOBS, student, "v1"))
   ```

The [guide](docs/Night-Shift-LLM-Guide.pdf) covers each step, a savings formula and troubleshooting.

## Files

| File | Purpose |
|---|---|
| `jobs.py` | Jobs, allowed answers, accuracy floors and vetoes |
| `store.py` | SQLite log and train/exam split |
| `gate.py` | The exam |
| `router.py` | Routing, fallback, live checks and demotion |
| `night.py` | Idle training and promotion |
| `models.py` | OpenAI-compatible and Ollama back ends |
| `export.py`, `train.py` | Training data export and QLoRA fine-tuning |

## What is tested, and what is not

- [x] The full loop with stand-in models, plus 11 tests: fallback, drift, vetoes, interrupted training and exam leakage
- [ ] `train.py` on a GPU
- [ ] `models.py` against live endpoints (so far, only a mock server)
- [ ] Accuracy and cost figures from a real workload

**Have a GPU?** Results from a real run, good or bad, are the most useful contribution. Please [open an issue](https://github.com/amitkumard/nightshift/issues/new) with your model, job and exam scores.

## Before you use it on real data

- Check that your big model's terms allow training on its output.
- Mask personal data before logging it.
- Agreement with the big model is not the same as being right, so have a person label some exam rows.

---

Built by **Amit Kumar D**. If this is useful, a ⭐ helps others find it. [MIT licence](LICENSE).
