"""Light-theme Glassmorphism design tokens, CSS, and UI helpers for VeriTask."""

from __future__ import annotations

from html import escape

import streamlit as st

LIGHT_GLASS_CSS = """
<style>
/* ---- Ambient Soft Pastel Canvas (Light Theme Only) ---- */
.stApp {
    background:
        radial-gradient(920px 520px at 6% -6%, rgba(99, 102, 241, 0.11), transparent 60%),
        radial-gradient(780px 460px at 94% 4%, rgba(139, 92, 246, 0.10), transparent 56%),
        radial-gradient(660px 420px at 52% 98%, rgba(14, 165, 233, 0.08), transparent 60%),
        #F8FAFC;
    color: #0F172A;
}

.block-container {
    padding-top: 4.5rem !important;
    padding-bottom: 3rem !important;
    max-width: 1380px !important;
}

/* ---- Frosted Top Header Bar ---- */
[data-testid="stHeader"] {
    background: rgba(248, 250, 252, 0.76) !important;
    backdrop-filter: blur(14px) saturate(150%);
    -webkit-backdrop-filter: blur(14px) saturate(150%);
    border-bottom: 1px solid rgba(226, 232, 240, 0.75);
}

/* ---- Smooth Lightweight Animations ---- */
@keyframes tfFadeSlideUp {
    from {
        opacity: 0;
        transform: translateY(8px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

@keyframes tfPulseGlow {
    0%, 100% {
        box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.45);
    }
    50% {
        box-shadow: 0 0 0 6px rgba(16, 185, 129, 0);
    }
}

/* ---- Frosted Light Sidebar ---- */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%, rgba(248, 250, 252, 0.94) 100%) !important;
    backdrop-filter: blur(20px) saturate(160%);
    -webkit-backdrop-filter: blur(20px) saturate(160%);
    border-right: 1px solid #E2E8F0 !important;
    box-shadow: 4px 0 24px rgba(15, 23, 42, 0.04);
}

[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 0.35rem;
}

[data-testid="stSidebar"] [role="radiogroup"] > label {
    background: rgba(248, 250, 252, 0.78);
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.55rem 0.85rem;
    margin-bottom: 0.15rem;
    color: #0F172A;
    transition: all 0.22s cubic-bezier(0.22, 1, 0.36, 1);
    cursor: pointer;
}

[data-testid="stSidebar"] [role="radiogroup"] > label:hover {
    background: rgba(99, 102, 241, 0.08);
    border-color: rgba(99, 102, 241, 0.35);
    transform: translateX(3px);
}

[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) {
    background: linear-gradient(135deg, rgba(99, 102, 241, 0.14), rgba(139, 92, 246, 0.12));
    border-color: rgba(99, 102, 241, 0.55);
    box-shadow: 0 4px 16px rgba(99, 102, 241, 0.12), inset 0 1px 0 rgba(255, 255, 255, 0.9);
}

/* ---- Light Glass Cards & Metric Widgets ---- */
[data-testid="stMetric"] {
    background: rgba(255, 255, 255, 0.78) !important;
    backdrop-filter: blur(16px) saturate(160%);
    -webkit-backdrop-filter: blur(16px) saturate(160%);
    border: 1px solid #E2E8F0 !important;
    border-top: 2px solid rgba(99, 102, 241, 0.35) !important;
    border-radius: 16px !important;
    padding: 1rem 1.15rem !important;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05), inset 0 1px 0 rgba(255, 255, 255, 0.9);
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.22s ease, box-shadow 0.22s ease;
    animation: tfFadeSlideUp 0.35s cubic-bezier(0.16, 1, 0.36, 1) both;
}

[data-testid="stMetric"]:hover {
    transform: translateY(-2px);
    border-color: rgba(99, 102, 241, 0.45) !important;
    box-shadow: 0 12px 28px rgba(99, 102, 241, 0.10), inset 0 1px 0 rgba(255, 255, 255, 1);
}

[data-testid="stMetricLabel"] {
    color: #64748B !important;
    font-weight: 500 !important;
}

[data-testid="stMetricValue"] {
    color: #0F172A !important;
    font-variant-numeric: tabular-nums;
    font-weight: 700 !important;
    letter-spacing: -0.02em;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(255, 255, 255, 0.75);
    backdrop-filter: blur(16px) saturate(150%);
    -webkit-backdrop-filter: blur(16px) saturate(150%);
    border: 1px solid #E2E8F0 !important;
    border-radius: 16px !important;
    box-shadow: 0 10px 28px rgba(15, 23, 42, 0.05), inset 0 1px 0 rgba(255, 255, 255, 0.9);
    animation: tfFadeSlideUp 0.36s cubic-bezier(0.16, 1, 0.36, 1) both;
}

/* ---- Buttons & Focus Accessibility ---- */
.stButton > button, .stDownloadButton > button {
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.95), rgba(238, 242, 255, 0.9));
    border: 1px solid rgba(99, 102, 241, 0.35);
    border-radius: 10px;
    color: #3730A3;
    font-weight: 600;
    box-shadow: 0 2px 8px rgba(99, 102, 241, 0.08);
    transition: all 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}

.stButton > button:hover, .stDownloadButton > button:hover {
    background: linear-gradient(135deg, #6366F1, #8B5CF6);
    border-color: #4F46E5;
    color: #FFFFFF;
    transform: translateY(-1px);
    box-shadow: 0 8px 20px rgba(99, 102, 241, 0.22);
}

.stButton > button:active, .stDownloadButton > button:active {
    transform: translateY(0) scale(0.98);
}

button:focus-visible, input:focus-visible, select:focus-visible {
    outline: 2px solid #6366F1 !important;
    outline-offset: 2px !important;
}

/* ---- Tabs ---- */
[data-testid="stTabs"] [role="tablist"] {
    background: rgba(241, 245, 249, 0.85);
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.25rem;
    gap: 0.25rem;
}

[data-testid="stTabs"] [role="tab"] {
    border-radius: 9px;
    padding: 0.45rem 0.9rem;
    color: #475569;
    font-weight: 500;
    transition: background 0.2s ease, color 0.2s ease;
}

[data-testid="stTabs"] [aria-selected="true"] {
    background: #FFFFFF !important;
    color: #4F46E5 !important;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
}

/* ---- Dataframes, Code & Expanders ---- */
[data-testid="stDataFrame"] {
    border-radius: 14px;
    overflow: hidden;
    border: 1px solid #E2E8F0;
}

[data-testid="stCodeBlock"] {
    border-radius: 14px !important;
    border: 1px solid #E2E8F0 !important;
    background: #F1F5F9 !important;
}

/* ---- Custom Light Glass Hero, Badges, Gate Rows & Footer ---- */
.tf-hero {
    position: relative;
    padding: 1.35rem 1.6rem;
    border-radius: 20px;
    background: linear-gradient(135deg, rgba(255, 255, 255, 0.92) 0%, rgba(241, 245, 249, 0.82) 55%, rgba(238, 242, 255, 0.88) 100%);
    backdrop-filter: blur(18px) saturate(160%);
    -webkit-backdrop-filter: blur(18px) saturate(160%);
    border: 1px solid #E2E8F0;
    border-top: 2px solid rgba(99, 102, 241, 0.35);
    box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06), inset 0 1px 0 rgba(255, 255, 255, 0.95);
    margin-bottom: 1.25rem;
    animation: tfFadeSlideUp 0.32s cubic-bezier(0.16, 1, 0.36, 1) both;
}

.tf-hero-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
}

.tf-brand-title {
    margin: 0;
    font-size: 1.65rem;
    font-weight: 700;
    letter-spacing: -0.025em;
    background: linear-gradient(90deg, #0F172A 0%, #4F46E5 55%, #8B5CF6 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.tf-hero-sub {
    margin: 0.45rem 0 0 0;
    color: #64748B;
    font-size: 0.95rem;
    line-height: 1.5;
}

.tf-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.3rem 0.78rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    background: #ECFDF5;
    color: #047857;
    border: 1px solid #A7F3D0;
}

.tf-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #10B981;
    animation: tfPulseGlow 2.4s infinite;
}

.tf-section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 0.5rem 0 0.6rem 0;
}

.tf-section-title {
    font-size: 1.12rem;
    font-weight: 600;
    color: #0F172A;
    margin: 0;
}

.tf-section-caption {
    font-size: 0.84rem;
    color: #64748B;
}

.tf-gate-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.72rem 0.95rem;
    margin-bottom: 0.45rem;
    border-radius: 12px;
    background: rgba(255, 255, 255, 0.82);
    border: 1px solid #E2E8F0;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
    transition: border-color 0.2s ease, background 0.2s ease, transform 0.2s ease;
}

.tf-gate-row:hover {
    background: #FFFFFF;
    border-color: rgba(99, 102, 241, 0.35);
    transform: translateY(-1px);
}

.tf-gate-left {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    color: #0F172A;
}

.tf-gate-name {
    color: #475569;
}

.tf-gate-meta {
    color: #64748B;
    font-size: 0.83rem;
}

.tf-badge-pass {
    padding: 0.18rem 0.58rem;
    border-radius: 999px;
    font-size: 0.73rem;
    font-weight: 700;
    background: #ECFDF5;
    color: #047857;
    border: 1px solid #A7F3D0;
}

.tf-badge-fail {
    padding: 0.18rem 0.58rem;
    border-radius: 999px;
    font-size: 0.73rem;
    font-weight: 700;
    background: #FEF2F2;
    color: #B91C1C;
    border: 1px solid #FECACA;
}

.tf-req-card {
    padding: 0.68rem 0.95rem;
    margin-bottom: 0.45rem;
    border-radius: 12px;
    background: rgba(255, 255, 255, 0.82);
    border: 1px solid #E2E8F0;
    border-left: 3.5px solid #6366F1;
    color: #0F172A;
    font-size: 0.91rem;
    line-height: 1.5;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
}

.tf-req-id {
    color: #4F46E5;
    font-weight: 700;
}

.tf-footer {
    margin-top: 2rem;
    padding: 0.9rem 1.2rem;
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.72);
    border: 1px solid #E2E8F0;
    color: #64748B;
    font-size: 0.82rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem;
}

/* ---- Accessibility: Respect reduced motion ---- */
@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
    }
}

/* ---- Responsive Mobile Refinements ---- */
@media (max-width: 768px) {
    .block-container {
        padding-left: 0.85rem !important;
        padding-right: 0.85rem !important;
        padding-top: 4rem !important;
    }
    .tf-hero {
        padding: 1rem 1.1rem;
        border-radius: 16px;
    }
    .tf-brand-title {
        font-size: 1.3rem;
    }
}
</style>
"""


def inject_glass_theme() -> None:
    """Inject the VeriTask Light Glassmorphism CSS into the active Streamlit page."""
    st.markdown(LIGHT_GLASS_CSS, unsafe_allow_html=True)


def render_hero(title: str, subtitle: str, badge_text: str = "Offline • Deterministic") -> None:
    """Render a light frosted glass hero header with status pill."""
    st.markdown(
        f"""
        <div class="tf-hero">
            <div class="tf-hero-top">
                <h1 class="tf-brand-title">{escape(title)}</h1>
                <span class="tf-pill"><span class="tf-dot"></span>{escape(badge_text)}</span>
            </div>
            <p class="tf-hero-sub">{escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(title: str, caption: str = "") -> None:
    """Render a clean light-theme section title with optional subtle caption."""
    cap_html = f'<span class="tf-section-caption">{escape(caption)}</span>' if caption else ""
    st.markdown(
        f'<div class="tf-section-header"><h3 class="tf-section-title">{escape(title)}</h3>{cap_html}</div>',
        unsafe_allow_html=True,
    )


def render_gate_row(gate_id: str, name: str, passed: bool, duration_s: float, details: str) -> None:
    """Render a light glass timeline row for a validation gate."""
    badge = '<span class="tf-badge-pass">PASS</span>' if passed else '<span class="tf-badge-fail">FAIL</span>'
    st.markdown(
        f"""
        <div class="tf-gate-row">
            <div class="tf-gate-left">
                {badge}
                <strong>{escape(gate_id)}</strong>
                <span class="tf-gate-name">{escape(name)}</span>
            </div>
            <div class="tf-gate-meta">
                <code>{duration_s:.2f}s</code> &nbsp;·&nbsp; {escape(details)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_requirement_card(req_id: str, text: str) -> None:
    """Render a single requirement card with indigo accent border."""
    st.markdown(
        f'<div class="tf-req-card"><span class="tf-req-id">{escape(req_id)}</span>: {escape(text)}</div>',
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    """Render a subtle light-glass footer."""
    st.markdown(
        """
        <div class="tf-footer">
            <span><strong>VeriTask</strong> · Automated Coding Benchmark Studio</span>
            <span>Deterministic • Sandboxed • 100% Offline</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
