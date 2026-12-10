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

div[class*="st-key-cia-card-"]{position:relative;isolation:isolate;overflow:hidden;border:1px solid rgba(255,255,255,.085);border-radius:16px;background:radial-gradient(ellipse at 100% 0%,rgba(255,255,255,.065),transparent 32%),radial-gradient(ellipse at 0% 100%,rgba(255,255,255,.025),transparent 38%),linear-gradient(145deg,#1b1e22,#111316);box-shadow:0 12px 30px rgba(0,0,0,.2);padding:var(--card-pad-y) var(--card-pad-x);gap:var(--card-gap);transition:border-color .18s ease}
div[class*="st-key-cia-card-"]:hover{border-color:rgba(255,255,255,.14)}
div[class*="st-key-cia-card-"] .section-caption{line-height:1.55;margin-bottom:.85rem}
.activity-row{padding:.82rem 0;line-height:1.45}
.activity-title{font-size:.8rem;line-height:1.4}
.activity-sub{font-size:.7rem;line-height:1.45}
.metric-value,[data-testid="stMetricValue"]{font-family:var(--font-heading);font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1}
/* Professional responsive sidebar: compact icon rail expands into a full workspace panel. */
@media (hover:hover) and (pointer:fine) and (min-width:900px){
  :root{
    --cia-sidebar-rail:clamp(4.25rem,5.2vw,4.7rem);
    --cia-sidebar-expanded:clamp(16.5rem,23vw,18.5rem);
    --cia-sidebar-ease:cubic-bezier(.22,.75,.25,1);
    --cia-sidebar-bg:#101216;
    --cia-sidebar-active:rgba(240,75,24,.13);
    --cia-sidebar-border:rgba(255,255,255,.075);
    --cia-sidebar-muted:#9299a3;
  }

  [data-testid="stSidebar"]{
    position:relative!important;left:0!important;inset-inline-start:0!important;
    margin-left:0!important;transform:none!important;
    flex:0 0 var(--cia-sidebar-rail)!important;
    width:var(--cia-sidebar-rail)!important;min-width:var(--cia-sidebar-rail)!important;
    max-width:var(--cia-sidebar-rail)!important;overflow:visible!important;
    align-self:stretch!important;z-index:300!important;background:transparent!important;border:0!important;
    outline:0!important;box-shadow:none!important;isolation:isolate;
  }
  [data-testid="stSidebarResizeHandle"]{display:none!important;pointer-events:none!important}
  [data-testid="stSidebar"]::before{
    content:"";position:absolute;left:0!important;right:auto!important;inset-block:0;width:var(--cia-sidebar-expanded);height:100%;
    z-index:-1;pointer-events:none;border-right:1px solid var(--cia-sidebar-border);
    background:linear-gradient(180deg,#12151a 0%,#0e1014 100%);
    box-shadow:10px 0 34px rgba(0,0,0,.17);
    transform:scaleX(calc(var(--cia-sidebar-rail) / var(--cia-sidebar-expanded)));
    transform-origin:left center;transition:transform .22s var(--cia-sidebar-ease);
  }
  [data-testid="stSidebar"]:hover::before{transform:scaleX(1)}

  [data-testid="stSidebarContent"],[data-testid="stSidebarUserContent"]{
    position:relative!important;left:0!important;margin-left:0!important;
    width:var(--cia-sidebar-expanded)!important;
    min-width:var(--cia-sidebar-expanded)!important;max-width:var(--cia-sidebar-expanded)!important;
    max-height:100dvh!important;overflow-y:auto!important;overflow-x:visible!important;
    box-sizing:border-box!important;border:0!important;outline:0!important;box-shadow:none!important;
    pointer-events:none!important;z-index:2;padding:1rem .85rem 7.2rem!important;
    scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.13) transparent;
  }
  [data-testid="stSidebar"]:hover [data-testid="stSidebarContent"],
  [data-testid="stSidebar"]:hover [data-testid="stSidebarUserContent"]{pointer-events:auto!important}
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"]{
    opacity:0;pointer-events:none;transition:opacity .13s ease;
  }
  [data-testid="stSidebar"]:hover [data-testid="stMarkdownContainer"]{
    opacity:1;pointer-events:auto;transition:opacity .16s ease .035s;
  }
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"]:has(.cia-brand){
    opacity:1!important;pointer-events:none!important;
  }

  /* Brand header: centred symbol in rail; symbol + wordmark when expanded. */
  [data-testid="stSidebar"] .cia-brand{
    display:flex;align-items:center;justify-content:center;
    width:var(--cia-sidebar-rail);min-height:2.85rem;
    margin:.05rem 0 1.15rem -.85rem;padding:0;white-space:nowrap;
    pointer-events:none!important;font-size:1.08rem;
  }
  [data-testid="stSidebar"] .cia-brand-mark{
    display:inline-grid;place-items:center;flex:none;width:2.35rem;height:2.35rem;
    margin:0;border:1px solid rgba(240,75,24,.28);border-radius:13px;
    color:#ff8058;background:radial-gradient(circle at 35% 20%,rgba(240,75,24,.2),rgba(240,75,24,.035) 72%),#191b20;
    box-shadow:0 7px 18px rgba(0,0,0,.18);
    transition:width .2s ease,height .2s ease,border-radius .2s ease;
  }
  [data-testid="stSidebar"] .cia-brand-mark svg{width:1.32rem;height:1.32rem;display:block}
  [data-testid="stSidebar"] .cia-brand-name{
    display:inline-block;width:0;overflow:hidden;margin:0;opacity:0;
    transform:translateX(-.25rem);transition:opacity .15s ease,transform .15s ease,width .15s ease;
    color:#f5f6f7!important;font-family:var(--font-heading);font-size:1.05rem;
    font-weight:750;letter-spacing:-.04em;
  }
  [data-testid="stSidebar"]:hover .cia-brand{
    justify-content:flex-start;width:100%;margin:.05rem 0 1.05rem 0;
  }
  [data-testid="stSidebar"]:hover .cia-brand-mark{
    width:2.15rem;height:2.15rem;border-radius:11px;
  }
  [data-testid="stSidebar"]:hover .cia-brand-name{
    width:auto;margin-left:.7rem;opacity:1;transform:translateX(0);transition-delay:.04s;
  }
  [data-testid="stSidebar"] .cia-brand-sub{display:none!important}

  /* Navigation heading and controls. Icon masks are vector SVGs for crisp scaling. */
  [data-testid="stSidebar"] .nav-section-heading{
    padding:.35rem .72rem .5rem!important;margin:0!important;
    color:#737c87!important;font-size:.63rem!important;font-weight:700!important;
    letter-spacing:.15em!important;line-height:1.3!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"]{
    width:100%!important;margin:.05rem 0 .3rem!important;
    opacity:1!important;pointer-events:auto!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"]{
    display:flex!important;flex-direction:column!important;align-items:stretch!important;
    gap:.28rem!important;width:100%!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label{
    --cia-nav-mask:none;
    position:relative!important;box-sizing:border-box!important;
    display:flex!important;align-items:center!important;justify-content:center!important;
    width:var(--cia-sidebar-rail)!important;min-width:var(--cia-sidebar-rail)!important;
    max-width:var(--cia-sidebar-rail)!important;min-height:2.85rem!important;
    padding:0!important;margin:0 0 0 -.85rem!important;
    border:1px solid transparent!important;border-radius:12px!important;
    color:#aeb5bf!important;background:transparent!important;cursor:pointer!important;
    transition:width .18s ease,background .16s ease,border-color .16s ease,color .16s ease;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(1){
    --cia-nav-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='white'%3E%3Crect x='3' y='3' width='8' height='8' rx='1.5'/%3E%3Crect x='14' y='3' width='7' height='5' rx='1.3'/%3E%3Crect x='14' y='11' width='7' height='10' rx='1.3'/%3E%3Crect x='3' y='14' width='8' height='7' rx='1.5'/%3E%3C/svg%3E");
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(2){
    --cia-nav-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 16V4m0 0L7 9m5-5 5 5'/%3E%3Cpath d='M4 16v4h16v-4'/%3E%3C/svg%3E");
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(3){
    --cia-nav-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M8 3h7l4 4v14H8z'/%3E%3Cpath d='M15 3v5h4M11 13h5M11 17h5'/%3E%3Cpath d='m4 8 1.5 1.5L8 7'/%3E%3C/svg%3E");
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(4){
    --cia-nav-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M5 4v16'/%3E%3Cpath d='M5 5h14l-3.5 4L19 13H5'/%3E%3C/svg%3E");
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(5){
    --cia-nav-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='12' cy='12' r='9'/%3E%3Cpath d='M12 11v5M12 8h.01'/%3E%3C/svg%3E");
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label::after{
    content:"";display:block;flex:none;width:1.28rem;height:1.28rem;
    background-color:currentColor;-webkit-mask:var(--cia-nav-mask) center/contain no-repeat;
    mask:var(--cia-nav-mask) center/contain no-repeat;
    transition:background-color .16s ease;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label p{
    display:none!important;font-size:0!important;line-height:0!important;
    margin:0!important;padding:0!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label input[type="radio"]{
    position:absolute!important;width:1px!important;height:1px!important;
    opacity:0!important;pointer-events:none!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){
    color:#ff8058!important;background:rgba(240,75,24,.105)!important;
    border-color:rgba(240,75,24,.17)!important;box-shadow:inset 0 0 0 1px rgba(240,75,24,.025)!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:hover{
    color:#fff!important;background:rgba(255,255,255,.055)!important;
    border-color:rgba(255,255,255,.045)!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked):hover{
    color:#ff9878!important;background:rgba(240,75,24,.16)!important;
    border-color:rgba(240,75,24,.22)!important;
  }

  /* Expanded navigation is intentionally text-only, matching the requested reference. */
  [data-testid="stSidebar"]:hover [data-testid="stRadio"] label{
    justify-content:flex-start!important;width:100%!important;min-width:0!important;
    max-width:100%!important;min-height:2.75rem!important;
    padding:.48rem .82rem!important;margin:0!important;
    color:#b8bec7!important;border-radius:10px!important;
  }
  [data-testid="stSidebar"]:hover [data-testid="stRadio"] label p{
    display:block!important;font-size:.86rem!important;line-height:1.45!important;
    font-weight:500!important;color:inherit!important;
  }
  [data-testid="stSidebar"]:hover [data-testid="stRadio"] label::after{display:none!important}
  [data-testid="stSidebar"]:hover [data-testid="stRadio"] label:has(input:checked){
    color:#fff!important;background:linear-gradient(100deg,rgba(240,75,24,.16),rgba(240,75,24,.055))!important;
    border-color:rgba(240,75,24,.22)!important;
  }
  [data-testid="stSidebar"]:hover [data-testid="stRadio"] label:hover{
    color:#fff!important;background:rgba(255,255,255,.055)!important;
    border-color:rgba(255,255,255,.05)!important;
  }
  [data-testid="stSidebar"] hr{
    border-color:rgba(255,255,255,.085)!important;
    margin:.72rem .1rem .7rem!important;
  }

  /* Recent conversations: a single compact chat mark in rail mode, full empty state on hover. */
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"]:has(.sidebar-history-empty){
    opacity:1!important;pointer-events:none!important;
  }
  [data-testid="stSidebar"] .sidebar-history-empty{
    display:flex;align-items:center;gap:.65rem;min-height:2.8rem;
    padding:.48rem .7rem;margin:.05rem .05rem 0;
    color:#9299a3;font-size:.75rem;line-height:1.45;
    border:1px solid rgba(255,255,255,.045);border-radius:10px;
    background:rgba(255,255,255,.025);
  }
  [data-testid="stSidebar"] .sidebar-history-empty .history-symbol{
    display:block;flex:none;width:1.15rem;height:1.15rem;
    background-color:#aab2bd;
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M20 11.5a7.5 7.5 0 0 1-7.5 7.5H5l-2 2v-9.5A7.5 7.5 0 0 1 10.5 4h2A7.5 7.5 0 0 1 20 11.5Z'/%3E%3C/svg%3E") center/contain no-repeat;
    mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M20 11.5a7.5 7.5 0 0 1-7.5 7.5H5l-2 2v-9.5A7.5 7.5 0 0 1 10.5 4h2A7.5 7.5 0 0 1 20 11.5Z'/%3E%3C/svg%3E") center/contain no-repeat;
  }
  [data-testid="stSidebar"] .sidebar-history-empty strong{
    display:block;color:#d9dde2;font-size:.75rem;font-weight:600;
  }
  [data-testid="stSidebar"] .sidebar-history-empty small{
    display:block;color:#7f8792;font-size:.66rem;margin-top:.15rem;
  }
  [data-testid="stSidebar"]:not(:hover) .sidebar-history-empty{
    justify-content:center;width:var(--cia-sidebar-rail);min-height:2.75rem;
    padding:0;margin:0 0 0 -.85rem;border:1px solid transparent;
    background:transparent;border-radius:11px;
  }
  [data-testid="stSidebar"]:not(:hover) .sidebar-history-empty .history-symbol{
    width:1.2rem;height:1.2rem;
  }
  [data-testid="stSidebar"]:not(:hover) .sidebar-history-empty strong,
  [data-testid="stSidebar"]:not(:hover) .sidebar-history-empty small{display:none!important}

  /* Fixed footer stays at the bottom regardless of viewport height or scroll position. */
  [data-testid="stSidebar"] .st-key-sidebar-bottom{
    position:fixed!important;left:0!important;bottom:0!important;
    width:var(--cia-sidebar-rail)!important;box-sizing:border-box!important;
    padding:.72rem .45rem .82rem!important;margin:0!important;z-index:350!important;
    background:linear-gradient(180deg,rgba(17,19,23,.94),#0e1014 36%);
    border-top:1px solid rgba(255,255,255,.08);
    transition:width .2s var(--cia-sidebar-ease);
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-bottom{
    width:var(--cia-sidebar-expanded)!important;padding:.72rem .85rem .82rem!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom [data-testid="stHorizontalBlock"]{
    display:flex!important;flex-direction:column-reverse!important;
    align-items:center!important;gap:.48rem!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom [data-testid="column"]{
    min-width:0!important;flex:0 0 auto!important;width:100%!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom .stButton{
    opacity:1!important;pointer-events:auto!important;margin:0!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom button{
    position:relative!important;display:flex!important;align-items:center!important;
    justify-content:center!important;width:2.8rem!important;height:2.8rem!important;
    min-height:2.8rem!important;padding:0!important;margin:0 auto!important;
    border-radius:50%!important;border:1px solid rgba(255,255,255,.1)!important;
    background:rgba(255,255,255,.045)!important;color:#dce1e7!important;
    box-shadow:none!important;white-space:nowrap!important;font-size:0!important;
    transition:background .16s ease,border-color .16s ease,transform .16s ease!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom button:hover{
    background:rgba(255,255,255,.09)!important;border-color:rgba(255,255,255,.18)!important;
    transform:translateY(-1px)!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button{
    border-color:rgba(240,75,24,.28)!important;
    background:linear-gradient(145deg,rgba(240,75,24,.16),rgba(240,75,24,.07))!important;
    color:#ff9878!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button::before,
  [data-testid="stSidebar"] .st-key-sidebar-settings-button button::before{
    content:"";display:block;flex:none;width:1.18rem;height:1.18rem;
    background-color:currentColor;
  }
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button::before{
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='9' cy='8' r='3.5'/%3E%3Cpath d='M3 20c.6-3.1 2.7-5 6-5s5.4 1.9 6 5M19 8v6m-3-3h6'/%3E%3C/svg%3E") center/contain no-repeat;
    mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='9' cy='8' r='3.5'/%3E%3Cpath d='M3 20c.6-3.1 2.7-5 6-5s5.4 1.9 6 5M19 8v6m-3-3h6'/%3E%3C/svg%3E") center/contain no-repeat;
  }
  [data-testid="stSidebar"] .st-key-sidebar-settings-button button{
    background:transparent!important;border-color:transparent!important;color:#a6adb7!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-settings-button button::before{
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z'/%3E%3Cpath d='m19.4 13.5 1.1.8-1.5 2.6-1.3-.5a7.7 7.7 0 0 1-1.5.9l-.2 1.4h-3l-.2-1.4a7.7 7.7 0 0 1-1.5-.9l-1.3.5-1.5-2.6 1.1-.8a7.5 7.5 0 0 1 0-1.8l-1.1-.8L8 8.3l1.3.5a7.7 7.7 0 0 1 1.5-.9L11 6.5h3l.2 1.4a7.7 7.7 0 0 1 1.5.9l1.3-.5 1.5 2.6-1.1.8a7.5 7.5 0 0 1 0 1.8Z'/%3E%3C/svg%3E") center/contain no-repeat;
    mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z'/%3E%3Cpath d='m19.4 13.5 1.1.8-1.5 2.6-1.3-.5a7.7 7.7 0 0 1-1.5.9l-.2 1.4h-3l-.2-1.4a7.7 7.7 0 0 1-1.5-.9l-1.3.5-1.5-2.6 1.1-.8a7.5 7.5 0 0 1 0-1.8l-1.1-.8L8 8.3l1.3.5a7.7 7.7 0 0 1 1.5-.9L11 6.5h3l.2 1.4a7.7 7.7 0 0 1 1.5.9l1.3-.5 1.5 2.6-1.1.8a7.5 7.5 0 0 1 0 1.8Z'/%3E%3C/svg%3E") center/contain no-repeat;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-bottom [data-testid="stHorizontalBlock"]{
    display:grid!important;grid-template-columns:minmax(0,1fr) 2.8rem!important;
    align-items:center!important;gap:.55rem!important;width:100%!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-bottom [data-testid="column"]:first-child{
    min-width:0!important;flex:none!important;width:100%!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-bottom [data-testid="column"]:last-child{
    min-width:2.8rem!important;flex:none!important;width:2.8rem!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-auth-button,
  [data-testid="stSidebar"]:hover .st-key-sidebar-auth-button [data-testid="stButton"]{
    width:100%!important;min-width:0!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-auth-button button{
    box-sizing:border-box!important;width:100%!important;min-width:0!important;
    height:2.8rem!important;min-height:2.8rem!important;border-radius:10px!important;
    display:flex!important;align-items:center!important;justify-content:flex-start!important;
    gap:.65rem!important;padding:0 .85rem!important;margin:0!important;
    font-size:.81rem!important;line-height:1.2!important;font-weight:600!important;
    color:#f2d2c8!important;white-space:nowrap!important;overflow:visible!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-auth-button button [data-testid="stMarkdownContainer"],
  [data-testid="stSidebar"]:hover .st-key-sidebar-auth-button button p{
    display:block!important;max-width:none!important;margin:0!important;padding:0!important;
    color:inherit!important;font-size:.81rem!important;line-height:1.2!important;
    font-weight:600!important;white-space:nowrap!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-auth-button button::after{content:none!important;display:none!important;}
  [data-testid="stSidebar"]:hover .st-key-sidebar-settings-button button{
    width:2.8rem!important;height:2.8rem!important;margin:0!important;
    border-radius:10px!important;justify-content:center!important;
  }
}

/* Touch devices and narrow windows keep the familiar full-width Streamlit drawer. */
@media (max-width:899px), (hover:none), (pointer:coarse){
  [data-testid="stSidebar"]{
    background:linear-gradient(180deg,#12151a 0%,#0e1014 100%)!important;
    border-right:1px solid rgba(255,255,255,.07)!important;
  }
  [data-testid="stSidebarContent"],[data-testid="stSidebarUserContent"]{
    width:auto!important;min-width:0!important;max-width:100%!important;
    max-height:none!important;overflow:visible!important;padding:1rem .9rem 1.2rem!important;
  }
  [data-testid="stSidebar"] .cia-brand{
    display:flex!important;align-items:center!important;justify-content:flex-start!important;
    width:100%!important;margin:.05rem 0 1.05rem!important;
  }
  [data-testid="stSidebar"] .cia-brand-mark{width:2.15rem!important;height:2.15rem!important;margin:0!important;transform:none!important}
  [data-testid="stSidebar"] .cia-brand-name{width:auto!important;margin-left:.7rem!important;opacity:1!important;transform:none!important}
  [data-testid="stSidebar"] .nav-section-heading{display:block!important;font-size:.64rem!important;letter-spacing:.14em!important}
  [data-testid="stSidebar"] [data-testid="stRadio"]{width:100%!important}
  [data-testid="stSidebar"] [data-testid="stRadio"] label{
    width:100%!important;min-width:0!important;max-width:100%!important;
    min-height:2.7rem!important;justify-content:flex-start!important;
    padding:.45rem .72rem!important;margin:0!important;border-radius:10px!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label p{
    display:block!important;font-size:.86rem!important;line-height:1.4!important;margin:0!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label::after{display:none!important}
  [data-testid="stSidebar"] .sidebar-history-empty{justify-content:flex-start!important;width:auto!important;padding:.48rem .7rem!important;margin:.05rem .05rem 0!important;background:rgba(255,255,255,.025)!important;border:1px solid rgba(255,255,255,.045)!important}
  [data-testid="stSidebar"] .sidebar-history-empty strong,
  [data-testid="stSidebar"] .sidebar-history-empty small{display:block!important}
  [data-testid="stSidebar"] .st-key-sidebar-bottom{
    position:static!important;width:100%!important;padding:.72rem 0 .1rem!important;
    margin-top:1rem!important;border-top:1px solid rgba(255,255,255,.08)!important;
    background:transparent!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom [data-testid="stHorizontalBlock"]{
    display:flex!important;flex-direction:row!important;gap:.55rem!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom [data-testid="column"]{flex:1 1 50%!important;width:50%!important}
  [data-testid="stSidebar"] .st-key-sidebar-bottom button{
    width:100%!important;height:2.8rem!important;min-height:2.8rem!important;
    border-radius:10px!important;font-size:.8rem!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button{
    display:flex!important;align-items:center!important;justify-content:center!important;
    gap:.5rem!important;padding:0 .75rem!important;font-size:.8rem!important;
    white-space:nowrap!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button [data-testid="stMarkdownContainer"],
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button p{
    display:block!important;margin:0!important;padding:0!important;
    font-size:.8rem!important;line-height:1.2!important;color:inherit!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button::after{content:none!important;display:none!important;}
}
@media(max-width:1024px){:root{--card-pad-x:1.3rem;--card-pad-y:1.2rem;--card-gap:.8rem}.block-container{padding-left:1.25rem;padding-right:1.25rem}.stHorizontalBlock{flex-wrap:wrap!important}.stHorizontalBlock>[data-testid="column"]{flex:1 1 calc(50% - .65rem)!important;min-width:min(100%,260px)!important}}
@media(max-width:640px){:root{--card-pad-x:1.05rem;--card-pad-y:1rem;--card-gap:.7rem}.block-container{padding-left:.85rem;padding-right:.85rem;padding-top:.25rem}.stHorizontalBlock>[data-testid="column"]{flex:1 1 100%!important;min-width:100%!important}.topline{margin-bottom:.6rem}.hero{padding-bottom:.7rem}.hero p{font-size:.9rem}.metric-value{font-size:1.45rem}.flow-row{flex-wrap:wrap}.st-key-search-shell{width:100%}.st-key-search-results{width:calc(100vw - 1.5rem);max-width:calc(100vw - 1.5rem)}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}



/* -------------------------------------------------------------------------
   Code Auditor sidebar — adapted from the supplied index.html layout.
   Keep the Code Auditor palette, labels, and Streamlit navigation widgets.
   Desktop: 68px rail -> 252px workspace panel; hover previews, logo pins.
   ------------------------------------------------------------------------- */
@media (hover:hover) and (pointer:fine) and (min-width:900px){
  :root{
    --cia-sidebar-rail:68px;
    --cia-sidebar-expanded:clamp(228px,21vw,260px);
    --cia-sidebar-motion:cubic-bezier(.2,.75,.25,1);
  }
  [data-testid="stSidebar"]{
    position:relative!important;
    left:0!important;right:auto!important;inset-inline-start:0!important;
    flex:0 0 var(--cia-sidebar-rail)!important;
    width:var(--cia-sidebar-rail)!important;
    min-width:var(--cia-sidebar-rail)!important;
    max-width:var(--cia-sidebar-rail)!important;
    margin:0!important;transform:none!important;overflow:visible!important;
    align-self:stretch!important;z-index:300!important;
    background:transparent!important;border:0!important;box-shadow:none!important;
    transition:flex-basis .27s var(--cia-sidebar-motion),width .27s var(--cia-sidebar-motion),min-width .27s var(--cia-sidebar-motion),max-width .27s var(--cia-sidebar-motion)!important;
    isolation:isolate;
  }
  [data-testid="stSidebar"]:hover,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open){
    flex-basis:var(--cia-sidebar-expanded)!important;
    width:var(--cia-sidebar-expanded)!important;
    min-width:var(--cia-sidebar-expanded)!important;
    max-width:var(--cia-sidebar-expanded)!important;
  }
  [data-testid="stSidebarResizeHandle"]{display:none!important;pointer-events:none!important}
  [data-testid="stSidebar"]::before{
    content:"";position:absolute;inset:0;width:100%;height:100%;z-index:-1;
    pointer-events:none;border-right:1px solid rgba(255,255,255,.075);
    background:linear-gradient(180deg,#12151a 0%,#0e1014 100%);
    box-shadow:10px 0 34px rgba(0,0,0,.17);
  }
  [data-testid="stSidebarContent"],[data-testid="stSidebarUserContent"]{
    position:relative!important;left:0!important;margin:0!important;
    width:var(--cia-sidebar-expanded)!important;
    min-width:var(--cia-sidebar-expanded)!important;
    max-width:var(--cia-sidebar-expanded)!important;
    max-height:100dvh!important;overflow-y:auto!important;overflow-x:visible!important;
    box-sizing:border-box!important;border:0!important;box-shadow:none!important;
    pointer-events:none!important;z-index:2;
    padding:1rem .78rem 7.1rem!important;
    scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.14) transparent;
  }
  [data-testid="stSidebar"]:hover [data-testid="stSidebarContent"],
  [data-testid="stSidebar"]:hover [data-testid="stSidebarUserContent"],
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) [data-testid="stSidebarContent"],
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) [data-testid="stSidebarUserContent"]{
    pointer-events:auto!important;
  }
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"]{
    opacity:0;pointer-events:none;transition:opacity .13s ease;
  }
  [data-testid="stSidebar"]:hover [data-testid="stMarkdownContainer"],
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) [data-testid="stMarkdownContainer"]{
    opacity:1;pointer-events:auto;transition:opacity .16s ease .035s;
  }
  [data-testid="stSidebar"] .cia-sidebar-state-open{display:none!important}
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"]:has(.cia-sidebar-state-open){display:none!important}

  /* Three-part header: logo toggle, Code Auditor wordmark, search action. */
  [data-testid="stSidebar"] .st-key-cia-sidebar-header{width:100%!important;margin:0 0 .9rem!important;padding:0!important}
  [data-testid="stSidebar"] .st-key-cia-sidebar-header [data-testid="stHorizontalBlock"]{
    display:grid!important;grid-template-columns:2.55rem minmax(0,1fr) 2.25rem!important;
    align-items:center!important;gap:.4rem!important;width:100%!important;flex-wrap:nowrap!important;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-header [data-testid="column"]{
    width:auto!important;min-width:0!important;flex:none!important;padding:0!important;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-logo-toggle,
  [data-testid="stSidebar"] .st-key-cia-sidebar-search-toggle{width:100%!important;margin:0!important;opacity:1!important;pointer-events:auto!important}
  [data-testid="stSidebar"] .st-key-cia-sidebar-logo-toggle button,
  [data-testid="stSidebar"] .st-key-cia-sidebar-search-toggle button{
    position:relative!important;display:flex!important;align-items:center!important;justify-content:center!important;
    width:2.5rem!important;height:2.5rem!important;min-height:2.5rem!important;
    padding:0!important;margin:0!important;border:1px solid transparent!important;border-radius:11px!important;
    background:transparent!important;color:#ff8058!important;box-shadow:none!important;font-size:0!important;
    transition:background .18s ease,border-color .18s ease,transform .18s ease!important;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-logo-toggle button:hover,
  [data-testid="stSidebar"] .st-key-cia-sidebar-search-toggle button:hover{
    background:#20242b!important;border-color:rgba(255,255,255,.08)!important;transform:translateY(-1px)!important;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-logo-toggle button::before,
  [data-testid="stSidebar"] .st-key-cia-sidebar-search-toggle button::before{
    content:"";display:block;flex:none;width:1.55rem;height:1.55rem;background-color:currentColor;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-logo-toggle button::before{
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 2.7 20 5.8v5.8c0 5.1-3.3 8.5-8 10.1-4.7-1.6-8-5-8-10.1V5.8l8-3.1Z'/%3E%3Cpath d='m8.2 12.1 2.5 2.5 5.2-5.2'/%3E%3C/svg%3E") center/contain no-repeat;
    mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 2.7 20 5.8v5.8c0 5.1-3.3 8.5-8 10.1-4.7-1.6-8-5-8-10.1V5.8l8-3.1Z'/%3E%3Cpath d='m8.2 12.1 2.5 2.5 5.2-5.2'/%3E%3C/svg%3E") center/contain no-repeat;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-search-toggle button::before{
    width:1.22rem;height:1.22rem;
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='10.8' cy='10.8' r='6.8'/%3E%3Cpath d='m16 16 4.2 4.2'/%3E%3C/svg%3E") center/contain no-repeat;
    mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='10.8' cy='10.8' r='6.8'/%3E%3Cpath d='m16 16 4.2 4.2'/%3E%3C/svg%3E") center/contain no-repeat;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-search-toggle{display:none!important}
  [data-testid="stSidebar"] .cia-brand-name{
    display:block!important;width:0!important;max-width:0!important;overflow:hidden!important;
    margin:0!important;padding:0!important;opacity:0!important;white-space:nowrap!important;
    color:#f5f6f7!important;font-family:var(--font-heading)!important;font-size:1.02rem!important;
    font-weight:750!important;letter-spacing:-.04em!important;line-height:1.2!important;
    transition:opacity .15s ease,max-width .18s ease!important;
  }
  [data-testid="stSidebar"]:hover .cia-brand-name,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .cia-brand-name{
    width:auto!important;max-width:100%!important;opacity:1!important;
  }
  [data-testid="stSidebar"]:hover .st-key-cia-sidebar-search-toggle,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .st-key-cia-sidebar-search-toggle{display:block!important}
  [data-testid="stSidebar"] .st-key-search-shell{width:100%!important;max-width:100%!important;margin:.1rem 0 .75rem!important;position:relative!important}
  [data-testid="stSidebar"] .st-key-search-shell input{height:2.35rem!important;font-size:.76rem!important}
  [data-testid="stSidebar"] .st-key-search-results{position:relative!important;left:auto!important;top:auto!important;transform:none!important;width:100%!important;max-height:42vh!important;margin-top:.35rem!important}

  /* Workspace pages: compact rail shows vector icons; expanded panel is text-only. */
  [data-testid="stSidebar"] .nav-section-heading{
    display:none!important;padding:.3rem .72rem .48rem!important;margin:0!important;
    color:#737c87!important;font-size:.63rem!important;font-weight:700!important;
    letter-spacing:.15em!important;line-height:1.3!important;white-space:nowrap!important;
  }
  [data-testid="stSidebar"]:hover .nav-section-heading,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .nav-section-heading{display:block!important}
  [data-testid="stSidebar"] [data-testid="stRadio"]{width:100%!important;margin:.05rem 0 .3rem!important;opacity:1!important;pointer-events:auto!important}
  [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"]{
    display:flex!important;flex-direction:column!important;align-items:stretch!important;gap:.28rem!important;width:100%!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label{
    position:relative!important;box-sizing:border-box!important;display:flex!important;align-items:center!important;justify-content:center!important;
    width:var(--cia-sidebar-rail)!important;min-width:var(--cia-sidebar-rail)!important;max-width:var(--cia-sidebar-rail)!important;
    min-height:2.82rem!important;padding:0!important;margin:0 0 0 -.78rem!important;
    border:1px solid transparent!important;border-radius:12px!important;
    color:#aeb5bf!important;background:transparent!important;cursor:pointer!important;
    transition:width .2s ease,background .16s ease,border-color .16s ease,color .16s ease!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label p{display:none!important;font-size:0!important;line-height:0!important;margin:0!important;padding:0!important}
  [data-testid="stSidebar"] [data-testid="stRadio"] label input[type="radio"]{position:absolute!important;width:1px!important;height:1px!important;opacity:0!important;pointer-events:none!important}
  [data-testid="stSidebar"] [data-testid="stRadio"] label::after{
    content:"";display:block;flex:none;width:1.28rem;height:1.28rem;background-color:currentColor;
    -webkit-mask:var(--cia-nav-mask) center/contain no-repeat;mask:var(--cia-nav-mask) center/contain no-repeat;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){
    color:#ff8058!important;background:rgba(240,75,24,.12)!important;border-color:rgba(240,75,24,.2)!important;
    box-shadow:inset 0 0 0 1px rgba(240,75,24,.025)!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label:hover{color:#fff!important;background:rgba(255,255,255,.055)!important;border-color:rgba(255,255,255,.05)!important}
  [data-testid="stSidebar"]:hover [data-testid="stRadio"] label,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) [data-testid="stRadio"] label{
    justify-content:flex-start!important;width:100%!important;min-width:0!important;max-width:100%!important;
    min-height:2.72rem!important;padding:.45rem .82rem!important;margin:0!important;border-radius:10px!important;
  }
  [data-testid="stSidebar"]:hover [data-testid="stRadio"] label p,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) [data-testid="stRadio"] label p{
    display:block!important;font-size:.85rem!important;line-height:1.45!important;font-weight:500!important;color:inherit!important;
  }
  [data-testid="stSidebar"]:hover [data-testid="stRadio"] label::after,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) [data-testid="stRadio"] label::after{display:none!important}
  [data-testid="stSidebar"] hr{border-color:rgba(255,255,255,.085)!important;margin:.72rem .1rem .7rem!important}

  /* Recent conversations remains an honest empty state until this project adds chat. */
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"]:has(.sidebar-history-empty){opacity:1!important;pointer-events:none!important}
  [data-testid="stSidebar"] .sidebar-history-empty{
    display:flex;align-items:center;gap:.65rem;min-height:2.75rem;padding:.45rem .68rem;margin:.05rem .05rem 0;
    color:#9299a3;font-size:.74rem;line-height:1.45;border:1px solid rgba(255,255,255,.045);
    border-radius:10px;background:rgba(255,255,255,.025);
  }
  [data-testid="stSidebar"] .sidebar-history-empty .history-symbol{
    display:block;flex:none;width:1.15rem;height:1.15rem;background-color:#aab2bd;
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M20 11.5a7.5 7.5 0 0 1-7.5 7.5H5l-2 2v-9.5A7.5 7.5 0 0 1 10.5 4h2A7.5 7.5 0 0 1 20 11.5Z'/%3E%3C/svg%3E") center/contain no-repeat;
    mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M20 11.5a7.5 7.5 0 0 1-7.5 7.5H5l-2 2v-9.5A7.5 7.5 0 0 1 10.5 4h2A7.5 7.5 0 0 1 20 11.5Z'/%3E%3C/svg%3E") center/contain no-repeat;
  }
  [data-testid="stSidebar"] .sidebar-history-empty strong{display:block;color:#d9dde2;font-size:.75rem;font-weight:600}
  [data-testid="stSidebar"] .sidebar-history-empty small{display:block;color:#7f8792;font-size:.66rem;margin-top:.15rem}
  [data-testid="stSidebar"]:not(:hover):not(:has(.cia-sidebar-state-open)) .sidebar-history-empty{
    justify-content:center;width:var(--cia-sidebar-rail);min-height:2.72rem;padding:0;margin:0 0 0 -.78rem;
    border:1px solid transparent;background:transparent;border-radius:11px;
  }
  [data-testid="stSidebar"]:not(:hover):not(:has(.cia-sidebar-state-open)) .sidebar-history-empty .history-symbol{width:1.2rem;height:1.2rem}
  [data-testid="stSidebar"]:not(:hover):not(:has(.cia-sidebar-state-open)) .sidebar-history-empty strong,
  [data-testid="stSidebar"]:not(:hover):not(:has(.cia-sidebar-state-open)) .sidebar-history-empty small{display:none!important}

  /* Account + Settings footer: stacked icon rail, horizontal expanded footer. */
  [data-testid="stSidebar"] .st-key-sidebar-bottom{
    position:fixed!important;left:0!important;bottom:0!important;z-index:350!important;
    width:var(--cia-sidebar-rail)!important;box-sizing:border-box!important;
    padding:.7rem .45rem .8rem!important;margin:0!important;
    background:linear-gradient(180deg,rgba(17,19,23,.94),#0e1014 36%);
    border-top:1px solid rgba(255,255,255,.08)!important;
    transition:width .27s var(--cia-sidebar-motion),padding .2s ease!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-bottom,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .st-key-sidebar-bottom{
    width:var(--cia-sidebar-expanded)!important;padding:.7rem .82rem .8rem!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom [data-testid="stHorizontalBlock"]{
    display:flex!important;flex-direction:column-reverse!important;align-items:center!important;gap:.48rem!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom [data-testid="column"]{min-width:0!important;flex:0 0 auto!important;width:100%!important;padding:0!important}
  [data-testid="stSidebar"] .st-key-sidebar-bottom .stButton{opacity:1!important;pointer-events:auto!important;margin:0!important;width:100%!important}
  [data-testid="stSidebar"] .st-key-sidebar-bottom button{
    position:relative!important;display:flex!important;align-items:center!important;justify-content:center!important;
    width:2.75rem!important;height:2.75rem!important;min-height:2.75rem!important;padding:0!important;margin:0 auto!important;
    border-radius:50%!important;border:1px solid rgba(255,255,255,.1)!important;
    background:rgba(255,255,255,.045)!important;color:#dce1e7!important;
    box-shadow:none!important;white-space:nowrap!important;font-size:0!important;
    transition:background .16s ease,border-color .16s ease,transform .16s ease!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom button:hover{background:rgba(255,255,255,.09)!important;border-color:rgba(255,255,255,.18)!important;transform:translateY(-1px)!important}
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button{border-color:rgba(240,75,24,.28)!important;background:linear-gradient(145deg,rgba(240,75,24,.16),rgba(240,75,24,.07))!important;color:#ff9878!important}
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button::before,
  [data-testid="stSidebar"] .st-key-sidebar-settings-button button::before{content:"";display:block;flex:none;width:1.2rem;height:1.2rem;background-color:currentColor}
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button::before{
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='9' cy='8' r='3.5'/%3E%3Cpath d='M3 20c.6-3.1 2.7-5 6-5s5.4 1.9 6 5M19 8v6m-3-3h6'/%3E%3C/svg%3E") center/contain no-repeat;
    mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='9' cy='8' r='3.5'/%3E%3Cpath d='M3 20c.6-3.1 2.7-5 6-5s5.4 1.9 6 5M19 8v6m-3-3h6'/%3E%3C/svg%3E") center/contain no-repeat;
  }
  [data-testid="stSidebar"] .st-key-sidebar-settings-button button{background:transparent!important;border-color:transparent!important;color:#a6adb7!important}
  [data-testid="stSidebar"] .st-key-sidebar-settings-button button::before{
    -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z'/%3E%3Cpath d='m19.4 13.5 1.1.8-1.5 2.6-1.3-.5a7.7 7.7 0 0 1-1.5.9l-.2 1.4h-3l-.2-1.4a7.7 7.7 0 0 1-1.5-.9l-1.3.5-1.5-2.6 1.1-.8a7.5 7.5 0 0 1 0-1.8l-1.1-.8L8 8.3l1.3.5a7.7 7.7 0 0 1 1.5-.9L11 6.5h3l.2 1.4a7.7 7.7 0 0 1 1.5.9l1.3-.5 1.5 2.6-1.1.8a7.5 7.5 0 0 1 0 1.8Z'/%3E%3C/svg%3E") center/contain no-repeat;
    mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z'/%3E%3Cpath d='m19.4 13.5 1.1.8-1.5 2.6-1.3-.5a7.7 7.7 0 0 1-1.5.9l-.2 1.4h-3l-.2-1.4a7.7 7.7 0 0 1-1.5-.9l-1.3.5-1.5-2.6 1.1-.8a7.5 7.5 0 0 1 0-1.8l-1.1-.8L8 8.3l1.3.5a7.7 7.7 0 0 1 1.5-.9L11 6.5h3l.2 1.4a7.7 7.7 0 0 1 1.5.9l1.3-.5 1.5 2.6-1.1.8a7.5 7.5 0 0 1 0 1.8Z'/%3E%3C/svg%3E") center/contain no-repeat;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-bottom [data-testid="stHorizontalBlock"],
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .st-key-sidebar-bottom [data-testid="stHorizontalBlock"]{
    display:grid!important;grid-template-columns:minmax(0,1fr) 2.75rem!important;
    align-items:center!important;gap:.55rem!important;width:100%!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-bottom [data-testid="column"],
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .st-key-sidebar-bottom [data-testid="column"]{min-width:0!important;flex:none!important;width:100%!important}
  [data-testid="stSidebar"]:hover .st-key-sidebar-bottom button,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .st-key-sidebar-bottom button{
    width:100%!important;height:2.75rem!important;min-height:2.75rem!important;border-radius:10px!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-auth-button button,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .st-key-sidebar-auth-button button{
    justify-content:flex-start!important;gap:.65rem!important;padding:0 .82rem!important;
    border-radius:10px!important;font-size:.8rem!important;font-weight:600!important;color:#f2d2c8!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-auth-button button p,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .st-key-sidebar-auth-button button p{
    display:block!important;margin:0!important;padding:0!important;color:inherit!important;
    font-size:.8rem!important;line-height:1.2!important;white-space:nowrap!important;
  }
  [data-testid="stSidebar"]:hover .st-key-sidebar-settings-button button,
  [data-testid="stSidebar"]:has(.cia-sidebar-state-open) .st-key-sidebar-settings-button button{
    width:2.75rem!important;height:2.75rem!important;min-height:2.75rem!important;border-radius:10px!important;
  }
}

/* Touch and narrow screens use a conventional full-width Streamlit drawer. */
@media (max-width:899px), (hover:none), (pointer:coarse){
  [data-testid="stSidebar"]{
    background:linear-gradient(180deg,#12151a 0%,#0e1014 100%)!important;
    border-right:1px solid rgba(255,255,255,.075)!important;
  }
  [data-testid="stSidebarContent"],[data-testid="stSidebarUserContent"]{
    width:100%!important;min-width:0!important;max-width:100%!important;
    max-height:none!important;overflow:visible!important;padding:1rem .9rem 1.1rem!important;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-header [data-testid="stHorizontalBlock"]{
    display:grid!important;grid-template-columns:2.55rem minmax(0,1fr) 2.25rem!important;gap:.45rem!important;align-items:center!important;
  }
  [data-testid="stSidebar"] .cia-brand-name{
    display:block!important;width:auto!important;max-width:100%!important;opacity:1!important;
    color:#f5f6f7!important;font-size:1.02rem!important;font-weight:750!important;white-space:nowrap!important;
  }
  [data-testid="stSidebar"] .st-key-cia-sidebar-search-toggle{display:block!important}
  [data-testid="stSidebar"] .nav-section-heading{display:block!important;font-size:.64rem!important;letter-spacing:.14em!important}
  [data-testid="stSidebar"] [data-testid="stRadio"]{width:100%!important}
  [data-testid="stSidebar"] [data-testid="stRadio"] label{
    width:100%!important;min-width:0!important;max-width:100%!important;min-height:2.7rem!important;
    justify-content:flex-start!important;padding:.45rem .72rem!important;margin:0!important;border-radius:10px!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label p{
    display:block!important;font-size:.86rem!important;line-height:1.4!important;margin:0!important;padding:0!important;
  }
  [data-testid="stSidebar"] [data-testid="stRadio"] label::after{display:none!important}
  [data-testid="stSidebar"] .sidebar-history-empty{
    justify-content:flex-start!important;width:auto!important;padding:.48rem .7rem!important;margin:.05rem .05rem 0!important;
    background:rgba(255,255,255,.025)!important;border:1px solid rgba(255,255,255,.045)!important;
  }
  [data-testid="stSidebar"] .sidebar-history-empty strong,
  [data-testid="stSidebar"] .sidebar-history-empty small{display:block!important}
  [data-testid="stSidebar"] .st-key-sidebar-bottom{
    position:static!important;width:100%!important;padding:.72rem 0 .1rem!important;margin-top:1rem!important;
    background:transparent!important;border-top:1px solid rgba(255,255,255,.08)!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom [data-testid="stHorizontalBlock"]{
    display:flex!important;flex-direction:row!important;gap:.55rem!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-bottom [data-testid="column"]{flex:1 1 50%!important;width:50%!important}
  [data-testid="stSidebar"] .st-key-sidebar-bottom button{
    width:100%!important;height:2.8rem!important;min-height:2.8rem!important;border-radius:10px!important;font-size:.8rem!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button{
    display:flex!important;align-items:center!important;justify-content:center!important;gap:.5rem!important;
    padding:0 .75rem!important;font-size:.8rem!important;white-space:nowrap!important;
  }
  [data-testid="stSidebar"] .st-key-sidebar-auth-button button p{
    display:block!important;margin:0!important;padding:0!important;font-size:.8rem!important;line-height:1.2!important;color:inherit!important;
  }
}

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



def get_secret(name, fallback=""):

    try:

        return st.secrets.get(name, fallback)

    except Exception:

        return os.getenv(name, fallback)



@st.dialog("Coming Soon", width="small")
def show_coming_soon(feature_name: str):
    """Small placeholder modal for account/settings features planned for a later release."""
    safe_name = html.escape(feature_name)
    st.markdown(
        f'<div style="padding:.25rem 0 .65rem;color:#d5d9df;line-height:1.65">'
        f'<strong style="color:#fff">{safe_name}</strong> is not available in this release yet.'
        f'<div style="color:#8e96a1;font-size:.88rem;margin-top:.35rem">'
        'This feature is planned for a future update.</div></div>',
        unsafe_allow_html=True,
    )
    st.info("Coming Soon", icon="🚀")


def _toggle_sidebar_pin():
    """Pin/unpin the desktop sidebar in its expanded layout."""
    st.session_state["cia_sidebar_pinned"] = not st.session_state.get("cia_sidebar_pinned", False)


def _toggle_sidebar_search():
    """Open the existing Code Auditor search inside the sidebar."""
    opening = not st.session_state.get("cia_sidebar_search_open", False)
    st.session_state["cia_sidebar_search_open"] = opening
    st.session_state["cia_sidebar_pinned"] = opening


def render_sidebar():
    """Render the Code Auditor sidebar using the supplied index.html layout."""
    pages = [
        "Overview",
        "Upload & Analyze",
        "Audit Results",
        "Development Roadmap",
        "About Project",
    ]

    st.session_state.setdefault("cia_sidebar_pinned", False)
    st.session_state.setdefault("cia_sidebar_search_open", False)

    with st.sidebar:
        if st.session_state.get("cia_sidebar_pinned"):
            st.markdown(
                '<div class="cia-sidebar-state-open" aria-hidden="true"></div>',
                unsafe_allow_html=True,
            )

        # Header is a three-column row, matching the HTML sidebar's logo,
        # wordmark, and search-control arrangement.
        with st.container(key="cia-sidebar-header"):
            logo_col, brand_col, search_col = st.columns([1, 3.2, 1], gap="small")
            with logo_col:
                st.button(
                    " ",
                    key="cia-sidebar-logo-toggle",
                    help=("Unpin expanded sidebar" if st.session_state.get("cia_sidebar_pinned")
                          else "Keep sidebar expanded"),
                    on_click=_toggle_sidebar_pin,
                    use_container_width=True,
                )
            with brand_col:
                st.markdown('<div class="cia-brand-name">Code Auditor</div>', unsafe_allow_html=True)
            with search_col:
                st.button(
                    " ",
                    key="cia-sidebar-search-toggle",
                    help=("Close search" if st.session_state.get("cia_sidebar_search_open")
                          else "Search files and audit findings"),
                    on_click=_toggle_sidebar_search,
                    use_container_width=True,
                )

        if st.session_state.get("cia_sidebar_search_open"):
            with st.container(key="search-shell"):
                search_panel()

        st.markdown(
            '<div class="nav-section-heading">WORKSPACE</div>',
            unsafe_allow_html=True,
        )
        if st.session_state.get("navigate_to") in pages:
            st.session_state["page_navigation"] = st.session_state.pop("navigate_to")

        page = st.radio(
            "NAVIGATION",
            pages,
            key="page_navigation",
            label_visibility="collapsed",
        )

        st.divider()
        st.markdown(
            '<div class="nav-section-heading">RECENT CONVERSATIONS</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="sidebar-history-empty">'
            '<span class="history-symbol" aria-hidden="true"></span>'
            '<span><strong>No conversations yet</strong>'
            '<small>Conversation history will appear here when chat is added.</small></span>'
            '</div>',
            unsafe_allow_html=True,
        )

        with st.container(key="sidebar-bottom"):
            auth_col, settings_col = st.columns([1, 0.22], gap="small")
            with auth_col:
                if st.button(
                    "Sign up / Login",
                    key="sidebar-auth-button",
                    help="Sign up / Login — Coming Soon",
                    use_container_width=True,
                ):
                    show_coming_soon("Sign up / Login")
            with settings_col:
                if st.button(
                    " ",
                    key="sidebar-settings-button",
                    help="Settings — Coming Soon",
                    use_container_width=True,
                ):
                    show_coming_soon("Settings")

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
        if not st.session_state.get("cia_sidebar_search_open", False):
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

                st.markdown(f'<div class="activity-row"><div class="activity-icon">⌘</div><div style="flex:1;min-width:0"><div class="activity-title">{rec["name"]}</div><div class="activity-sub">{rec["language"]} · {rec["line_count"]} lines</div></div><div class="activity-right"><span class="pill {cls}">{status}</span></div></div>',unsafe_allow_html=True)

            if not records: st.markdown('<div class="small-muted">No submissions yet. Add code to begin.</div>',unsafe_allow_html=True)


    with middle:

        with card("panel-4"):

            st.markdown('<div class="section-heading">Similarity review flow</div><div class="section-caption">Top structural matches</div>',unsafe_allow_html=True)

            for c in sorted(comparisons,key=lambda x:x["similarity"],reverse=True)[:3]:

                col="negative" if c["similarity"]>=75 else "positive"

                st.markdown(f'<div class="flow-row"><div class="flow-node">{c["file_a"][:12]}</div><div class="flow-arrow">↔</div><div class="flow-node">{c["file_b"][:12]}<br><span class="{col}">{c["similarity"]:.1f}%</span></div></div>',unsafe_allow_html=True)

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

                    raw=pasted.encode("utf-8")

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

                render_html_table([{"File":r["name"],"Language":r["language"],"Lines":r["line_count"],"Size KB":round(r["size"]/1024,1),"Analyzed":r["id"] in st.session_state.analysis_results} for r in records])

                sel=st.selectbox("Preview source",options=[r["id"] for r in records],format_func=lambda x:next(r["name"] for r in records if r["id"]==x))

                item=next(r for r in records if r["id"]==sel)

                st.code(item["content"],language={"Python":"python","JavaScript":"javascript","C":"c"}[item["language"]],line_numbers=True)

                d1,d2=st.columns(2)

                d1.download_button("Download selected file",item["content"],file_name=item["name"],mime="text/plain",use_container_width=True)

                d2.download_button("Download source ZIP",create_source_archive(records),file_name="code-auditor-submissions.zip",mime="application/zip",use_container_width=True)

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
                except Exception as exc:
                    st.session_state["analysis_running"] = False
                    st.error(f"Analysis could not be completed: {type(exc).__name__}: {exc}")

        if st.button("Clear all submissions and results"):

            st.session_state.uploaded_files=[]

            st.session_state.analysis_results={}

            st.session_state.comparisons=[]

            st.session_state.fragment_comparisons=[]

            st.session_state.invalid_files=[]

            st.session_state.upload_version+=1

            st.rerun()

    else:

        st.info("Workspace is empty. Paste a code sample or upload one or more files.")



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
            except Exception as exc:
                st.session_state["analysis_running"] = False
                st.error(f"Analysis could not be completed: {type(exc).__name__}: {exc}")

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

    except Exception as exc:

        st.error(f"Could not generate PDF report: {exc}")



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
