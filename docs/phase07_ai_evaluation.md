# Phase 07 classifier evaluation status

## Release gate

Automatic routing stays disabled until the real 20-case evaluation has zero incorrect direct routes and correctly routes at least 8 of the 10 clear cases. The evaluation runner is `scripts/evaluate_classifier.py`; its labels and expected outcomes are recorded before inference. It uses the approved local `facebook/bart-large-mnli` model and does not substitute mock results.

## Environment check on 2026-12-10

- Python: 3.14.4.
- CPU: Intel Core i7-1355U, 12 logical CPUs reported.
- Available memory at inspection: 1.9 GiB; free swap: 874 MiB.
- GPU: `nvidia-smi` is not installed, so NVIDIA GPU availability was not verified; GPU inference was not tested.
- `.venv` contains Django 5.2.20 and Pillow 13.0.0 only; neither `torch` nor `transformers` is installed.
- The Hugging Face model page describes the checkpoint as 0.4B parameters with F32 weights. That is roughly 1.6 GB for parameter weights alone, before Python, PyTorch, model runtime, and inference memory. The available memory is too close to that lower bound for a safe local evaluation.
- No hosted inference was attempted. Complaint text was not transmitted to an external service.

Technical references: [approved model card](https://huggingface.co/facebook/bart-large-mnli) and [Transformers pipeline documentation](https://huggingface.co/docs/transformers/main_classes/pipelines).

## Actual result

- Real model inference: **not run** because of the measured memory limitation and missing AI runtime packages.
- Evaluation cases executed: **0**.
- Automatic routing: **disabled** by default and not verified.
- Mocked adapter and policy tests validate application behavior only; they are not classifier accuracy evidence.

On a suitable machine, install compatible dependencies in the project virtual environment, pin the exact versions in `requirements-ai.txt`, then run:

```bash
.venv/bin/python scripts/evaluate_classifier.py --output docs/phase07_ai_evaluation.json
```

Review every case and the report before changing `RESOLVELOOP_AUTO_ROUTE_ENABLED`. A generated report is real inference evidence only if it records successful model outputs for all 20 cases and the gate passes.
