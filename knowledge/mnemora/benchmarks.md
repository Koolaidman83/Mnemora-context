# Mnemora experimental benchmark ledger

Historical reported results, pending raw-log verification. Not independently reproduced.

- November 30, 2026: retrieval corpus of 876,029 characters and 200 ground-truth questions. Chunk sizes 500, 1000, 2000, 4000 and 8000; overlap settings 0, 10, 20 and 30. One reported configuration (size 1000, overlap 30, top-k 1, 1252 chunks) achieved 100% evidence recall on that test. Overlap units and scoring require verification. Evidence recall is not answer accuracy or generalization.
- Deepnote: 17 configurations reportedly tested; raw results pending audit.
- Colab: reported Tesla T4 FP16 4096 matrix benchmark approximately 17.22 TFLOPS; CPU 2048 matrix benchmark approximately 63.16 GFLOPS; 64 MB memory copy approximately 5045 MB/s. Timing methodology requires verification.
- Android: reported Qwen2 3B Q4_0 approximately 5.30 tokens/s and Qwen2 1.5B Q4_K approximately 8.68 tokens/s on MT6833 hardware. Test settings and metric definitions require verification.

Future records should include hardware, software versions, dataset hash, configuration, repetitions, latency, memory use, scoring definitions, failures and artifact links. No theoretical speedup is presented as measured.

## December 16, 2026 — recovered benchmark evidence

**191.878× Transwarp — LG Sunrise, Android 4.4.2/API 19, ARMv7.** Original 4,096 × 4 KiB CRC workload (16 MiB): 67,829 ms loose-object worker launch baseline versus 353.5 ms pooled median of 22 original J1024 packed persistent journal rounds. Seven-round median 349 ms (194.352×); fifteen-round median 360 ms (188.414×). The ratio is retrospective from historical primary terminal captures, not independently rerun on the original phone. It measures this end-to-end storage/dispatch architecture, not CPU or LLM inference. CRC streams matched; see private source registry for failure/recovery details. The 262 ms sequential read+CRC floor is not a measured 262× speedup.

| RLM / agentic run | Elapsed | Model calls | Verified / rejected |
|---|---:|---:|---:|
| Controlled RLM | 49.68 s | 4 | 14 / 6 |
| Agentic v1 | 54.86 s | 5 | 8 / 4 |
| Agentic v0.2 | 18.94 s | 3 | 8 / 3 |

Agentic v1 → v0.2: 2.897× elapsed-time ratio; prompt/output tokens 1,226/299 → 621/57; two cache hits and 11 MCP calls in v0.2. Historical runs, not a matched accuracy-controlled speedup. Controlled and agentic evidence counts differ. The founder's earlier **20× and 44× RLM** figures are preserved as historical reported results pending recovery of the original paired measurements. No multiplication with Transwarp is justified.

**Deepnote:** recovered 200-test synthetic benchmark: retrieval chunk 500, overlap setting 10, top-k 1, 100% evidence recall; 32 MiB synthetic Transwarp profile 521.69 MB/s, 256 KiB blocks, four workers, prefetch eight, zlib level 1, integrity true. This is distinct from the Colab retrieval sweep above.

**Next experiment:** Transwarp journal + controlled RLM + agentic RAG + MCP + layer/weight swapping, in Colab. Compare matched resident versus CPU/disk offload and read-ahead; measure end-to-end time, quality, memory, I/O, integrity, and recovery. Exact originals privately retained. Syntax and isolated fixture checks completed; live model, MCP and combined throughput not yet tested. No theoretical combined number is recorded as an observed result.

[Public master catalog](https://koolaidman83.github.io/Mnemora-context/knowledge/mnemora/master-catalog.json) — stable IDs 100.001–600.001, tags, conditions and evidence status. Private corpus, originals and source links are deliberately excluded.
