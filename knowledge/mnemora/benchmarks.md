# Mnemora experimental benchmark ledger

Historical reported results, pending raw-log verification. Not independently reproduced.

- November 30, 2026: retrieval corpus of 876,029 characters and 200 ground-truth questions. Chunk sizes 500, 1000, 2000, 4000 and 8000; overlap settings 0, 10, 20 and 30. One reported configuration (size 1000, overlap 30, top-k 1, 1252 chunks) achieved 100% evidence recall on that test. Overlap units and scoring require verification. Evidence recall is not answer accuracy or generalization.
- Deepnote: 17 configurations reportedly tested; raw results pending audit.
- Colab: reported Tesla T4 FP16 4096 matrix benchmark approximately 17.22 TFLOPS; CPU 2048 matrix benchmark approximately 63.16 GFLOPS; 64 MB memory copy approximately 5045 MB/s. Timing methodology requires verification.
- Android: reported Qwen2 3B Q4_0 approximately 5.30 tokens/s and Qwen2 1.5B Q4_K approximately 8.68 tokens/s on MT6833 hardware. Test settings and metric definitions require verification.

Future records should include hardware, software versions, dataset hash, configuration, repetitions, latency, memory use, scoring definitions, failures and artifact links. No theoretical speedup is presented as measured.
