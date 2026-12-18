
"""Section 2: Component Image Upload & File Metadata Preview."""

from __future__ import annotations

import html
import io
import re
from pathlib import Path

import streamlit as st
from PIL import Image, UnidentifiedImageError

from frontend import api_client
from frontend.demo_data import (
    create_inspection_from_upload,
    navigate_to,
)
from frontend.styles import render_page_header, render_section_heading


def _sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", Path(name).name)
    return cleaned or "uploaded_component.png"


def _load_image_metadata(
    raw_bytes: bytes,
    filename: str,
    source: str,
    component_id: str,
    component_name: str,
) -> dict:
    with Image.open(io.BytesIO(raw_bytes)) as img:
        width, height = img.size
        fmt = img.format or Path(filename).suffix.lstrip(".").upper() or "PNG"
        mode = img.mode

    return {
        "name": filename,
        "size_kb": round(len(raw_bytes) / 1024, 1),
        "format": fmt,
        "color_mode": mode,
        "width": width,
        "height": height,
        "source": source,
        "component_id": component_id.strip(),
        "component_name": component_name.strip()
        or Path(filename).stem.replace("_", " ").title(),
    }


def render_upload_page() -> None:
    """Render the image upload and metadata preview page."""

    render_page_header(
        title="Component Image Upload",
        subtitle="Upload a painted component photograph (JPG, JPEG, PNG).",
        badge_text="STAGE 1 • INPUT CAPTURE",
        badge_variant="info",
    )

    left_col, right_col = st.columns([1.05, 1.15], gap="large")

    with left_col:
        with st.container(border=True):
            render_section_heading(
                "Upload Component Image",
                "Supported formats: JPG, JPEG, and PNG.",
            )

            uploaded_file = st.file_uploader(
                "Select painted component photograph",
                type=["jpg", "jpeg", "png"],
                help="Upload a photograph of the painted component.",
            )

            current_meta = st.session_state.get("uploaded_file_meta") or {}

            comp_id_input = st.text_input(
                "Component ID",
                value=current_meta.get("component_id", ""),
                placeholder="e.g., CMP-BP-402 (leave empty to auto-generate)",
            )

            comp_name_input = st.text_input(
                "Component Description",
                value=current_meta.get("component_name", ""),
                placeholder="e.g., Front Bumper Fascia",
            )

            if uploaded_file is not None:
                raw_bytes = uploaded_file.getvalue()
                safe_name = _sanitize_filename(uploaded_file.name)

                try:
                    meta = _load_image_metadata(
                        raw_bytes=raw_bytes,
                        filename=safe_name,
                        source="User Upload",
                        component_id=comp_id_input,
                        component_name=comp_name_input,
                    )

                    st.session_state["uploaded_image_bytes"] = raw_bytes
                    st.session_state["uploaded_file_meta"] = meta

                    st.success(f"Image ready: {safe_name}. Click 'Continue to Inspection' to save it.")

                except (UnidentifiedImageError, OSError, ValueError):
                    st.error("Unable to read this image. Please upload a valid JPG or PNG file.")

    with right_col:
        with st.container(border=True):
            render_section_heading(
                "Image Preview & File Information",
                "Verify the uploaded image and its metadata.",
            )

            img_bytes = st.session_state.get("uploaded_image_bytes")
            meta = st.session_state.get("uploaded_file_meta") or {}

            if meta:
                meta["component_id"] = (
                    comp_id_input.strip()
                    if "comp_id_input" in locals() and comp_id_input.strip()
                    else meta.get("component_id", "")
                )
                meta["component_name"] = (
                    comp_name_input.strip()
                    if "comp_name_input" in locals() and comp_name_input.strip()
                    else meta.get("component_name", "Painted Component")
                )

            if img_bytes and meta:
                try:
                    preview_img = Image.open(io.BytesIO(img_bytes))
                    st.image(
                        preview_img,
                        caption=f"Preview: {meta.get('name', 'component.png')}",
                        width="stretch",
                    )

                    width = meta.get("width", 0)
                    height = meta.get("height", 0)
                    aspect = round(width / max(1, height), 2)

                    st.markdown(
                        f"""
                        <div class="cg-meta-grid">
                            <div class="cg-meta-item">
                                <div class="cg-meta-label">File Name</div>
                                <div class="cg-meta-value cg-mono">
                                    {html.escape(str(meta.get('name', '—')))}
                                </div>
                            </div>
                            <div class="cg-meta-item">
                                <div class="cg-meta-label">Format & Mode</div>
                                <div class="cg-meta-value">
                                    {html.escape(str(meta.get('format', '—')))}
                                    ({html.escape(str(meta.get('color_mode', '—')))})
                                </div>
                            </div>
                            <div class="cg-meta-item">
                                <div class="cg-meta-label">Resolution</div>
                                <div class="cg-meta-value cg-mono">
                                    {width} × {height} px
                                </div>
                            </div>
                            <div class="cg-meta-item">
                                <div class="cg-meta-label">File Size</div>
                                <div class="cg-meta-value cg-mono">
                                    {meta.get('size_kb', 0)} KB
                                </div>
                            </div>
                            <div class="cg-meta-item">
                                <div class="cg-meta-label">Aspect Ratio</div>
                                <div class="cg-meta-value cg-mono">
                                    {aspect}:1
                                </div>
                            </div>
                            <div class="cg-meta-item">
                                <div class="cg-meta-label">Input Source</div>
                                <div class="cg-meta-value">
                                    {html.escape(str(meta.get('source', 'Upload')))}
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)

                    if st.button(
                        "Continue to Inspection",
                        type="primary",
                        key="inspect_image_btn",
                        width="stretch",
                    ):
                        try:
                            with st.spinner("Saving image to the backend..."):
                                create_inspection_from_upload(img_bytes, meta)
                        except api_client.ApiError as error:
                            st.error(f"Could not save the inspection: {error}")
                        else:
                            navigate_to("Inspection & Findings")
                            st.rerun()

                except (UnidentifiedImageError, OSError, ValueError):
                    st.error("Unable to display the uploaded image. Please upload it again.")

            else:
                st.info(
                    "Upload a JPG, JPEG, or PNG component image to preview it here."
                )
