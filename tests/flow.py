"""Walks the same node and edge tables that LangGraph is built from, so tests run without it."""
from core import graph
from core.state import merge_by_id


def run(question, role="analyst", offline=True, evidence=None):
    state = {"question": question, "role": role, "evidence": evidence or []}
    frontier, joined = ["t17_front_door"], set()
    for _ in range(60):
        if not frontier:
            return state
        updates = [graph.guarded(name, offline)(dict(state)) for name in frontier]
        for update in updates:
            for key, value in update.items():
                if key == "evidence":
                    state[key] = merge_by_id(state.get(key), value)
                elif key == "trace":
                    state[key] = state.get(key, []) + value
                else:
                    state[key] = value
        following = []
        for name in frontier:
            if name == "t17_front_door" and graph.route_front_door(state) != "end":
                following.append("t12_planner")
            if name == "t14_conflicts":
                following.append(graph.evidence_gate(state))
            following += [t for s, t in graph.EDGES if s == name]
            if name in graph.JOIN[0]:
                joined.add(name)
                if joined == set(graph.JOIN[0]):
                    following.append(graph.JOIN[1])
        frontier = list(dict.fromkeys(following))
    raise AssertionError("graph did not finish")
