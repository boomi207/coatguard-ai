
"""Section 7: Inspection History Log & Record Explorer."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from frontend.demo_data import navigate_to
from frontend.styles import (
    render_badge,
    render_page_header,
    render_section_heading,
)


def render_history_page() -> None:
    """Render inspection history records and record details."""

    render_page_header(
        title="Inspection History",
        subtitle=(
            "View painted component inspection records, "
            "defect classifications, and inspector corrections."
        ),
        badge_text="INSPECTION RECORDS",
        badge_variant="info",
    )

    records = st.session_state.get("inspection_history") or []

    if not records:
        st.info(
            "No inspection history records found. "
            "Upload a component image to create your first record."
        )
        return

    # Filter and Search
    with st.container(border=True):

        render_section_heading(
            "Filter & Search Records",
            "Search inspections by component, status, or inspector decision.",
        )

        f1, f2, f3 = st.columns(
            [1.4, 1, 1],
            gap="medium",
        )

        with f1:
            search_query = st.text_input(
                "Search Component ID, Inspection ID, or Description",
                placeholder="e.g., CMP-001 or Bumper",
                key="history_search_query",
            ).strip().lower()

        with f2:
            status_filter = st.selectbox(
                "Defect Status",
                ["All", "Defects Detected", "Clean", "Pending Review"],
                key="history_status_filter",
            )

        with f3:
            decision_filter = st.selectbox(
                "Inspector Decision",
                [
                    "All",
                    "Pending Review",
                    "Accepted",
                    "Rejected",
                    "Corrected",
                ],
                key="history_decision_filter",
            )

    # Apply filters
    filtered = []

    for record in records:

        defect_status = record.get(
            "defect_status",
            "Pending Review",
        )

        inspector_decision = record.get(
            "inspector_decision",
            "Pending Review",
        )

        if (
            status_filter != "All"
            and defect_status != status_filter
        ):
            continue

        if (
            decision_filter != "All"
            and inspector_decision != decision_filter
        ):
            continue

        if search_query:
            haystack = " ".join(
                [
                    str(record.get("inspection_id", "")),
                    str(record.get("component_id", "")),
                    str(record.get("component_name", "")),
                    str(record.get("defect_classification", "")),
                ]
            ).lower()

            if search_query not in haystack:
                continue

        filtered.append(record)

    # Inspection Records Table
    with st.container(border=True):

        render_section_heading(
            f"Inspection Records ({len(filtered)} matching)",
            "Inspection dates, component details, and final QA decisions.",
        )

        if not filtered:
            st.warning(
                "No records match your active filters."
            )
            return

        table_data = []

        for record in filtered:

            table_data.append(
                {
                    "Inspection ID": record.get(
                        "inspection_id",
                        "N/A",
                    ),
                    "Inspection Date": record.get(
                        "inspection_date",
                        "N/A",
                    ),
                    "Component ID": record.get(
                        "component_id",
                        "N/A",
                    ),
                    "Component Name": record.get(
                        "component_name",
                        "N/A",
                    ),
                    "Defect Status": record.get(
                        "defect_status",
                        "Pending Review",
                    ),
                    "Classification": record.get(
                        "defect_classification",
                        "Not reviewed",
                    ),
                    "Inspector Decision": record.get(
                        "inspector_decision",
                        "Pending Review",
                    ),
                    "Reviewed By": record.get(
                        "reviewed_by",
                        "—",
                    ),
                }
            )

        table_df = pd.DataFrame(table_data)

        st.dataframe(
            table_df,
            width="stretch",
            hide_index=True,
        )

    # Record Details
    with st.container(border=True):

        render_section_heading(
            "Inspect Record Details",
            "Select an inspection to view its details and inspector remarks.",
        )

        record_ids = [
            record.get("inspection_id", "N/A")
            for record in filtered
        ]

        sel_id = st.selectbox(
            "Choose Inspection Record",
            options=record_ids,
            format_func=lambda inspection_id: next(
                (
                    f"{record.get('inspection_id', 'N/A')} | "
                    f"{record.get('component_id', 'N/A')} "
                    f"({record.get('inspector_decision', 'Pending Review')})"
                    for record in filtered
                    if record.get("inspection_id") == inspection_id
                ),
                inspection_id,
            ),
            key="history_detail_select",
        )

        chosen = next(
            (
                record for record in filtered
                if record.get("inspection_id") == sel_id
            ),
            filtered[0],
        )

        d1, d2 = st.columns(
            [1.6, 1],
            gap="medium",
        )

        with d1:

            current_status = chosen.get(
                "defect_status",
                "Pending Review",
            )

            current_decision = chosen.get(
                "inspector_decision",
                "Pending Review",
            )

            status_variant = {
                "Clean": "clean",
                "Defects Detected": "defect",
                "Pending Review": "warning",
            }.get(current_status, "neutral")

            decision_variant = {
                "Accepted": "clean",
                "Pending Review": "warning",
                "Rejected": "defect",
                "Corrected": "info",
            }.get(current_decision, "neutral")

            status_badge = render_badge(
                current_status,
                status_variant,
            )

            decision_badge = render_badge(
                current_decision,
                decision_variant,
            )

            component_id = html.escape(
                str(chosen.get("component_id", "N/A"))
            )

            inspection_id = html.escape(
                str(chosen.get("inspection_id", "N/A"))
            )

            component_name = html.escape(
                str(chosen.get("component_name", "N/A"))
            )

            inspection_date = html.escape(
                str(chosen.get("inspection_date", "N/A"))
            )

            classification = html.escape(
                str(chosen.get("defect_classification", "Not reviewed"))
            )

            reviewer = html.escape(
                str(chosen.get("reviewed_by", "—"))
            )

            notes = html.escape(
                str(
                    chosen.get("inspector_notes")
                    or "No remarks recorded."
                )
            )

            ai_suggestion = html.escape(
                str(
                    chosen.get(
                        "ai_suggestion",
                        "AI model is not connected.",
                    )
                )
            )

            st.markdown(
                f"""
                <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:0.95rem 1.05rem;">
                    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:0.5rem;margin-bottom:0.7rem;">
                        <span class="cg-mono" style="font-weight:700;color:#0F172A;">
                            {inspection_id} • {component_id}
                        </span>
                        <span>{status_badge} {decision_badge}</span>
                                       </div>
                    <div style="font-size:0.86rem;color:#334155;line-height:1.8;">
                        <b>Component:</b> {component_name}<br/>
                        <b>Inspection Date:</b> {inspection_date}<br/>
                        <b>AI Suggestion:</b> {ai_suggestion}<br/>
                        <b>Final Classification:</b> {classification}<br/>
                        <b>Reviewed By:</b> {reviewer}<br/>
                        <b>Inspector Notes:</b> {notes}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with d2:

            st.markdown(
                "<div style='height:0.25rem;'></div>",
                unsafe_allow_html=True,
            )

            if st.button(
                "Open in Human Review →",
                type="primary",
                key="hist_to_review",
                width="stretch",
            ):
                st.session_state["active_inspection"] = chosen
                navigate_to("Human Review")
                st.rerun()

            if chosen.get("image_bytes"):

                if st.button(
                    "Open Inspection Preview",
                    key="hist_to_insp",
                    width="stretch",
                ):
                    st.session_state["active_inspection"] = chosen
                    navigate_to("Inspection & Findings")
                    st.rerun()
