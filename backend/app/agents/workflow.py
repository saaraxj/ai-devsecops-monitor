from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph


class InvestigationState(TypedDict):
    context: dict
    capabilities: dict
    evidence: list[dict]
    calls: list[dict]
    round: int
    limits: dict
    conclusion: dict
    awaiting_approval: bool


def build_workflow(runtime: Any):
    graph = StateGraph(InvestigationState)

    async def collect(state):
        runtime.transition(
            "collecting_evidence", "Retrieve real stored metrics and anomaly evidence"
        )
        evidence = []
        for name in ("get_session_metrics", "get_session_anomalies"):
            evidence.append(await runtime.tool(name, {}))
        return {"evidence": evidence}

    async def select(state):
        runtime.transition(
            "selecting_tools", "Gemini selects further diagnostics from prior tool results"
        )
        decision = await runtime.select(state)
        runtime.note(decision["summary"])
        return {"calls": decision["calls"], "round": state["round"] + 1}

    async def execute(state):
        runtime.transition(
            "executing_tools", "Execute only validated, authorized diagnostic requests"
        )
        evidence = list(state["evidence"])
        for call in state["calls"]:
            if runtime.remaining() <= 1:
                # Close every native call/response pair even when budget is exhausted.
                # This denial is not an executed diagnostic and cannot become evidence.
                result = {"status": "denied", "error": "tool_budget_exhausted"}
                runtime.note("Tool request skipped: diagnostic budget exhausted")
            else:
                result = await runtime.tool(call["name"], call["args"])
                evidence.append(result)
            runtime.tool_response(call, result)
        return {"evidence": evidence, "calls": []}

    async def conclude(state):
        runtime.transition(
            "analyzing", "Gemini correlates evidence into qualified hypotheses and recommendations"
        )
        conclusion = await runtime.conclude(state)
        waiting = runtime.save_conclusion(conclusion, state["evidence"])
        return {"conclusion": conclusion.model_dump(), "awaiting_approval": waiting}

    async def verify(state):
        runtime.transition("verifying", "Run a predefined evidence-integrity check")
        evidence = await runtime.tool("verify_session_integrity", {})
        runtime.complete(evidence)
        return {"evidence": [*state["evidence"], evidence]}

    graph.add_node("collect", collect)
    graph.add_node("select", select)
    graph.add_node("execute", execute)
    graph.add_node("conclude", conclude)
    graph.add_node("verify", verify)
    graph.add_edge(START, "collect")
    graph.add_edge("collect", "select")
    graph.add_conditional_edges("select", lambda state: "execute" if state["calls"] else "conclude")
    graph.add_conditional_edges(
        "execute",
        lambda state: (
            "select"
            if (state["round"] < state["limits"]["rounds"] and runtime.remaining() > 1)
            else "conclude"
        ),
    )
    graph.add_conditional_edges(
        "conclude", lambda state: END if state["awaiting_approval"] else "verify"
    )
    graph.add_edge("verify", END)
    return graph.compile()
