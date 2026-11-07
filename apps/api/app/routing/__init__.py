"""Distributed routing (Phase 5).

Public surface: the routing engine (``decide_upload_target``,
``get_routing_rules``, ``set_routing_rules``) and its decision value
objects. See ``engine.py`` for the rules — one file = one provider,
no automatic replication, unknown capacity is never unlimited.
"""

from __future__ import annotations

from .engine import (
    CandidateAssessment,
    RoutingDecision,
    decide_upload_target,
    get_routing_rules,
    set_routing_rules,
)

__all__ = [
    "CandidateAssessment",
    "RoutingDecision",
    "decide_upload_target",
    "get_routing_rules",
    "set_routing_rules",
]
