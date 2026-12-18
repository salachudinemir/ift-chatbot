"""Upload a tracker workbook and ask questions about its rows."""

import re
from pathlib import Path

import pandas as pd
import streamlit as st

from src.chart_response import ChartResponse
from src.load import column_catalog, load_excel
from src.router import answer

st.set_page_config(page_title="RAIAGRID - Chatbot & AI Assistant", layout="centered")
st.title("RAIAGRID - Chatbot & AI Assistant")
st.caption("All metrics and incident statistics provided by this assistant are dynamically calculated directly from Kresna Database to ensure 100% accuracy and zero data fabrication..")

DEFAULT_FILE = Path(__file__).with_name("Master_Tracker_Analysis.xlsx")


_LOOKUP_HEADER_RE = re.compile(r"^Ditemukan \d+ (?:Ticket|Tiket) untuk ")


def _is_lookup_reply(text: str) -> bool:
    first_line = text.split("\n", 1)[0]
    return bool(_LOOKUP_HEADER_RE.match(first_line))


def _assistant_text_markdown(text: str) -> str:
    """Streamlit markdown collapses single newlines; use hard breaks for multiline replies."""
    if _is_lookup_reply(text):
        lines = [line for line in text.splitlines() if line.strip()]
        return "\n".join(f"{line}  " for line in lines)
    return "\n".join(f"{line}  " if line else "" for line in text.splitlines())


def _load_default() -> pd.DataFrame | None:
    if DEFAULT_FILE.exists():
        return load_excel(DEFAULT_FILE)
    return None


if "frame" not in st.session_state:
    st.session_state.frame = _load_default()
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.subheader("Data")
    upload = st.file_uploader("Workbook Excel", type=["xlsx"], accept_multiple_files=False)
    if upload is not None:
        st.session_state.frame = load_excel(upload.getvalue())
        st.session_state.messages = []
    frame = st.session_state.frame
    if frame is None:
        st.info("Unggah file .xlsx untuk mulai.", title="Belum ada data")
    else:
        st.success(f"{len(frame)} baris dimuat.", title="Siap")
        catalog = column_catalog(frame)
        st.dataframe(
            pd.DataFrame([{"column": name, "dtype": dtype} for name, dtype in catalog.items()]),
            hide_index=True,
            width="stretch",
        )

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        content = message["content"]
        if message["role"] == "assistant" and message.get("chart_figure") is None:
            st.markdown(_assistant_text_markdown(content))
        else:
            st.markdown(content)
        if message.get("chart_figure") is not None:
            st.pyplot(message["chart_figure"])

prompt = st.chat_input(
    "Tanya jumlah tiket, TOP vendor, MTTR, atau nomor tiket",
    submit_mode="disable",
)

suggestions = {
    "Jumlah tiket": "Berapa jumlah tiket?",
    "Top vendor": "Top 5 vendor terbanyak",
    "MTTR per vendor": "Rata-rata MTTR per vendor",
}
if frame is not None and not st.session_state.messages:
    slot = st.empty()
    picked = slot.pills("Contoh pertanyaan", list(suggestions), label_visibility="collapsed")
    if picked:
        prompt = suggestions[picked]
        slot.empty()

if prompt and frame is None:
    st.warning("Unggah Excel dulu.", title="Tidak ada data")
elif prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        reply = answer(frame, prompt)
        assistant_entry: dict = {"role": "assistant", "content": ""}
        if isinstance(reply, ChartResponse):
            assistant_entry["content"] = reply.summary
            assistant_entry["chart_figure"] = reply.figure
            st.markdown(reply.summary)
            st.pyplot(reply.figure)
        else:
            assistant_entry["content"] = reply
            st.markdown(_assistant_text_markdown(reply))
        st.session_state.messages.append(assistant_entry)
