from __future__ import annotations



import os
import logging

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

    create_source_archive, decode_source, validate_source_limits,

)

from engines.ast_engine import ASTEngine, compare_analyses, compare_fragments

from engines.stylometry_engine import StylometryEngine

from engines.llm_engine import LLMEngine

from analyzers.complexity import analyze_complexity

from analyzers.risk_engine import calculate_risk

from utils.reporting import build_pdf_report
from utils.comparison_viewer import (
    cached_line_diff, compatible_record_pairs, fragment_diff_row,
    orient_fragment_matches, render_code_rows, selected_fragment_ranges,
    source_lines, step_match_index,
)
from utils.final_analysis_summary import build_final_analysis_summary



load_dotenv()
logger = logging.getLogger(__name__)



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

        '</table></div>'

    )

    st.markdown(

        "<style>"

        "div[data-testid='stMarkdown'] table th{background:#202429;color:#f4f5f6;"

        "text-align:left;padding:10px;border-bottom:1px solid #363b42;white-space:nowrap;}"

        "div[data-testid='stMarkdown'] table td{padding:9px 10px;color:#d7d9dc;"

        "border-bottom:1px solid rgba(255,255,255,.06);vertical-align:top;}"

        "div[data-testid='stMarkdown'] table tr:last-child td{border-bottom:0;}"

        "</style>" + table,

        unsafe_allow_html=True,

    )



st.set_page_config(page_title="CodeAuditor · Student Code Integrity", page_icon="🛡️",

                   layout="wide", initial_sidebar_state="auto")



CSS = """

<style>

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');

:root{--bg:#0b0c0e;--panel:#141619;--line:rgba(255,255,255,.075);--muted:#858b94;--text:#f4f5f6;--green:#39d98a;--red:#f05252;--amber:#f4bd50;--font-heading:Manrope,Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;--font-body:Inter,Manrope,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;--card-pad-x:1.45rem;--card-pad-y:1.35rem;--card-gap:.9rem}

html,body,[class*="css"]{font-family:var(--font-body);line-height:1.5}
h1,h2,h3,h4,h5,h6,.hero h1,.section-heading,.metric-label,.metric-value,.cia-brand{font-family:var(--font-heading)}
button,input,textarea,select,[data-baseweb="select"],table,th,td{font-family:var(--font-body)}
pre,code,[data-testid="stCode"]{font-family:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace!important}

.stApp{background:#0b0c0e;color:var(--text)}

[data-testid="stHeader"]{background:transparent!important;box-shadow:none!important}

[data-testid="stSidebar"]{background:linear-gradient(180deg,#111316 0%,#0e1012 100%);border-right:0!important;outline:0!important}
[data-testid="stSidebarResizeHandle"]{background-image:none!important}
[data-testid="stSidebarContent"]{padding-top:.4rem}
[data-testid="stSidebarUserContent"]{padding-top:.35rem}

[data-testid="stSidebar"] *{color:#d7d9dc}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{color:#9298a1}

[data-testid="stSidebar"] [data-testid="stRadio"]{width:100%}
[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"]{width:100%}
[data-testid="stSidebar"] [data-testid="stRadio"] label{box-sizing:border-box;width:100%;min-height:2.75rem;display:flex;align-items:center;padding:.42rem .55rem;border-radius:9px;cursor:pointer;transition:background-color .1s ease,color .1s ease}

@media (hover:hover) and (pointer:fine){[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#24272b}}

.block-container{max-width:1680px;padding-top:.85rem;padding-bottom:2.5rem}

.cia-brand{display:flex;align-items:center;font-size:1.08rem;font-weight:700;letter-spacing:-.035em;color:#fff;margin:.15rem 0 .1rem;min-height:2rem}
.cia-brand-mark{display:inline-grid;place-items:center;width:1.7rem;height:1.7rem;margin-right:.35rem;border:1px solid rgba(240,75,24,.3);border-radius:9px;background:radial-gradient(circle at 35% 25%,rgba(240,75,24,.28),rgba(240,75,24,.05) 65%),#17191c;color:#ff7045}
.nav-section-heading{font-family:var(--font-heading);font-size:.67rem;font-weight:600;letter-spacing:.1em;color:#7f8791;padding:.25rem .55rem}

.cia-brand-sub{font-size:.64rem;letter-spacing:.08em;color:#858b94;margin-bottom:.75rem}

.topline{display:flex;align-items:center;justify-content:space-between;gap:1rem;color:#8e949c;font-size:.78rem;margin:.15rem 0 1.15rem}

.crumb strong{color:#e8e9eb;font-weight:600}

.searchfake{background:rgba(255,255,255,.055);border:1px solid var(--line);border-radius:22px;padding:.55rem 1rem;min-width:250px;color:#8d939b}
.st-key-search-shell{position:relative!important;z-index:45;width:min(520px,100%);margin:0 auto}
.st-key-search-shell [data-testid="stTextInput"]{margin:0}
.st-key-search-shell input{height:2.45rem!important;border-radius:22px!important;background:rgba(255,255,255,.055)!important;border-color:rgba(255,255,255,.10)!important;padding-left:.9rem!important}
.st-key-search-shell input:focus{border-color:rgba(255,255,255,.25)!important;box-shadow:0 0 0 1px rgba(255,255,255,.08)!important}
.st-key-search-results{position:absolute!important;top:calc(100% + .35rem);left:50%;transform:translateX(-50%);width:min(520px,92vw);max-height:min(68vh,38rem);overflow-y:auto;overscroll-behavior:contain;z-index:1000;background:#141619;border:1px solid rgba(255,255,255,.11);border-radius:14px;padding:.45rem .7rem;box-shadow:0 14px 34px rgba(0,0,0,.34)}
.st-key-search-shell:not(:focus-within) .st-key-search-results{display:none!important}
.st-key-search-results [data-testid="stSelectbox"]{margin:.25rem 0 .4rem}
.st-key-search-results .search-hit{padding:.35rem .45rem}

.comparison-viewer{margin:1.2rem 0}
.comparison-code-scroll{max-height:34rem;min-height:14rem;overflow:auto;overscroll-behavior:contain;background:#0b0d0f;border:1px solid rgba(255,255,255,.1);border-radius:12px}
.comparison-code{width:max-content;min-width:100%;border-collapse:separate;border-spacing:0;font-family:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace!important;font-size:.74rem;line-height:1.55}
.comparison-code-wrap{overflow-x:hidden}
.comparison-code-wrap .comparison-code{width:100%;min-width:100%;table-layout:fixed}
.comparison-code td{padding:0;vertical-align:top;font-family:inherit!important}
.comparison-line-number{position:sticky;left:0;width:3.5rem;min-width:3.5rem;padding:0 .65rem!important;text-align:right;color:#89919b;background:#111417;border-right:1px solid rgba(255,255,255,.07);user-select:none;font-variant-numeric:tabular-nums}
.comparison-source-line{padding:0 .8rem!important;white-space:pre;min-width:max-content;color:#d7dce2}
.comparison-code-wrap .comparison-source-line{white-space:pre-wrap;overflow-wrap:anywhere;word-break:normal;min-width:0}
.comparison-source-line code{font:inherit!important;white-space:pre}
.comparison-code-wrap .comparison-source-line code{white-space:inherit;overflow-wrap:inherit;word-break:inherit}
.comparison-code-row.diff-added .comparison-source-line{background:rgba(48,150,94,.16)}
.comparison-code-row.diff-removed .comparison-source-line{background:rgba(185,63,70,.17)}
.comparison-code-row.diff-changed .comparison-source-line{background:rgba(194,143,48,.18)}
.comparison-code-row.fragment-selected .comparison-source-line{box-shadow:inset 3px 0 rgba(167,139,250,.8);background-image:linear-gradient(rgba(139,92,246,.13),rgba(139,92,246,.13))}
.comparison-code-row.fragment-selected .comparison-line-number{color:#c4b5fd}
.tok-keyword{color:#c792ea}.tok-function{color:#82aaff}.tok-name{color:#d7dce2}.tok-string{color:#c3e88d}.tok-number{color:#f78c6c}.tok-comment{color:#77818c}.tok-operator,.tok-punctuation{color:#89ddff}
.comparison-legend{display:flex;flex-wrap:wrap;gap:.45rem .9rem;color:#9da4ad;font-size:.72rem;margin:.4rem 0 .7rem}
.comparison-legend span{display:inline-flex;align-items:center;gap:.3rem}
.comparison-legend i{display:inline-block;width:.62rem;height:.62rem;border-radius:2px}
.legend-added{background:#3fa56b}.legend-removed{background:#c75a60}.legend-changed{background:#d2a447}.legend-unchanged{background:#59616b}.legend-fragment{background:#9295f5}
@media(max-width:1024px){.comparison-code-scroll{max-height:30rem}.comparison-code{font-size:.7rem}}
@media(max-width:640px){.comparison-code-scroll{max-height:26rem;min-height:12rem}.comparison-code{font-size:.72rem}.comparison-line-number{width:3.2rem;min-width:3.2rem;padding:0 .45rem!important}.comparison-source-line{padding:0 .55rem!important}}

.hero{padding:.3rem 0 1.1rem;margin-bottom:.5rem}

.hero-kicker{color:#9ba1a9;text-transform:uppercase;letter-spacing:.14em;font-size:.66rem;font-weight:700;margin-bottom:.45rem}

.hero h1{color:#fff;font-size:clamp(1.65rem,3vw,2.25rem);line-height:1.15;letter-spacing:-.04em;margin:0 0 .45rem;font-weight:700}

.hero p{color:#9298a1;font-size:.9rem;max-width:850px;margin:0;line-height:1.6;font-family:var(--font-body)}

.section-heading{color:#f0f1f2;font-size:1rem;font-weight:650;letter-spacing:-.02em;line-height:1.35;margin:.15rem 0 .35rem}

.section-caption{color:#858b94;font-size:.79rem;line-height:1.55;margin:0 0 .85rem}
.search-category{color:#ff8058;font-size:.68rem;font-weight:800;text-transform:uppercase;letter-spacing:.1em;margin:.65rem 0 .3rem}
.search-hit{font-size:.74rem;color:#a4aab2;padding:.36rem .55rem;border-left:1px solid rgba(255,255,255,.09);margin:.12rem 0 .12rem .25rem;overflow-wrap:anywhere}
.search-hit b{display:block;color:#e7e9ec;font-weight:650;margin-bottom:.08rem}
.search-hit mark{background:rgba(240,75,24,.22);color:#ffc0a9;border-radius:3px;padding:0 .08em}

.dash-card,.metric-card{border:1px solid rgba(255,255,255,.085);background:radial-gradient(ellipse at 100% 0%,rgba(255,255,255,.055),transparent 31%),radial-gradient(ellipse at 0% 100%,rgba(255,255,255,.018),transparent 40%),linear-gradient(145deg,rgba(27,30,34,.98),rgba(17,19,22,.98));border-radius:16px;padding:1rem 1.05rem;box-shadow:0 12px 30px rgba(0,0,0,.2);position:relative;overflow:hidden}

.metric-card{min-height:125px;position:relative;overflow:hidden}

.metric-label{color:#a1a7b0;font-size:.78rem}

.metric-value{color:#f5f6f7;font-size:1.65rem;line-height:1.2;font-weight:800;letter-spacing:-.045em;margin:.35rem 0 .2rem}

.metric-foot{color:#9298a1;font-size:.72rem}

.metric-orb{position:absolute;right:-22px;top:-35px;width:110px;height:110px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.06),transparent 68%)}

.pill{display:inline-block;border:1px solid var(--line);border-radius:30px;padding:.23rem .55rem;font-size:.65rem;color:#c6c9cd;background:rgba(255,255,255,.045)}

.pill-green{color:#54dfa0;background:rgba(57,217,138,.09);border-color:rgba(57,217,138,.18)}

.pill-red{color:#ff7777;background:rgba(240,82,82,.09);border-color:rgba(240,82,82,.2)}

.pill-amber{color:#f4c86d;background:rgba(244,189,80,.09);border-color:rgba(244,189,80,.2)}

.small-muted{color:#858b94;font-size:.79rem;line-height:1.55}

.activity-row{display:flex;align-items:center;gap:.75rem;padding:.72rem 0;border-bottom:1px solid rgba(255,255,255,.055)}

.activity-row:last-child{border-bottom:0}

.activity-icon{width:34px;height:34px;border-radius:11px;display:flex;align-items:center;justify-content:center;background:#25292e;color:#e8eaed;flex-shrink:0}

.activity-title{color:#eceef0;font-size:.77rem;font-weight:600}

.activity-sub{color:#858b94;font-size:.66rem;margin-top:.15rem}

.activity-right{margin-left:auto;text-align:right;font-size:.7rem;white-space:nowrap}

.heatmap{display:grid;grid-template-columns:repeat(14,1fr);gap:4px;margin-top:.8rem}

.heat{aspect-ratio:1;border-radius:3px;background:#25292d}

.heat.l1{background:#454a50}.heat.l2{background:#777e85}.heat.l3{background:#b7bdc3}.heat.l4{background:#f1f3f4}

.flow-row{display:flex;align-items:center;justify-content:space-between;gap:.5rem;margin:.55rem 0}

.flow-node{background:#25292e;border:1px solid var(--line);border-radius:9px;padding:.5rem .6rem;color:#d8dadd;font-size:.68rem;text-align:center;flex:1}

.flow-arrow{color:#777e85;font-size:1.1rem}

div[data-testid="stMetric"]{background:#171a1e;border:1px solid var(--line);padding:.75rem .9rem;border-radius:13px}

div[data-testid="stMetric"] label{color:#9298a1!important;font-family:var(--font-heading);font-weight:600}

div[data-testid="stMetric"] [data-testid="stMetricValue"]{color:#f5f6f7;font-weight:800}

div.stButton>button,div.stDownloadButton>button{border-radius:10px;font-weight:600;border:1px solid #343940;background:#202429;color:#eceef0;transition:border-color .18s ease,background-color .18s ease,color .18s ease,transform .18s ease}

div.stButton>button[kind="primary"]{background:#f04b18;border-color:#f04b18;color:white}

div.stButton>button:hover,div.stDownloadButton>button:hover{border-color:#737b84;color:#fff;transform:translateY(-1px)}

div.stButton>button[kind="primary"]:hover{background:#d93f12;border-color:#d93f12}

[data-testid="stFileUploader"]{background:#171a1e;border:1px dashed #454b53;padding:.7rem;border-radius:14px}

[data-baseweb="select"]>div,input,textarea{background:#191c20!important;color:#f2f3f4!important;border-color:#343940!important}

[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:12px;overflow:hidden}

hr{border-color:var(--line)}

.footer{color:#686f78;font-size:.68rem;text-align:center;padding-top:1.3rem}
.workspace-file-row-divider{border:0;border-top:1px solid rgba(255,255,255,.055);margin:.2rem 0}
div[class*="st-key-workspace-row-delete-"] button{min-width:2.35rem!important;padding:.3rem .45rem!important;color:#ff9c91!important;border-color:rgba(240,82,82,.24)!important;background:rgba(240,82,82,.08)!important}
div[class*="st-key-workspace-row-delete-"] button:hover{color:#fff!important;border-color:rgba(240,82,82,.55)!important;background:rgba(190,55,55,.23)!important}

div[class*="st-key-cia-card-"]{position:relative;isolation:isolate;overflow:hidden;border:1px solid rgba(255,255,255,.085);border-radius:16px;background:radial-gradient(ellipse at 100% 0%,rgba(255,255,255,.065),transparent 32%),radial-gradient(ellipse at 0% 100%,rgba(255,255,255,.025),transparent 38%),linear-gradient(145deg,#1b1e22,#111316);box-shadow:0 12px 30px rgba(0,0,0,.2);padding:var(--card-pad-y) var(--card-pad-x);gap:var(--card-gap);transition:border-color .18s ease}
div[class*="st-key-cia-card-"]:hover{border-color:rgba(255,255,255,.14)}
div[class*="st-key-cia-card-"] .section-caption{line-height:1.55;margin-bottom:.85rem}
.activity-row{padding:.82rem 0;line-height:1.45}
.activity-title{font-size:.8rem;line-height:1.4}
.activity-sub{font-size:.7rem;line-height:1.45}
.metric-value,[data-testid="stMetricValue"]{font-family:var(--font-heading);font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1}
@media (hover:hover) and (pointer:fine) and (min-width:801px){
  [data-testid="stSidebar"]{position:relative!important;width:4.25rem!important;min-width:4.25rem!important;max-width:4.25rem!important;overflow:visible!important;z-index:20;background:transparent!important;border:0!important;outline:0!important;box-shadow:none!important;isolation:isolate}
  [data-testid="stSidebarResizeHandle"]{right:0!important;pointer-events:none!important}
  [data-testid="stSidebar"]:before{content:"";position:absolute;inset:0 auto 0 0;width:18rem;z-index:-1;background:linear-gradient(180deg,#111316 0%,#0e1012 100%);transform:scaleX(.236);transform-origin:left center;transition:transform .19s cubic-bezier(.2,.75,.25,1)}
  [data-testid="stSidebar"]:has(.sidebar-hover-trigger:hover,[data-testid="stRadio"]:hover,[data-testid="stSidebarCollapseButton"]:hover):before{transform:scaleX(1)}
  [data-testid="stSidebarContent"],[data-testid="stSidebarUserContent"]{position:relative!important;width:18rem!important;min-width:18rem!important;max-width:18rem!important;overflow:visible!important;border:0!important;outline:0!important;box-shadow:none!important;pointer-events:none!important;z-index:21}
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],[data-testid="stSidebar"] [data-testid="stRadio"]{opacity:0;pointer-events:none;transition:opacity .14s ease}
  [data-testid="stSidebar"]:has(.sidebar-hover-trigger:hover,[data-testid="stRadio"]:hover,[data-testid="stSidebarCollapseButton"]:hover) [data-testid="stMarkdownContainer"]{opacity:1;transition:opacity .16s ease .06s}
  [data-testid="stSidebar"]:has(.sidebar-hover-trigger:hover,[data-testid="stRadio"]:hover) [data-testid="stRadio"]{opacity:1;pointer-events:auto;transition:opacity .1s ease}
  [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"]{pointer-events:none}
  [data-testid="stSidebar"]:has(.sidebar-hover-trigger:hover,[data-testid="stRadio"]:hover,[data-testid="stSidebarCollapseButton"]:hover) [data-testid="stSidebarCollapseButton"]{pointer-events:auto}
  [data-testid="stSidebar"]:not(:has(.sidebar-hover-trigger:hover,[data-testid="stRadio"]:hover,[data-testid="stSidebarCollapseButton"]:hover)) [data-testid="stMarkdownContainer"]:has(.cia-brand){opacity:1!important}
  [data-testid="stSidebar"] .cia-brand{display:flex;align-items:center;justify-content:flex-start;width:18rem;min-height:2rem;margin:.15rem 0 .1rem .45rem;pointer-events:none!important;font-size:1.08rem;white-space:nowrap}
  [data-testid="stSidebar"] .cia-brand-mark{flex:none;font-size:.9rem;margin:0;transform:translateX(.8rem);transition:transform .19s ease}
  [data-testid="stSidebar"] .cia-brand-name{opacity:0;transform:translateX(-.2rem);transition:opacity .14s ease,transform .14s ease}
  [data-testid="stSidebar"]:has(.sidebar-hover-trigger:hover,[data-testid="stRadio"]:hover,[data-testid="stSidebarCollapseButton"]:hover) .cia-brand-mark{transform:translateX(0)}
  [data-testid="stSidebar"]:has(.sidebar-hover-trigger:hover,[data-testid="stRadio"]:hover,[data-testid="stSidebarCollapseButton"]:hover) .cia-brand-name{opacity:1;transform:translateX(0);transition-delay:.05s}
  [data-testid="stSidebar"] .cia-brand-sub{display:block;max-height:0;margin:0;overflow:hidden;opacity:0;transition:opacity .14s ease,max-height .14s ease,margin .14s ease}
  [data-testid="stSidebar"]:has(.sidebar-hover-trigger:hover,[data-testid="stRadio"]:hover,[data-testid="stSidebarCollapseButton"]:hover) .cia-brand-sub{max-height:1.2rem;margin-bottom:.75rem;opacity:1;transition-delay:.08s}
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"]:has(.sidebar-hover-trigger){position:static!important;height:0!important;margin:0!important;padding:0!important;overflow:visible!important}
  [data-testid="stSidebar"] .sidebar-hover-trigger{position:fixed;inset:0 auto 0 0;width:4.25rem;height:100dvh;z-index:19;opacity:0;pointer-events:auto}
}
@media(max-width:1024px){:root{--card-pad-x:1.3rem;--card-pad-y:1.2rem;--card-gap:.8rem}.block-container{padding-left:1.25rem;padding-right:1.25rem}.stHorizontalBlock{flex-wrap:wrap!important}.stHorizontalBlock>[data-testid="column"]{flex:1 1 calc(50% - .65rem)!important;min-width:min(100%,260px)!important}}
@media(max-width:640px){:root{--card-pad-x:1.05rem;--card-pad-y:1rem;--card-gap:.7rem}.block-container{padding-left:.85rem;padding-right:.85rem;padding-top:.25rem}.stHorizontalBlock>[data-testid="column"]{flex:1 1 100%!important;min-width:100%!important}.topline{margin-bottom:.6rem}.hero{padding-bottom:.7rem}.hero p{font-size:.9rem}.metric-value{font-size:1.45rem}.flow-row{flex-wrap:wrap}.st-key-search-shell{width:100%}.st-key-search-results{width:calc(100vw - 1.5rem);max-width:calc(100vw - 1.5rem)}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}

</style>

"""

st.markdown(CSS, unsafe_allow_html=True)



DEFAULTS = {"uploaded_files": [], "invalid_files": [], "analysis_results": {},

            "comparisons": [], "fragment_comparisons": [], "upload_version": 0, "notice": ""}

for key, value in DEFAULTS.items():

    if key not in st.session_state:

        st.session_state[key] = value



from parsers.registry import registry as parser_registry
import parsers.adapters  # noqa: F401
LANGUAGES = list(parser_registry.languages())

REVIEW_PROMPTS = {
    "Codebase Overview and Architecture": "Explain the purpose of the submitted code. Describe its structure and major components. Explain important functions/classes and how they relate. Identify design choices and potential improvements.",
    "Code Quality, Weaknesses and Suggestions": "Identify code quality problems. Highlight maintainability issues. Identify potential bugs and edge cases. Suggest practical improvements with explanations.",
    "Support the Other Analysis Engines": "Interpret only the AST and structural similarity findings, fragment matches and locations, and stylometry signals supplied in the evidence context. Explain which findings deserve manual review, note possible limitations or misleading similarities, and do not treat scores as proof of plagiarism or AI authorship. Do not invent findings.",
    "Complexity and Risk Review": "Explain complexity-related findings. Identify risky patterns and difficult-to-maintain sections. Suggest practical refactoring opportunities.",
    "Educational Code Explanation": "Explain the submitted code in beginner-friendly language. Explain important programming concepts used. Identify confusing sections and suggest how to improve them.",
    "Custom Prompt": "",
}

def sync_review_prompt():
    st.session_state["review_prompt_text"] = REVIEW_PROMPTS[st.session_state["review_prompt_preset"]]




def add_record(record):

    updated, added = add_unique_record(st.session_state.uploaded_files, record)
    if not added:
        return False

    st.session_state.uploaded_files = updated
    st.session_state.analysis_results.pop(record["id"], None)
    return True


def _invalidate_workspace_references(removed_ids):
    removed_ids = set(removed_ids)
    st.session_state.analysis_results = {
        key: value for key, value in st.session_state.get("analysis_results", {}).items()
        if key not in removed_ids
    }
    st.session_state.comparisons = [
        item for item in st.session_state.get("comparisons", [])
        if item.get("file_a_id") not in removed_ids and item.get("file_b_id") not in removed_ids
    ]
    st.session_state.fragment_comparisons = [
        item for item in st.session_state.get("fragment_comparisons", [])
        if item.get("file_a_id") not in removed_ids and item.get("file_b_id") not in removed_ids
    ]
    comparisons = st.session_state.comparisons
    for record_id, result in st.session_state.analysis_results.items():
        if isinstance(result.get("similarity"), list):
            result["similarity"] = [
                item for item in result["similarity"]
                if item.get("file_a_id") not in removed_ids and item.get("file_b_id") not in removed_ids
            ]
        ast_result = result.get("ast", {})
        style_result = result.get("stylometry", {})
        if ast_result and style_result:
            related_scores = [
                item.get("similarity_v1", item.get("similarity")) for item in comparisons
                if record_id in (item.get("file_a_id"), item.get("file_b_id"))
                and item.get("similarity_v1", item.get("similarity")) is not None
            ]
            result["risk"] = calculate_risk({
                "max_similarity": max(related_scores) if related_scores else None,
                "stylometry_score": style_result.get("stylometry_score"),
                "syntax_valid": ast_result.get("syntax_valid"),
            })
        llm_result = result.get("llm", {})
        if llm_result and (
            llm_result.get("status") == "Completed" or llm_result.get("summary")
            or llm_result.get("issues") or llm_result.get("hints")
        ):
            result["llm"] = {
                "enabled": False, "status": "Stale after workspace change",
                "adherence_score": None, "passed_constraints": [], "issues": [],
                "hints": [], "summary": "",
            }
    diff_cache = st.session_state.get("_comparison_viewer_diff_cache", {})
    for cache_key in list(diff_cache):
        if isinstance(cache_key, tuple) and any(
            cache_key[index] in removed_ids for index in (0, 2) if index < len(cache_key)
        ):
            diff_cache.pop(cache_key, None)
    st.session_state.pop("_local_search_index", None)
    st.session_state.pop("_search_result_map", None)
    st.session_state.pop("selected_result_id", None)
    selected_a = st.session_state.get("comparison_viewer_file_a")
    selected_b = st.session_state.get("comparison_viewer_file_b")
    selected_pair_affected = selected_a in removed_ids or selected_b in removed_ids
    if selected_pair_affected:
        st.session_state.pop("comparison_viewer_file_a", None)
        st.session_state.pop("comparison_viewer_file_b", None)
    if selected_pair_affected:
        for key in ("comparison_viewer_fragment", "comparison_source_anchor",
                    "comparison_source_page_a", "comparison_source_page_b",
                    "comparison_viewer_diff_page"):
            st.session_state.pop(key, None)
    st.session_state.pop("analysis_completion", None)


def delete_workspace_file(file_id):
    """Delete exactly one stable-ID record and invalidate dependent session results."""
    records = st.session_state.get("uploaded_files", [])
    if not any(item.get("id") == file_id for item in records):
        return False
    st.session_state.uploaded_files = [item for item in records if item.get("id") != file_id]
    _invalidate_workspace_references({file_id})
    st.session_state.pop("workspace_delete_candidate", None)
    st.session_state.pop("workspace_delete_confirmation_location", None)
    st.session_state.upload_version = st.session_state.get("upload_version", 0) + 1
    return True


def clear_workspace():
    """Clear every workspace record after explicit UI confirmation."""
    removed_ids = {item.get("id") for item in st.session_state.get("uploaded_files", [])}
    st.session_state.uploaded_files = []
    _invalidate_workspace_references(removed_ids)
    st.session_state.get("_comparison_viewer_diff_cache", {}).clear()
    st.session_state.pop("_local_search_index", None)
    for key in ("comparison_viewer_file_a", "comparison_viewer_file_b",
                "comparison_viewer_fragment", "comparison_source_anchor",
                "comparison_source_page_a", "comparison_source_page_b",
                "comparison_viewer_diff_page", "selected_result_id"):
        st.session_state.pop(key, None)
    st.session_state.analysis_results = {}
    st.session_state.comparisons = []
    st.session_state.fragment_comparisons = []
    st.session_state.invalid_files = []
    st.session_state.pop("workspace_delete_candidate", None)
    st.session_state.pop("workspace_delete_confirmation_location", None)
    st.session_state.upload_version = st.session_state.get("upload_version", 0) + 1



def get_secret(name, fallback=""):

    try:

        return st.secrets.get(name, fallback)

    except Exception:

        return os.getenv(name, fallback)



def render_sidebar():

    with st.sidebar:

        st.markdown('<div class="cia-brand"><span class="cia-brand-mark">&#10033;</span><span class="cia-brand-name">CodeAuditor</span></div><div class="cia-brand-sub">STUDENT CODE INTEGRITY</div>', unsafe_allow_html=True)

        st.markdown('<div class="sidebar-hover-trigger" aria-hidden="true"></div>', unsafe_allow_html=True)

        st.markdown('<div class="nav-section-heading">GENERAL</div>', unsafe_allow_html=True)

        pages = ["Overview", "Upload & Analyze", "Audit Results", "Development Roadmap", "About Project"]
        if st.session_state.get("navigate_to") in pages:
            st.session_state["page_navigation"] = st.session_state.pop("navigate_to")
        page = st.radio("NAVIGATION", pages, key="page_navigation", label_visibility="collapsed")

        st.divider()

        st.markdown('<div class="nav-section-heading">TOOLS</div>', unsafe_allow_html=True)

        st.markdown("🛡️  Structural Plagiarism")

        st.markdown("✦  Code Stylometry")

        st.markdown("⌘  Assignment Evaluator")

        st.markdown("▣  Multi-file Vault")

        st.divider()

        st.markdown('<div class="nav-section-heading">INSIGHTS</div>', unsafe_allow_html=True)

        st.markdown("◷  Flagged Activity")

        st.markdown("▥  Analytics")

        st.markdown("▤  Audit Reports")

        st.divider()

        st.markdown('<div class="nav-section-heading">OTHER</div>', unsafe_allow_html=True)

        st.markdown("⚙️  Settings")

        st.markdown("☷  System Logs")

        st.markdown('<div class="dash-card" style="padding:.85rem;margin-top:1rem"><b>✦ Auditor Pro</b><div class="small-muted">Local-first analysis · Optional LLM review</div></div>', unsafe_allow_html=True)

        st.caption("Python · JavaScript · C")

        st.caption(f"{MAX_FILE_SIZE // (1024*1024)} MB per file · {MAX_FILES_PER_BATCH} per batch")

    return page



_SEARCH_WORDS = re.compile(r"[a-z0-9_]+")


def _query_terms(query):
    return tuple(dict.fromkeys(_SEARCH_WORDS.findall(query.casefold())))


def _query_score(query, terms, text):
    if not text:
        return 0
    value = str(text).casefold()
    if value == query:
        return 150
    if value.startswith(query):
        return 125
    if query in value:
        return 105
    if terms and all(term in value for term in terms):
        return 70
    return 0


def _search_index():
    records = st.session_state.get("uploaded_files", [])
    analysis_results = st.session_state.get("analysis_results", {})
    record_signature = tuple(
        (r.get("id"), r.get("name"), r.get("language"), r.get("line_count"),
         r.get("size"), hash(r.get("content", "")))
        for r in records
    )
    fragment_signature = tuple(
        (record_id, tuple(f.get("name") for f in result.get("ast", {}).get("fragments", [])))
        for record_id, result in analysis_results.items()
    )
    signature = (record_signature, fragment_signature)
    cached = st.session_state.get("_local_search_index")
    if cached and cached["signature"] == signature:
        return cached["records"]

    indexed = []
    declarations = re.compile(
        r"\b(?:def|class|function|struct|enum)\s+([A-Za-z_]\w*)"
        r"|^\s*(?:const|let|var)\s+([A-Za-z_]\w*)"
        r"|^\s*([A-Za-z_]\w*)\s*=",
        re.MULTILINE,
    )
    for record in records:
        content = record.get("content", "")
        symbols, seen = [], set()
        for match in declarations.finditer(content):
            symbol = next((value for value in match.groups() if value), None)
            if symbol and symbol.casefold() not in seen:
                seen.add(symbol.casefold())
                symbols.append(symbol)
            if len(symbols) >= 1000:
                break
        result = analysis_results.get(record.get("id"), {})
        for fragment in result.get("ast", {}).get("fragments", []):
            symbol = fragment.get("name")
            if symbol and symbol.casefold() not in seen:
                seen.add(symbol.casefold())
                symbols.append(symbol)

        line_starts = array("I", [0])
        term_lines = {}
        offset = 0
        for line_number, line in enumerate(content.splitlines(keepends=True)):
            for token in set(_SEARCH_WORDS.findall(line.casefold())):
                term_lines.setdefault(token, set()).add(line_number)
            offset += len(line)
            line_starts.append(offset)

        indexed.append({
            **record,
            "_content_lower": content.casefold(),
            "_line_starts": line_starts,
            "_term_lines": term_lines,
            "_symbols": symbols,
        })
    st.session_state["_local_search_index"] = {"signature": signature, "records": indexed}
    return indexed


def _source_matches(record, query, terms, limit=2):
    content_lower = record.get("_content_lower", "")
    starts = record.get("_line_starts", array("I", [0]))
    hits = {}

    # Fast exact phrase search uses the cached lowercase source string.
    offset = 0
    while query and len(hits) < limit:
        offset = content_lower.find(query, offset)
        if offset < 0:
            break
        line_number = max(0, bisect_right(starts, offset) - 1)
        hits.setdefault(line_number, offset)
        offset += max(1, len(query))

    # If the words are present on one line but not as an exact phrase, use
    # the cached per-token line postings rather than rescanning source lines.
    if not hits and terms:
        postings = record.get("_term_lines", {})
        term_sets = []
        for term in terms:
            matching = [lines for token, lines in postings.items()
                        if token == term or token.startswith(term)]
            if not matching:
                term_sets = []
                break
            merged = set().union(*matching)
            term_sets.append(merged)
        if term_sets:
            candidates = set.intersection(*term_sets)
            for line_number in sorted(candidates)[:limit]:
                hits[line_number] = starts[line_number]

    source = record.get("content", "")
    rows = []
    for line_number, position in sorted(hits.items())[:limit]:
        start = starts[line_number]
        end = source.find("\n", start)
        if end < 0:
            end = len(source)
        line = source[start:end].strip()
        if line:
            rows.append((line_number + 1, line[:180]))
    return rows


def _search_matches(query):
    q = query.strip().casefold()
    terms = _query_terms(q)
    if not q:
        return {}

    groups = {"Pages": [], "Files": [], "Code Symbols": [], "Code": [], "Audit Findings": []}

    def add(group, label, detail, page, file_id=None, score=0):
        groups[group].append({
            "label": label, "detail": str(detail)[:220], "page": page,
            "file_id": file_id, "_score": score,
        })

    pages = [
        ("Overview", "Workspace metrics and recent analysis", "Overview"),
        ("Upload & Analyze", "Add submissions and run the analysis engines", "Upload & Analyze"),
        ("Audit Results", "AST, stylometry, similarity, fragments and LLM results", "Audit Results"),
        ("Development Roadmap", "Project implementation status", "Development Roadmap"),
        ("About Project", "CodeAuditor architecture and limitations", "About Project"),
        ("Structural similarity", "Overview similarity chart and pairwise audit findings", "Overview"),
        ("Stylometry", "Code-style signals and feature profile", "Audit Results"),
        ("LLM review", "Optional prompt-based code review", "Upload & Analyze"),
    ]
    for title, description, target in pages:
        score = max(_query_score(q, terms, title),
                    int(_query_score(q, terms, description) * .65))
        if score:
            add("Pages", title, description, target, score=score)

    results = st.session_state.get("analysis_results", {})
    for record in _search_index():
        file_id = record.get("id")
        name = record.get("name", "Submission")
        metadata = f'{record.get("language", "Source")} | {record.get("line_count", 0)} lines | {record.get("size", 0)} bytes'
        file_score = max(_query_score(q, terms, name),
                         int(_query_score(q, terms, metadata) * .75))
        if file_score:
            add("Files", name, metadata, "Audit Results", file_id, file_score)

        symbol_matches = []
        for symbol in record.get("_symbols", []):
            score = _query_score(q, terms, symbol)
            if score:
                symbol_matches.append((score + 20, symbol))
        for score, symbol in sorted(symbol_matches, key=lambda value: (-value[0], value[1].casefold()))[:8]:
            add("Code Symbols", f"{symbol} | {name}",
                f'Declared in {name} ({record.get("language", "source")})',
                "Audit Results", file_id, score)

        for line_number, snippet in _source_matches(record, q, terms):
            score = _query_score(q, terms, snippet)
            add("Code", f'{name} | line {line_number}', snippet,
                "Audit Results", file_id, score)

        item = results.get(file_id, {})
        ast_result = item.get("ast", {})
        style = item.get("stylometry", {})
        llm = item.get("llm", {})
        findings = [
            ("AST structure", f'Parser {ast_result.get("parse_status", "")}; '
             f'{ast_result.get("functions", 0)} functions, {ast_result.get("classes", 0)} classes, '
             f'{ast_result.get("loops", 0)} loops'),
            ("Parse detail", ast_result.get("parse_error")),
            ("Stylometry", f'{style.get("band", "")} style signal; '
             f'{style.get("stylometry_score", "")} / 100. {style.get("interpretation", "")}'),
            ("LLM review", llm.get("summary")),
            ("LLM status", llm.get("status")),
        ]
        complexity = item.get("complexity", {})
        findings.extend(("Complexity", f'{key.replace("_", " ")}: {value}')
                        for key, value in complexity.items()
                        if key in {"estimated_complexity", "branches", "loops"})
        risk = item.get("risk", {})
        if risk.get("review_score") is not None:
            findings.append(("Review priority", str(risk["review_score"])))
        findings.extend(("Stylometry signal", value) for value in style.get("signals", []))
        findings.extend(("LLM issue", value) for value in llm.get("issues", []))
        findings.extend(("LLM hint", value) for value in llm.get("hints", []))
        for title, detail in findings:
            if detail:
                score = max(_query_score(q, terms, title),
                            int(_query_score(q, terms, detail) * .8))
                if score:
                    add("Audit Findings", f"{title} | {name}", detail,
                        "Audit Results", file_id, score)

    for comparison in st.session_state.get("comparisons", []):
        label = (f'{comparison.get("file_a", "")} vs {comparison.get("file_b", "")} | '
                 f'{comparison.get("similarity", 0):.1f}% similarity')
        score = max(_query_score(q, terms, label),
                    int(_query_score(q, terms, comparison.get("interpretation", "")) * .8))
        if score:
            add("Audit Findings", label,
                comparison.get("interpretation", "Pairwise structural comparison"),
                "Audit Results", comparison.get("file_a_id"), score)

    for comparison in st.session_state.get("fragment_comparisons", []):
        fragment_a = comparison.get("fragment_a", {})
        fragment_b = comparison.get("fragment_b", {})
        label = (f'{comparison.get("file_a", "")} {fragment_a.get("name", "fragment")} '
                 f'vs {comparison.get("file_b", "")} {fragment_b.get("name", "fragment")}')
        detail = (
            f'Lines {fragment_a.get("start_line", "?")}-{fragment_a.get("end_line", "?")} '
            f'and {fragment_b.get("start_line", "?")}-{fragment_b.get("end_line", "?")}; '
            f'V1 score {comparison.get("similarity_v1_raw", "unavailable")}'
        )
        score = max(_query_score(q, terms, label),
                    int(_query_score(q, terms, detail) * .7))
        if score:
            add("Audit Findings", label, detail, "Audit Results",
                comparison.get("file_a_id"), score)

    return {
        name: sorted(entries, key=lambda item: (-item["_score"], item["label"].casefold()))[:20]
        for name, entries in groups.items() if entries
    }


def _clear_search_choices():
    for key in list(st.session_state):
        if key.startswith("search_choice_"):
            st.session_state.pop(key, None)


def _open_search_choice(category):
    choice = st.session_state.get("search_choice_all")
    result = st.session_state.get("_search_result_map", {}).get(choice)
    if result:
        if result.get("file_id"):
            st.session_state["selected_result_id"] = result["file_id"]
        st.session_state["navigate_to"] = result["page"]
        st.rerun(scope="app")


@st.fragment
def search_panel():
    query = st.text_input(
        "Search CodeAuditor", key="app_search_query",
        placeholder="Search files, code and findings...",
        label_visibility="collapsed", on_change=_clear_search_choices,
    )
    if not query.strip():
        return

    groups = _search_matches(query)
    with st.container(key="search-results"):
        if not groups:
            st.markdown('<div class="search-hit">No matching pages, files, code or findings in this workspace.</div>',
                        unsafe_allow_html=True)
            return

        result_map = {}
        options = []
        highlighted = []
        for category, entries in groups.items():
            if not entries:
                continue
            highlighted.append(
                f'<div class="search-category">{html.escape(category)}</div>'
            )
            for entry in entries[:4]:
                label = f'{category} / {entry["label"]}'
                if label in result_map:
                    label = f'{label} / {len(options) + 1}'
                options.append(label)
                result_map[label] = entry
                detail = html.escape(str(entry["detail"]))
                for term in sorted(set(_query_terms(query)), key=len, reverse=True):
                    escaped_term = html.escape(term)
                    detail = re.sub(
                        re.escape(escaped_term),
                        lambda match: f'<mark>{match.group(0)}</mark>',
                        detail, flags=re.IGNORECASE,
                    )
                highlighted.append(
                    f'<div class="search-hit"><b>{html.escape(entry["label"])}</b>'
                    f'<div>{detail}</div></div>'
                )

        st.session_state["_search_result_map"] = result_map
        st.selectbox(
            "Search results", options, index=None,
            key="search_choice_all",
            placeholder="Choose a result (? / ?, Enter)...",
            label_visibility="collapsed", on_change=_open_search_choice,
            args=("all",),
        )
        st.markdown("".join(highlighted), unsafe_allow_html=True)


def topbar(current):
    left, search, right = st.columns([1.05, 1.5, 1.05])
    with left:
        st.markdown(f'<div class="topline"><div class="crumb"><span class="cia-brand-mark" style="width:1.35rem;height:1.35rem;font-size:.78rem">&#10033;</span>&nbsp;Dashboard&nbsp; / &nbsp;<strong>{html.escape(current)}</strong></div></div>', unsafe_allow_html=True)
    with search:
        with st.container(key="search-shell"):
            search_panel()


def hero(title, subtitle, kicker="STUDENT CODE INTEGRITY AUDITOR"):

    st.markdown(f'<section class="hero"><div class="hero-kicker">{kicker}</div><h1>{title}</h1><p>{subtitle}</p></section>', unsafe_allow_html=True)



def metric_card(label, value, foot, tag, tagclass):

    st.markdown(f'<div class="metric-card"><div class="metric-orb"></div><div class="metric-label">{label}</div><div class="metric-value">{value}</div><div class="metric-foot">{foot}</div><div style="margin-top:.65rem"><span class="pill {tagclass}">{tag}</span></div></div>', unsafe_allow_html=True)



def run_analysis(progress=None):

    records = st.session_state.uploaded_files

    ast_engine, style_engine, llm_engine = ASTEngine(), StylometryEngine(), LLMEngine()

    results = {}

    for index, record in enumerate(records, start=1):
        if progress:
            progress(f"Running AST, stylometry and complexity · {index}/{len(records)}: {record['name']}")

        ast_result = ast_engine.analyze(record["content"], record["language"])

        style_result = style_engine.analyze(record["content"], record["language"])

        complexity = analyze_complexity(record["content"], record["language"])

        results[record["id"]] = {

            "ast": ast_result, "stylometry": style_result, "complexity": complexity,

            "llm": {"enabled": False, "status": "Not requested", "adherence_score": None,

                    "passed_constraints": [], "issues": [], "hints": [], "summary": ""},

            "risk": {}, "summary": "Static analysis completed.",

        }



    comparisons = []
    fragment_comparisons = []

    for index, (a, b) in enumerate(combinations(records, 2), start=1):

        if a["language"] != b["language"]:

            continue

        fragment_comparisons.extend(compare_fragments(
            a, b, results[a["id"]]["ast"].get("fragments", []),
            results[b["id"]]["ast"].get("fragments", []),
        ))

        comp = compare_analyses(results[a["id"]]["ast"], results[b["id"]]["ast"])

        if comp.get("comparable"):

            row = {"file_a": a["name"], "file_b": b["name"], "file_a_id": a["id"], "file_b_id": b["id"], **comp}

            comparisons.append(row)

            results[a["id"]].setdefault("similarity", []).append(row)

            results[b["id"]].setdefault("similarity", []).append(row)

        if progress:
            progress(f"Comparing same-language submissions · {index}")



    requirements = st.session_state.get("review_prompt_text", st.session_state.get("assignment_requirements", "")).strip()

    enable_llm = st.session_state.get("enable_llm", False)

    if enable_llm:

        provider = get_secret("LLM_PROVIDER", "gemini").lower()

        api_key = get_secret("OPENAI_API_KEY" if provider == "openai" else "GEMINI_API_KEY", "")

        model = get_secret("OPENAI_MODEL" if provider == "openai" else "GEMINI_MODEL",

                           "gpt-4o-mini" if provider == "openai" else "gemini-2.5-flash")

        for record in records:

            if progress:
                progress(f"Running optional {provider.upper()} review: {record['name']}")

            review_text = requirements
            if st.session_state.get("review_prompt_preset") == "Support the Other Analysis Engines":
                item = results[record["id"]]
                pair_evidence = [
                    {"other_file": c["file_b"] if c.get("file_a_id") == record["id"] else c["file_a"],
                     "similarity_percent": c.get("similarity_v1", c.get("similarity")),
                     "interpretation": c.get("interpretation_v1", c.get("interpretation"))}
                    for c in comparisons if record["id"] in (c.get("file_a_id"), c.get("file_b_id"))
                ]
                fragment_evidence = [
                    {"fragment_a": c["fragment_a"], "fragment_b": c["fragment_b"],
                     "similarity_v1_raw": c.get("similarity_v1_raw"), "similarity_v4": c.get("similarity_v4")}
                    for c in fragment_comparisons if record["id"] in (c.get("file_a_id"), c.get("file_b_id"))
                ]
                evidence = {
                    "ast": {k: item["ast"].get(k) for k in ("parse_status", "syntax_valid", "functions", "classes", "branches", "loops")},
                    "stylometry": {k: item["stylometry"].get(k) for k in ("stylometry_score", "band", "interpretation", "signals")},
                    "complexity": item.get("complexity"),
                    "risk": calculate_risk({
                        "max_similarity": max([c["similarity"] for c in comparisons if record["id"] in (c.get("file_a_id"), c.get("file_b_id"))], default=None),
                        "stylometry_score": item["stylometry"]["stylometry_score"],
                        "syntax_valid": item["ast"]["syntax_valid"],
                    }),
                    "pairwise_comparisons": pair_evidence, "fragment_matches": fragment_evidence,
                }
                review_text += "\n\nACTUAL LOCAL ANALYSIS EVIDENCE (JSON; interpret only these supplied findings):\n" + json.dumps(evidence, ensure_ascii=False, default=str)

            results[record["id"]]["llm"] = llm_engine.analyze(

                record["content"], record["language"], review_text,

                api_key=api_key, model=model, provider=provider

            )



    for record in records:

        item = results[record["id"]]

        relevant = [c["similarity"] for c in comparisons if record["id"] in (c.get("file_a_id"), c.get("file_b_id"))]

        item["risk"] = calculate_risk({

            "max_similarity": max(relevant) if relevant else None,

            "stylometry_score": item["stylometry"]["stylometry_score"],

            "syntax_valid": item["ast"]["syntax_valid"],

        })

    st.session_state.analysis_results = results

    st.session_state.comparisons = comparisons

    st.session_state.fragment_comparisons = fragment_comparisons

    engines = ["AST structural analysis", "Stylometry", "Complexity", "Pairwise comparisons"]
    llm_failures = [r["name"] for r in records if enable_llm and results[r["id"]]["llm"].get("status") != "Completed"]
    if enable_llm:
        engines.append("LLM review")
    st.session_state["analysis_completion"] = {
        "partial": bool(llm_failures), "engines": engines,
        "detail": "LLM review needs attention for: " + ", ".join(llm_failures) if llm_failures else "",
    }



def render_overview():

    topbar("Overview")

    completion = st.session_state.pop("analysis_completion", None)
    if completion:
        message = "Analysis completed" if not completion["partial"] else "Analysis completed with a partial LLM review"
        message += ". Engines: " + ", ".join(completion["engines"]) + "."
        if completion["detail"]:
            message += " " + completion["detail"]
        (st.warning if completion["partial"] else st.success)(message)
        st.toast("Analysis results are ready on Overview.", icon="✅")

    hero("Integrity Overview", "Monitor source submissions, inspect structural similarities and review transparent code-style signals from one workspace.")

    records = st.session_state.uploaded_files

    results = st.session_state.analysis_results

    n = len(records)

    analyzed = len(results)

    comparisons = st.session_state.comparisons

    flagged_pairs = sum(c["similarity"] >= 75 for c in comparisons)

    mean_style = round(sum(r["stylometry"]["stylometry_score"] for r in results.values()) / analyzed, 1) if analyzed else None

    syntax_issues = sum(not r["ast"]["syntax_valid"] for r in results.values())

    cols = st.columns(4)

    values = [

        ("Total submissions", f"{n:,}", f"{analyzed} analyzed · {sum(x['line_count'] for x in records):,} lines", "LIVE", "pill-green"),

        ("High similarity pairs", f"{flagged_pairs:,}", f"{len(comparisons)} same-language comparisons", "ENGINE 1", "pill-red"),

        ("Stylometry average", f"{mean_style:.1f}" if mean_style is not None else "—", "Heuristic style-anomaly indicator", "ENGINE 2", "pill-amber"),

        ("Syntax issues", f"{syntax_issues:,}", "Parser errors / incomplete parses", "PARSER", "pill-green" if syntax_issues == 0 else "pill-amber"),

    ]

    for col, args in zip(cols, values):

        with col: metric_card(*args)

    st.write("")

    c1,c2,c3 = st.columns([1,1,1.8])

    with c1:

        if st.button("＋ Add submissions", type="primary", use_container_width=True):

            st.session_state["navigate_to"] = "Upload & Analyze"

            st.rerun()

    with c2:

        if st.button("↻ Re-run engines", use_container_width=True, disabled=not bool(records)):

            with st.status("Refreshing analysis...", expanded=False) as status:
                run_analysis(progress=lambda message: status.update(label=message, state="running"))
                status.update(label="Analysis refreshed.", state="complete")
            st.rerun()

    with c3:

        st.markdown('<div class="small-muted" style="padding:.55rem 0">Metrics are computed from the current workspace. No demo counts are mixed into live results.</div>', unsafe_allow_html=True)



    left,right = st.columns([1.55,1])

    with left:

        with card("panel-1"):

            st.markdown('<div class="section-heading">Structural similarity by comparison</div><div class="section-caption">Engine 1 · same-language submissions only</div>',unsafe_allow_html=True)

            if comparisons:

                fig=go.Figure()

                labels=[f'{c["file_a"][:16]} ↔ {c["file_b"][:16]}' for c in comparisons[:12]]

                vals=[c["similarity"] for c in comparisons[:12]]

                fig.add_trace(go.Scatter(x=list(range(len(vals))),y=vals,mode="lines+markers",name="Similarity",

                                         line=dict(color="#39d98a",width=2.5,shape="spline"),

                                         marker=dict(size=7,color=["#f05252" if v>=75 else "#39d98a" for v in vals])))

                fig.update_layout(height=250,margin=dict(l=5,r=5,t=12,b=35),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",

                    font=dict(color="#8c929a",size=9),xaxis=dict(tickmode="array",tickvals=list(range(len(labels))),ticktext=labels,showgrid=False),

                    yaxis=dict(range=[0,100],showgrid=True,gridcolor="rgba(255,255,255,.06)",ticksuffix="%"),showlegend=False)

                st.plotly_chart(fig,use_container_width=True,config={"displayModeBar":False},key="overview_similarity")

            else:

                st.markdown('<div class="small-muted" style="padding:3rem 1rem;text-align:center">Add at least two submissions in the same language to populate structural comparisons.</div>',unsafe_allow_html=True)


    with right:

        with card("panel-2"):

            st.markdown('<div class="section-heading">Engine activity</div><div class="section-caption">Current workspace coverage</div>',unsafe_allow_html=True)

            engine_data=[("AST structural parser", analyzed, n),("Stylometry scanner",analyzed,n),

                         ("LLM evaluator",sum(1 for r in results.values() if r["llm"].get("status")=="Completed"),n)]

            for label,count,total in engine_data:

                pct=100*count/max(1,total)

                st.markdown(f'<div style="display:flex;justify-content:space-between;font-size:.75rem;margin:.8rem 0 .25rem"><span>{label}</span><span>{count}/{total}</span></div>',unsafe_allow_html=True)

                st.progress(pct/100)

            st.markdown('<div class="small-muted">LLM engine requires an API key and assignment requirements.</div>',unsafe_allow_html=True)




    st.write("")

    left,middle,right=st.columns([1.2,1.05,.9])

    with left:

        with card("panel-3"):

            st.markdown('<div class="section-heading">Recent analysis activity</div><div class="section-caption">Latest workspace submissions</div>',unsafe_allow_html=True)

            for rec in records[-5:][::-1]:

                res=results.get(rec["id"],{})

                status="Analyzed" if res else "Awaiting analysis"

                cls="pill-green" if res else "pill-amber"

                st.markdown(f'<div class="activity-row"><div class="activity-icon">⌘</div><div style="flex:1;min-width:0"><div class="activity-title">{html.escape(str(rec["name"]))}</div><div class="activity-sub">{html.escape(str(rec["language"]))} · {rec["line_count"]} lines</div></div><div class="activity-right"><span class="pill {cls}">{status}</span></div></div>',unsafe_allow_html=True)

            if not records: st.markdown('<div class="small-muted">No submissions yet. Add code to begin.</div>',unsafe_allow_html=True)


    with middle:

        with card("panel-4"):

            st.markdown('<div class="section-heading">Similarity review flow</div><div class="section-caption">Top structural matches</div>',unsafe_allow_html=True)

            for c in sorted(comparisons,key=lambda x:x["similarity"],reverse=True)[:3]:

                col="negative" if c["similarity"]>=75 else "positive"

                st.markdown(f'<div class="flow-row"><div class="flow-node">{html.escape(str(c["file_a"])[:12])}</div><div class="flow-arrow">↔</div><div class="flow-node">{html.escape(str(c["file_b"])[:12])}<br><span class="{col}">{c["similarity"]:.1f}%</span></div></div>',unsafe_allow_html=True)

            if not comparisons: st.markdown('<div class="small-muted" style="padding:1.2rem 0">Pairwise flows appear when multiple same-language files have been analyzed.</div>',unsafe_allow_html=True)


    with right:

        with card("panel-5"):

            st.markdown('<div class="section-heading">Code activity</div><div class="section-caption">Lines per submission</div>',unsafe_allow_html=True)

            vals=[r["line_count"] for r in records[-10:]]

            heat_html=''.join(f'<div class="heat {"l"+str(min(4,1+v//25)) if v else ""}'+'></div>' for v in vals)

            st.markdown(f'<div class="heatmap">{heat_html or "".join(["<div class=heat></div>" for _ in range(28)])}</div><div class="small-muted" style="margin-top:.7rem">{sum(vals):,} lines across recent files</div>',unsafe_allow_html=True)




    st.write("")

    st.markdown('<div class="small-muted">ENGINE OUTPUTS · LIVE</div>',unsafe_allow_html=True)

    a,b,c,d=st.columns(4)

    a.metric("Files analyzed",analyzed)

    b.metric("Pair comparisons",len(comparisons))

    c.metric("Avg. stylometry",f"{mean_style:.1f}/100" if mean_style is not None else "—")

    d.metric("LLM reviews",sum(1 for r in results.values() if r["llm"].get("status")=="Completed"))

    summary = build_final_analysis_summary(
        records, results, comparisons, st.session_state.get("fragment_comparisons", [])
    )
    st.write("")
    with card("final-analysis-summary"):
        st.markdown('<div class="section-heading">Final Analysis Summary</div>', unsafe_allow_html=True)
        st.caption("A simple explanation of what the analysis found.")
        summary_columns = st.columns(2)

        with summary_columns[0]:
            with card("summary-structural"):
                st.markdown("**AST / Structural Analysis**")
                st.write(summary["ast"]["text"])
                st.caption(
                    f"Analyzed {summary['ast']['analyzed']}/{summary['submission_count']} submissions · "
                    f"{summary['ast']['functions']} functions · {summary['ast']['classes']} classes · "
                    f"{summary['ast']['branches']} decision points · {summary['ast']['loops']} loops"
                    if summary["ast"]["analyzed"] else "Not available"
                )

        with summary_columns[1]:
            with card("summary-tokens"):
                st.markdown("**Token / Pattern Analysis**")
                st.write(summary["tokens"]["text"])

        with summary_columns[0]:
            with card("summary-stylometry"):
                st.markdown("**Stylometry Analysis**")
                st.write(summary["stylometry"]["text"])
                if summary["stylometry"]["signals"]:
                    st.caption("Measured style signals")
                    for signal in summary["stylometry"]["signals"]:
                        st.write(f"• {signal}")

        with summary_columns[1]:
            with card("summary-fragments"):
                st.markdown("**Fragment-Level Analysis · V1 / V4**")
                st.write(summary["fragments"]["text"])
                for match in summary["fragments"]["matches"][:8]:
                    a, b = match["fragment_a"], match["fragment_b"]
                    name_a = str(a.get("name") or "Unnamed function or method")
                    name_b = str(b.get("name") or "Unnamed function or method")
                    location_a = f"lines {a['start_line']}–{a['end_line']}" if a.get("start_line") and a.get("end_line") else "line range unavailable"
                    location_b = f"lines {b['start_line']}–{b['end_line']}" if b.get("start_line") and b.get("end_line") else "line range unavailable"
                    st.write(f"{match['file_a']}: {name_a} ({location_a}) ↔ {match['file_b']}: {name_b} ({location_b})")
                    scores = []
                    if match["v1"] is not None:
                        scores.append(f"V1 {match['v1']:.1f}/100")
                    if match["v4"] is not None:
                        scores.append(f"V4 experimental {match['v4']:.1f}/100")
                    if scores:
                        st.caption(" · ".join(scores))
                if len(summary["fragments"]["matches"]) > 8:
                    st.caption(f"Showing 8 of {len(summary['fragments']['matches'])} stored matches.")

        with summary_columns[0]:
            with card("summary-complexity"):
                st.markdown("**Complexity Analysis**")
                st.write(summary["complexity"]["text"])
                for values in summary["complexity"]["files"][:5]:
                    st.write(
                        f"{values['name']}: {values.get('functions', '—')} functions, "
                        f"{values.get('branches', '—')} decision points, {values.get('loops', '—')} loops"
                    )

        with summary_columns[1]:
            with card("summary-risk"):
                st.markdown("**Review Priority**")
                st.write(summary["risk"]["text"])
                st.write(summary["risk"]["recommendation"])

        with summary_columns[0]:
            with card("summary-llm"):
                st.markdown("**Optional LLM Requirement Review**")
                st.write(summary["llm"]["text"])
                for review in summary["llm"]["reviews"]:
                    st.write(review["name"])
                    if review["summary"]:
                        st.write(review["summary"])
                    if review["adherence_score"] is not None:
                        st.caption(f"Requirement adherence: {review['adherence_score']}/100")
                    for issue in review["issues"]:
                        st.write(f"Finding: {issue}")
                    for hint in review["hints"]:
                        st.write(f"Suggestion: {hint}")

        with summary_columns[1]:
            with card("summary-ai-likelihood"):
                st.markdown("**AI-Writing Likelihood**")
                st.write(f"Assessment: {summary['ai_likelihood']['assessment']}")
                st.write(summary["ai_likelihood"]["explanation"])
                if summary["ai_likelihood"]["signals"]:
                    st.caption("Available style signals (not AI-detection signals)")
                    for signal in summary["ai_likelihood"]["signals"]:
                        st.write(f"• {signal}")
                st.warning(summary["ai_likelihood"]["disclaimer"])

        st.markdown("**What should a reviewer take away?**")
        conclusion = summary["conclusion"]
        st.write(f"Structural similarity: {conclusion['structural_similarity']}.")
        st.write(f"Token patterns: {conclusion['token_patterns']}.")
        st.write(
            "Matching code fragments: "
            + (str(conclusion["matching_fragments"]) if conclusion["matching_fragments"] is not None else "Unavailable")
            + "."
        )
        st.write(f"Coding-style similarity: {conclusion['coding_style_similarity']}.")
        st.write(f"AI-writing indicators: {conclusion['ai_indicators']}.")
        st.write(f"Review recommendation: {conclusion['review_recommendation']}")



def render_upload():

    topbar("Upload & Analyze")

    hero("Upload & Analyze", "Paste source code or add a batch of files. All selected submissions are analyzed locally; the optional LLM layer runs only when configured.", "SUBMISSION WORKSPACE")

    with card("upload-paste"):
        st.markdown('<div class="section-heading">Add code by pasting</div><div class="section-caption">Useful for a quick single submission. Choose the language explicitly.</div>',unsafe_allow_html=True)

        with st.form("paste_form",clear_on_submit=True):

            p1,p2=st.columns([1,2])

            with p1:

                paste_lang=st.selectbox("Programming language",LANGUAGES,key="paste_lang")

                paste_name=st.text_input("Submission name",value="pasted_submission")

            with p2:

                pasted=st.text_area("Paste code here",height=170,placeholder="Paste Python, JavaScript or C source code...")

            submit_paste=st.form_submit_button("＋ Add pasted submission",type="primary",use_container_width=True)

            if submit_paste:

                if pasted.strip():

                    name=paste_name.strip() or "pasted_submission"

                    ext={"Python":".py","JavaScript":".js","C":".c"}[paste_lang]

                    if not name.lower().endswith(ext): name+=ext

                    from utils.file_handler import validate_filename
                    filename_ok, filename_error = validate_filename(name)
                    if not filename_ok:
                        st.error(filename_error)
                    else:
                        raw=pasted.encode("utf-8")
                        limit_error = validate_source_limits(pasted)
                        decoded_ok, _, decode_error = decode_source(raw)
                        if len(raw) > MAX_FILE_SIZE:
                            st.error(f"Pasted source exceeds the {MAX_FILE_SIZE // (1024 * 1024)} MB limit.")
                        elif not decoded_ok:
                            st.error(decode_error)
                        elif limit_error:
                            st.error(limit_error)
                        else:
                            from utils.file_handler import _make_record

                            rec=_make_record(name,raw,pasted,"Pasted UTF-8",paste_lang)

                            if add_record(rec):
                                st.success(f"Added {name}.")
                            else:
                                st.info(f"{name} has the same content as a file already in your workspace. No duplicate was added.")

                else:

                    st.error("Paste some source code before adding.")



    st.divider()

    with card("upload-files"):
        st.markdown('<div class="section-heading">Upload files</div><div class="section-caption">Supported: .py, .js, .c, .txt and text-based .pdf · up to 20 files per batch.</div>',unsafe_allow_html=True)

        generic_lang=st.selectbox("Language for .txt and .pdf files",LANGUAGES,key="generic_upload_language")

        uploads=st.file_uploader("Choose multiple submissions",type=["py","js","c","txt","pdf"],accept_multiple_files=True,key=f"uploads_{st.session_state.upload_version}")

        if st.button("Validate & add files",type="primary",disabled=not bool(uploads),use_container_width=False):

            valid,invalid,duplicates=process_new_uploads(
                uploads,generic_lang,st.session_state.uploaded_files
            )

            added=0
            for item in valid:
                added += int(add_record(item))
            duplicates += len(valid)-added

            st.session_state.invalid_files=invalid

            summary=[]
            if added:
                summary.append(f"{added} file{'s' if added != 1 else ''} added successfully.")
            if duplicates:
                summary.append(f"{duplicates} duplicate file{'s' if duplicates != 1 else ''} skipped.")
            if invalid:
                summary.append(f"{len(invalid)} invalid file{'s' if len(invalid) != 1 else ''} rejected.")
            message=" ".join(summary)
            if added:
                st.success(message)
            elif duplicates:
                st.info(message + " No duplicates were added.")
            elif invalid:
                st.warning("No files were added. " + message)

            for item in valid:
                if item.get("validation_note"):
                    st.info(f"{item['name']}: {item['validation_note']}")

    if st.session_state.invalid_files:

        with st.expander(f"Rejected files ({len(st.session_state.invalid_files)})",expanded=True):

            for item in st.session_state.invalid_files:

                st.error(f'{item["name"]}: {item["error"]}')

    records=st.session_state.uploaded_files

    with card("workspace-metrics"):
        st.write("")

        m1,m2,m3,m4=st.columns(4)

        m1.metric("Workspace files",len(records))

        m2.metric("Source lines",f'{sum(r["line_count"] for r in records):,}')

        m3.metric("Languages",len({r["language"] for r in records}))

        m4.metric("Workspace size",f'{sum(r["size"] for r in records)/(1024*1024):.2f} MB')

    if records:

        with card("workspace-preview"):
            with st.expander("Review workspace files",expanded=False):
                record_by_id = {r["id"]: r for r in records}
                record_ids = list(record_by_id)
                header = st.columns([4.2, 1.25, .65, .9, 1.1, .65])
                for column, label in zip(header, ("File", "Language", "Lines", "Size KB", "Analyzed", "Actions")):
                    column.markdown(f"**{label}**")
                delete_candidate = st.session_state.get("workspace_delete_candidate")
                delete_location = st.session_state.get("workspace_delete_confirmation_location")
                for record in records:
                    row = st.columns([4.2, 1.25, .65, .9, 1.1, .65])
                    row[0].text(str(record["name"]))
                    row[1].text(str(record["language"]))
                    row[2].text(f'{record["line_count"]:,}')
                    row[3].text(f'{record["size"] / 1024:.1f}')
                    row[4].text("Yes" if record["id"] in st.session_state.analysis_results else "No")
                    with row[5]:
                        with st.container(key=f"workspace-row-delete-{record['id']}"):
                            if st.button(
                                "🗑", key=f"workspace_row_delete_{record['id']}",
                                help="Delete this file", use_container_width=True,
                            ):
                                st.session_state["workspace_delete_candidate"] = record["id"]
                                st.session_state["workspace_delete_confirmation_location"] = "row"
                                st.rerun()
                    if delete_candidate == record["id"] and delete_location == "row":
                        st.warning("Delete this workspace file? Its stored analysis and comparison evidence will also be removed.")
                        st.code(str(record["name"]))
                        confirm_col, cancel_col, _ = st.columns([1.1, 1, 4])
                        if confirm_col.button("Confirm delete", key=f"workspace_row_delete_confirm_{record['id']}"):
                            delete_workspace_file(record["id"])
                            st.rerun()
                        if cancel_col.button("Cancel", key=f"workspace_row_delete_cancel_{record['id']}"):
                            st.session_state.pop("workspace_delete_candidate", None)
                            st.session_state.pop("workspace_delete_confirmation_location", None)
                            st.rerun()
                    st.markdown('<hr class="workspace-file-row-divider">', unsafe_allow_html=True)

                if st.session_state.get("workspace_preview_id") not in record_by_id:
                    st.session_state["workspace_preview_id"] = record_ids[0]
                sel=st.selectbox("Preview source",options=record_ids,key="workspace_preview_id",
                                 format_func=lambda x:f"{record_by_id[x]['name']} · {record_by_id[x]['language']} · {record_by_id[x]['size']:,} bytes")

                item=next(r for r in records if r["id"]==sel)

                st.code(item["content"],language={"Python":"python","JavaScript":"javascript","C":"c"}[item["language"]],line_numbers=True)

                d1,d2,d3=st.columns(3)

                d1.download_button("Download selected file",item["content"],file_name=item["name"],mime="text/plain",use_container_width=True)

                d2.download_button("Download source ZIP",create_source_archive(records),file_name="code-auditor-submissions.zip",mime="application/zip",use_container_width=True)

                if d3.button("Delete selected file", key="delete_workspace_file_request", use_container_width=True):
                    st.session_state["workspace_delete_candidate"] = sel
                    st.session_state["workspace_delete_confirmation_location"] = "preview"
                    st.rerun()

                candidate_id = st.session_state.get("workspace_delete_candidate")
                if candidate_id in record_by_id and st.session_state.get("workspace_delete_confirmation_location") == "preview":
                    candidate = record_by_id[candidate_id]
                    st.warning(f"Delete this selected file ({candidate['language']}, {candidate['size']:,} bytes)? Its saved results and pairwise evidence will also be removed.")
                    st.code(candidate["name"])
                    confirm_col, cancel_col, _ = st.columns([1.2, 1, 4])
                    if confirm_col.button("Confirm file deletion", key="confirm_workspace_file_delete"):
                        delete_workspace_file(candidate_id)
                        st.session_state.pop("workspace_delete_candidate", None)
                        st.rerun()
                    if cancel_col.button("Cancel", key="cancel_workspace_file_delete"):
                        st.session_state.pop("workspace_delete_candidate", None)
                        st.session_state.pop("workspace_delete_confirmation_location", None)
                        st.rerun()
                elif candidate_id and st.session_state.get("workspace_delete_confirmation_location") == "preview":
                    st.session_state.pop("workspace_delete_candidate", None)
                    st.session_state.pop("workspace_delete_confirmation_location", None)

        st.divider()

        with card("upload-review"):
            st.markdown('<div class="section-heading">Engine 3 - Optional LLM review</div><div class="section-caption">Choose a review focus, inspect its prompt, then customize it if needed. Reviews are assistance and do not assess authorship.</div>',unsafe_allow_html=True)

            st.selectbox("Ready-made review prompt", list(REVIEW_PROMPTS), key="review_prompt_preset", on_change=sync_review_prompt)
            if "review_prompt_text" not in st.session_state:
                st.session_state["review_prompt_text"] = REVIEW_PROMPTS["Codebase Overview and Architecture"]
            st.text_area("Review prompt", height=140, key="review_prompt_text", placeholder="Write a focused code review request...")

            selected_provider=get_secret("LLM_PROVIDER","gemini").lower()

            api_available=bool(get_secret("OPENAI_API_KEY" if selected_provider=="openai" else "GEMINI_API_KEY",""))

            st.checkbox("Run optional LLM review for each submission",key="enable_llm",help="Requires a configured provider API key in .env or Streamlit secrets.")

            st.caption(f"{selected_provider.upper()} key status: " + ("Configured" if api_available else "Not configured — local Engines 1 and 2 still work."))

            if st.button("Run all available engines", type="primary", use_container_width=True, disabled=st.session_state.get("analysis_running", False)):
                st.session_state["analysis_running"] = True
                try:
                    with st.status("Starting analysis...", expanded=True) as status:
                        run_analysis(progress=lambda message: status.update(label=message, state="running"))
                        status.update(label="Analysis finished. Opening Overview...", state="complete", expanded=False)
                    st.session_state["analysis_running"] = False
                    st.session_state["navigate_to"] = "Overview"
                    st.rerun()
                except Exception:
                    logger.exception("Analysis failed from Upload & Analyze")
                    st.session_state["analysis_running"] = False
                    st.error("Analysis could not be completed. Check the selected files and try again.")

        if st.button("Clear entire workspace", key="request_clear_workspace"):
            st.session_state["confirm_clear_workspace"] = True
            st.rerun()

        if st.session_state.get("confirm_clear_workspace"):
            st.warning(f"This will permanently remove all {len(records)} workspace file(s) and their analysis results.")
            clear_col, cancel_col = st.columns([1.3, 1])
            if clear_col.button("Confirm clear workspace", key="confirm_clear_workspace_button", type="primary"):
                clear_workspace()
                st.session_state.pop("confirm_clear_workspace", None)
                st.rerun()
            if cancel_col.button("Cancel", key="cancel_clear_workspace"):
                st.session_state.pop("confirm_clear_workspace", None)
                st.rerun()

    else:

        st.info("Workspace is empty. Paste a code sample or upload one or more files.")



def _select_comparison_match(index):
    st.session_state["comparison_viewer_fragment"] = index


@st.fragment
def render_comparison_viewer(records):
    """Render a read-only source comparison using already stored analysis evidence."""
    st.markdown('<div class="section-heading">Side-by-side comparison viewer</div>', unsafe_allow_html=True)
    pairs = compatible_record_pairs(records)
    if not pairs:
        st.caption("Add at least two submissions with source code in the same language to compare them.")
        return

    by_id = {item["id"]: item for item in records}
    first_id, second_id = pairs[0]
    first_ids = list(dict.fromkeys(pair[0] for pair in pairs))
    left, right = st.columns(2)
    with left:
        file_a_id = st.selectbox(
            "Submission A", options=first_ids, key="comparison_viewer_file_a",
            format_func=lambda item_id: by_id[item_id]["name"],
        )
    candidates = [b_id for a_id, b_id in pairs if a_id == file_a_id]
    if not candidates:
        candidates = [b_id for a_id, b_id in pairs if b_id == file_a_id]
    if not candidates:
        file_a_id = first_id
        candidates = [second_id]
    if st.session_state.get("comparison_viewer_file_b") not in candidates:
        st.session_state["comparison_viewer_file_b"] = candidates[0]
    with right:
        file_b_id = st.selectbox(
            "Submission B", options=candidates, key="comparison_viewer_file_b",
            format_func=lambda item_id: by_id[item_id]["name"],
        )

    record_a, record_b = by_id[file_a_id], by_id[file_b_id]
    st.caption(f"{record_a['language']} · source shown as submitted · scores below are stored analysis results")
    stored_pair = next((item for item in st.session_state.get("comparisons", [])
                        if {item.get("file_a_id"), item.get("file_b_id")} == {file_a_id, file_b_id}), None)
    if stored_pair:
        metrics = st.columns(3)
        metrics[0].metric("Whole-file V1", f"{stored_pair.get('similarity_v1', stored_pair.get('similarity', '—'))}%")
        metrics[1].metric("Whole-file V2", f"{stored_pair.get('similarity_v2', '—')}%")
        metrics[2].metric("Whole-file V3", f"{stored_pair.get('similarity_v3', '—')}%")

    fragment_matches = orient_fragment_matches(
        st.session_state.get("fragment_comparisons", []), file_a_id, file_b_id
    )
    modes = ["Side-by-side diff", "Fragment evidence", "Full source"]
    mode = st.radio("View", modes, horizontal=True, key="comparison_viewer_mode")
    word_wrap = st.toggle("Word wrap", value=True, key="comparison_viewer_word_wrap")
    diff_rows = None
    if mode == "Side-by-side diff":
        cache = st.session_state.setdefault("_comparison_viewer_diff_cache", {})
        diff_rows = cached_line_diff(cache, record_a, record_b)
        if diff_rows is None:
            st.info("This pair is too large for line diff. Full source remains available in bounded windows.")

    selected_index = 0
    selected = None
    if mode == "Fragment evidence":
        if not fragment_matches:
            st.info("No stored fragment matches exist for this pair. Fragment scores are never recalculated here.")
        else:
            key = "comparison_viewer_fragment"
            if st.session_state.get(key, 0) >= len(fragment_matches):
                st.session_state[key] = len(fragment_matches) - 1
            selected_index = st.selectbox(
                "Fragment match", range(len(fragment_matches)),
                format_func=lambda i: f"Match {i + 1} of {len(fragment_matches)} · "
                f"{fragment_matches[i].get('fragment_a', {}).get('name', 'Fragment')} ↔ "
                f"{fragment_matches[i].get('fragment_b', {}).get('name', 'Fragment')}",
                key=key,
            )
            match = fragment_matches[selected_index]
            selected_ranges = selected_fragment_ranges(
                fragment_matches, selected_index,
                len(source_lines(record_a["content"])), len(source_lines(record_b["content"])),
            )
            nav1, nav2, nav3 = st.columns([1, 1, 4])
            with nav1:
                st.button(
                    "Previous", disabled=selected_index == 0, key="comparison_fragment_prev",
                    on_click=_select_comparison_match,
                    args=(step_match_index(selected_index, len(fragment_matches), -1),),
                )
            with nav2:
                st.button(
                    "Next", disabled=selected_index >= len(fragment_matches) - 1, key="comparison_fragment_next",
                    on_click=_select_comparison_match,
                    args=(step_match_index(selected_index, len(fragment_matches), 1),),
                )
            fragment_a, fragment_b = match.get("fragment_a", {}), match.get("fragment_b", {})
            if selected_ranges:
                range_a, range_b = selected_ranges
                st.markdown(
                    f"**Match {selected_index + 1} of {len(fragment_matches)}** · "
                    f"Submission A: `{html.escape(str(fragment_a.get('name', 'Fragment')))}` "
                    f"lines {range_a[0]}–{range_a[1]} · "
                    f"Submission B: `{html.escape(str(fragment_b.get('name', 'Fragment')))}` "
                    f"lines {range_b[0]}–{range_b[1]}"
                )
                selected = (match, range_a, range_b)
            else:
                st.warning("This stored match has a missing or invalid source range; no source lines are highlighted.")
            score_a = match.get("similarity_v1_raw", "—")
            score_b = match.get("similarity_v4", "—")
            st.caption(f"Stored fragment V1 raw: {score_a}% · Stored fragment V4 (experimental): {score_b}%")
            st.caption("Stored evidence only; these values are not recalculated or combined here.")

    if mode in {"Full source", "Fragment evidence"} or diff_rows is None:
        if mode == "Side-by-side diff" and diff_rows is None:
            st.caption("Showing source instead of a diff because this pair exceeds the diff size limit.")
        source_a, source_b = source_lines(record_a["content"]), source_lines(record_b["content"])
        page_size = 240
        max_pages_a = max(1, (len(source_a) + page_size - 1) // page_size)
        max_pages_b = max(1, (len(source_b) + page_size - 1) // page_size)
        fragment_a_lines, fragment_b_lines = set(), set()
        selected_a_lines, selected_b_lines = set(), set()
        if selected:
            _, range_a, range_b = selected
            selected_a_lines.update(range(range_a[0], range_a[1] + 1))
            selected_b_lines.update(range(range_b[0], range_b[1] + 1))
            selection_token = (file_a_id, file_b_id, selected_index)
            if st.session_state.get("comparison_source_anchor") != selection_token:
                st.session_state["comparison_source_page_a"] = max(1, min(max_pages_a, (range_a[0] - 1) // page_size + 1))
                st.session_state["comparison_source_page_b"] = max(1, min(max_pages_b, (range_b[0] - 1) // page_size + 1))
                st.session_state["comparison_source_anchor"] = selection_token
        if st.session_state.get("comparison_source_page_a", 1) > max_pages_a:
            st.session_state["comparison_source_page_a"] = max_pages_a
        if st.session_state.get("comparison_source_page_b", 1) > max_pages_b:
            st.session_state["comparison_source_page_b"] = max_pages_b
        page_a_col, page_b_col = st.columns(2)
        with page_a_col:
            page_a = st.number_input("Submission A source page", min_value=1, max_value=max_pages_a,
                                     value=1, step=1, key="comparison_source_page_a")
        with page_b_col:
            page_b = st.number_input("Submission B source page", min_value=1, max_value=max_pages_b,
                                     value=1, step=1, key="comparison_source_page_b")
        start_a, start_b = (page_a - 1) * page_size, (page_b - 1) * page_size
        rows_a = [{"a_line": i + 1, "a_text": line, "a_status": "unchanged"} for i, line in enumerate(source_a[start_a:start_a + page_size], start_a)]
        rows_b = [{"b_line": i + 1, "b_text": line, "b_status": "unchanged"} for i, line in enumerate(source_b[start_b:start_b + page_size], start_b)]
        code_a, code_b = st.columns(2)
        with code_a:
            st.markdown(f"**{html.escape(record_a['name'])}**", unsafe_allow_html=True)
            st.markdown(render_code_rows(rows_a, "a", record_a["language"], fragment_a_lines, selected_a_lines, word_wrap), unsafe_allow_html=True)
        with code_b:
            st.markdown(f"**{html.escape(record_b['name'])}**", unsafe_allow_html=True)
            st.markdown(render_code_rows(rows_b, "b", record_b["language"], fragment_b_lines, selected_b_lines, word_wrap), unsafe_allow_html=True)
        return

    fragment_a_lines, fragment_b_lines = set(), set()
    selected_a_lines, selected_b_lines = set(), set()
    if selected:
        match, a_range, b_range = selected
        selected_a_lines.update(range(a_range[0], a_range[1] + 1))
        selected_b_lines.update(range(b_range[0], b_range[1] + 1))
    st.markdown('<div class="comparison-legend"><span><i class="legend-added"></i>Added</span><span><i class="legend-removed"></i>Removed</span><span><i class="legend-changed"></i>Changed</span><span><i class="legend-unchanged"></i>Unchanged</span><span><i class="legend-fragment"></i>Fragment match</span></div>', unsafe_allow_html=True)
    diff_page_size = 240
    max_diff_pages = max(1, (len(diff_rows) + diff_page_size - 1) // diff_page_size)
    if selected:
        target = fragment_diff_row(diff_rows, "a", selected[1][0])
        default_page = min(max_diff_pages, (target or 0) // diff_page_size + 1)
    else:
        default_page = 1
    if selected and st.session_state.get("comparison_viewer_diff_page", default_page) != default_page:
        st.session_state["comparison_viewer_diff_page"] = default_page
    if st.session_state.get("comparison_viewer_diff_page", default_page) > max_diff_pages:
        st.session_state["comparison_viewer_diff_page"] = max_diff_pages
    diff_page = st.number_input("Diff page", min_value=1, max_value=max_diff_pages, value=default_page,
                                step=1, key="comparison_viewer_diff_page")
    row_start = (diff_page - 1) * diff_page_size
    diff_rows = diff_rows[row_start:row_start + diff_page_size]
    code_a, code_b = st.columns(2)
    with code_a:
        st.markdown(f"**{html.escape(record_a['name'])}**", unsafe_allow_html=True)
        st.markdown(render_code_rows(diff_rows, "a", record_a["language"], fragment_a_lines, selected_a_lines, word_wrap), unsafe_allow_html=True)
    with code_b:
        st.markdown(f"**{html.escape(record_b['name'])}**", unsafe_allow_html=True)
        st.markdown(render_code_rows(diff_rows, "b", record_b["language"], fragment_b_lines, selected_b_lines, word_wrap), unsafe_allow_html=True)


def render_results():

    topbar("Audit Results")

    hero("Audit Results", "Inspect per-file structural parsing, code-style statistics, pairwise similarity and optional assignment feedback.", "ANALYSIS REPORT")

    records=st.session_state.uploaded_files

    results=st.session_state.analysis_results

    if not records:

        st.info("Add submissions in Upload & Analyze first.")

        return

    if not results:

        st.warning("Files are in the workspace but engines have not been run yet.")

        if st.button("Run all available engines", type="primary", disabled=st.session_state.get("analysis_running", False)):
            st.session_state["analysis_running"] = True
            try:
                with st.status("Starting analysis...", expanded=True) as status:
                    run_analysis(progress=lambda message: status.update(label=message, state="running"))
                    status.update(label="Analysis finished. Opening Overview...", state="complete", expanded=False)
                st.session_state["analysis_running"] = False
                st.session_state["navigate_to"] = "Overview"
                st.rerun()
            except Exception:
                logger.exception("Analysis failed from Audit Results")
                st.session_state["analysis_running"] = False
                st.error("Analysis could not be completed. Check the selected files and try again.")

        return

    st.markdown('<div class="section-heading">Submission results</div>',unsafe_allow_html=True)

    summary=[]

    for rec in records:

        res=results.get(rec["id"])

        if not res: continue

        summary.append({"File":rec["name"],"Language":rec["language"],"Parser":res["ast"]["parse_status"],

                        "Syntax": "Valid" if res["ast"]["syntax_valid"] else "Issue",

                        "Functions":res["ast"]["functions"],"Loops":res["ast"]["loops"],

                        "Stylometry":res["stylometry"]["stylometry_score"],

                        "Review priority":res["risk"]["review_score"]})

    render_html_table(summary)

    with card("comparison-viewer"):
        render_comparison_viewer(records)

    result_ids = [r["id"] for r in records if r["id"] in results]
    if st.session_state.get("selected_result_id") not in result_ids:
        st.session_state["selected_result_id"] = result_ids[0]
    selected=st.selectbox("Select submission", options=result_ids, key="selected_result_id",
                          format_func=lambda x:next(r["name"] for r in records if r["id"]==x))

    rec=next(r for r in records if r["id"]==selected)

    res=results[selected]

    st.divider()

    x1,x2,x3,x4=st.columns(4)

    x1.metric("Structural nodes",res["ast"]["node_count"])

    x2.metric("Functions",res["ast"]["functions"])

    x3.metric("Stylometry signal",f'{res["stylometry"]["stylometry_score"]}/100')

    x4.metric("Review priority",f'{res["risk"]["review_score"]}/100' if res["risk"]["review_score"] is not None else "—")

    left,right=st.columns([1.1,1])

    with left:

        with card("panel-6"):

            st.markdown('<div class="section-heading">Engine 1 · AST structural analysis</div>',unsafe_allow_html=True)

            st.write("Parser:",res["ast"]["parse_status"])

            st.write("Syntax:", "Valid" if res["ast"]["syntax_valid"] else "Issue detected")

            st.write("Fingerprint:",res["ast"]["structural_fingerprint"][:24]+"…")

            st.write("Structure counts:",f'{res["ast"]["functions"]} functions · {res["ast"]["classes"]} classes · {res["ast"]["branches"]} branches · {res["ast"]["loops"]} loops')

            if res["ast"].get("parse_error"): st.warning(res["ast"]["parse_error"])


    with right:

        with card("panel-7"):

            st.markdown('<div class="section-heading">Engine 2 · Stylometry</div>',unsafe_allow_html=True)

            st.metric("Style-anomaly indicator",f'{res["stylometry"]["stylometry_score"]}/100',res["stylometry"]["band"])

            st.write(res["stylometry"]["interpretation"])

            for signal in res["stylometry"]["signals"]: st.markdown("• "+signal)
            pep8 = res["stylometry"].get("pep8", {})
            if rec["language"] == "Python":
                if pep8.get("available"):
                    st.caption(f"PEP-8 diagnostics: {pep8.get('error_count', 0)} style issue(s). This is a style check, not an authorship signal.")
                else:
                    st.caption("PEP-8 diagnostics unavailable: " + str(pep8.get("note", "checker not installed")))


    st.write("")

    with card("panel-8"):

        st.markdown('<div class="section-heading">Stylometric feature profile</div>',unsafe_allow_html=True)

        feat=res["stylometry"]["features"]

        render_html_table([{"Feature":k.replace("_"," ").title(),"Value":v} for k,v in feat.items()])


    st.write("")

    with card("panel-9"):

        st.markdown('<div class="section-heading">Engine 3 · Assignment evaluator</div>',unsafe_allow_html=True)

        llm=res["llm"]

        st.write("Status:",llm.get("status","Not run"))

        if llm.get("adherence_score") is not None: st.metric("Requirement adherence",f'{llm["adherence_score"]}/100')

        if llm.get("summary"): st.write(llm["summary"])

        if llm.get("passed_constraints"):

            st.markdown("**Requirements apparently met**")

            for x in llm["passed_constraints"]: st.markdown("• "+str(x))

        if llm.get("issues"):

            st.markdown("**Potential gaps**")

            for x in llm["issues"]: st.warning(str(x))

        if llm.get("hints"):

            st.markdown("**Learning hints**")

            for x in llm["hints"]: st.info(str(x))


    st.write("")

    with card("panel-10"):

        st.markdown('<div class="section-heading">Pairwise similarity evidence</div>',unsafe_allow_html=True)

        related=[c for c in st.session_state.comparisons if rec["id"] in (c.get("file_a_id"), c.get("file_b_id"))]

        fragment_related = [c for c in st.session_state.get("fragment_comparisons", [])
                            if rec["id"] in (c.get("file_a_id"), c.get("file_b_id"))]

        st.markdown('<div class="section-heading">Function and method fragment matches</div>',unsafe_allow_html=True)
        if fragment_related:
            fragment_rows = []
            for c in fragment_related:
                left, right = c["fragment_a"], c["fragment_b"]
                other_name = c["file_b"] if c.get("file_a_id") == rec["id"] else c["file_a"]
                fragment_rows.append({
                    "Other submission": other_name,
                    "Fragment A": f'{left["name"]} (lines {left["start_line"]}–{left["end_line"]})',
                    "Fragment B": f'{right["name"]} (lines {right["start_line"]}–{right["end_line"]})',
                    "Language": left["language"],
                    "V1 raw fragment %": c["similarity_v1_raw"],
                    "V4 experimental %": c.get("similarity_v4", "Not available"),
                })
            render_html_table(fragment_rows)
            st.caption("V1 is the preserved raw fragment score. V4 is an experimental semantic-feature candidate; it is not calibrated for misconduct and never changes review priority.")
            with st.expander("View V4 component evidence", expanded=False):
                for c in fragment_related:
                    left, right = c["fragment_a"], c["fragment_b"]
                    st.markdown(f'**{left["name"]} ↔ {right["name"]}: {c.get("similarity_v4", "—")}%**')
                    components = c.get("components_v4", {})
                    render_html_table([
                        {"Feature family": key.replace("_", " ").title(), "Overlap %": value if value is not None else "No features"}
                        for key, value in components.items()
                    ])
        else:
            st.caption("No comparable function or method fragments were found for this submission.")

        if related:
            comparison_rows = []
            for c in related:
                comparison_rows.append({
                    "Other submission": c["file_b"] if c.get("file_a_id") == rec["id"] else c["file_a"],
                    "V1 similarity %": c.get("similarity_v1", c.get("similarity", "—")),
                    "V2 experimental %": c.get("similarity_v2", "Not available"),
                    "V3 logic-aware %": c.get("similarity_v3", "Not available"),
                    "AST structure V1 %": c.get("structure_similarity", "—"),
                    "Token n-grams V1 %": c.get("normalized_token_similarity", "—"),
                    "V1 interpretation": c.get("interpretation_v1", c.get("interpretation", "—")),
                    "V2 interpretation": c.get("interpretation_v2", "Not available"),
                })
            render_html_table(comparison_rows)

            st.caption(
                "V1 remains the default review-priority input. V2 and V3 are experimental comparison "
                "candidates shown for evaluation only; none of these scores is a misconduct verdict."
            )

            with st.expander("View V1 / V2 component breakdown", expanded=False):
                for index, c in enumerate(related, start=1):
                    other_name = c["file_b"] if c["file_a"] == rec["name"] else c["file_a"]
                    st.markdown(f"**{index}. {other_name}**")
                    v1_components = c.get("components_v1")
                    v2_components = c.get("components_v2")

                    if v1_components or v2_components:
                        left_breakdown, right_breakdown = st.columns(2)
                        with left_breakdown:
                            st.markdown("**V1 · Original scoring**")
                            if v1_components:
                                render_html_table([
                                    {"Component": name.title(), "Score %": value}
                                    for name, value in v1_components.items()
                                ])
                            else:
                                st.caption("V1 component details are unavailable for this stored result.")
                        with right_breakdown:
                            st.markdown("**V2 · Experimental scoring**")
                            if v2_components:
                                render_html_table([
                                    {"Component": name.title(), "Score %": value}
                                    for name, value in v2_components.items()
                                ])
                            else:
                                st.caption("V2 data is unavailable. Rerun analysis with the updated AST engine.")
                    else:
                        st.caption("This comparison predates the V1/V2 scoring update. Rerun analysis to generate both breakdowns.")
                    if index < len(related):
                        st.divider()

            with st.expander("View V3 logic-aware component breakdown", expanded=False):
                st.caption(
                    "V3 combines predicate/iteration/update patterns with local AST shapes, "
                    "operation/API features, tokens and normalized sequence. It is experimental "
                    "and must not be used as a standalone plagiarism decision."
                )
                for index, c in enumerate(related, start=1):
                    other_name = c["file_b"] if c["file_a"] == rec["name"] else c["file_a"]
                    st.markdown(f"**{index}. {other_name} · V3: {c.get('similarity_v3', '—')}%**")
                    v3_components = c.get("components_v3")
                    if v3_components:
                        render_html_table([
                            {"Component": name.replace("_", " ").title(), "Score %": value}
                            for name, value in v3_components.items()
                        ])
                    else:
                        st.caption("V3 details are unavailable. Rerun the audit with the updated engine.")
                    if index < len(related):
                        st.divider()
        else:
            st.caption("No same-language comparison is available. Add another submission in the same language.")


    with st.expander("View submitted source"):

        st.code(rec["content"],language={"Python":"python","JavaScript":"javascript","C":"c"}.get(rec["language"], "text"),line_numbers=True)

    st.warning("Review-priority and stylometry scores are indicators only. They are not proof of plagiarism or AI authorship.")



    st.divider()

    st.markdown('<div class="section-heading">Export faculty report</div>',unsafe_allow_html=True)

    try:

        pdf=build_pdf_report(records,results,st.session_state.comparisons,
                             st.session_state.get("fragment_comparisons", []))

        st.download_button("⇩ Download PDF audit report",data=pdf,file_name="student-code-integrity-audit.pdf",mime="application/pdf",type="primary")

    except Exception:
        logger.exception("PDF report generation failed")
        st.error("Could not generate the PDF report. Please try again.")



def render_roadmap():

    topbar("Development Roadmap")

    hero("Engineering Roadmap","The core analysis workflow is implemented in this release. Further tuning will follow measured evaluation, not assumed accuracy.","PROJECT DELIVERY")

    items=[

        ("Engine 1","AST structural parser","Python native AST; Esprima JavaScript AST; pycparser C AST; normalized pairwise comparison","Implemented"),

        ("Engine 2","Statistical stylometry","Shannon entropy, token diversity, comment density, indentation and formatting features","Implemented"),

        ("Engine 3","LLM requirement evaluator","Optional Gemini JSON review, requirement adherence and educational hints","Implemented · optional key"),

        ("Interface","Submission dashboard","Paste, multi-file upload, text PDF extraction, live metrics and PDF report","Implemented"),

        ("Next","Calibration and dataset evaluation","Human-labelled benchmark set, false-positive analysis, threshold tuning","Next phase"),

    ]

    for tag,title,detail,status in items:

        with card("roadmap-" + tag.lower().replace(" ", "-")):

            a,b,c=st.columns([1,4,1.7])

            a.markdown(f"**{tag}**")

            b.markdown(f"**{title}**")

            b.caption(detail)

            c.success(status) if status.startswith("Implemented") else c.info(status)



def render_about():

    topbar("About Project")

    hero("A student-focused code integrity toolkit","A local-first academic review assistant that combines compiler structure, statistical code-style features and optional LLM requirement feedback.","ABOUT CODEAUDITOR")

    st.markdown("### Three-engine architecture")

    cols=st.columns(3)

    cards=[

        ("01 · AST Structural Parser","Native Python AST plus Tree-sitter grammar parsing for JavaScript and C. Identifiers and literals are normalized for structural comparison."),

        ("02 · Statistical Stylometry","Measures Shannon entropy, token diversity, comment ratio, indentation consistency and formatting signals. It is not a trained AI detector."),

        ("03 · Smart Logic Evaluator","Optional Gemini-powered assignment requirement review with strict JSON output, issue summaries and student-friendly hints."),

    ]

    for index, (col, (title, body)) in enumerate(zip(cols, cards), start=1):
        with col:
            with card(f"about-{index}"):
                st.markdown(f'<div class="section-heading">{html.escape(title)}</div><div class="small-muted">{html.escape(body)}</div>', unsafe_allow_html=True)

    st.write("")

    st.info("The capstone presentation describes a five-step flow: script ingestion, AST normalization, stylometric scan, LLM prompt check and faculty report. This release implements those stages with an optional LLM provider and transparent offline fallbacks.")

    st.warning("Neither similarity nor code style can conclusively establish misconduct. Results are designed to support an instructor's review and a fair conversation with the student.")



page=render_sidebar()

if page=="Overview": render_overview()

elif page=="Upload & Analyze": render_upload()

elif page=="Audit Results": render_results()

elif page=="Development Roadmap": render_roadmap()

else: render_about()

st.markdown('<div class="footer">CODEAUDITOR · STUDENT CODE INTEGRITY · LOCAL-FIRST STATIC ANALYSIS</div>',unsafe_allow_html=True)
