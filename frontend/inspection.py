"""Sections 3, 4 & 5: Inspection Preview and Findings."""

from __future__ import annotations

import html
import io

import streamlit as st
from PIL import Image

from frontend.demo_data import get_analysis, navigate_to
from frontend.styles import render_badge


def render_inspection_page() -> None:
    """Render the component image and inspection information in Stitch layout."""

    record = st.session_state.get("active_inspection") or {}

    inspection_id = record.get("inspection_id", "N/A")
    component_id = record.get("component_id", "N/A")
    component_name = record.get("component_name", "Component")
    inspection_date = record.get(
        "inspection_date",
        record.get("created_at", "N/A"),
    )
    inspector_decision = record.get(
        "inspector_decision",
        "Pending Review",
    )
    defect_status = record.get("defect_status", "Pending Review")
    classification = record.get("defect_classification") or "Not reviewed"

    img_bytes = (
        record.get("image_bytes")
        or st.session_state.get("uploaded_image_bytes")
    )

    # Top Header Row matching Stitch layout
    hdr_left, hdr_right = st.columns([4.5, 1.35], vertical_alignment="center")
    with hdr_left:
        st.markdown(
            """
            <div style="margin-bottom:0.55rem;">
                <div style="font-size:1.35rem;font-weight:700;color:#0F172A;line-height:1.25;">
                    Inspection & Findings
                </div>
                <div style="font-size:0.82rem;color:#64748B;margin-top:0.15rem;">
                    Side-by-side comparison of original and processed component images
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with hdr_right:
        if st.button(
            "Proceed to Human Review",
            type="primary",
            key="insp_top_to_review",
            use_container_width=True,
            disabled=not (record and img_bytes),
        ):
            navigate_to("Human Review")
            st.rerun()

    if not record:
        st.warning(
            "No active component image found. "
            "Please upload a component image first."
        )
        if st.button("Go to Image Upload", type="primary", key="insp_no_rec_upload"):
            navigate_to("Image Upload")
            st.rerun()
        return

    if not img_bytes:
        st.warning(
            "Image is not available. Please upload the component image again."
        )
        if st.button("Go to Image Upload", type="primary", key="insp_no_img_upload"):
            navigate_to("Image Upload")
            st.rerun()
        return

    try:
        original_img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    except Exception:
        st.error(
            "Unable to open this image. "
            "Please upload a valid image file."
        )
        return

    analysis = get_analysis(record.get("inspection_id", "")) or {}
    regions_info = analysis.get("candidate_regions", {}) if analysis else {}
    region_list = regions_info.get("regions") or []

    show_boxes_key = f"show_boxes_{inspection_id}"
    if show_boxes_key not in st.session_state:
        st.session_state[show_boxes_key] = True

    # Component Summary Bar matching Stitch layout
    with st.container(border=True):
        s1, s2, s3, s4, s5 = st.columns([1.5, 1.1, 1.2, 1.1, 1.1], vertical_alignment="center")
        with s1:
            st.markdown(
                f"""
                <div style="font-size:0.68rem;color:#64748B;text-transform:uppercase;">Component</div>
                <div style="font-size:0.85rem;font-weight:700;color:#0F172A;">{html.escape(str(component_name))}</div>
                <div class="cg-mono" style="font-size:0.72rem;color:#475569;">#{html.escape(str(component_id))}</div>
                """,
                unsafe_allow_html=True,
            )
        with s2:
            st.markdown(
                f"""
                <div style="font-size:0.68rem;color:#64748B;text-transform:uppercase;">Inspection ID</div>
                <div class="cg-mono" style="font-size:0.82rem;font-weight:600;color:#0F172A;">{html.escape(str(inspection_id))}</div>
                """,
                unsafe_allow_html=True,
            )
        with s3:
            st.markdown(
                f"""
                <div style="font-size:0.68rem;color:#64748B;text-transform:uppercase;">Date</div>
                <div style="font-size:0.8rem;color:#1E293B;">{html.escape(str(inspection_date))}</div>
                """,
                unsafe_allow_html=True,
            )
        with s4:
            st.markdown(
                f"""
                <div style="font-size:0.68rem;color:#64748B;text-transform:uppercase;">Regions Flagged</div>
                <div style="font-size:0.84rem;font-weight:700;color:#DC2626;">{len(region_list)} Detected</div>
                """,
                unsafe_allow_html=True,
            )
        with s5:
            btn_label = "Hide Overlays" if st.session_state[show_boxes_key] else "Show Overlays"
            if st.button(btn_label, key=f"toggle_overlay_{inspection_id}", use_container_width=True):
                st.session_state[show_boxes_key] = not st.session_state[show_boxes_key]
                st.rerun()

    st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)

    # Side-by-Side Image Cards matching Stitch layout
    left_img_col, right_img_col = st.columns(2, gap="medium")

    with left_img_col:
        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.45rem;">
                    <div>
                        <div style="font-size:0.92rem;font-weight:700;color:#0F172A;">
                            Original Captured Image
                        </div>
                        <div style="font-size:0.73rem;color:#64748B;">
                            Uploaded component capture
                        </div>
                    </div>
                    <span class="cg-mono" style="font-size:0.7rem;color:#64748B;">
                        {original_img.width} × {original_img.height} px
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.image(
                original_img,
                caption=f"Uploaded Component: {component_name}",
                use_container_width=True,
            )

    with right_img_col:
        with st.container(border=True):
            st.markdown(
                """
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.45rem;">
                    <div>
                        <div style="font-size:0.92rem;font-weight:700;color:#0F172A;">
                            AI Processed Findings
                        </div>
                        <div style="font-size:0.73rem;color:#64748B;">
                            Candidate defect regions & analysis overlay
                        </div>
                    </div>
                    <span style="background:#EFF6FF;color:#1D4ED8;font-size:0.7rem;font-weight:600;padding:0.16rem 0.5rem;border-radius:999px;">
                        Inspection View
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            processed_img = (
                analysis.get("overlay_png")
                if (st.session_state[show_boxes_key] and analysis.get("overlay_png"))
                else original_img
            )
            st.image(
                processed_img,
                caption="Processed Inspection View",
                use_container_width=True,
            )

    st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)

    # AI Inspection Status & Candidate Defect Regions
    with st.container(border=True):
        st.markdown(
            """
            <div style="font-size:0.95rem;font-weight:700;color:#0F172A;">
                AI Inspection Status
            </div>
            <div style="font-size:0.75rem;color:#64748B;margin-bottom:0.5rem;">
                Result of the trained model. Nothing is shown unless a real model produced it.
            </div>
            """,
            unsafe_allow_html=True,
        )

        if analysis.get("error"):
            st.error(f"Analysis could not run: {analysis['error']}")
        else:
            model = analysis.get("model", {})
            prediction = analysis.get("prediction")

            if not model.get("available"):
                st.info(
                    "AI model is not trained yet, so there is no AI prediction. "
                    "Train a model on real labelled photographs "
                    "(python ml\\train.py) and it will be used automatically."
                )
                if model.get("reason"):
                    st.caption(model.get("reason", ""))
            else:
                if not model.get("reliable"):
                    st.warning(
                        "This is a TRIAL model trained on very little data. "
                        "Its predictions are NOT reliable. The inspector decides."
                    )
                if prediction:
                    p1, p2 = st.columns(2)
                    p1.metric("AI Prediction", prediction["prediction"])
                    p2.metric("AI Confidence", f"{prediction['confidence'] * 100:.1f}%")

                    st.dataframe(
                        [
                            {
                                "Class": key,
                                "Probability": f"{value * 100:.1f}%",
                            }
                            for key, value in sorted(
                                prediction["probabilities"].items(),
                                key=lambda item: -item[1],
                            )
                        ],
                        hide_index=True,
                        use_container_width=True,
                    )
                    st.caption(f"Model version: {prediction['model_version']}")

    if analysis and not analysis.get("error"):
        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown(
                """
                <div style="font-size:0.95rem;font-weight:700;color:#0F172A;">
                    Candidate Defect Regions
                </div>
                <div style="font-size:0.75rem;color:#64748B;margin-bottom:0.5rem;">
                    Found by image processing, not by AI. Marks can also be reflections, edges or dirt.
                </div>
                """,
                unsafe_allow_html=True,
            )

            if region_list:
                st.dataframe(
                    [
                        {
                            "No.": region["number"],
                            "X": region["x"],
                            "Y": region["y"],
                            "Width": region["width"],
                            "Height": region["height"],
                            "Area %": region["area_percent"],
                            "Contrast": region["contrast"],
                        }
                        for region in region_list
                    ],
                    hide_index=True,
                    use_container_width=True,
                )
            else:
                st.success("No candidate regions were found by the image-processing check.")

            st.caption(
                "The inspector must confirm every mark. A clean result here "
                "does not prove the component is defect-free."
            )

    # Inspector Review Summary & Bottom Navigation
    st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(
            """
            <div style="font-size:0.95rem;font-weight:700;color:#0F172A;margin-bottom:0.4rem;">
                Inspector Review Information
            </div>
            """,
            unsafe_allow_html=True,
        )
        i1, i2, i3 = st.columns(3)
        with i1:
            st.markdown(f"**Final Defect Status:** {html.escape(str(defect_status))}")
        with i2:
            st.markdown(f"**Defect Classification:** {html.escape(str(classification))}")
        with i3:
            dec_badge = render_badge(
                str(inspector_decision),
                "warning" if inspector_decision == "Pending Review" else "info",
            )
            st.markdown(f"**Inspector Decision:** {dec_badge}", unsafe_allow_html=True)

        reviewer = record.get(
            "inspector_name",
            record.get("reviewed_by", "Not reviewed"),
        )
        notes = record.get("inspector_notes", "")
        st.markdown(f"**Reviewed By:** {html.escape(str(reviewer))}")
        st.markdown(f"**Inspector Notes:** {html.escape(str(notes or 'No remarks recorded.'))}")

        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        with b1:
            if st.button(
                "Proceed to Human Review →",
                type="primary",
                key="insp_to_review",
                use_container_width=True,
            ):
                navigate_to("Human Review")
                st.rerun()
        with b2:
            if st.button(
                "Upload Another Image",
                key="insp_to_upload",
                use_container_width=True,
            ):
                navigate_to("Image Upload")
                st.rerun()