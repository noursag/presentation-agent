import os
import io
import contextlib
import traceback
import streamlit as st

from agent import run_agent

st.set_page_config(page_title="Presentation Agent", page_icon="📊", layout="centered")

# ---------------------------------------------------------------------------
# Visual identity: echoes the same accent blue and title-bar treatment used
# in the actual generated decks (see tools/slide_writer.py), so the tool
# that promises "not another generic AI deck" doesn't look like one itself.
# ---------------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@600;700;800&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
    color: #1B2430;
}

.block-container {
    max-width: 760px;
    padding-top: 3rem;
}

/* Hero title area — staged like the opening slide of a generated deck */
.hero-title {
    font-family: 'Sora', sans-serif;
    font-weight: 800;
    font-size: 2.6rem;
    line-height: 1.1;
    color: #1B2430;
    margin-bottom: 0.6rem;
}
.hero-bar {
    width: 64px;
    height: 4px;
    background: #2E74B5;
    border-radius: 2px;
    margin-bottom: 1.1rem;
}
.hero-sub {
    font-family: 'Inter', sans-serif;
    font-size: 1.02rem;
    color: #5B6472;
    line-height: 1.55;
    margin-bottom: 2.4rem;
    max-width: 560px;
}

/* Input labels */
label, .stTextInput label, .stNumberInput label {
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.85rem !important;
    color: #1B2430 !important;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}

/* Text + number inputs */
.stTextInput input, .stNumberInput input {
    background-color: #FFFFFF !important;
    border: 1.5px solid #E3E7EC !important;
    border-radius: 10px !important;
    padding: 0.6rem 0.8rem !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 1rem !important;
}
.stTextInput input:focus, .stNumberInput input:focus {
    border-color: #2E74B5 !important;
    box-shadow: 0 0 0 3px rgba(46,116,181,0.12) !important;
}

/* Primary button — the one warm accent-pop in the whole page */
.stButton > button {
    background-color: #E8A33D !important;
    color: #1B2430 !important;
    border: none !important;
    border-radius: 10px !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
    padding: 0.65rem 1.6rem !important;
    transition: transform 0.12s ease, box-shadow 0.12s ease;
}
.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 14px rgba(232,163,61,0.35);
}

/* Download button */
.stDownloadButton > button {
    background-color: #2E74B5 !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
    padding: 0.65rem 1.6rem !important;
}

/* Alerts — quieter, rounded, on-palette */
[data-testid="stAlert"] {
    border-radius: 10px !important;
    font-family: 'Inter', sans-serif !important;
    border: none !important;
}

/* The tool-call log — the one deliberate visual risk: a dark console
   panel against the otherwise light, airy page */
[data-testid="stExpander"] {
    border-radius: 12px !important;
    border: 1px solid #E3E7EC !important;
    overflow: hidden;
}
[data-testid="stExpander"] summary {
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    background-color: #FFFFFF;
}
[data-testid="stExpander"] .streamlit-expanderContent {
    background-color: #161C26 !important;
    padding: 1.2rem !important;
}
[data-testid="stExpander"] .streamlit-expanderContent pre,
[data-testid="stExpander"] .streamlit-expanderContent p,
[data-testid="stExpander"] .streamlit-expanderContent div {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.8rem !important;
    color: #C9D4E0 !important;
    line-height: 1.6 !important;
}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------
st.markdown('<div class="hero-title">Presentation Agent</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-bar"></div>', unsafe_allow_html=True)
st.markdown(
    '<div class="hero-sub">Give it a topic and a slide count. It researches real facts, '
    'fetches icons and illustrations, builds the slides, and reviews its own '
    'finished deck to prepare a list of questions you might get asked.</div>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Build panel
# ---------------------------------------------------------------------------
topic = st.text_input("Topic", placeholder="e.g. Neural Networks")
num_slides = st.number_input("Number of content slides", min_value=1, max_value=15, value=6, step=1)

generate_clicked = st.button("Generate Presentation", type="primary")

if generate_clicked:
    if not topic.strip():
        st.error("Enter a topic first.")
    elif not os.environ.get("GEMINI_API_KEY") and not os.path.exists(".env"):
        st.error("No Gemini API key found. Add GEMINI_API_KEY to your .env file.")
    else:
        log_buffer = io.StringIO()
        with st.spinner("Researching, building slides, and reviewing its own work..."):
            try:
                with contextlib.redirect_stdout(log_buffer):
                    run_agent(topic, int(num_slides))
                success = True
            except Exception:
                success = False
                error_message = traceback.format_exc()

        if success:
            st.success("Presentation complete.")

            output_path = "output/presentation.pptx"
            if os.path.exists(output_path):
                with open(output_path, "rb") as f:
                    st.download_button(
                        label="Download Presentation",
                        data=f,
                        file_name="presentation.pptx",
                        mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    )
            else:
                st.warning("Agent finished, but no output file was found at output/presentation.pptx.")

            with st.expander("See what the agent did"):
                st.text(log_buffer.getvalue())
        else:
            st.error("Something went wrong.")
            with st.expander("See the log up to the point of failure"):
                st.text(log_buffer.getvalue())
                st.text(error_message)