
"""Main Streamlit entry point for the AI-Assisted Painted Component Quality Inspection Frontend."""

from __future__ import annotations

import html
import streamlit as st

from frontend.dashboard import render_dashboard
from frontend.demo_data import (
    PAGES,
    compute_dashboard_metrics,
    init_session_state,
    navigate_to,
    refresh_history,
)
from frontend.history import render_history_page
from frontend.inspection import render_inspection_page
from frontend.review import render_review_page
from frontend.styles import inject_custom_css
from frontend.upload import render_upload_page


st.set_page_config(
    page_title="CoatGuard AI • Painted Component Quality Inspection",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _render_sidebar() -> str:
    """Render the sidebar and return the active page name."""

    current_page = st.session_state.get("current_page", "Dashboard")
    metrics = compute_dashboard_metrics()
    active_rec = st.session_state.get("active_inspection") or {}
    active_cid = active_rec.get("component_id", "—")
    backend_ok = not st.session_state.get("backend_error")
    backend_label = "ONLINE" if backend_ok else "OFFLINE"
    backend_color = "#4ADE80" if backend_ok else "#F87171"

    with st.sidebar:
        st.markdown(
            """
            <div class="cg-sidebar-brand">
                <div class="cg-brand-row">
                    <div class="cg-brand-icon">CG</div>
                    <div>
                        <div class="cg-brand-title">CoatGuard AI</div>
                        <div class="cg-brand-sub">Painted Component QA Console</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="cg-nav-label">Inspection Workspace</div>',
            unsafe_allow_html=True,
        )

        for page_name, icon in PAGES:
            is_active = current_page == page_name
            label = f"{icon}  {page_name}"

            if page_name == "Human Review" and metrics["pending"] > 0:
                label = f"{icon}  {page_name} ({metrics['pending']})"

            if st.button(
                label,
                key=f"nav_{page_name}",
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                navigate_to(page_name)
                st.rerun()

        st.markdown("---")

        st.markdown(
            '<div class="cg-nav-label">Session Telemetry</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            f"""
            <div class="cg-sidebar-status">
                <div class="cg-sidebar-status-row">
                    <span class="cg-sidebar-status-key">Backend</span>
                    <span class="cg-sidebar-status-val"
                          style="color:{backend_color} !important;">
                        {backend_label}
                    </span>
                </div>
                <div class="cg-sidebar-status-row">
                    <span class="cg-sidebar-status-key">Active Part</span>
                    <span class="cg-sidebar-status-val">
                        {html.escape(str(active_cid))}
                    </span>
                </div>
                <div class="cg-sidebar-status-row">
                    <span class="cg-sidebar-status-key">Pending Reviews</span>
                    <span class="cg-sidebar-status-val"
                          style="color:#FBBF24 !important;">
                        {metrics['pending']}
                    </span>
                </div>
                <div class="cg-sidebar-status-row">
                    <span class="cg-sidebar-status-key">Total Records</span>
                    <span class="cg-sidebar-status-val">
                        {metrics['total']}
                    </span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            """
            <div style='font-size:0.72rem;color:#64748B;
                        margin-top:0.85rem;line-height:1.4;'>
                AI model: not trained yet. No AI predictions are shown
                until a model is trained on enough real labelled images.
            </div>
            """,
            unsafe_allow_html=True,
        )

    return st.session_state.get("current_page", "Dashboard")


def main() -> None:
    """Initialize state, apply styling, and route to the selected page."""

    inject_custom_css()
    init_session_state()
    refresh_history()

    page = _render_sidebar()

    if st.session_state.get("backend_error"):
        st.error(
            f"Backend is not reachable: {st.session_state['backend_error']}"
        )

    routes = {
        "Dashboard": render_dashboard,
        "Image Upload": render_upload_page,
        "Inspection & Findings": render_inspection_page,
        "Human Review": render_review_page,
        "Inspection History": render_history_page,
    }

    renderer = routes.get(page, render_dashboard)
    renderer()


if __name__ == "__main__":
    main()
