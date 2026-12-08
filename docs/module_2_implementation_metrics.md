# AutoSmart – Module 2: Autonomous Self-Healing Security Loop
**Implementation Blueprint & Performance Evaluation Metrics**

---

## 1. Overview
While **Module 1** guarantees that AI-generated Solidity smart contracts compile cleanly in Foundry and anchor stabilized PUF hashes, compilation alone does not guarantee on-chain security. **Module 2** introduces an autonomous, closed-loop auditing and refactoring layer. By integrating static analysis (**Slither**) and symbolic execution (**Mythril**) into a cyclic **LangGraph** state machine, the framework detects vulnerabilities, strips out scanner noise, and iteratively patches its own code until zero critical defects remain.

---

## 2. Architecture & Tech Stack
* **Static Analysis (AST):** `Slither` (Python) for rapid detection of syntax-level and structural vulnerabilities (e.g., reentrancy, unprotected access controls).
* **Symbolic Execution (Bytecode):** `Mythril` for deep EVM bytecode path exploration to catch complex logical flaws.
* **Cyclic Orchestration:** `LangGraph` utilizing cyclic edges to route failed security audits back to the Developer Agent.
* **Diagnostic Parser:** Custom `Python` (`re` & `json`) scripts to filter false positives and extract High/Medium severity issues with exact line-number offsets.
* **Local Inference Engine:** `Ollama` serving `DeepSeek-Coder` locally (100% data sovereignty, zero cloud APIs).
* **Verification Sandbox:** Ephemeral `Docker` containers running `Foundry` (`forge build` and `forge test`) to verify compilation and functional preservation after every patch.

---

## 3. Execution Workflow
1. **Artifact Ingestion:** Receives the compiled `.sol` file and bytecode from Module 1.
2. **Dual-Scanner Audit:**
   * Runs **Slither** first (fast-fail) to catch immediate AST vulnerabilities.
   * Runs **Mythril** (with a strict timeout, e.g., 60s–120s) for deep symbolic execution.
3. **Differential Diagnostic Parsing:** Discards informational/style warnings and formats High/Medium findings into a concise, line-referenced JSON repair prompt.
4. **Autonomous Refactoring:** Routes the repair prompt back to the **Developer Agent** (`DeepSeek-Coder`) via LangGraph to generate a targeted code patch.
5. **Regression Verification:** Re-compiles the patched contract in **Foundry** (`forge build`) and runs PUF provenance unit tests (`forge test`) to ensure the AI did not break core functionality.
6. **Exit Condition:** The loop terminates when **0 High/Medium defects** are reported (ready for Sepolia deployment) or when the maximum iteration cap ($k_{max} = 5$) is reached.

---

## 4. Evaluation Dataset
To benchmark Module 2 rigorously, evaluate the pipeline across **20–30 smart contracts**:
* **Standard Benchmark (50%):** Vulnerable contracts sampled from the **SmartBugs** dataset covering common SWC categories.
* **Domain-Specific (50%):** AutoSmart Module 1 PUF-anchored semiconductor provenance contracts (including variants with injected access-control and state-mutation bugs).

---

## 5. Performance Metrics Framework

> **Note on Training Time:** Because AutoSmart uses a pre-trained local model via Ollama + RAG without fine-tuning, **Training Time = 0 seconds**. Highlight this as an architectural advantage (zero GPU training overhead).

### 5.1 Self-Heal Accuracy (Remediation Rate)
Measures the system's ability to eliminate real vulnerabilities, broken down by Smart Contract Weakness Classification (SWC):
* **Defect Reduction Rate:**
  $$\text{Remediation Rate} = \frac{\text{Defects}_{\text{pre}} - \text{Defects}_{\text{post}}}{\text{Defects}_{\text{pre}}} \times 100\%$$
* **Pass@k Repair Rate:** Percentage of contracts reaching 0 High/Medium defects on **Iteration 1** (`Pass@1`) vs. within **Iteration 3** (`Pass@3`).

| SWC Category | Vulnerability Type | Pre-Heal Count | Post-Heal Count | Remediation Rate (%) |
| :--- | :--- | :---: | :---: | :---: |
| `SWC-107` | Reentrancy | -- | -- | -- |
| `SWC-105` | Unprotected Ether / Access Control | -- | -- | -- |
| `SWC-104` | Unchecked Call Return Value | -- | -- | -- |
| `SWC-101` | Integer Overflow / Underflow | -- | -- | -- |
| **Total** | **All High/Medium Defects** | **--** | **--** | **--%** |

### 5.2 Functional & Compilation Preservation
Ensures the LLM does not "cheat" by deleting vulnerable functions or introducing syntax errors:
* **Post-Heal Compilation Rate (`forge build`):** Percentage of healed contracts that compile with Exit Code 0.
* **Unit Test Preservation (`forge test`):** Percentage of healed contracts that still pass all PUF hash verification and supply chain handover unit tests.

### 5.3 Pipeline Latency Breakdown (Inference & Audit Time)
Tracks wall-clock execution time per repair iteration to identify bottlenecks:

| Pipeline Stage | Tool / Component | Avg. Latency (s) | Share of Total (%) |
| :--- | :--- | :---: | :---: |
| Static Analysis | Slither (AST) | -- | -- |
| Symbolic Execution | Mythril (EVM Bytecode) | -- | -- |
| AI Refactoring | Ollama (`DeepSeek-Coder`) | -- | -- |
| Re-Compilation & Tests | Foundry (`forge`) | -- | -- |
| **Total per Iteration** | **End-to-End Cycle** | **--** | **100%** |

### 5.4 LangGraph Convergence & Parser Efficiency
* **Average Iterations to Convergence:** Mean number of repair loops required to achieve 0 High/Medium defects.
* **Non-Convergence (Timeout) Rate:** Percentage of contracts hitting the max iteration cap ($k_{max} = 5$) without full remediation.
* **Diagnostic Parser Noise Reduction:** Percentage of low-severity/informational scanner warnings stripped out before entering the LLM context window (demonstrating prompt token savings).

### 5.5 Ablation / Baseline Comparison
Compares the full Module 2 pipeline against Module 1 alone and a Slither-only loop:

| Configuration | Compiles (`forge`) | 0 High/Med Bugs | Unit Tests Pass | Avg. Total Time (s) |
| :--- | :---: | :---: | :---: | :---: |
| **Module 1 Only** (No Auditor) | --% | --% | --% | -- |
| **Module 2 (Slither-Only Loop)** | --% | --% | --% | -- |
| **AutoSmart Full (Slither + Mythril)** | --% | --% | --% | -- |