"""Routing utilities for the Cursor Support Router demo."""

from __future__ import annotations

from datetime import datetime
from typing import Iterable


CATEGORY_SKILL_MAP = {
    "Authentication issues": "Auth",
    "Billing": "Billing",
    "Agent/Automation bugs": "Senior Engineering",
    "Performance": "Platform",
    "General/How-to": "General",
}

PRIORITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
URGENT_PRIORITIES = {"P0", "P1"}

ROUTING_EMERGENCY_STOP = "Emergency Stop"
ROUTING_URGENT_ONLY = "Urgent Only"
ROUTING_ALL_HANDS = "All Hands"


def wait_minutes(wait_time: str) -> int:
    """Convert compact wait labels such as '42m' into minutes."""
    try:
        return int(str(wait_time).lower().replace("m", "").strip())
    except ValueError:
        return 0


def load_percentage(engineer: dict) -> float:
    """Return an engineer's workload as a percentage of capacity."""
    capacity = engineer.get("Capacity", 0)
    if not capacity:
        return 0.0
    return round((engineer.get("Active Tickets", 0) / capacity) * 100, 1)


def fairness_score(engineers: Iterable[dict]) -> float:
    """Return a 0-100 score where 100 means the ticket load is perfectly even."""
    loads = [engineer.get("Active Tickets", 0) for engineer in engineers]
    if not loads or sum(loads) == 0:
        return 100.0

    mean_load = sum(loads) / len(loads)
    difference_sum = sum(abs(left - right) for left in loads for right in loads)
    gini = difference_sum / (2 * len(loads) ** 2 * mean_load)
    return round((1 - gini) * 100, 1)


def can_route_priority(priority: str, routing_mode: str) -> bool:
    """Check whether a priority is eligible under the current manager mode."""
    if routing_mode == ROUTING_EMERGENCY_STOP:
        return False
    if routing_mode == ROUTING_URGENT_ONLY:
        return priority in URGENT_PRIORITIES
    return True


def required_skill(category: str) -> str:
    """Resolve the primary skill needed for a ticket category."""
    return CATEGORY_SKILL_MAP.get(category, "General")


def eligible_engineers(ticket: dict, engineers: list[dict]) -> list[dict]:
    """Return capacity-available engineers who can handle a ticket's category."""
    required = required_skill(ticket.get("Category", "General/How-to"))
    if required == "General":
        candidates = engineers
    else:
        candidates = [
            engineer
            for engineer in engineers
            if required in engineer.get("Skills", [])
            or ticket.get("Category") in engineer.get("Skills", [])
        ]

    return [
        engineer
        for engineer in candidates
        if engineer.get("Active Tickets", 0) < engineer.get("Capacity", 0)
    ]


def select_engineer(ticket: dict, engineers: list[dict]) -> dict | None:
    """Pick the best available engineer by skill match and current load."""
    candidates = eligible_engineers(ticket, engineers)
    if not candidates:
        return None

    return sorted(
        candidates,
        key=lambda engineer: (
            load_percentage(engineer),
            engineer.get("Active Tickets", 0),
            engineer.get("Engineer Name", ""),
        ),
    )[0]


def route_ticket(ticket: dict, engineers: list[dict], routing_mode: str) -> tuple[bool, str | None]:
    """Assign a single ticket if it is waiting and eligible for the current mode."""
    if ticket.get("Assigned Engineer"):
        return False, None

    if not can_route_priority(ticket.get("Priority", "P3"), routing_mode):
        return False, "Paused by routing mode"

    engineer = select_engineer(ticket, engineers)
    if not engineer:
        return False, "No available skill-matched capacity"

    ticket["Assigned Engineer"] = engineer["Engineer Name"]
    ticket["Status"] = "Routed"
    engineer["Active Tickets"] += 1
    return True, None


def route_queue(tickets: list[dict], engineers: list[dict], routing_mode: str) -> tuple[int, list[dict]]:
    """Route all eligible waiting tickets and return routing count plus escalations."""
    routed_count = 0
    escalations = []

    sorted_tickets = sorted(
        tickets,
        key=lambda ticket: (
            PRIORITY_ORDER.get(ticket.get("Priority", "P3"), 99),
            -wait_minutes(ticket.get("Wait Time", "0m")),
        ),
    )

    for ticket in sorted_tickets:
        if ticket.get("Assigned Engineer"):
            continue

        routed, reason = route_ticket(ticket, engineers, routing_mode)
        if routed:
            routed_count += 1
            if ticket.get("Priority") == "P0":
                escalations.append(
                    build_escalation(
                        ticket["Ticket ID"],
                        "P0 routed with manager visibility",
                    )
                )
        elif reason and ticket.get("Priority") in URGENT_PRIORITIES:
            escalations.append(build_escalation(ticket["Ticket ID"], reason))

    return routed_count, escalations


def build_escalation(ticket_id: str, reason: str) -> dict:
    """Create a manager-facing escalation log entry."""
    return {
        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Ticket ID": ticket_id,
        "Reason": reason,
    }
