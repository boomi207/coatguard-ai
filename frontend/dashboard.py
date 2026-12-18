
"""Section 1: Industrial QA Overview Dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from frontend.demo_data import compute_dashboard_metrics, navigate_to
from frontend.styles import (
    render_kpi_card,
    render_page_header,
    render_section_heading,
)


def render_dashboard() -> None:
    """Render the quality inspection dashboard."""

    render_page_header(
        title="Quality Inspection Dashboard",
        subtitle=(
            "Overview of painted component inspections, "
            "defect status, and inspector reviews."
        ),
        badge_text="QUALITY ASSURANCE",
        badge_variant="info",
    )

    metrics = compute_dashboard_metrics()

    total = metrics.get("total", 0)
    defects = metrics.get("defects", 0)
    clean = metrics.get("clean", 0)
    pending = metrics.get("pending", 0)

    clean_rate = round((clean / total) * 100, 1) if total else 0.0
    defect_rate = round((defects / total) * 100, 1) if total else 0.0

    # KPI Cards
    col1, col2, col3, col4 = st.columns(4, gap="medium")

    with col1:
        render_kpi_card(
            label="Total Inspections",
            value=total,
            delta_text="Uploaded component inspections",
            accent_color="#2563EB",
        )

    with col2:
        render_kpi_card(
            label="Defects Detected",
            value=defects,
            delta_text=f"{defect_rate}% of inspections",
            accent_color="#DC2626",
        )

    with col3:
        render_kpi_card(
            label="Clean Components",
            value=clean,
            delta_text=f"{clean_rate}% of inspections",
            accent_color="#059669",
        )

    with col4:
        render_kpi_card(
            label="Pending Reviews",
            value=pending,
            delta_text="Awaiting inspector review",
            accent_color="#D97706",
        )

    st.markdown(
        "<div style='height:0.9rem;'></div>",
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns(
        [1.65, 1],
        gap="large",
    )

    # Recent Inspection Activity
    with left_col:
        with st.container(border=True):

            render_section_heading(
                "Recent Inspection Activity",
                "Latest uploaded component inspection records.",
            )

            records = (
                st.session_state.get("inspection_history") or []
            )[:6]

            if not records:
                st.info(
                    "No inspection records available yet. "
                    "Upload a component image to get started."
                )

            else:
                rows = []

                for rec in records:
                    rows.append(
                        {
                            "Component ID": rec.get(
                                "component_id", "N/A"
                            ),
                            "Part Description": rec.get(
                                "component_name", "Component"
                            ),
                            "Date": rec.get(
                                "inspection_date", "N/A"
                            ),
                            "Defect Status": rec.get(
                                "defect_status", "Pending Review"
                            ),
                            "Inspector Decision": rec.get(
                                "inspector_decision", "Pending Review"
                            ),
                        }
                    )

                activity_df = pd.DataFrame(rows)

                st.dataframe(
                    activity_df,
                    hide_index=True,
                    use_container_width=True,
                )

            btn_a, btn_b, _ = st.columns([1, 1, 1.2])

            with btn_a:
                if st.button(
                    "View Full History →",
                    key="dash_to_history",
                    width="stretch",
                ):
                    navigate_to("Inspection History")
                    st.rerun()

            with btn_b:
                if st.button(
                    "Review Pending Queue",
                    key="dash_to_review",
                    width="stretch",
                ):
                    navigate_to("Human Review")
                    st.rerun()

    # Defect Category Breakdown
    with right_col:
        with st.container(border=True):

            render_section_heading(
                "Defect Category Breakdown",
                "Classification of inspected components.",
            )

            records_all = (
                st.session_state.get("inspection_history") or []
            )

            counts = {}

            for record in records_all:
                classification = record.get(
                    "defect_classification",
                    "Not reviewed",
                )

                if classification and classification != "Not reviewed":
                    counts[classification] = (
                        counts.get(classification, 0) + 1
                    )

            if counts:
                chart_df = pd.DataFrame(
                    {
                        "Category": list(counts.keys()),
                        "Components": list(counts.values()),
                    }
                ).set_index("Category")

                st.bar_chart(
                    chart_df,
                    color="#2563EB",
                    height=215,
                )

            else:
                st.info(
                    "No inspector classifications available yet. "
                    "Complete an inspection review to see the breakdown."
                )

        # Quick Actions
        with st.container(border=True):

            render_section_heading(
                "Quick Actions",
                "Choose your next inspection activity.",
            )

            q1, q2 = st.columns(2)

            with q1:
                if st.button(
                    "Upload New Image",
                    type="primary",
                    key="dash_upload_btn",
                    width="stretch",
                ):
                    navigate_to("Image Upload")
                    st.rerun()

            with q2:
                if st.button(
                    "Open Active Preview",
                    key="dash_inspect_btn",
                    width="stretch",
                ):
                    navigate_to("Inspection & Findings")
                    st.rerun()
