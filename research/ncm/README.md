# Next-Concept Modeling (NCM) research card

**Candidate:** Next-Concept Modeling (NCM)  
**Primary paper:** Kumbong et al., *Next-Concept Modeling: Fast, Parallel Coarse-to-Fine Text Generation* (2026), https://arxiv.org/abs/2610.14162  
**Official implementation:** https://github.com/HazyResearch/ncm  
**Checkpoint collection:** https://huggingface.co/collections/hazyresearch/ncm

## What NCM actually is

NCM is a text-generation architecture, not a human-readable concept bottleneck. A multiscale residual vector-quantized tokenizer represents a sequence as hierarchical discrete codes. A transformer generator predicts the hierarchy level-by-level from coarse to fine; positions within a level are predicted in parallel. It has two separate components: the tokenizer and next-concept generator. The "concept" term refers to coarse information carried by learned codes, not a manually labeled financial concept.

The upstream repository provides task-specific generation/evaluation configurations and checkpoints (including TinyStories, XSum, WMT14, Sudoku, LM1B and OpenWebText). Its results compare with diffusion-language-model baselines on those tasks; the reported speedups must not be generalized to GPT-like autoregressive models, financial generation, or FinAI's laptop.

## FinAI feasibility and integration decision

**Decision: DEFER direct integration into FinAI chat.**

- No financial-domain NCM checkpoint was found in the official task checkpoint list.
- The upstream inference code and checkpoints are optional, network/download-dependent and GPU-oriented.
- The FinAI target laptop is a Windows system with RTX 4060 Laptop GPU (8 GB VRAM); this exact hardware/configuration has not been tested with upstream NCM.
- No NCM model is bundled in FinAI. NCM must not become the default provider or be described as a trained financial model.
- The official release tree inspected exposes generation and evaluation code but no ready-to-run FinAI financial training pipeline. A finance adaptation would require an appropriate dataset, tokenizer/generator training method, resource profiling and held-out domain evaluation.

## Reproducible research plan

1. Pin an upstream commit, Python/PyTorch/CUDA versions, checkpoint and config; record hashes.
2. Run a supported upstream task first to establish a working baseline (no FinAI financial claims).
3. Profile peak VRAM, RAM, load time, generation time, and output length on the target GPU if compatible.
4. Compare the NCM output with a same-domain autoregressive baseline on identical prompts; use finance-specific factuality, task completion, citation correctness, and latency—not a single speed figure.
5. If finance training is feasible, freeze evaluation prompts/splits before training; include safety/policy tests and compare against existing FinAI providers.
6. Keep provider routing disabled until a complete reproducible financial checkpoint and evaluation demonstrate value.

## Resources and limitations

NCM inference is not part of the keyless FinAI baseline. CI does not download checkpoints, train, or run GPU benchmarks. The research card records a defer decision, not a positive benchmark result or an integration claim.
