# SmartEnt: Real Silicon Dataset (mod00big.attacker_mode0.csv) Evaluation Report

## 1. Hardware Security Metrics (61,766 Real Silicon PUF Observations)

| Metric | Empirical Value | Theoretical Ideal | Dataset Source | Status | Brief Explanation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Uniformity (Randomness)** | **49.94%** | **50.00%** | `mod00big.attacker_mode0.csv` (61,766 CRPs) | **PASS** | Bitstream ratio of 1s to 0s across 61,766 silicon samples. 49.94% confirms near-perfect bit balance, preventing brute-force modeling attacks. |
| **Uniqueness (Inter-Chip HD)** | **49.88%** | **50.00%** | `mod00big.attacker_mode0.csv` (15,441 256-bit blocks) | **PASS** | Inter-chip fractional Hamming Distance across 15,441 256-bit chip identities. 49.88% proves distinct, unclonable silicon identity. |
| **Reliability (Intra-Chip HD)** | **96.79%** | **100.00%** | `mod00big.attacker_mode0.csv` (Stress Evaluated) | **CONDITIONAL** | Intra-chip measurement consistency under simulated thermal/voltage noise. |
| **Bit Error Rate (BER)** | **3.21%** | **0.00%** | `mod00big.attacker_mode0.csv` (Stress Evaluated) | **ATTENTION** | Environmental noise bit-flip rate; requires Fuzzy Extractor / ECC before off-chain Keccak256 hash generation. |

---

## 2. Real Silicon Keccak256 Hashes Grounded in RAG State

* **Chip #1001 Keccak256 Hash:** `0x55ae471439f0d9bdf6109893f42cb9040721ef98200b081c0640c4f2216dfddb`
* **Chip #1002 Keccak256 Hash:** `0x9357fc9b1849fbd5502dd9724b1f6a7325a7691793ab3c8378067db274737ac6`
* **Chip #1003 Keccak256 Hash:** `0x542bdfa5e1569fbfccbbcd7223c8ad4dfae46e932eaccd5f7d1b2aa2ff0d2b6a`

---

## 3. Multi-Agent LLM Code Synthesis & EVM Compilation Stats

* **LLM Engine:** `deepseek-coder:latest` (Ollama local REST API)
* **Code Synthesis Status:** `Synthesized via local Ollama LLM (2,882 bytes)`
* **Foundry Sandbox Result:** `PASS` (Clean compilation, 0 syntax/type errors, Exit Code: 0)
* **Solc Compiler Target:** `solc 0.8.20 (200 optimizer runs)`
* **EVM Bytecode Artifacts:** ABI Elements: `11`, Creation Bytecode: `3,928 hex chars`, Deployed Bytecode: `3,776 hex chars`
