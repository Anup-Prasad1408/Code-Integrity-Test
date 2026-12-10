from __future__ import annotations



import os
import json

import html
import re
from array import array
from bisect import bisect_right
from contextlib import contextmanager

from itertools import combinations

from pathlib import Path



import streamlit as st

import plotly.graph_objects as go

from dotenv import load_dotenv



from utils.file_handler import (

    MAX_FILE_SIZE, MAX_FILES_PER_BATCH, add_unique_record, process_new_uploads,

    create_source_archive,

)

from engines.ast_engine import ASTEngine, compare_analyses, compare_fragments

from engines.stylometry_engine import StylometryEngine

from engines.llm_engine import LLMEngine

from analyzers.complexity import analyze_complexity

from analyzers.risk_engine import calculate_risk

from utils.reporting import build_pdf_report



load_dotenv()



@contextmanager
def card(key: str):
    """Render a real Streamlit card container so all child blocks share its surface."""
    with st.container(key=f"cia-card-{key}"):
        yield


def render_html_table(rows):

    """Render tabular data without Streamlit's Pandas-backed dataframe widget."""

    if not rows:

        st.caption("No data to display.")

        return

    columns = list(rows[0].keys())

    header = "".join(f"<th>{html.escape(str(col))}</th>" for col in columns)

    body_rows = []

    for row in rows:

        cells = "".join(

            f"<td>{html.escape(str(row.get(col, '')))}</td>" for col in columns

        )

        body_rows.append(f"<tr>{cells}</tr>")

    table = (

        '<div style="width:100%;overflow-x:auto;border:1px solid rgba(255,255,255,.10);'

        'border-radius:10px;margin:.5rem 0 1rem;">'

        '<table style="width:100%;border-collapse:collapse;font-size:.88rem;">'

        f'<thead><tr>{header}</tr></thead><tbody>{"".join(body_rows)}</tbody>'
