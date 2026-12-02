from __future__ import annotations

import html
from pathlib import Path
from datetime import datetime

import streamlit as st
import plotly.graph_objects as go

from utils.file_handler import (
    MAX_FILE_SIZE,
    MAX_FILES_PER_BATCH,
    process_multiple_files,
    create_source_archive,
)
from utils.dashboard_metrics import calculate_workspace_metrics
from utils.reporting import build_csv_inventory, build_json_manifest

st.set_page_config(
    page_title="CodeAuditor · Integrity Workspace",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_ROOT = Path(__file__).resolve().parent
PAGES = [
    "⌂  Overview",
    "⇧  Upload Workspace",
    "◫  Analytics",
    "▤  Reports & Exports",
    "◇  Development Roadmap",
    "⚙  Settings & About",
]

DEFAULT_STATE = {
    "uploaded_files": [],
    "invalid_files": [],
    "theme_light": False,
    "nav_page": PAGES[0],
    "last_upload_at": None,
    "workspace_search": "",
}
for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


def esc(value: object) -> str:
    return html.escape(str(value))


def inject_css(light: bool = False) -> None:
    if light:
        tokens = """
        :root{--bg:#f2f4f5;--panel:#ffffff;--panel-2:#f8fafb;--line:rgba(28,36,43,.10);--text:#20272d;--muted:#68737c;--subtle:#85919a;--sidebar:#edf0f1;--sidebar-hover:#e3e8e9;--field:#fff;--shadow:0 14px 34px rgba(22,32,40,.07);--grid:rgba(40,55,65,.08)}
        """
        app_bg = "linear-gradient(135deg,#f4f6f7 0%,#eef1f2 100%)"
        sidebar_bg = "linear-gradient(180deg,#f8fafb 0%,#edf0f1 100%)"
    else:
        tokens = """
        :root{--bg:#0b0c0e;--panel:#141619;--panel-2:#191c20;--line:rgba(255,255,255,.075);--text:#f4f5f6;--muted:#9299a1;--subtle:#737b84;--sidebar:#101215;--sidebar-hover:#202429;--field:#191c20;--shadow:0 16px 42px rgba(0,0,0,.22);--grid:rgba(255,255,255,.065)}
        """
        app_bg = "radial-gradient(ellipse at 84% 0%,rgba(102,111,120,.15),transparent 32%),radial-gradient(ellipse at 15% 13%,rgba(47,54,61,.24),transparent 34%),#0b0c0e"
        sidebar_bg = "linear-gradient(180deg,#111316 0%,#0e1012 100%)"

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
    {tokens}
    html,body,[class*="css"]{{font-family:'DM Sans',sans-serif;color:var(--text)}}
    .stApp{{background:{app_bg};color:var(--text)}}
    [data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"]{{display:none!important;height:0!important;visibility:hidden!important}}
    #MainMenu,footer{{visibility:hidden!important}}
    [data-testid="stAppViewContainer"]{{background:transparent}}
    [data-testid="stSidebar"]{{
      background:{sidebar_bg};border-right:1px solid var(--line);width:76px!important;min-width:76px!important;max-width:76px!important;
      overflow:visible!important;transition:width .34s cubic-bezier(.22,.8,.22,1),min-width .34s cubic-bezier(.22,.8,.22,1),max-width .34s cubic-bezier(.22,.8,.22,1),box-shadow .34s ease;
      z-index:1001;box-shadow:6px 0 24px rgba(0,0,0,.08)
    }}
    [data-testid="stSidebar"]:hover,[data-testid="stSidebar"]:focus-within{{width:286px!important;min-width:286px!important;max-width:286px!important;box-shadow:18px 0 44px rgba(0,0,0,.22)}}
    [data-testid="stSidebar"]>div:first-child{{width:100%!important;overflow-x:hidden!important}}
    [data-testid="stSidebarContent"]{{padding:1.1rem .65rem 1rem!important}}
    [data-testid="stSidebarUserContent"]{{overflow-x:hidden!important}}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{{color:var(--muted)}}
    .brand-wrap{{height:54px;display:flex;align-items:center;gap:12px;padding:0 8px;margin:0 0 1.25rem;white-space:nowrap;overflow:hidden}}
    .brand-mark{{width:40px;height:40px;min-width:40px;border-radius:13px;display:grid;place-items:center;color:#fff;font-size:19px;font-weight:800;background:linear-gradient(145deg,#303840,#171b20);border:1px solid rgba(255,255,255,.12);box-shadow:0 8px 18px rgba(0,0,0,.20)}}
    .brand-name{{font-family:Manrope,sans-serif;font-size:1rem;font-weight:800;letter-spacing:-.04em;color:var(--text);opacity:0;transform:translateX(-5px);transition:opacity .18s ease,transform .25s ease}}
    .brand-sub{{display:block;color:var(--subtle);font-size:.59rem;letter-spacing:.13em;font-weight:700;margin-top:1px}}
    [data-testid="stSidebar"]:hover .brand-name,[data-testid="stSidebar"]:focus-within .brand-name{{opacity:1;transform:translateX(0)}}
    .side-section{{font-size:.62rem;font-weight:800;letter-spacing:.15em;color:var(--subtle);padding:0 11px;margin:1rem 0 .45rem;opacity:0;transition:opacity .2s ease;white-space:nowrap}}
    [data-testid="stSidebar"]:hover .side-section,[data-testid="stSidebar"]:focus-within .side-section{{opacity:1}}
    [data-testid="stSidebar"] [data-testid="stRadio"]{{width:100%}}
    [data-testid="stSidebar"] [data-testid="stRadio"]>label{{display:none}}
    [data-testid="stSidebar"] [role="radiogroup"]{{gap:5px!important}}
    [data-testid="stSidebar"] [role="radiogroup"] label{{display:flex!important;align-items:center!important;min-height:43px!important;padding:0 12px!important;border-radius:12px!important;border:1px solid transparent!important;white-space:nowrap!important;overflow:hidden!important;transition:background .2s ease,border-color .2s ease,transform .2s ease!important}}
    [data-testid="stSidebar"] [role="radiogroup"] label:hover{{background:var(--sidebar-hover)!important;transform:translateX(2px)}}
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){{background:rgba(57,217,138,.105)!important;border-color:rgba(57,217,138,.20)!important}}
    [data-testid="stSidebar"] [role="radiogroup"] label p{{font-size:0!important;line-height:1!important;margin:0!important;color:var(--text)!important;transition:font-size .2s ease}}
    [data-testid="stSidebar"] [role="radiogroup"] label p::first-letter{{font-size:19px!important;line-height:1!important}}
    [data-testid="stSidebar"]:hover [role="radiogroup"] label p,[data-testid="stSidebar"]:focus-within [role="radiogroup"] label p{{font-size:.84rem!important;line-height:1.3!important}}
    [data-testid="stSidebar"]:hover [role="radiogroup"] label p::first-letter,[data-testid="stSidebar"]:focus-within [role="radiogroup"] label p::first-letter{{font-size:inherit!important}}
    [data-testid="stSidebar"] [role="radiogroup"] label input{{opacity:0!important;width:0!important;margin:0!important;padding:0!important}}
    .sidebar-foot{{border:1px solid var(--line);background:var(--panel);border-radius:14px;padding:12px;margin-top:1.2rem;min-width:236px;opacity:0;transform:translateY(5px);transition:opacity .2s ease,transform .25s ease}}
    [data-testid="stSidebar"]:hover .sidebar-foot,[data-testid="stSidebar"]:focus-within .sidebar-foot{{opacity:1;transform:translateY(0)}}
    .sidebar-foot-title{{font-size:.77rem;color:var(--text);font-weight:700;margin-bottom:4px}}
    .sidebar-foot-copy{{font-size:.66rem;color:var(--muted);line-height:1.5}}
    .block-container{{max-width:1640px;padding-top:1.05rem;padding-bottom:3rem;padding-left:clamp(1rem,2.5vw,2.5rem);padding-right:clamp(1rem,2.5vw,2.5rem)}}
    .custom-topbar{{display:flex;align-items:center;justify-content:space-between;gap:1rem;padding:0 0 1rem;margin:0 0 1.25rem;border-bottom:1px solid var(--line)}}
    .topbar-left{{display:flex;align-items:center;gap:12px;min-width:0}}
    .topbar-orb{{width:9px;height:9px;border-radius:50%;background:#39d98a;box-shadow:0 0 0 5px rgba(57,217,138,.10)}}
    .topbar-crumb{{font-size:.77rem;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
    .topbar-crumb b{{color:var(--text);font-weight:700}}
    .topbar-right{{display:flex;align-items:center;gap:9px;white-space:nowrap}}
    .topbar-badge{{border:1px solid var(--line);background:var(--panel);border-radius:30px;padding:7px 11px;font-size:.68rem;color:var(--muted)}}
    .topbar-version{{font-size:.68rem;color:var(--subtle)}}
    .hero{{padding:.15rem 0 1.25rem;margin-bottom:.45rem;animation:fadeUp .48s ease both}}
    .hero-kicker{{font-size:.64rem;letter-spacing:.16em;text-transform:uppercase;font-weight:800;color:#39d98a;margin-bottom:.55rem}}
    .hero h1{{font-family:Manrope,sans-serif;color:var(--text);font-size:clamp(1.8rem,3.25vw,2.55rem);letter-spacing:-.055em;line-height:1.08;font-weight:800;margin:0 0 .5rem}}
    .hero p{{font-size:.88rem;color:var(--muted);line-height:1.65;max-width:860px;margin:0}}
    .section-heading{{font-family:Manrope,sans-serif;color:var(--text);font-size:1rem;font-weight:800;letter-spacing:-.025em;margin:.25rem 0 .28rem}}
    .section-caption{{color:var(--muted);font-size:.74rem;margin:0 0 .85rem;line-height:1.5}}
    .metric-card,.surface-card{{border:1px solid var(--line);background:linear-gradient(145deg,var(--panel),var(--panel-2));border-radius:17px;box-shadow:var(--shadow);position:relative;overflow:hidden}}
    .metric-card{{padding:1.05rem 1.1rem;min-height:147px;transition:transform .24s ease,border-color .24s ease,box-shadow .24s ease}}
    .metric-card:hover{{transform:translateY(-4px);border-color:rgba(57,217,138,.28);box-shadow:0 20px 38px rgba(0,0,0,.2)}}
    .metric-card::after{{content:"";position:absolute;right:-34px;top:-50px;width:132px;height:132px;border-radius:50%;background:radial-gradient(circle,rgba(57,217,138,.10),transparent 68%);pointer-events:none}}
    .metric-label{{font-size:.71rem;color:var(--muted);font-weight:600}}
    .metric-value{{font-family:Manrope,sans-serif;font-size:1.85rem;color:var(--text);font-weight:800;letter-spacing:-.06em;margin:.45rem 0 .15rem;line-height:1.15}}
    .metric-foot{{font-size:.67rem;color:var(--subtle)}}
    .metric-icon{{position:absolute;right:16px;top:15px;width:33px;height:33px;border:1px solid var(--line);background:rgba(255,255,255,.035);border-radius:11px;display:grid;place-items:center;color:#39d98a;font-size:15px}}
    .surface-card{{padding:1.1rem 1.15rem;margin-bottom:.9rem}}
    .pill{{display:inline-flex;align-items:center;gap:6px;border-radius:30px;border:1px solid var(--line);padding:4px 9px;font-size:.64rem;color:var(--muted);background:rgba(255,255,255,.025)}}
    .pill-green{{color:#54dfa0;background:rgba(57,217,138,.09);border-color:rgba(57,217,138,.2)}}
    .pill-amber{{color:#f4c86d;background:rgba(244,189,80,.09);border-color:rgba(244,189,80,.2)}}
    .pill-red{{color:#ff8585;background:rgba(240,82,82,.09);border-color:rgba(240,82,82,.2)}}
    .activity-row{{display:flex;align-items:center;gap:11px;padding:.72rem 0;border-bottom:1px solid var(--line)}}
    .activity-row:last-child{{border-bottom:0}}
    .activity-icon{{width:36px;height:36px;flex-shrink:0;border-radius:12px;background:rgba(57,217,138,.08);border:1px solid rgba(57,217,138,.12);display:grid;place-items:center;color:#4cdb98;font-size:.85rem}}
    .activity-title{{font-size:.77rem;font-weight:700;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}}
    .activity-sub{{font-size:.66rem;color:var(--muted);margin-top:3px}}
    .activity-right{{margin-left:auto;text-align:right;white-space:nowrap;font-size:.68rem}}
    .empty-state{{padding:2.2rem 1rem;text-align:center;border:1px dashed var(--line);border-radius:15px;background:rgba(255,255,255,.012)}}
    .empty-icon{{font-size:1.7rem;margin-bottom:.45rem}}
    .empty-title{{font-size:.9rem;color:var(--text);font-weight:700;margin-bottom:.3rem}}
    .empty-copy{{font-size:.72rem;color:var(--muted);max-width:430px;margin:0 auto;line-height:1.55}}
    .footer{{font-size:.66rem;color:var(--subtle);text-align:center;padding:1.25rem 0 .3rem}}
    div.stButton>button,div.stDownloadButton>button,button[kind="secondary"]{{border-radius:11px!important;font-weight:700!important;min-height:2.55rem!important;border:1px solid var(--line)!important;background:var(--panel-2)!important;color:var(--text)!important;transition:all .2s ease!important}}
    div.stButton>button:hover,div.stDownloadButton>button:hover{{border-color:rgba(57,217,138,.45)!important;transform:translateY(-1px)!important;color:var(--text)!important}}
    div.stButton>button[kind="primary"]{{background:#e94a19!important;border-color:#e94a19!important;color:white!important;box-shadow:0 7px 18px rgba(233,74,25,.16)}}
    div.stButton>button[kind="primary"]:hover{{background:#d94113!important;border-color:#d94113!important;box-shadow:0 9px 22px rgba(233,74,25,.24)}}
    [data-testid="stFileUploader"]{{background:var(--panel);border:1px dashed rgba(57,217,138,.34);padding:.65rem;border-radius:15px}}
    [data-testid="stFileUploader"] section{{background:transparent}}
    [data-baseweb="select"]>div,input,textarea{{background:var(--field)!important;color:var(--text)!important;border-color:var(--line)!important;border-radius:10px!important}}
    [data-testid="stDataFrame"],[data-testid="stTable"]{{border:1px solid var(--line);border-radius:13px;overflow:hidden}}
    [data-testid="stMetric"]{{background:var(--panel);border:1px solid var(--line);padding:.8rem .9rem;border-radius:13px}}
    [data-testid="stMetric"] label{{color:var(--muted)!important}}
    [data-testid="stMetric"] [data-testid="stMetricValue"]{{color:var(--text)!important;font-weight:800}}
    [data-testid="stAlert"]{{border-radius:12px}}
    hr{{border-color:var(--line)!important}}
    .stProgress>div>div>div>div{{background:#39d98a}}
    @keyframes fadeUp{{from{{opacity:0;transform:translateY(9px)}}to{{opacity:1;transform:translateY(0)}}}}
    @media(max-width:800px){{
      [data-testid="stSidebar"]{{width:285px!important;min-width:285px!important;max-width:285px!important;box-shadow:12px 0 30px rgba(0,0,0,.16)}}
      [data-testid="stSidebar"] .brand-name,[data-testid="stSidebar"] .side-section,[data-testid="stSidebar"] .sidebar-foot{{opacity:1;transform:none}}
      [data-testid="stSidebar"] [role="radiogroup"] label p{{font-size:.84rem!important;line-height:1.3!important}}
      [data-testid="stSidebar"] [role="radiogroup"] label p::first-letter{{font-size:inherit!important}}
      .block-container{{padding-left:1rem;padding-right:1rem}}
      .topbar-version{{display:none}}.metric-value{{font-size:1.5rem}}
    }}
    @media(prefers-reduced-motion:reduce){{*,*::before,*::after{{animation-duration:.01ms!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}}}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


def sidebar() -> str:
    with st.sidebar:
        st.markdown(
            '<div class="brand-wrap"><div class="brand-mark">C</div><div class="brand-name">CodeAuditor<span class="brand-sub">INTEGRITY WORKSPACE</span></div></div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div class="side-section">WORKSPACE</div>', unsafe_allow_html=True)
        page = st.radio(
            "Navigation",
            PAGES,
            key="nav_page",
            label_visibility="collapsed",
            horizontal=False,
        )
        st.markdown('<div class="side-section">PREFERENCES</div>', unsafe_allow_html=True)
        light = st.toggle("Light appearance", key="theme_light")
        st.markdown(
            f'<div class="sidebar-foot"><div class="sidebar-foot-title">✦ Auditor Workspace</div><div class="sidebar-foot-copy">Local-first file validation<br>{MAX_FILE_SIZE // (1024 * 1024)} MB per file · {MAX_FILES_PER_BATCH} files per batch</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div style="height:12px"></div>', unsafe_allow_html=True)
    return page


def topbar(page: str) -> None:
    current = page.split("  ", 1)[-1]
    st.markdown(
        f'''<div class="custom-topbar">
          <div class="topbar-left"><span class="topbar-orb"></span><div class="topbar-crumb">CodeAuditor&nbsp; / &nbsp;<b>{esc(current)}</b></div></div>
          <div class="topbar-right"><span class="topbar-badge">●&nbsp; Workspace ready</span><span class="topbar-version">v2.0&nbsp; · &nbsp;Local session</span></div>
        </div>''',
        unsafe_allow_html=True,
    )


def hero(title: str, subtitle: str, kicker: str = "SOURCE CODE INTELLIGENCE") -> None:
    st.markdown(
        f'<section class="hero"><div class="hero-kicker">{esc(kicker)}</div><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></section>',
        unsafe_allow_html=True,
    )


def metric_card(icon: str, label: str, value: str, foot: str) -> None:
    st.markdown(
        f'<div class="metric-card"><div class="metric-icon">{esc(icon)}</div><div class="metric-label">{esc(label)}</div><div class="metric-value">{esc(value)}</div><div class="metric-foot">{esc(foot)}</div></div>',
        unsafe_allow_html=True,
    )


def surface_title(title: str, caption: str = "") -> None:
    st.markdown(
        f'<div class="section-heading">{esc(title)}</div><div class="section-caption">{esc(caption)}</div>',
        unsafe_allow_html=True,
    )


def empty_state(title: str, copy: str, icon: str = "⌘") -> None:
    st.markdown(
        f'<div class="empty-state"><div class="empty-icon">{esc(icon)}</div><div class="empty-title">{esc(title)}</div><div class="empty-copy">{esc(copy)}</div></div>',
        unsafe_allow_html=True,
    )


def get_records() -> list[dict]:
    return st.session_state.uploaded_files


def render_overview() -> None:
    topbar(PAGES[0])
    hero(
        "Your code workspace, at a glance.",
        "A calm, focused command centre for validating source files, understanding your workspace and exporting clean submission inventories.",
    )
    records = get_records()
    metrics = calculate_workspace_metrics(records)
    cols = st.columns(4, gap="medium")
    cards = [
        ("⌘", "Workspace files", f"{metrics['file_count']:,}", "Validated source files"),
        ("≋", "Source lines", f"{metrics['line_count']:,}", "Across the current workspace"),
        ("◈", "Languages", f"{metrics['language_count']:,}", "Python · C++ · Java"),
        ("▱", "Workspace size", metrics["total_size_label"], f"{metrics['average_size_label']} average per file"),
    ]
    for col, args in zip(cols, cards):
        with col:
            metric_card(*args)
    st.write("")
    left, right = st.columns([1.25, 1], gap="large")
    with left:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Language distribution", "Share of validated files in this session")
        language_counts = metrics["language_counts"]
        if language_counts:
            fig = go.Figure(go.Pie(
                labels=list(language_counts.keys()),
                values=list(language_counts.values()),
                hole=.72,
                sort=False,
                textinfo="label+percent",
                marker=dict(colors=["#39d98a", "#e94a19", "#8b96a2"], line=dict(color="rgba(0,0,0,0)", width=0)),
                textfont=dict(size=11, color="#aeb5bc"),
            ))
            fig.update_layout(
                height=260,
                margin=dict(l=6, r=6, t=8, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                showlegend=False,
                annotations=[dict(text=f"{metrics['file_count']}<br><span style='font-size:10px'>FILES</span>", x=.5, y=.5, showarrow=False, font=dict(size=22, color="#e9edef"))],
            )
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key="overview_languages")
        else:
            empty_state("Your language mix will appear here", "Upload Python, C++ or Java files to begin building workspace insights.", "◉")
        st.markdown('</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Workspace health", "A quick view of the current session")
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin:.95rem 0 .5rem"><span style="font-size:.77rem;color:var(--muted)">Validated files</span><span class="pill pill-green">{metrics["file_count"]} accepted</span></div>',
            unsafe_allow_html=True,
        )
        st.progress(1.0 if records else 0.0)
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin:1rem 0 .5rem"><span style="font-size:.77rem;color:var(--muted)">Rejected in latest batch</span><span class="pill {"pill-amber" if st.session_state.invalid_files else "pill-green"}">{len(st.session_state.invalid_files)} items</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div style="font-size:.71rem;color:var(--muted);line-height:1.6;margin-top:1rem">Files are processed locally in this Streamlit session. Inventory exports contain file metadata, not source-code contents.</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
    st.write("")
    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    surface_title("Recent submissions", "The latest files added to your workspace")
    if records:
        for rec in records[-5:][::-1]:
            st.markdown(
                f'<div class="activity-row"><div class="activity-icon">⌘</div><div style="flex:1;min-width:0"><div class="activity-title">{esc(rec["name"])}</div><div class="activity-sub">{esc(rec["language"])} · {rec["line_count"]:,} lines · {esc(rec["size_label"])}</div></div><div class="activity-right"><span class="pill pill-green">Validated</span></div></div>',
                unsafe_allow_html=True,
            )
    else:
        empty_state("No submissions yet", "Open Upload Workspace to add your first batch of source files.", "⇧")
    st.markdown('</div>', unsafe_allow_html=True)
    a, b, c = st.columns([1, 1, 2])
    with a:
        if st.button("＋  Add submissions", type="primary", use_container_width=True):
            st.session_state.nav_page = PAGES[1]
            st.rerun()
    with b:
        if st.button("▤  View reports", use_container_width=True):
            st.session_state.nav_page = PAGES[3]
            st.rerun()
    with c:
        st.caption("Integrity analysis and authorship-related capabilities are not represented as conclusive findings in this dashboard.")


def render_upload() -> None:
    topbar(PAGES[1])
    hero(
        "Bring your source files together.",
        "Upload a batch, validate each file independently and build a clean local workspace. One invalid file will not block the rest of the batch.",
        "WORKSPACE INGESTION",
    )
    left, right = st.columns([1.25, .75], gap="large")
    with left:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Upload source files", "Supported formats: .py, .cpp and .java · Up to 20 files per batch")
        with st.form("upload_form", clear_on_submit=True):
            files = st.file_uploader(
                "Choose source files",
                type=["py", "cpp", "java"],
                accept_multiple_files=True,
                help=f"Maximum {MAX_FILE_SIZE // (1024 * 1024)} MiB per file and {MAX_FILES_PER_BATCH} files per batch.",
            )
            submitted = st.form_submit_button("Validate & add to workspace", type="primary", use_container_width=True)
        if submitted:
            accepted, rejected = process_multiple_files(files or [])
            existing = {item["id"]: item for item in get_records()}
            for record in accepted:
                existing[record["id"]] = record
            st.session_state.uploaded_files = list(existing.values())
            st.session_state.invalid_files = rejected
            st.session_state.last_upload_at = datetime.now().strftime("%d %b %Y · %H:%M")
            if accepted:
                st.success(f"{len(accepted)} file(s) validated and added to your workspace.")
            if rejected:
                st.warning(f"{len(rejected)} file(s) could not be added. Review the details on the right.")
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Validation rules", "Every file is checked before it is accepted")
        rules = [
            ("✓", "Allowed extensions", ".py · .cpp · .java"),
            ("✓", "File size", f"Up to {MAX_FILE_SIZE // (1024 * 1024)} MiB each"),
            ("✓", "Batch size", f"Up to {MAX_FILES_PER_BATCH} files"),
            ("✓", "Text encoding", "UTF-8 and BOM-marked UTF-16"),
            ("✓", "Content checks", "Empty and binary files rejected"),
        ]
        for icon, title, desc in rules:
            st.markdown(f'<div class="activity-row"><div class="activity-icon">{icon}</div><div><div class="activity-title">{esc(title)}</div><div class="activity-sub">{esc(desc)}</div></div></div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
    st.write("")
    tabs = st.tabs([f"Validated files · {len(get_records())}", f"Rejected files · {len(st.session_state.invalid_files)}"])
    with tabs[0]:
        records = get_records()
        if not records:
            empty_state("Your workspace is ready", "Validated files will appear here with their language, line count and SHA-256 fingerprint.", "⌘")
        else:
            for rec in records:
                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([2.1, .85, .8, .8])
                    with c1:
                        st.markdown(f"**{esc(rec['name'])}**")
                        st.caption(f"{rec['language']} · SHA-256 {rec['sha256'][:16]}…")
                    with c2:
                        st.metric("Lines", f"{rec['line_count']:,}")
                    with c3:
                        st.metric("Size", rec["size_label"])
                    with c4:
                        if st.button("Remove", key=f"remove_{rec['id']}", use_container_width=True):
                            st.session_state.uploaded_files = [x for x in records if x["id"] != rec["id"]]
                            st.rerun()
                    d1, d2 = st.columns([1, 4])
                    with d1:
                        st.download_button("Download", data=rec["content"].encode("utf-8"), file_name=rec["name"], mime="text/plain", key=f"download_{rec['id']}")
                    with d2:
                        with st.expander("Preview source"):
                            st.code(rec["content"], language=rec["language"].lower())
    with tabs[1]:
        rejected = st.session_state.invalid_files
        if not rejected:
            empty_state("No rejected files", "Each rejected file will include a clear reason so you can correct it and try again.", "✓")
        else:
            for item in rejected:
                st.markdown(f'<div class="activity-row"><div class="activity-icon" style="color:#f4bd50">!</div><div style="flex:1"><div class="activity-title">{esc(item["name"])}</div><div class="activity-sub">{esc(item["reason"])}</div></div><span class="pill pill-amber">Rejected</span></div>', unsafe_allow_html=True)


def render_analytics() -> None:
    topbar(PAGES[2])
    hero("Understand your workspace.", "Explore file distribution, source volume and the largest submissions using metrics computed from your current session.", "WORKSPACE ANALYTICS")
    records = get_records()
    metrics = calculate_workspace_metrics(records)
    if not records:
        empty_state("Analytics will appear when files are added", "Upload source files first. The dashboard will calculate your metrics from validated workspace data.", "◫")
        return
    cols = st.columns(4)
    cards = [
        ("⌘", "Files", str(metrics["file_count"]), "Validated submissions"),
        ("≋", "Lines", f"{metrics['line_count']:,}", "Total source lines"),
        ("◈", "Languages", str(metrics["language_count"]), "Detected from extensions"),
        ("▱", "Average file", metrics["average_size_label"], "Average source size"),
    ]
    for col, args in zip(cols, cards):
        with col:
            metric_card(*args)
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Language mix", "Number of files by detected language")
        counts = metrics["language_counts"]
        fig = go.Figure(go.Bar(x=list(counts.keys()), y=list(counts.values()), marker_color=["#39d98a", "#e94a19", "#8b96a2"], text=list(counts.values()), textposition="outside"))
        fig.update_layout(height=300, margin=dict(l=5, r=8, t=18, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#9299a1", size=11), yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,.07)", zeroline=False), xaxis=dict(showgrid=False), showlegend=False)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key="analytics_language")
        st.markdown('</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Largest files", "Top files by source size")
        largest = sorted(records, key=lambda x: x["size_bytes"], reverse=True)[:8]
        fig = go.Figure(go.Bar(x=[x["size_bytes"] / 1024 for x in largest], y=[x["name"] for x in largest], orientation="h", marker_color="#39d98a", text=[x["size_label"] for x in largest], textposition="outside"))
        fig.update_layout(height=300, margin=dict(l=5, r=65, t=18, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#9299a1", size=10), xaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,.07)", title="KiB"), yaxis=dict(autorange="reversed", showgrid=False), showlegend=False)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key="analytics_largest")
        st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    surface_title("Workspace inventory", "Search by filename or detected language")
    query = st.text_input("Search workspace", key="workspace_search", placeholder="e.g. main.py or Python")
    subset = [x for x in records if query.lower() in x["name"].lower() or query.lower() in x["language"].lower()]
    st.dataframe([{"File": x["name"], "Language": x["language"], "Lines": x["line_count"], "Size": x["size_label"], "SHA-256": x["sha256"][:24] + "…"} for x in subset], use_container_width=True, hide_index=True)
    st.caption(f"Showing {len(subset)} of {len(records)} validated files.")
    st.markdown('</div>', unsafe_allow_html=True)


def render_reports() -> None:
    topbar(PAGES[3])
    hero("Reports, ready when you are.", "Export a transparent file inventory or download the complete validated source workspace as a ZIP archive.", "REPORTING & EXPORTS")
    records = get_records()
    metrics = calculate_workspace_metrics(records)
    cols = st.columns(3)
    for col, args in zip(cols, [("⌘", "Source files", str(metrics["file_count"]), "Included in the workspace archive"), ("▤", "Inventory rows", str(metrics["file_count"]), "Metadata-only report"), ("◈", "Total source size", metrics["total_size_label"], "Validated files only")]):
        with col:
            metric_card(*args)
    st.write("")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Workspace source archive", "A ZIP containing the validated source files")
        st.markdown("<div style='font-size:.76rem;color:var(--muted);line-height:1.6;margin:.75rem 0 1rem'>The source archive preserves accepted filenames and contents. Files are not uploaded to an external service by this app.</div>", unsafe_allow_html=True)
        if records:
            st.download_button("↓  Download source ZIP", data=create_source_archive(records), file_name="codeauditor_workspace.zip", mime="application/zip", type="primary", use_container_width=True)
        else:
            st.button("↓  Download source ZIP", disabled=True, use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Metadata inventory", "CSV and JSON manifest exports")
        st.markdown("<div style='font-size:.76rem;color:var(--muted);line-height:1.6;margin:.75rem 0 1rem'>Inventory exports include filename, language, file size, line count and SHA-256. They do not embed source-code contents.</div>", unsafe_allow_html=True)
        d1, d2 = st.columns(2)
        with d1:
            st.download_button("↓  Export CSV", data=build_csv_inventory(records), file_name="codeauditor_inventory.csv", mime="text/csv", disabled=not records, use_container_width=True)
        with d2:
            st.download_button("↓  Export JSON", data=build_json_manifest(records), file_name="codeauditor_manifest.json", mime="application/json", disabled=not records, use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    surface_title("Export preview", "The fields included in your metadata inventory")
    if records:
        st.dataframe([{"File": x["name"], "Language": x["language"], "Lines": x["line_count"], "Bytes": x["size_bytes"], "SHA-256": x["sha256"]} for x in records], use_container_width=True, hide_index=True)
    else:
        empty_state("Nothing to export yet", "Add source files in Upload Workspace to prepare your reports.", "▤")
    st.markdown('</div>', unsafe_allow_html=True)


def render_roadmap() -> None:
    topbar(PAGES[4])
    hero("A clear path forward.", "The workspace is being developed in focused stages. Planned capabilities are labelled clearly and are not presented as active analysis today.", "PRODUCT ROADMAP")
    roadmap = [
        ("01", "Workspace foundation", "Multi-file ingestion, independent validation, local session storage, metrics and exports.", "Available", "pill-green"),
        ("02", "Structural parsing", "Language-aware syntax trees and explainable structural signals for supported languages.", "Planned", "pill-amber"),
        ("03", "Similarity review", "Evidence-led comparisons with clear context, thresholds and reviewer controls.", "Planned", "pill-amber"),
        ("04", "Code-style signals", "Transparent, uncertainty-aware style summaries. Not an author identity detector.", "Planned", "pill-amber"),
        ("05", "Assisted review", "Optional AI-assisted feedback with explicit configuration and privacy safeguards.", "Planned", "pill-amber"),
    ]
    for number, title, desc, status, cls in roadmap:
        st.markdown(f'<div class="surface-card" style="display:flex;align-items:flex-start;gap:16px"><div class="brand-mark" style="width:42px;height:42px;min-width:42px;font-size:.8rem">{number}</div><div style="flex:1"><div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap"><div class="activity-title" style="font-size:.88rem">{esc(title)}</div><span class="pill {cls}">{esc(status)}</span></div><div class="activity-sub" style="font-size:.74rem;line-height:1.6;margin-top:6px">{esc(desc)}</div></div></div>', unsafe_allow_html=True)


def render_settings() -> None:
    topbar(PAGES[5])
    hero("Designed for clarity and control.", "Project information, privacy boundaries and the visual preferences for your CodeAuditor workspace.", "SETTINGS & ABOUT")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("About CodeAuditor", "Source Code Integrity Workspace")
        st.markdown("""
        **CodeAuditor** is a local-first workspace for collecting and validating source-code submissions. It helps organise files, inspect descriptive workspace metrics and export file inventories.

        **Supported languages:** Python, C++ and Java.

        **Current release:** file validation, session workspace, descriptive analytics and metadata exports.
        """)
        st.markdown('</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        surface_title("Privacy & session storage", "Understand how the current workspace behaves")
        st.markdown("""
        - Uploaded files stay in the active Streamlit session memory.
        - This release does not configure permanent file storage or a database.
        - Source files are not sent to an external AI provider by the active upload workflow.
        - Do not upload confidential or third-party source code unless you have permission.
        - File-style metrics cannot prove who authored a source file or whether misconduct occurred.
        """)
        st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    surface_title("Workspace controls", "Clear the current browser session workspace")
    st.warning("Clearing the workspace removes all accepted and rejected file records from this Streamlit session.")
    if st.button("Clear workspace data", type="primary"):
        st.session_state.uploaded_files = []
        st.session_state.invalid_files = []
        st.session_state.last_upload_at = None
        st.session_state.workspace_search = ""
        st.success("The current workspace has been cleared.")
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)


def main() -> None:
    page = sidebar()
    inject_css(st.session_state.theme_light)
    if page == PAGES[0]:
        render_overview()
    elif page == PAGES[1]:
        render_upload()
    elif page == PAGES[2]:
        render_analytics()
    elif page == PAGES[3]:
        render_reports()
    elif page == PAGES[4]:
        render_roadmap()
    else:
        render_settings()
    st.markdown('<div class="footer">CodeAuditor · Source Code Integrity Workspace · Local session only</div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()
