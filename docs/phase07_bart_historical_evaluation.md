# Historical Phase 07 BART feasibility and evaluation (superseded)

> Historical record only. BART has been replaced by Cloudflare Workers AI Clef-flash by approved decision D-004. The old runner `scripts/evaluate_classifier.py` has been removed. Do not use the BART setup instructions below for the current application. Historical results and references are retained without alteration.

## Release gate

These results document the superseded BART model only. Its evaluation runner was removed during the provider migration; the current Cloudflare instructions and evaluation status are in `ResolveLoop_implementationplans/07_AI_Hybrid_Routing.md` and `docs/phase07_clef_evaluation.md`.

## Initial environment check on 2026-12-10

- Python: 3.14.4.
- CPU: Intel Core i7-1355U, 12 logical CPUs reported.
- Available memory at the initial inspection: 1.9 GiB; free swap: 874 MiB. A later check before the feasibility run showed 3.5 GiB available.
- GPU: `nvidia-smi` is not installed, so NVIDIA GPU availability was not verified; GPU inference was not tested.
- `.venv` contains Django 5.2.20 and Pillow 13.0.0 only; neither `torch` nor `transformers` is installed.
- The Hugging Face model page describes the checkpoint as 0.4B parameters with F32 weights. That is roughly 1.6 GB for parameter weights alone, before Python, PyTorch, model runtime, and inference memory. The available memory is too close to that lower bound for a safe local evaluation.
- No hosted inference was attempted. Complaint text was not transmitted to an external service.

Technical references: [approved model card](https://huggingface.co/facebook/bart-large-mnli) and [Transformers pipeline documentation](https://huggingface.co/docs/transformers/main_classes/pipelines).

## CPU int8 feasibility test, 2026-12-10

The human approved an isolated int8 feasibility test. It used a temporary environment at `/var/tmp/resolveloop-bart-int8-venv`; the project `.venv`, application adapter and settings were not changed. `requirements-ai.txt` still has no package pins and now records the failed test result. The model cache is in the default Hugging Face cache (`~/.cache/huggingface/hub`, about 1.6 GiB).

- Hardware/runtime: Python 3.14.4; Intel Core i7-1355U; PyTorch 2.15.0+cpu; Transformers 5.27.0; bitsandbytes 0.50.2; Accelerate 1.16.0.
- Checkpoint: `facebook/bart-large-mnli`, revision `d7645e127eaf1aefc7862fd59a17a5aa8558b8ce`.
- Method: bitsandbytes 8-bit quantization on CPU, `low_cpu_mem_usage=True`, one inference process and one CPU thread. A one-case zero-shot smoke inference completed and selected IT for the synthetic Wi-Fi complaint; its score (0.799) remained below the 0.85 direct-route threshold.
- First model download took about 5 minutes. Xet transfer stalled, so the successful download used the standard Hugging Face transfer path. This was download time, not model loading time.
- Quantized 20-case result: 20 cases executed, zero inference errors, 2/10 clear cases directly routed correctly, and 4 incorrect direct routes. **Release gate failed.** See [int8 case report](phase07_ai_evaluation_int8.json).
- Quantized evaluation runtime: 55.46 seconds including 3.23 seconds to load the cached model; mean case time 2.43 seconds. Peak process RSS was 2,278,424 KiB (about 2.17 GiB).
- The unchanged full precision adapter was then evaluated with the same 20 cases and same release gate. It achieved 3/10 clear direct routes and 4 incorrect direct routes, with zero inference errors. **Release gate failed.** See [full precision case report](phase07_ai_evaluation.json).
- Full precision evaluation runtime: 32.35 seconds; peak process RSS was 1,849,308 KiB (about 1.76 GiB). Mean case time was 1.58 seconds.
- Int8 changed one decision relative to full precision: `clear-02` fell back to manual review instead of direct routing. It did not remove the four unsafe direct routes and had a higher measured peak RSS and slower average case time in this run. These measurements are specific to this host and run; they do not establish a general performance comparison.

The int8 test demonstrates that local inference can run on this 6.8 GiB system, but **int8 is not an acceptable production optimization for the current thresholds and evaluation set**. The accuracy gate also fails for the unchanged full precision model, so quantization is not the only issue. Do not lower thresholds to force the gate: that would increase unsafe direct routing. Automatic routing remains disabled, and no quantized integration or dependency change is approved by this feasibility result.

The per-case reports are actual model outputs on the approved non-sensitive evaluation set. The evaluation runner returns exit status 1 when its release gate fails; both runs completed all 20 inferences, and that exit status accurately reflects the failed gate rather than an inference crash. The original evaluation command used was:

```bash
DJANGO_SETTINGS_MODULE=config.settings HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  /var/tmp/resolveloop-bart-int8-venv/bin/python scripts/evaluate_classifier.py \
  --output /tmp/resolveloop_bart_fp32_evaluation.json
```

The int8 evaluation used the same `classify_departments()` validation and `decide_routing()` policy, injecting a CPU int8 Transformers pipeline into the adapter for the test only. Its temporary evaluation harness was not added to the application.

## Current status

- Full precision real inference and the full 20-case evaluation: **run; release gate failed**.
- CPU int8 feasibility and 20-case evaluation: **run; release gate failed**.
- Automatic routing: **disabled**. No production integration was changed.
- No hosted inference or external complaint-text transmission was used.
- Next action: keep Phase 07 blocked; review the false direct routes and the project's approved evaluation/policy with the human before any change. Do not enable automatic routing.
