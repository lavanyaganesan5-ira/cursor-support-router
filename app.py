from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from data.engineers import ENGINEERS
from data.tickets import TICKETS
from utils.router import (
    ROUTING_ALL_HANDS,
    ROUTING_EMERGENCY_STOP,
    ROUTING_URGENT_ONLY,
    fairness_score,
    load_percentage,
    route_queue,
)


APP_TITLE = "Cursor Support Router"

SENTIMENT_BADGES = {
    "Frustrated": "🔴 Frustrated",
    "Neutral": "🟡 Neutral",
    "Positive": "🟢 Positive",
}

PRIORITY_COLORS = {
    "P0": "#ef4444",
    "P1": "#f97316",
    "P2": "#facc15",
    "P3": "#22c55e",
}

SENTIMENT_COLORS = {
    "🔴 Frustrated": "#7f1d1d",
    "🟡 Neutral": "#713f12",
    "🟢 Positive": "#14532d",
}


def configure_page() -> None:
    st.set_page_config(
        page_title=APP_TITLE,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    px.defaults.template = "plotly_dark"
    st.markdown(
        """
        <style>
            .stApp {
                background: linear-gradient(135deg, #0f172a 0%, #111827 45%, #020617 100%);
                color: #e5e7eb;
            }
            [data-testid="stSidebar"] {
                background: #020617;
                border-right: 1px solid rgba(148, 163, 184, 0.18);
            }
            .hero-card {
                padding: 1.25rem 1.5rem;
                border: 1px solid rgba(148, 163, 184, 0.25);
                border-radius: 18px;
                background: rgba(15, 23, 42, 0.78);
                box-shadow: 0 16px 40px rgba(0, 0, 0, 0.25);
                margin-bottom: 1rem;
            }
            .status-pill {
                display: inline-flex;
                align-items: center;
                padding: 0.35rem 0.75rem;
                border-radius: 999px;
                font-weight: 700;
                letter-spacing: 0.02em;
                border: 1px solid rgba(255, 255, 255, 0.16);
            }
            .metric-card {
                padding: 1rem;
                border-radius: 16px;
                background: rgba(30, 41, 59, 0.76);
                border: 1px solid rgba(148, 163, 184, 0.18);
            }
            .engineer-card {
                padding: 1rem;
                border-radius: 16px;
                background: rgba(15, 23, 42, 0.78);
                border: 1px solid rgba(148, 163, 184, 0.22);
                margin-bottom: 0.8rem;
            }
            .load-track {
                width: 100%;
                height: 12px;
                border-radius: 999px;
                background: #1f2937;
                overflow: hidden;
                margin-top: 0.5rem;
            }
            .load-fill {
                height: 12px;
                border-radius: 999px;
            }
            .small-muted {
                color: #94a3b8;
                font-size: 0.9rem;
            }
            .table-scroll {
                max-height: 640px;
                overflow-y: auto;
                border: 1px solid rgba(148, 163, 184, 0.22);
                border-radius: 14px;
            }
            table.support-table {
                width: 100%;
                border-collapse: collapse;
                background: rgba(15, 23, 42, 0.72);
                font-size: 0.92rem;
            }
            table.support-table th {
                position: sticky;
                top: 0;
                z-index: 1;
                background: #0f172a;
                color: #cbd5e1;
                padding: 0.75rem;
                border-bottom: 1px solid rgba(148, 163, 184, 0.28);
                text-align: left;
            }
            table.support-table td {
                padding: 0.7rem 0.75rem;
                border-bottom: 1px solid rgba(148, 163, 184, 0.12);
                vertical-align: top;
            }
            .badge {
                display: inline-flex;
                align-items: center;
                white-space: nowrap;
                border-radius: 999px;
                padding: 0.2rem 0.55rem;
                font-size: 0.82rem;
                font-weight: 800;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def initialize_state() -> None:
    if "tickets" not in st.session_state:
        st.session_state.tickets = deepcopy(TICKETS)
    if "engineers" not in st.session_state:
        st.session_state.engineers = deepcopy(ENGINEERS)
    if "routing_mode" not in st.session_state:
        st.session_state.routing_mode = ROUTING_ALL_HANDS
    if "escalation_log" not in st.session_state:
        st.session_state.escalation_log = seed_escalations()


def seed_escalations() -> list[dict]:
    now = datetime.now()
    reasons = [
        ("CUR-1044", "P0 agent start-script blocker needs senior review"),
        ("CUR-1042", "Enterprise SSO outage risk"),
        ("CUR-1051", "Performance regression impacting remote container users"),
        ("CUR-1043", "Billing state mismatch for paid team"),
        ("CUR-1057", "SAML metadata accepted but login failing"),
        ("CUR-1058", "Usage dashboard unavailable for workspace owner"),
        ("CUR-1047", "Billing dashboard infinite loading"),
        ("CUR-1053", "Passwordless verification failing repeatedly"),
        ("CUR-1045", "Tab completion latency over SLA threshold"),
        ("CUR-1050", "Automation duplicate trigger requires audit"),
    ]
    return [
        {
            "Timestamp": (now - timedelta(minutes=index * 7)).strftime("%Y-%m-%d %H:%M:%S"),
            "Ticket ID": ticket_id,
            "Reason": reason,
        }
        for index, (ticket_id, reason) in enumerate(reasons)
    ]


def sidebar_navigation() -> str:
    st.sidebar.title(APP_TITLE)
    st.sidebar.caption("Intelligent support case routing simulator")
    return st.sidebar.radio(
        "Navigate",
        ["Live Queue Dashboard", "Engineer Workload", "Manager Controls"],
    )


def status_color(mode: str) -> str:
    if mode == ROUTING_EMERGENCY_STOP:
        return "#ef4444"
    if mode == ROUTING_URGENT_ONLY:
        return "#f59e0b"
    return "#22c55e"


def render_status_indicator() -> None:
    mode = st.session_state.routing_mode
    st.markdown(
        f"""
        <span class="status-pill" style="background:{status_color(mode)}22;color:{status_color(mode)};">
            Routing Status: {mode}
        </span>
        """,
        unsafe_allow_html=True,
    )


def ticket_dataframe() -> pd.DataFrame:
    df = pd.DataFrame(st.session_state.tickets)
    df["Sentiment"] = df["Sentiment"].map(SENTIMENT_BADGES).fillna(df["Sentiment"])
    return df[
        [
            "Ticket ID",
            "Description",
            "Category",
            "Priority",
            "Sentiment",
            "Wait Time",
            "Assigned Engineer",
            "Status",
        ]
    ]


def badge(label: str, background: str, color: str = "#ffffff") -> str:
    return (
        f'<span class="badge" style="background:{background}; color:{color};">'
        f"{escape(label)}</span>"
    )


def priority_badge(value: str) -> str:
    text_color = "#111827" if value == "P2" else "#ffffff"
    return badge(value, PRIORITY_COLORS.get(value, "#64748b"), text_color)


def sentiment_badge(value: str) -> str:
    return badge(value, SENTIMENT_COLORS.get(value, "#334155"))


def render_html_table(df: pd.DataFrame, max_height: int | None = None) -> None:
    style = f"max-height:{max_height}px;" if max_height else ""
    headers = "".join(f"<th>{escape(column)}</th>" for column in df.columns)
    rows = []

    for _, row in df.iterrows():
        cells = []
        for column in df.columns:
            value = row[column]
            if column == "Priority":
                cell = priority_badge(str(value))
            elif column == "Sentiment":
                cell = sentiment_badge(str(value))
            elif column == "Assigned Engineer" and not value:
                cell = '<span class="small-muted">Unassigned</span>'
            elif column == "Status":
                color = "#22c55e" if value == "Routed" else "#64748b"
                cell = badge(str(value), color)
            elif column == "Load %":
                load_pct = float(value)
                color = load_color(load_pct)
                cell = (
                    f"<strong>{load_pct}%</strong>"
                    '<div class="load-track">'
                    f'<div class="load-fill" style="width:{min(load_pct, 100)}%; background:{color};"></div>'
                    "</div>"
                )
            else:
                cell = escape(str(value))
            cells.append(f"<td>{cell}</td>")
        rows.append(f"<tr>{''.join(cells)}</tr>")

    st.markdown(
        f"""
        <div class="table-scroll" style="{style}">
            <table class="support-table">
                <thead><tr>{headers}</tr></thead>
                <tbody>{''.join(rows)}</tbody>
            </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_live_queue() -> None:
    st.markdown(
        """
        <div class="hero-card">
            <h1>Cursor Support Router</h1>
            <p class="small-muted">
                Live intake view for support engineering managers routing high-context Cursor customer issues.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_status_indicator()

    tickets = st.session_state.tickets
    waiting_count = sum(1 for ticket in tickets if not ticket["Assigned Engineer"])
    routed_count = len(tickets) - waiting_count
    urgent_waiting = sum(
        1
        for ticket in tickets
        if not ticket["Assigned Engineer"] and ticket["Priority"] in {"P0", "P1"}
    )

    metric_cols = st.columns(4)
    metric_cols[0].metric("Incoming Tickets", len(tickets))
    metric_cols[1].metric("Waiting", waiting_count)
    metric_cols[2].metric("Routed", routed_count)
    metric_cols[3].metric("Urgent Waiting", urgent_waiting)

    route_col, note_col = st.columns([1, 3])
    with route_col:
        if st.button("Route Ticket", type="primary", use_container_width=True):
            routed, escalations = route_queue(
                st.session_state.tickets,
                st.session_state.engineers,
                st.session_state.routing_mode,
            )
            st.session_state.escalation_log = (
                escalations + st.session_state.escalation_log
            )[:10]
            if routed:
                st.success(f"Routed {routed} ticket(s) to skill-matched engineers.")
            else:
                st.warning("No tickets were routed under the current controls.")
    with note_col:
        st.info("Routing prioritizes P0/P1 tickets, then longest wait time, while respecting skill match and capacity.")

    df = ticket_dataframe()
    render_html_table(df, max_height=640)

    priority_counts = df["Priority"].value_counts().rename_axis("Priority").reset_index(name="Tickets")
    fig = px.bar(
        priority_counts,
        x="Priority",
        y="Tickets",
        color="Priority",
        color_discrete_map=PRIORITY_COLORS,
        title="Incoming Tickets by Priority",
    )
    fig.update_layout(showlegend=False, paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True)


def engineer_dataframe() -> pd.DataFrame:
    rows = []
    for engineer in st.session_state.engineers:
        rows.append(
            {
                "Engineer Name": engineer["Engineer Name"],
                "Skill Speciality": engineer["Skill Speciality"],
                "Active Tickets": engineer["Active Tickets"],
                "Capacity": engineer["Capacity"],
                "Load %": load_percentage(engineer),
            }
        )
    return pd.DataFrame(rows)


def load_color(load_pct: float) -> str:
    if load_pct < 70:
        return "#22c55e"
    if load_pct <= 90:
        return "#facc15"
    return "#ef4444"


def render_load_bar(engineer: dict) -> None:
    load_pct = load_percentage(engineer)
    color = load_color(load_pct)
    st.markdown(
        f"""
        <div class="engineer-card">
            <strong>{engineer["Engineer Name"]}</strong>
            <div class="small-muted">{engineer["Skill Speciality"]}</div>
            <div>{engineer["Active Tickets"]} / {engineer["Capacity"]} active tickets &middot; {load_pct}% load</div>
            <div class="load-track">
                <div class="load-fill" style="width:{min(load_pct, 100)}%; background:{color};"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_engineer_workload() -> None:
    st.markdown(
        """
        <div class="hero-card">
            <h1>Engineer Workload</h1>
            <p class="small-muted">Capacity, active ticket load, and fairness across the support engineering team.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    df = engineer_dataframe()
    fairness = fairness_score(st.session_state.engineers)

    col1, col2 = st.columns([1, 2])
    with col1:
        st.metric("Fairness Score (Genie Coefficient)", f"{fairness}%")
        st.caption("100% means work is perfectly even; lower values indicate more imbalance.")
    with col2:
        fig = px.bar(
            df,
            x="Engineer Name",
            y=["Active Tickets", "Capacity"],
            barmode="group",
            title="Active Tickets vs Capacity",
        )
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", legend_title_text="")
        st.plotly_chart(fig, use_container_width=True)

    render_html_table(df)

    st.subheader("Load Progress")
    left, right = st.columns(2)
    for index, engineer in enumerate(st.session_state.engineers):
        column = left if index % 2 == 0 else right
        with column:
            render_load_bar(engineer)


def set_routing_mode(mode: str) -> None:
    st.session_state.routing_mode = mode


def render_manager_controls() -> None:
    st.markdown(
        """
        <div class="hero-card">
            <h1>Manager Controls</h1>
            <p class="small-muted">Override routing behavior during incidents, billing spikes, and queue surges.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Emergency Stop", use_container_width=True):
            set_routing_mode(ROUTING_EMERGENCY_STOP)
    with col2:
        if st.button("Urgent Only", use_container_width=True):
            set_routing_mode(ROUTING_URGENT_ONLY)
    with col3:
        if st.button("All Hands", type="primary", use_container_width=True):
            set_routing_mode(ROUTING_ALL_HANDS)

    render_status_indicator()

    mode_descriptions = {
        ROUTING_EMERGENCY_STOP: "All routing is paused until the manager resumes intake.",
        ROUTING_URGENT_ONLY: "Only P0 and P1 tickets are eligible for routing.",
        ROUTING_ALL_HANDS: "All priorities are eligible for skill-matched routing.",
    }
    st.info(mode_descriptions[st.session_state.routing_mode])

    st.subheader("Escalation Log")
    log_df = pd.DataFrame(st.session_state.escalation_log[:10])
    st.dataframe(log_df, use_container_width=True, hide_index=True)


def main() -> None:
    configure_page()
    initialize_state()
    page = sidebar_navigation()

    if page == "Live Queue Dashboard":
        render_live_queue()
    elif page == "Engineer Workload":
        render_engineer_workload()
    else:
        render_manager_controls()


if __name__ == "__main__":
    main()
