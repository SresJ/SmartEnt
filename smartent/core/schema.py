#!/usr/bin/env python3
"""
SmartEnt Core Data Schemas, State Definitions, and System Prompts
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

from typing import Dict, Any, List, Optional, TypedDict
from pydantic import BaseModel, Field, model_validator
from enum import Enum


# ---------------------------------------------------------------------------
# 1. Pydantic Structured Design Schemas
# ---------------------------------------------------------------------------

class SecurityLevel(str, Enum):
    STANDARD = "Standard"
    HIGH = "High"
    CRITICAL = "Critical"


class SystemDesignSpec(BaseModel):
    """Structured architectural specification parsed by the Architect Agent."""
    contract_name: str = Field(..., description="Target name of the Solidity smart contract")
    target_workflow: str = Field(..., description="Supply chain lifecycle stage (e.g., Fab-to-OSAT Handover)")
    roles: List[str] = Field(default_factory=list, description="Access control roles (e.g., FoundryAdmin, OSATOperator)")
    state_entities: List[str] = Field(default_factory=list, description="Primary state entities (e.g., WaferBatch, ChipLot)")
    events: List[str] = Field(default_factory=list, description="EVM log events emitted during transitions")
    puf_required: bool = Field(default=True, description="Whether PUF cryptographic verification is mandated")
    state_variables: List[Dict[str, str]] = Field(default_factory=list, description="State variables with names and types")
    functions: List[Dict[str, str]] = Field(default_factory=list, description="Contract functions with access modifiers")
    security_requirements: List[str] = Field(
        default_factory=lambda: ["Ownable", "AccessControl", "ReentrancyGuard", "PUFValidation"],
        description="Security patterns mandated for compilation"
    )


class RAGSnippet(BaseModel):
    """Context snippet retrieved from vector database for model grounding."""
    title: str
    category: str
    content: str


class BuildArtifacts(BaseModel):
    """EVM compilation output extracted from Foundry sandbox sandbox environment."""
    abi: List[Dict[str, Any]] = Field(default_factory=list)
    bytecode: str = Field(default="", description="Hex-encoded EVM creation bytecode")
    deployed_bytecode: str = Field(default="", description="Hex-encoded EVM runtime bytecode")
    compiler_version: str = Field(default="0.8.20")
    optimizer_runs: int = Field(default=200)


class SeverityLevel(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFORMATIONAL = "Informational"
    OPTIMIZATION = "Optimization"


class ScanMode(str, Enum):
    FULL = "full"
    SLITHER_ONLY = "slither_only"
    NONE = "none"


class AuditFinding(BaseModel):
    """Normalized security finding emitted by Slither, Mythril, or SemanticSpec."""
    tool: str = Field(..., description="Scanner source: Slither | Mythril | SemanticSpec | FallbackAST")
    severity: SeverityLevel = Field(..., description="Normalized severity level")
    swc_id: str = Field(default="SWC-000", description="Mapped SWC classification ID")
    check: str = Field(..., description="Detector or vulnerability check identifier")
    line_start: int = Field(default=0, ge=0, description="1-based start line in Solidity source")
    line_end: int = Field(default=0, ge=0, description="1-based end line in Solidity source")
    description: str = Field(default="", description="Raw finding message from scanner")

    @model_validator(mode="after")
    def _normalize_line_range(self) -> "AuditFinding":
        if self.line_start > 0 and self.line_end < self.line_start:
            self.line_end = self.line_start
        return self


class RepairDirective(BaseModel):
    """Filtered, actionable High/Medium repair directive for the Developer Agent."""
    tool: str
    severity: SeverityLevel
    swc_id: str = Field(default="SWC-000")
    check: str
    line_start: int = Field(default=0, ge=0)
    line_end: int = Field(default=0, ge=0)
    diagnostic_summary: str

    @model_validator(mode="after")
    def _normalize_line_range(self) -> "RepairDirective":
        if self.line_start > 0 and self.line_end < self.line_start:
            self.line_end = self.line_start
        return self


class IterationMetric(BaseModel):
    """Per-iteration latency, noise-reduction, and verification metrics."""
    iteration: int = Field(..., ge=0)
    slither_s: float = Field(default=0.0, ge=0.0)
    mythril_s: float = Field(default=0.0, ge=0.0)
    repair_s: float = Field(default=0.0, ge=0.0)
    foundry_s: float = Field(default=0.0, ge=0.0)
    raw_findings_count: int = Field(default=0, ge=0)
    filtered_findings_count: int = Field(default=0, ge=0)
    noise_reduction_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    compilation_passed: bool = False
    tests_passed: bool = False


class Module1ExportPackage(BaseModel):
    """Formal Module 1 -> Module 2 handoff package schema."""
    contract_name: str
    solidity_code: str
    design_spec: Dict[str, Any] = Field(default_factory=dict)
    build_artifacts: Optional[BuildArtifacts] = Field(default_factory=BuildArtifacts)

    @model_validator(mode="after")
    def _ensure_build_artifacts(self) -> "Module1ExportPackage":
        if self.build_artifacts is None:
            self.build_artifacts = BuildArtifacts()
        return self


# ---------------------------------------------------------------------------
# 2. State Machine Shared Graph State (TypedDict)
# ---------------------------------------------------------------------------

class SmartContractState(TypedDict, total=False):
    """Shared state passed between LangGraph state machine execution nodes."""
    user_prompt: str
    design_spec: Dict[str, Any]
    rag_snippets: List[Dict[str, Any]]
    generated_code: str
    sanitized_code: str
    compilation_passed: bool
    stdout: str
    stderr: str
    build_artifacts: Dict[str, Any]
    iteration_count: int
    history: List[Dict[str, str]]
    # Module 2: Autonomous Self-Healing Security Loop fields
    raw_findings: List[Dict[str, Any]]
    repair_directives: List[Dict[str, Any]]
    security_passed: bool
    tests_passed: bool
    test_results: Dict[str, Any]
    audit_iteration: int
    max_audit_iterations: int
    scan_mode: str
    metrics_log: List[Dict[str, Any]]
    escalated_for_manual_review: bool


def create_initial_state(
    user_prompt: str,
    scan_mode: str = ScanMode.FULL.value,
    max_audit_iterations: int = 5
) -> SmartContractState:
    """Helper to initialize graph state with clean default values."""
    validated_mode = ScanMode(scan_mode).value
    if max_audit_iterations < 1:
        raise ValueError("max_audit_iterations must be >= 1")

    return SmartContractState(
        user_prompt=user_prompt,
        design_spec={},
        rag_snippets=[],
        generated_code="",
        sanitized_code="",
        compilation_passed=False,
        stdout="",
        stderr="",
        build_artifacts={},
        iteration_count=0,
        history=[],
        raw_findings=[],
        repair_directives=[],
        security_passed=False,
        tests_passed=False,
        test_results={},
        audit_iteration=0,
        max_audit_iterations=max_audit_iterations,
        scan_mode=validated_mode,
        metrics_log=[],
        escalated_for_manual_review=False
    )


# ---------------------------------------------------------------------------
# 3. Agent System Prompts
# ---------------------------------------------------------------------------

ARCHITECT_SYSTEM_PROMPT = """You are the Lead Systems Architect for Semiconductor Provenance Smart Contracts.
Your role is to translate high-level supply chain prompts into a rigid, structured SystemDesignSpec schema.
Ensure all physical state handoffs (Foundry -> OSAT -> Assembly) require 256-bit Keccak256 PUF CRP authentication.
"""

DEVELOPER_SYSTEM_PROMPT = """You are an expert Web3 Hardware Integration Engineer.
Your task is to write production-ready, self-contained Solidity code (^0.8.20) based strictly on the provided SystemDesignSpec and RAG snippets.
Do NOT include markdown formatting or extra commentary outside the raw Solidity code block.
"""


if __name__ == "__main__":
    print("=" * 65)
    print(" SmartEnt Core - Schema Module Unit Test ")
    print("=" * 65)
    spec = SystemDesignSpec(
        contract_name="SemiconductorTracker",
        target_workflow="Fab-to-OSAT Handover",
        roles=["FoundryAdmin", "OSATOperator"]
    )
    print(f"Sample Spec Contract Name: {spec.contract_name}")
    print(f"PUF Required: {spec.puf_required}")
    print(f"Default Security Requirements: {spec.security_requirements}")
    
    st = create_initial_state("Test prompt")
    print(f"Initial State Prompt: '{st['user_prompt']}'")
    print("=" * 65)
