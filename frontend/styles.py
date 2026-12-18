"""Shared industrial styling, CSS tokens, and reusable UI components."""

from __future__ import annotations

import html
import streamlit as st

INDUSTRIAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --navy-950: #080F1E;
    --navy-900: #0F172A;
    --navy-800: #1E293B;
    --navy-700: #334155;
    --slate-50: #F8FAFC;
    --slate-100: #F1F5F9;
    --slate-200: #E2E8F0;
    --slate-300: #CBD5E1;
    --slate-500: #64748B;
    --slate-600: #475569;
    --slate-800: #1E293B;
    --slate-900: #0F172A;
    --blue-600: #2563EB;
    --blue-700: #1D4ED8;
    --blue-100: #DBEAFE;
    --blue-50: #EFF6FF;
}

/* Global Typography & App Canvas */
html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.stApp {
    background-color: #F8FAFC;
    color: var(--slate-900);
}

/* Main Content Container */
.main .block-container {
    padding-top: 1.15rem;
    padding-bottom: 2.25rem;
    padding-left: 1.65rem;
    padding-right: 1.65rem;
    max-width: 1400px;
}

/* Dark Navy Sidebar */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #091122 0%, #0F1B33 100%);
    border-right: 1px solid #1E293B;
}

[data-testid="stSidebar"] * {
    color: #E2E8F0;
}

[data-testid="stSidebar"] hr {
    border-color: rgba(148, 163, 184, 0.2);
    margin: 0.7rem 0;
}

/* Sidebar Brand Block */
.cg-sidebar-brand {
    padding: 0.25rem 0.2rem 0.55rem 0.2rem;
}

.cg-brand-row {
    display: flex;
    align-items: center;
    gap: 0.65rem;
}

.cg-brand-icon {
    width: 34px;
    height: 34px;
    border-radius: 8px;
    background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 0.92rem;
    color: #FFFFFF !important;
    box-shadow: 0 3px 10px rgba(37, 99, 235, 0.32);
    flex-shrink: 0;
}

.cg-brand-title {
    font-size: 0.98rem;
    font-weight: 700;
    color: #FFFFFF !important;
    line-height: 1.2;
    letter-spacing: -0.01em;
}

.cg-brand-sub {
    font-size: 0.7rem;
    color: #94A3B8 !important;
    margin-top: 2px;
}

.cg-nav-label {
    font-size: 0.66rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #64748B !important;
    margin: 0.35rem 0 0.4rem 0.2rem;
}

/* Sidebar Navigation Buttons */
[data-testid="stSidebar"] .stButton > button {
    width: 100%;
    justify-content: flex-start;
    text-align: left;
    border-radius: 7px;
    padding: 0.48rem 0.75rem;
    font-size: 0.84rem;
    font-weight: 500;
    transition: all 0.14s ease;
    margin-bottom: 0.1rem;
}

[data-testid="stSidebar"] .stButton > button[kind="secondary"] {
    background-color: transparent;
    border: 1px solid transparent;
    color: #CBD5E1 !important;
}

[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
    background-color: rgba(30, 41, 59, 0.85);
    border-color: rgba(148, 163, 184, 0.2);
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background-color: #2563EB;
    border: 1px solid #2563EB;
    color: #FFFFFF !important;
    font-weight: 600;
}

/* Sidebar Footer Status Card */
.cg-sidebar-status {
    background: rgba(15, 23, 42, 0.75);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 8px;
    padding: 0.65rem 0.75rem;
    font-size: 0.75rem;
}

.cg-sidebar-status-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.18rem 0;
}

.cg-sidebar-status-key {
    color: #94A3B8 !important;
}

.cg-sidebar-status-val {
    color: #F8FAFC !important;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
}

/* Main Action Buttons */
.main .stButton > button[kind="primary"] {
    background-color: #2563EB;
    border-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
    border-radius: 7px;
    padding: 0.42rem 0.95rem;
    font-size: 0.84rem;
}

.main .stButton > button[kind="primary"]:hover {
    background-color: #1D4ED8;
    border-color: #1D4ED8;
}

.main .stButton > button[kind="secondary"] {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    color: #1E293B;
    font-weight: 500;
    border-radius: 7px;
    font-size: 0.82rem;
}

.main .stButton > button[kind="secondary"]:hover {
    border-color: #2563EB;
    color: #2563EB;
    background-color: #EFF6FF;
}

/* Page Header */
.cg-page-header {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.9rem 1.2rem;
    margin-bottom: 0.9rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}

.cg-page-title {
    font-size: 1.3rem;
    font-weight: 700;
    color: #0F172A;
    margin: 0;
    letter-spacing: -0.015em;
}

.cg-page-subtitle {
    font-size: 0.82rem;
    color: #64748B;
    margin: 0.15rem 0 0 0;
}

/* Notice Banner */
.cg-demo-banner {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    background: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-left: 4px solid #2563EB;
    border-radius: 8px;
    padding: 0.6rem 0.9rem;
    margin-bottom: 0.85rem;
    font-size: 0.8rem;
    color: #1E293B;
}

.cg-demo-pill {
    display: inline-block;
    background: #2563EB;
    color: #FFFFFF;
    font-size: 0.66rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    padding: 0.18rem 0.5rem;
    border-radius: 999px;
    flex-shrink: 0;
}

/* KPI Cards */
.cg-kpi-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.9rem 1.05rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
    height: 100%;
}

.cg-kpi-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.35rem;
}

.cg-kpi-label {
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.01em;
    color: #475569;
}

.cg-kpi-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
}

.cg-kpi-value {
    font-size: 1.55rem;
    font-weight: 700;
    color: #0F172A;
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
}

.cg-kpi-delta {
    margin-top: 0.3rem;
    font-size: 0.74rem;
    color: #64748B;
}

/* Generic White Card */
.cg-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 1rem 1.15rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
    margin-bottom: 0.85rem;
}

.cg-card-title {
    font-size: 0.95rem;
    font-weight: 700;
    color: #0F172A;
    margin-bottom: 0.2rem;
}

.cg-card-caption {
    font-size: 0.78rem;
    color: #64748B;
    margin-bottom: 0.65rem;
}

/* Status Badges */
.cg-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    padding: 0.16rem 0.52rem;
    border-radius: 999px;
    font-size: 0.7rem;
    font-weight: 600;
    line-height: 1.25;
    white-space: nowrap;
}

.cg-badge-clean { background: #ECFDF5; color: #047857; border: 1px solid #A7F3D0; }
.cg-badge-defect { background: #FEF2F2; color: #B91C1C; border: 1px solid #FECACA; }
.cg-badge-warning { background: #FFFBEB; color: #B45309; border: 1px solid #FDE68A; }
.cg-badge-info { background: #EFF6FF; color: #1D4ED8; border: 1px solid #BFDBFE; }
.cg-badge-demo { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; }
.cg-badge-neutral { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; }

/* Key-Value Metadata Grid */
.cg-meta-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 0.6rem;
    margin-top: 0.45rem;
}

.cg-meta-item {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 0.55rem 0.7rem;
}

.cg-meta-label {
    font-size: 0.68rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748B;
    font-weight: 600;
}

.cg-meta-value {
    font-size: 0.82rem;
    font-weight: 600;
    color: #0F172A;
    margin-top: 0.15rem;
    word-break: break-word;
}

.cg-mono {
    font-family: 'JetBrains Mono', monospace;
}

/* Defect Finding Row Card */
.cg-finding-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-left: 4px solid #2563EB;
    border-radius: 8px;
    padding: 0.75rem 0.9rem;
    margin-bottom: 0.6rem;
}

.cg-finding-card.severity-high { border-left-color: #DC2626; }
.cg-finding-card.severity-medium { border-left-color: #D97706; }
.cg-finding-card.severity-low { border-left-color: #2563EB; }

.cg-finding-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.45rem;
    margin-bottom: 0.3rem;
}

.cg-finding-title {
    font-weight: 600;
    font-size: 0.88rem;
    color: #0F172A;
}

.cg-finding-meta {
    font-size: 0.76rem;
    color: #475569;
    display: flex;
    flex-wrap: wrap;
    gap: 0.85rem;
}

/* Streamlit Native Containers Border Polish */
[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF;
    border-radius: 10px !important;
    border-color: #E2E8F0 !important;
}

/* Responsive Breakpoints */
@media (max-width: 768px) {
    .main .block-container {
        padding-left: 0.85rem;
        padding-right: 0.85rem;
        padding-top: 0.85rem;
    }
    .cg-page-header {
        padding: 0.85rem;
    }
    .cg-page-title {
        font-size: 1.15rem;
    }
    .cg-kpi-value {
        font-size: 1.35rem;
    }
}
</style>
"""


def inject_custom_css() -> None:
    """Inject global industrial theme CSS into the Streamlit page."""
    st.markdown(INDUSTRIAL_CSS, unsafe_allow_html=True)


def render_badge(label: str, variant: str = "neutral") -> str:
    """Return an HTML status pill badge."""
    safe_label = html.escape(label)
    allowed = {"clean", "defect", "warning", "info", "demo", "neutral"}
    cls = variant if variant in allowed else "neutral"
    return f'<span class="cg-badge cg-badge-{cls}">{safe_label}</span>'


def render_page_header(
    title: str,
    subtitle: str,
    badge_text: str | None = None,
    badge_variant: str = "info",
) -> None:
    """Render a consistent top page header card."""
    badge_html = render_badge(badge_text, badge_variant) if badge_text else ""
    st.markdown(
        f"""
        <div class="cg-page-header">
            <div>
                <h1 class="cg-page-title">{html.escape(title)}</h1>
                <p class="cg-page-subtitle">{html.escape(subtitle)}</p>
            </div>
            <div>{badge_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_demo_banner(message: str) -> None:
    """Render a clean notice banner using existing message text."""
    st.markdown(
        f"""
        <div class="cg-demo-banner">
            <span class="cg-demo-pill">STATUS</span>
            <span>{html.escape(message)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str | int,
    delta_text: str,
    accent_color: str = "#2563EB",
) -> None:
    """Render a styled industrial KPI metric card."""
    st.markdown(
        f"""
        <div class="cg-kpi-card">
            <div class="cg-kpi-top">
                <span class="cg-kpi-label">{html.escape(label)}</span>
                <span class="cg-kpi-dot" style="background:{html.escape(accent_color)};"></span>
            </div>
            <div class="cg-kpi-value">{html.escape(str(value))}</div>
            <div class="cg-kpi-delta">{html.escape(delta_text)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_heading(title: str, caption: str | None = None) -> None:
    """Render a clean section title and optional subtitle."""
    caption_html = (
        f'<div class="cg-card-caption" style="margin-bottom:0.55rem;">{html.escape(caption)}</div>'
        if caption
        else ""
    )
    st.markdown(
        f"""
        <div style="margin-top:0.2rem; margin-bottom:0.35rem;">
            <div class="cg-card-title" style="font-size:1rem;">{html.escape(title)}</div>
            {caption_html}
        </div>
        """,
        unsafe_allow_html=True,
    )