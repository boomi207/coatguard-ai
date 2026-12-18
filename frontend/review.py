
"""Section 6: Human-in-the-Loop QA Review & Inspector Correction."""

from __future__ import annotations

import html

import streamlit as st

from frontend import api_client
from frontend.demo_data import (
    DEFECT_CLASSES,
    build_processed_preview_placeholder,
    navigate_to,
)

from frontend.styles import (
    render_page_header,
    render_section_heading,
)


def _apply_review_update(
    inspection_id: str,
    decision: str,
    classification: str | None,
    reviewer: str,
    notes: str,
) -> bool:
    """Save the inspector's decision to the database through the backend.

    The AI prediction is never changed: the inspector's classification is
    stored separately. Returns True if saved, False if it was refused.
    """

    try:
        saved = api_client.save_review(
            inspection_id=inspection_id,
            decision=decision,
            inspector_name=reviewer,
            human_correction=classification,
            inspector_notes=notes,
        )
    except api_client.ApiError as error:
        st.error(f"Review was NOT saved: {error}")
        return False

    st.session_state["inspector_name_default"] = reviewer.strip()
    st.session_state["last_review_confirmation"] = {
        "inspection_id": inspection_id,
        "decision": saved["inspector_decision"],
        "classification": saved.get("human_correction") or "—",
        "reviewer": saved["inspector_name"],
        "timestamp": saved["reviewed_at"],
    }
    return True


def render_review_page() -> None:
    """Render the human inspector review and correction workflow."""

    render_page_header(
        title="Human Quality Review",
        subtitle=(
            "Review inspection results, verify component condition, "
            "and record inspector corrections."
        ),
        badge_text="STAGE 3 • QA SIGN-OFF",
        badge_variant="warning",
    )

    history = st.session_state.get("inspection_history") or []

    if not history:
        st.info(
            "No inspections available for review yet. "
            "Upload a component image first."
        )
        return

    active_id = (st.session_state.get("active_inspection") or {}).get("inspection_id")

    option_labels = {
        rec["inspection_id"]: (
            f"{rec.get('inspection_id', 'N/A')} | "
            f"{rec.get('component_id', 'N/A')} — "
            f"{rec.get('component_name', 'Component')} "
            f"[{rec.get('inspector_decision', 'Pending Review')}]"
        )
        for rec in history
    }
    ids = list(option_labels.keys())
    default_index = ids.index(active_id) if active_id in ids else 0

    selected_id = st.selectbox(
        "Select Component Inspection to Review",
        options=ids,
        index=default_index,
        format_func=lambda x: option_labels[x],
        key="review_selected_id",
    )

    record = next((r for r in history if r.get("inspection_id") == selected_id), history[0])
    ai_prediction = record.get("ai_prediction")  # None = no AI result exists
    has_ai = bool(ai_prediction)

    confirmation = st.session_state.get("last_review_confirmation")
    if confirmation and confirmation.get("inspection_id") == selected_id:
        st.success(
            f"✅ Review saved to the database. "
            f"Decision: {confirmation['decision']} | "
            f"Classification: {confirmation['classification']} | "
            f"Inspector: {confirmation['reviewer']} | "
            f"Time: {confirmation['timestamp']}"
        )

    left_col, right_col = st.columns([1.05, 1.2], gap="large")

    # LEFT SIDE: component details (AI result and inspector result kept apart)
    with left_col:
        with st.container(border=True):
            render_section_heading(
                "Component & Inspection Summary",
                f"Reference record for {record.get('component_id', 'N/A')}.",
            )

            img_bytes = record.get("image_bytes")
            if img_bytes:
                st.image(
                    build_processed_preview_placeholder(img_bytes, []),
                    caption="Component Inspection Preview",
                    width="stretch",
                )
            else:
                st.info("No component image is attached to this inspection.")

            ai_text = ai_prediction if has_ai else "Not available — no trained AI model yet"
            conf_text = f"{float(record.get('ai_confidence') or 0.0):.1f}%" if has_ai else "Not available"
            inspector_class = record.get("human_correction") or "Not reviewed"

            st.markdown(
                f"""
                <div class="cg-meta-grid">
                    <div class="cg-meta-item">
                        <div class="cg-meta-label">AI Result</div>
                        <div class="cg-meta-value" style="font-size:0.83rem;">
                            {html.escape(str(ai_text))}
                        </div>
                    </div>
                    <div class="cg-meta-item">
                        <div class="cg-meta-label">AI Confidence</div>
                        <div class="cg-meta-value cg-mono">{html.escape(conf_text)}</div>
                    </div>
                    <div class="cg-meta-item">
                        <div class="cg-meta-label">Inspector Classification</div>
                        <div class="cg-meta-value" style="font-size:0.83rem;">
                            {html.escape(str(inspector_class))}
                        </div>
                    </div>
                    <div class="cg-meta-item">
                        <div class="cg-meta-label">Inspector Decision</div>
                        <div class="cg-meta-value">
                            {html.escape(str(record.get('inspector_decision', 'Pending Review')))}
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # RIGHT SIDE: inspector actions
    with right_col:
        reviewer_default = (
            record.get("reviewed_by")
            if record.get("reviewed_by") not in (None, "", "—")
            else st.session_state.get("inspector_name_default", "")
        )

        if has_ai:
            with st.container(border=True):
                render_section_heading(
                    "Quick Review Decision",
                    "Accept or reject the AI prediction.",
                )
                q_acc, q_rej = st.columns(2, gap="medium")
                name_for_quick = st.session_state.get(f"reviewer_name_{selected_id}", reviewer_default)
                notes_for_quick = st.session_state.get(f"reviewer_notes_{selected_id}", "")

                with q_acc:
                    if st.button("✅ Accept AI Result", type="primary",
                                 key=f"accept_{selected_id}", width="stretch"):
                        if _apply_review_update(selected_id, "Accepted", None,
                                                name_for_quick, notes_for_quick):
                            st.rerun()
                with q_rej:
                    if st.button("❌ Reject AI Result", type="secondary",
                                 key=f"reject_{selected_id}", width="stretch"):
                        if _apply_review_update(selected_id, "Rejected", None,
                                                name_for_quick, notes_for_quick):
                            st.rerun()
                st.caption("Enter your name in the form below first. "
                           "To replace the AI result, use the classification form.")
        else:
            st.info(
                "No AI prediction exists for this inspection, so the final "
                "classification is made by the inspector below."
            )

        with st.container(border=True):
            render_section_heading(
                "Inspector Classification & Sign-off",
                "The final decision is saved separately from the AI result.",
            )

            placeholder = "— Select classification —"
            options = [placeholder] + DEFECT_CLASSES
            current = record.get("human_correction")
            class_idx = options.index(current) if current in DEFECT_CLASSES else 0

            chosen_class = st.selectbox(
                "Final Defect Classification",
                options=options,
                index=class_idx,
                key=f"edit_class_{selected_id}",
            )

            if has_ai:
                decision_options = ["Corrected", "Accepted", "Rejected"]
                cur_dec = record.get("inspector_decision")
                dec_idx = decision_options.index(cur_dec) if cur_dec in decision_options else 0
                decision = st.selectbox(
                    "Inspector Decision Label",
                    options=decision_options,
                    index=dec_idx,
                    key=f"edit_decision_{selected_id}",
                )
            else:
                decision = "Corrected"
                st.caption("Decision recorded as: Corrected (inspector classification, no AI result).")

            inspector_name = st.text_input(
                "Inspector Name / Badge ID (required)",
                value=reviewer_default,
                key=f"reviewer_name_{selected_id}",
            )
            inspector_notes = st.text_area(
                "Inspector Notes / Correction Rationale",
                value=record.get("inspector_notes", ""),
                placeholder="Enter inspection findings, correction details, or reason for classification change...",
                height=95,
                key=f"reviewer_notes_{selected_id}",
            )

            save_col, nav_col = st.columns([1.3, 1])

            with save_col:
                if st.button("💾 Save Inspector Review", type="primary",
                             key=f"save_corr_{selected_id}", width="stretch"):
                    if not inspector_name.strip():
                        st.error("Please enter the inspector name before saving.")
                    elif chosen_class == placeholder and decision == "Corrected":
                        st.error("Please select the final defect classification.")
                    else:
                        final_class = None if chosen_class == placeholder else chosen_class
                        if _apply_review_update(selected_id, decision, final_class,
                                                inspector_name, inspector_notes):
                            st.toast("Inspector review saved to the database ✅", icon="✅")
                            st.rerun()

            with nav_col:
                if st.button("View Inspection History →", key="rev_to_history", width="stretch"):
                    navigate_to("Inspection History")
                    st.rerun()
                    
