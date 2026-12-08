#!/usr/bin/env python3
"""
SmartEnt State Machine Graph Orchestrator Module
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

from typing import Dict, Any, Callable

try:
    from smartent.core.schema import SmartContractState, create_initial_state
    from smartent.agents.graph_nodes import (
        architect_node,
        rag_retriever_node,
        developer_node,
        regex_sanitizer_node,
        sandbox_compilation_node
    )
except ImportError:
    from schema import SmartContractState, create_initial_state
    from graph_nodes import (
        architect_node,
        rag_retriever_node,
        developer_node,
        regex_sanitizer_node,
        sandbox_compilation_node
    )

# Attempt importing official langgraph library; fall back to custom GraphRunner if absent
try:
    from langgraph.graph import StateGraph, START, END
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False


class FallbackStateGraphRunner:
    """
    Deterministic State Machine Runner mirroring LangGraph's API interface
    for environments where `langgraph` package is not installed.
    """
    def __init__(self):
        self.nodes: Dict[str, Callable[[SmartContractState], SmartContractState]] = {}
        self.execution_order = []

    def add_node(self, name: str, node_func: Callable[[SmartContractState], SmartContractState]):
        self.nodes[name] = node_func
        self.execution_order.append(name)

    def invoke(self, state: SmartContractState) -> SmartContractState:
        current_state = state
        for node_name in self.execution_order:
            node_func = self.nodes[node_name]
            current_state = node_func(current_state)
        return current_state


def build_orchestration_graph():
    """
    Builds and compiles the Multi-Agent State Machine Graph:
    START -> Architect Node -> RAG Retriever Node -> Developer Node -> Regex Sanitizer Node -> Foundry Sandbox Node -> END.
    """
    if LANGGRAPH_AVAILABLE:
        workflow = StateGraph(SmartContractState)
        
        # Add Nodes
        workflow.add_node("architect", architect_node)
        workflow.add_node("rag_retriever", rag_retriever_node)
        workflow.add_node("developer", developer_node)
        workflow.add_node("regex_sanitizer", regex_sanitizer_node)
        workflow.add_node("sandbox_compilation", sandbox_compilation_node)
        
        # Add Edges
        workflow.add_edge(START, "architect")
        workflow.add_edge("architect", "rag_retriever")
        workflow.add_edge("rag_retriever", "developer")
        workflow.add_edge("developer", "regex_sanitizer")
        workflow.add_edge("regex_sanitizer", "sandbox_compilation")
        workflow.add_edge("sandbox_compilation", END)
        
        return workflow.compile()
    else:
        # Fallback runner with exact same API signature
        runner = FallbackStateGraphRunner()
        runner.add_node("architect", architect_node)
        runner.add_node("rag_retriever", rag_retriever_node)
        runner.add_node("developer", developer_node)
        runner.add_node("regex_sanitizer", regex_sanitizer_node)
        runner.add_node("sandbox_compilation", sandbox_compilation_node)
        return runner


if __name__ == "__main__":
    print("=" * 65)
    print(" SmartEnt - LangGraph Orchestrator Test ")
    print("=" * 65)
    print(f"Native LangGraph Installed: {LANGGRAPH_AVAILABLE}")
    
    app = build_orchestration_graph()
    prompt = "Design an access-controlled contract transferring chip ownership from foundry to testing facility, requiring a PUF hash sign-off."
    initial_state = create_initial_state(prompt)
    
    final_state = app.invoke(initial_state)
    
    print(f"\n[✓] State Machine Execution Finished!")
    print(f"    Contract Name:      {final_state['design_spec']['contract_name']}")
    print(f"    Compilation Passed: {final_state['compilation_passed']}")
    print(f"    History Trace Log:  {len(final_state['history'])} steps")
    for idx, trace in enumerate(final_state['history'], 1):
        print(f"      Step {idx} [{trace['node']}]: {trace['action']}")
    print("=" * 65)
