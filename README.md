# Night Shift

Move routine agent calls from an expensive LLM to a small local model, one job at a time, and only when the evidence supports it.

1. **Log** every answer the big model gives.
2. **Hold back** about a third of inputs as an exam.
3. **Fine-tune** a small model on the rest while the agent is idle.
4. **Promote** it for a job only if the lower end of the 95% Wilson interval clears the floor, with no vetoed mistakes.
5. **Keep checking** a sample of live answers, and demote the job if agreement slips.

## Try it

Needs only Python 3. No GPU, API key or packages.

```bash
python demo.py
python test_nightshift.py
```

The demo uses synthetic alerts, hand-written rules as the "big model" and a naive Bayes classifier as the small one. It shows that the loop works, not how a real 1.5B model will score on your data.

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

## Status

- The demo and all 11 tests pass.
- `train.py` needs an NVIDIA GPU and **has not been run yet**.
- `models.py` has been tested only against a mock server.

Check your big model's terms before training on its output, and do not log personal data unmasked.
