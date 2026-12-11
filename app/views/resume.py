"""Resume input shared by 'Check my resume' and 'Match a job'."""

from __future__ import annotations

import streamlit as st

from resumematch.parse import ResumeReadError, read_resume

import ui

SAMPLES = {"Priya · Data Analyst fresher": "resume_data_analyst_fresher.txt",
           "Arjun · Data Scientist, 2 yrs": "resume_data_scientist.txt",
           "Kavya · Software Engineer, 3 yrs": "resume_software_engineer.txt"}


def load_resume_input(key: str = "resume") -> str | None:
    """Upload, sample or paste. Remembers the text in session_state['resume_text']."""
    f = st.file_uploader("Upload your resume (PDF, Word .docx or .txt)",
                         type=["pdf", "docx", "txt"], key=f"{key}_file")
    pick = st.pills("No resume handy? Try a sample", list(SAMPLES), key=f"{key}_sample")
    with st.expander("Or paste the resume text"):
        pasted = st.text_area("Resume text", height=180, key=f"{key}_paste",
                              label_visibility="collapsed",
                              placeholder="Paste the full resume here...")
    text = None
    if f is not None:
        try:
            text = read_resume(f.name, f.getvalue())
        except ResumeReadError as e:
            st.error(str(e))
    elif pasted:
        if len(pasted) < 50:
            st.warning("Please paste the full resume (at least a few lines).")
        else:
            text = pasted
    elif pick:
        text = (ui.EXAMPLES / SAMPLES[pick]).read_text(encoding="utf-8")
    if text:
        st.session_state["resume_text"] = text
    return text
