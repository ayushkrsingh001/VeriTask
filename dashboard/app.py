"""Streamlit Glassmorphism Dashboard for VeriTask Benchmark Explorer."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from styles import (  # noqa: E402
    inject_glass_theme,
    render_footer,
    render_gate_row,
    render_hero,
    render_requirement_card,
    render_section_header,
)

OUTPUT_DIR = Path("output")
DEMO_DATA_DIR = Path("demo_data")
_ACTIVE_ROOT = (
    OUTPUT_DIR
    if (OUTPUT_DIR / "tasks").exists() or (OUTPUT_DIR / "reports" / "summary.json").exists()
    else (DEMO_DATA_DIR if DEMO_DATA_DIR.exists() else OUTPUT_DIR)
)
TASKS_DIR = _ACTIVE_ROOT / "tasks"
REJECTED_DIR = _ACTIVE_ROOT / "rejected"
REPORTS_DIR = _ACTIVE_ROOT / "reports"
SUMMARY_FILE = REPORTS_DIR / "summary.json"

st.set_page_config(
    page_title="VeriTask — Benchmark Studio",
    page_icon=":material/deployed_code:",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_glass_theme()


@st.cache_data(ttl=10)
def load_json(path_str: str) -> dict[str, Any] | None:
    """Load a JSON file from output/ if it exists."""
    p = Path(path_str)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


@st.cache_data(ttl=10)
def load_all_tasks() -> list[dict[str, Any]]:
    """Load task metadata and validation reports from output/tasks and output/rejected."""
    records: list[dict[str, Any]] = []
    for bucket, root in (("accepted", TASKS_DIR), ("rejected", REJECTED_DIR)):
        if not root.exists():
            continue
        for tdir in sorted(root.iterdir()):
            task_json = tdir / "task.json"
            if not tdir.is_dir() or not task_json.exists():
                continue
            spec = json.loads(task_json.read_text(encoding="utf-8"))
            val_path = tdir / "validation_report.json"
            val = json.loads(val_path.read_text(encoding="utf-8")) if val_path.exists() else None
            records.append(
                {
                    "task_id": spec["task_id"],
                    "template_id": spec["template_id"],
                    "task_type": spec["task_type"],
                    "category": spec["category"],
                    "difficulty": spec["difficulty"],
                    "difficulty_score": spec["difficulty_score"],
                    "title": spec["title"],
                    "status": (
                        "accepted"
                        if (val and val.get("passed"))
                        else ("rejected" if val else bucket)
                    ),
                    "flake_rate": val.get("flake_rate") if val else None,
                    "mutation_score": val.get("mutation_score") if val else None,
                    "spec": spec,
                    "validation": val,
                    "dir": str(tdir),
                }
            )
    return records


def load_eval_reports() -> dict[str, dict[str, Any]]:
    """Load all eval_<solver>.json files from output/reports."""
    reports: dict[str, dict[str, Any]] = {}
    if not REPORTS_DIR.exists():
        return reports
    for p in sorted(REPORTS_DIR.glob("eval_*.json")):
        solver = p.stem.replace("eval_", "", 1)
        data = load_json(str(p))
        if data is not None:
            reports[solver] = data
    return reports


def _style_altair(chart: alt.Chart | alt.LayerChart) -> alt.Chart | alt.LayerChart:
    """Apply crisp light-theme glass styling to Altair charts."""
    return chart.configure(background="transparent").configure_view(stroke=None).configure_axis(
        labelColor="#475569",
        titleColor="#0F172A",
        gridColor="rgba(148, 163, 184, 0.25)",
        domainColor="#CBD5E1",
    ).configure_legend(
        labelColor="#334155",
        titleColor="#0F172A",
    )


def main() -> None:
    """Render the multi-page VeriTask Glassmorphism dashboard."""
    tasks = load_all_tasks()
    summary = load_json(str(SUMMARY_FILE))
    eval_reports = load_eval_reports()
    profile_files = sorted(REPORTS_DIR.glob("*profile*.json")) if REPORTS_DIR.exists() else []

    with st.sidebar:
        st.markdown("### :material/deployed_code: VeriTask")
        st.caption("Benchmark Studio · v0.1")
        page = st.radio(
            "Navigation",
            [
                "Overview",
                "Codebase Profiles",
                "Tasks",
                "Task Detail",
                "Diversity",
                "Repeatability",
                "Solvers",
            ],
            label_visibility="collapsed",
        )
        with st.container(border=True):
            st.caption("Pipeline Status")
            accepted_n = sum(1 for t in tasks if t["status"] == "accepted")
            st.markdown(
                f":green-badge[{accepted_n} Accepted] &nbsp; :blue-badge[{len(profile_files)} Profiles]"
            )
            if _ACTIVE_ROOT == DEMO_DATA_DIR:
                st.caption("Source: bundled `demo_data/` snapshot")
            if st.button("Refresh data", icon=":material/refresh:", width="stretch"):
                st.cache_data.clear()
                st.toast("Dashboard data refreshed", icon=":material/check_circle:")
                st.rerun()

    if not tasks and summary is None and not profile_files:
        render_hero(
            "VeriTask Benchmark Studio",
            "Generate, validate, and evaluate deterministic coding challenges from any Python repository.",
            badge_text="Waiting for data",
        )
        st.info(
            "No generated benchmark outputs found yet. Run `python -m veritask run-all --count 12 --seed 42` first.",
            icon=":material/terminal:",
        )
        return

    if page == "Overview":
        _render_overview(tasks, summary, eval_reports)
    elif page == "Codebase Profiles":
        _render_codebase_profiles(profile_files)
    elif page == "Tasks":
        _render_tasks_page(tasks)
    elif page == "Task Detail":
        _render_task_detail(tasks)
    elif page == "Diversity":
        _render_diversity(summary)
    elif page == "Repeatability":
        _render_repeatability(summary)
    elif page == "Solvers":
        _render_solvers(tasks, eval_reports)

    render_footer()


def _render_overview(
    tasks: list[dict[str, Any]],
    summary: dict[str, Any] | None,
    eval_reports: dict[str, dict[str, Any]],
) -> None:
    render_hero(
        "VeriTask Benchmark Studio",
        "Automated generation, 8-gate sandbox validation, mutation testing, and solver evaluation.",
        badge_text="100% Offline • Deterministic",
    )

    accepted = [t for t in tasks if t["status"] == "accepted"]
    rejected = [t for t in tasks if t["status"] == "rejected"]

    rel = summary.get("reliability", {}) if summary else {}
    rep = summary.get("repeatability", {}) if summary else {}
    div = summary.get("diversity", {}) if summary else {}

    flake = rel.get("mean_flake_rate", 0.0)
    mut = rel.get("mean_mutation_score", 0.0)
    noop_rate = eval_reports.get("noop", {}).get("resolved_rate", 0.0) * 100.0
    ref_rate = eval_reports.get("reference", {}).get("resolved_rate", 0.0) * 100.0
    rep_rate = rep.get("repeatability_rate", 0.0) * 100.0

    with st.container(horizontal=True):
        st.metric("Tasks generated", len(tasks), f"{div.get('unique_templates', 0)} templates", border=True)
        st.metric("Accepted", len(accepted), f"{len(rejected)} rejected", border=True)
        st.metric("Flake rate (5 runs)", f"{flake:.2f}", "target = 0.00", border=True)
        st.metric("Mean mutation score", f"{mut:.2f}", "target >= 0.75", border=True)

    with st.container(horizontal=True):
        st.metric("Noop resolved", f"{noop_rate:.1f}%", "baseline trap check", border=True)
        st.metric("Reference resolved", f"{ref_rate:.1f}%", "100% oracle pass", border=True)
        st.metric("Same-seed repeatability", f"{rep_rate:.1f}%", f"{rep.get('seed_sensitivity_pct', 0):.1f}% alt seed diff", border=True)
        st.metric("TF-IDF similarity", f"{div.get('mean_tfidf_similarity', 0.0):.3f}", "target < 0.55", border=True)

    col_left, col_right = st.columns([1.35, 1.0], gap="medium")
    with col_left:
        with st.container(border=True):
            render_section_header("Validation gate pass rates", "G1–G8 across candidate tasks")
            if rel.get("gate_stats"):
                gate_rows = [
                    {
                        "Gate": gid,
                        "Name": info["name"],
                        "Passed": info["passed"],
                        "Total": info["total"],
                        "Pass Rate (%)": round(info["pass_rate"] * 100.0, 1),
                    }
                    for gid, info in rel["gate_stats"].items()
                ]
                gdf = pd.DataFrame(gate_rows)
                chart = (
                    alt.Chart(gdf)
                    .mark_bar(cornerRadiusEnd=6)
                    .encode(
                        x=alt.X("Pass Rate (%):Q", scale=alt.Scale(domain=[0, 105])),
                        y=alt.Y("Gate:N", sort=list(gdf["Gate"])),
                        color=alt.condition(
                            alt.datum["Pass Rate (%)"] == 100.0,
                            alt.value("#10B981"),
                            alt.value("#F59E0B"),
                        ),
                        tooltip=["Gate", "Name", "Passed", "Total", "Pass Rate (%)"],
                    )
                    .properties(height=250)
                )
                st.altair_chart(_style_altair(chart))
                st.dataframe(
                    gdf,
                    column_config={
                        "Pass Rate (%)": st.column_config.ProgressColumn(
                            "Pass Rate", min_value=0, max_value=100, format="%.1f%%"
                        )
                    },
                    width="stretch",
                    hide_index=True,
                )
            else:
                st.caption("Run `python -m veritask report` to compute gate statistics.")

    with col_right:
        with st.container(border=True):
            render_section_header("Validator self-test", "Automated sabotage proof")
            st_info = summary.get("validator_self_test", {}) if summary else {}
            if st_info:
                st.caption(f"Sabotage probe executed on task `{st_info.get('source_task_id', '-')}`")
                caught_g6 = st_info.get("weakened_tests_caught_by_g6", False)
                caught_g3 = st_info.get("broken_patch_caught_by_g3", False)
                render_gate_row(
                    "Sabotage A",
                    "Weakened test assertions caught by G6",
                    caught_g6,
                    0.0,
                    f"mutation_score={st_info.get('weakened_tests_mutation_score')}",
                )
                render_gate_row(
                    "Sabotage B",
                    "Broken reference.patch caught by G3",
                    caught_g3,
                    0.0,
                    "F2P verification rejected broken patch",
                )
            else:
                st.caption("No self-test data recorded yet.")

        if tasks:
            with st.container(border=True):
                render_section_header("Task mix", "Types & difficulty spread")
                tdf = pd.DataFrame([{"type": t["task_type"], "difficulty": t["difficulty"]} for t in tasks])
                mix_chart = (
                    alt.Chart(tdf)
                    .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                    .encode(
                        x=alt.X("type:N", title="Task Type"),
                        y=alt.Y("count():Q", title="Count"),
                        color=alt.Color("difficulty:N", scale=alt.Scale(domain=["easy", "medium", "hard"], range=["#10B981", "#F59E0B", "#EF4444"])),
                        tooltip=["type", "difficulty", "count()"],
                    )
                    .properties(height=210)
                )
                st.altair_chart(_style_altair(mix_chart))


def _render_codebase_profiles(profile_files: list[Path]) -> None:
    render_hero(
        "Analyzed Codebase Profiles",
        "Inspect AST-discovered modules, classes, public functions, and collected tests for any target repo.",
        badge_text=f"{len(profile_files)} Profiles Saved",
    )
    if not profile_files:
        st.info("No profile JSON files found. Run `python -m veritask analyze --target <path>` first.", icon=":material/search:")
        return

    selected_path = st.selectbox(
        "Select analyzed codebase",
        profile_files,
        format_func=lambda p: p.name,
    )
    prof = load_json(str(selected_path))
    if not prof:
        st.warning("Could not load selected profile.")
        return

    with st.container(horizontal=True):
        st.metric("Target repo", Path(prof["target_path"]).name, border=True)
        st.metric("Modules", len(prof.get("modules", [])), border=True)
        st.metric("Total LOC", f"{prof.get('total_loc', 0):,}", border=True)
        st.metric("Classes", len(prof.get("all_classes", [])), border=True)
        st.metric("Tests collected", prof.get("num_tests", 0), border=True)

    with st.container(border=True):
        st.caption(f"Full path: `{prof['target_path']}`  |  Base SHA-256: `{prof['base_hash']}`")
        query = st.text_input(
            "Search modules, classes, or functions",
            placeholder="Filter by module path, class name, or function...",
            icon=":material/search:",
        ).strip().lower()

        mod_rows = []
        for m in prof.get("modules", []):
            cls_str = ", ".join(c["name"] for c in m.get("classes", [])) or "-"
            fn_str = ", ".join(f["name"] for f in m.get("functions", [])) or "-"
            if query:
                haystack = f"{m['path']} {cls_str} {fn_str}".lower()
                if query not in haystack:
                    continue
            mod_rows.append(
                {
                    "Module": m["path"],
                    "LOC": m["loc"],
                    "Classes": cls_str,
                    "Public Functions": fn_str,
                    "Imports": len(m.get("imports", [])),
                }
            )
        st.dataframe(
            pd.DataFrame(mod_rows),
            column_config={
                "LOC": st.column_config.NumberColumn("LOC", format="%d"),
                "Imports": st.column_config.NumberColumn("Imports", format="%d"),
            },
            width="stretch",
            hide_index=True,
        )


def _render_tasks_page(tasks: list[dict[str, Any]]) -> None:
    render_hero(
        "Generated Benchmark Tasks",
        "Search and filter every generated coding challenge across templates, categories, and difficulties.",
        badge_text=f"{len(tasks)} Total Tasks",
    )
    if not tasks:
        st.warning("No tasks available.")
        return

    df = pd.DataFrame(
        [
            {
                "task_id": t["task_id"],
                "template": t["template_id"],
                "title": t["title"],
                "type": t["task_type"],
                "category": t["category"],
                "difficulty": t["difficulty"],
                "score": t["difficulty_score"],
                "status": t["status"],
                "flake_rate": t["flake_rate"] if t["flake_rate"] is not None else 0.0,
                "mutation_pct": round((t["mutation_score"] or 0.0) * 100.0, 1),
            }
            for t in tasks
        ]
    )

    with st.container(border=True):
        search = st.text_input(
            "Search tasks",
            placeholder="Search by task ID, template, or title...",
            icon=":material/search:",
        ).strip().lower()

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            types = st.multiselect("Task type", sorted(df["type"].unique()), default=sorted(df["type"].unique()))
        with col2:
            cats = st.multiselect("Category", sorted(df["category"].unique()), default=sorted(df["category"].unique()))
        with col3:
            diffs = st.multiselect("Difficulty", sorted(df["difficulty"].unique()), default=sorted(df["difficulty"].unique()))
        with col4:
            statuses = st.multiselect("Status", sorted(df["status"].unique()), default=sorted(df["status"].unique()))

    mask = (
        df["type"].isin(types)
        & df["category"].isin(cats)
        & df["difficulty"].isin(diffs)
        & df["status"].isin(statuses)
    )
    if search:
        mask = mask & (
            df["task_id"].str.lower().str.contains(search)
            | df["template"].str.lower().str.contains(search)
            | df["title"].str.lower().str.contains(search)
        )
    filtered = df[mask]

    with st.container(border=True):
        render_section_header("Filtered task catalog", f"Showing {len(filtered)} of {len(df)} tasks")
        if filtered.empty:
            st.info("No tasks match the current filters.", icon=":material/filter_alt_off:")
        else:
            st.dataframe(
                filtered,
                column_config={
                    "task_id": st.column_config.TextColumn("Task ID"),
                    "template": st.column_config.TextColumn("Template"),
                    "title": st.column_config.TextColumn("Title"),
                    "score": st.column_config.NumberColumn("Difficulty Score", format="%.2f"),
                    "flake_rate": st.column_config.NumberColumn("Flake Rate", format="%.2f"),
                    "mutation_pct": st.column_config.ProgressColumn(
                        "Mutation Kill %", min_value=0, max_value=100, format="%.0f%%"
                    ),
                },
                width="stretch",
                hide_index=True,
            )


def _render_task_detail(tasks: list[dict[str, Any]]) -> None:
    render_hero(
        "Task Inspector",
        "Inspect numbered requirements, interface contract, reference solution diff, hidden tests, and validation timeline.",
        badge_text="Deep Dive",
    )
    if not tasks:
        st.warning("No tasks available.")
        return

    options = {f"{t['task_id']} — {t['template_id']} ({t['status']})": t for t in tasks}
    selected_label = st.selectbox("Select task to inspect", list(options.keys()))
    item = options[selected_label]
    tdir = Path(item["dir"])
    spec = item["spec"]

    with st.container(horizontal=True):
        st.metric("Template", spec["template_id"], border=True)
        st.metric("Type", spec["task_type"], border=True)
        st.metric("Category", spec["category"], border=True)
        st.metric("Difficulty", f"{spec['difficulty']} ({spec['difficulty_score']})", border=True)
        st.metric("F2P / P2P", f"{len(spec['fail_to_pass'])} / {len(spec['pass_to_pass'])}", border=True)

    tab_req, tab_gates, tab_patch, tab_tests = st.tabs(
        [
            ":material/checklist: Requirements & Contract",
            ":material/verified: Gate Timeline (G1–G8)",
            ":material/difference: Reference Patch",
            ":material/science: Tests (Hidden & Public)",
        ]
    )

    with tab_req:
        col_req, col_con = st.columns([1.1, 1.0], gap="medium")
        with col_req:
            with st.container(border=True):
                render_section_header("Requirements", f"{len(spec['requirements'])} items")
                for req in spec["requirements"]:
                    render_requirement_card(req["id"], req["text"])
        with col_con:
            with st.container(border=True):
                render_section_header("Interface contract", "Required public API")
                st.markdown(spec["interface_contract"])
                render_section_header("Files to inspect / modify", "")
                for fpath in spec.get("files_to_modify", []):
                    st.markdown(f"- `{fpath}`")

    with tab_gates:
        with st.container(border=True):
            render_section_header("Validation gate execution", "Isolated sandbox checks")
            val = item["validation"]
            if val:
                for gate in val["gates"]:
                    render_gate_row(
                        gate["gate"],
                        gate["name"],
                        gate["passed"],
                        gate["duration_s"],
                        gate["details"],
                    )
            else:
                st.info("Task has not been validated yet.")

    with tab_patch:
        with st.container(border=True):
            render_section_header("Reference solution diff", "reference.patch")
            patch_file = tdir / "reference.patch"
            if patch_file.exists():
                patch_txt = patch_file.read_text(encoding="utf-8")
                st.download_button(
                    "Download reference.patch",
                    data=patch_txt,
                    file_name=f"{spec['task_id']}_reference.patch",
                    icon=":material/download:",
                )
                st.code(patch_txt, language="diff")
            else:
                st.caption("No reference.patch found.")

    with tab_tests:
        col_h, col_p = st.columns(2, gap="medium")
        with col_h:
            with st.container(border=True):
                render_section_header("Hidden tests", "Full evaluation suite")
                hidden_dir = tdir / "hidden_tests"
                if hidden_dir.exists():
                    for tf in sorted(hidden_dir.glob("test_*.py")):
                        st.caption(tf.name)
                        st.code(tf.read_text(encoding="utf-8"), language="python")
        with col_p:
            with st.container(border=True):
                render_section_header("Public example tests", "~30% visible subset")
                pub_dir = tdir / "public_tests"
                if pub_dir.exists():
                    for tf in sorted(pub_dir.glob("test_*.py")):
                        st.caption(tf.name)
                        st.code(tf.read_text(encoding="utf-8"), language="python")


def _render_diversity(summary: dict[str, Any] | None) -> None:
    render_hero(
        "Diversity Evidence",
        "Quantitative proof that generated challenges span diverse templates, code footprints, and requirements.",
        badge_text="Multi-Axis Variety",
    )
    if not summary:
        st.info("Run `python -m veritask run-all` or `python -m veritask report` first.")
        return

    div = summary["diversity"]
    with st.container(horizontal=True):
        st.metric("Unique templates", div["unique_templates"], f"{div['unique_types']} task types", border=True)
        st.metric("Mean TF-IDF similarity", f"{div['mean_tfidf_similarity']:.4f}", "target < 0.55", border=True)
        st.metric("Mean Jaccard distance", f"{div['mean_jaccard_distance']:.4f}", "target > 0.40", border=True)
        st.metric("Param uniqueness", f"{div['parameter_uniqueness_pct']:.1f}%", "no duplicates", border=True)

    col1, col2 = st.columns(2, gap="medium")
    with col1:
        with st.container(border=True):
            render_section_header("Distribution by category", "Tasks per domain")
            cat_df = pd.DataFrame(
                [{"Category": k, "Tasks": v} for k, v in div["category_counts"].items()]
            )
            cat_chart = (
                alt.Chart(cat_df)
                .mark_bar(cornerRadiusEnd=6)
                .encode(
                    x=alt.X("Tasks:Q"),
                    y=alt.Y("Category:N", sort="-x"),
                    color=alt.Color("Category:N", legend=None),
                    tooltip=["Category", "Tasks"],
                )
                .properties(height=230)
            )
            st.altair_chart(_style_altair(cat_chart))

    with col2:
        with st.container(border=True):
            render_section_header("Distribution by template", "Coverage across 10 templates")
            tmpl_df = pd.DataFrame(
                [{"Template": k, "Tasks": v} for k, v in div["template_counts"].items()]
            )
            tmpl_chart = (
                alt.Chart(tmpl_df)
                .mark_bar(cornerRadiusEnd=6, color="#6366F1")
                .encode(
                    x=alt.X("Tasks:Q"),
                    y=alt.Y("Template:N", sort="-x"),
                    tooltip=["Template", "Tasks"],
                )
                .properties(height=230)
            )
            st.altair_chart(_style_altair(tmpl_chart))

    mat = div.get("similarity_matrix", [])
    labels = div.get("task_labels", [])
    if mat and labels:
        with st.container(border=True):
            render_section_header("Interactive TF-IDF cosine similarity heatmap", "Hover cells to inspect pairwise similarity")
            heat_rows = [
                {"Task A": labels[i], "Task B": labels[j], "Similarity": mat[i][j]}
                for i in range(len(labels))
                for j in range(len(labels))
            ]
            heat_df = pd.DataFrame(heat_rows)
            heat_chart = (
                alt.Chart(heat_df)
                .mark_rect(cornerRadius=3)
                .encode(
                    x=alt.X("Task A:N", sort=labels, axis=alt.Axis(labelAngle=-35)),
                    y=alt.Y("Task B:N", sort=labels),
                    color=alt.Color("Similarity:Q", scale=alt.Scale(scheme="purples", domain=[0, 1])),
                    tooltip=["Task A", "Task B", alt.Tooltip("Similarity:Q", format=".3f")],
                )
                .properties(height=380)
            )
            st.altair_chart(_style_altair(heat_chart))

    diff_info = div.get("same_template_diff", {})
    if diff_info and diff_info.get("task_a"):
        with st.container(border=True):
            render_section_header(
                f"Same template, different parameters ({diff_info.get('template_id')})",
                "Proves intra-template variation",
            )
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                st.markdown(f"**Variant A:** `{diff_info['task_a']['task_id']}`")
                st.json(diff_info["task_a"]["params"])
                for line in diff_info["task_a"]["requirements"]:
                    st.markdown(f"- {line}")
            with c2:
                st.markdown(f"**Variant B:** `{diff_info['task_b']['task_id']}`")
                st.json(diff_info["task_b"]["params"])
                for line in diff_info["task_b"]["requirements"]:
                    st.markdown(f"- {line}")
            if diff_info.get("diff"):
                with st.expander("View unified diff of requirements", icon=":material/difference:"):
                    st.code(diff_info["diff"], language="diff")

    charts_dir = REPORTS_DIR / "charts"
    if charts_dir.exists():
        with st.expander("Static report PNG charts", icon=":material/image:"):
            c1, c2 = st.columns(2)
            for idx, (fname, caption) in enumerate(
                (
                    ("distribution.png", "Distribution chart"),
                    ("similarity_heatmap.png", "Similarity heatmap"),
                    ("difficulty_spread.png", "Difficulty spread"),
                    ("solver_comparison.png", "Solver & gate comparison"),
                )
            ):
                cpath = charts_dir / fname
                if cpath.exists():
                    with (c1 if idx % 2 == 0 else c2):
                        st.image(str(cpath), caption=caption)


def _render_repeatability(summary: dict[str, Any] | None) -> None:
    render_hero(
        "Repeatability & Determinism",
        "Byte-identical hashes on the same seed vs. high divergence on a different seed.",
        badge_text="Zero Non-Determinism",
    )
    rep = summary.get("repeatability", {}) if summary else {}
    if not rep:
        rep = load_json(str(REPORTS_DIR / "repeatability.json")) or {}
    if not rep:
        st.info("Run `python -m veritask repeatability` or `python -m veritask run-all` first.")
        return

    with st.container(horizontal=True):
        st.metric("Primary seed", rep["seed"], border=True)
        st.metric(
            "Same-seed hash match",
            f"{rep['matching']}/{rep['total']} ({rep['repeatability_rate']*100:.1f}%)",
            "target = 100%",
            border=True,
        )
        st.metric(
            f"Seed {rep['seed']} vs {rep['other_seed']} diff",
            f"{rep['seed_sensitivity_pct']:.1f}%",
            "target > 80%",
            border=True,
        )
        st.metric(
            "Cross-run validation",
            "Identical" if rep["cross_run_validation_identical"] else "Mismatch",
            border=True,
        )

    rows = [
        {
            "Status": "✅ Match" if comp["match"] else "❌ Mismatch",
            "Task ID": comp["task_id"],
            "Template": comp["template_id"],
            "TASK.md SHA (A)": comp["run_a_task_md_sha"][:14],
            "TASK.md SHA (B)": comp["run_b_task_md_sha"][:14],
            "Patch SHA (A)": comp["run_a_patch_sha"][:14],
            "Patch SHA (B)": comp["run_b_patch_sha"][:14],
            "Tests SHA (A)": comp["run_a_tests_sha"][:14],
            "Tests SHA (B)": comp["run_b_tests_sha"][:14],
        }
        for comp in rep.get("comparisons", [])
    ]
    with st.container(border=True):
        render_section_header("Per-task SHA-256 comparison", "Run A vs. Run B")
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def _render_solvers(
    tasks: list[dict[str, Any]],
    eval_reports: dict[str, dict[str, Any]],
) -> None:
    render_hero(
        "Solver Evaluation Leaderboard",
        "Compare baseline solvers (`noop` vs `reference`) across task categories and difficulty tiers.",
        badge_text="0% vs 100% Sanity Check",
    )
    if not eval_reports:
        st.info("Run `python -m veritask evaluate --solver noop` and `--solver reference` first.")
        return

    task_meta = {t["task_id"]: t for t in tasks}
    lb_rows = []
    per_task_rows = []

    for solver_name, report in sorted(eval_reports.items()):
        lb_rows.append(
            {
                "Solver": solver_name,
                "Resolved": report["resolved_count"],
                "Total": report["total"],
                "Resolved (%)": round(report["resolved_rate"] * 100.0, 1),
                "Mean Score": round(report["mean_score"], 4),
            }
        )
        for res in report.get("results", []):
            meta = task_meta.get(res["task_id"], {})
            per_task_rows.append(
                {
                    "solver": solver_name,
                    "task_id": res["task_id"],
                    "category": meta.get("category", "unknown"),
                    "difficulty": meta.get("difficulty", "unknown"),
                    "resolved": 1.0 if res["resolved"] else 0.0,
                    "score": res["score"],
                }
            )

    lb_df = pd.DataFrame(lb_rows)
    col_tbl, col_chart = st.columns([1.15, 1.0], gap="medium")
    with col_tbl:
        with st.container(border=True):
            render_section_header("Solver leaderboard", "")
            st.dataframe(
                lb_df,
                column_config={
                    "Resolved (%)": st.column_config.ProgressColumn(
                        "Resolved %", min_value=0, max_value=100, format="%.1f%%"
                    ),
                    "Mean Score": st.column_config.NumberColumn("Mean Score", format="%.2f"),
                },
                width="stretch",
                hide_index=True,
            )

    with col_chart:
        with st.container(border=True):
            render_section_header("Resolved rate comparison", "")
            s_chart = (
                alt.Chart(lb_df)
                .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
                .encode(
                    x=alt.X("Solver:N"),
                    y=alt.Y("Resolved (%):Q", scale=alt.Scale(domain=[0, 105])),
                    color=alt.Color(
                        "Solver:N",
                        scale=alt.Scale(domain=["noop", "reference"], range=["#EF4444", "#10B981"]),
                        legend=None,
                    ),
                    tooltip=["Solver", "Resolved", "Total", "Resolved (%)", "Mean Score"],
                )
                .properties(height=210)
            )
            st.altair_chart(_style_altair(s_chart))

    if per_task_rows:
        df = pd.DataFrame(per_task_rows)
        col1, col2 = st.columns(2, gap="medium")
        with col1:
            with st.container(border=True):
                render_section_header("Resolved rate by category (%)", "")
                cat_pivot = df.pivot_table(index="category", columns="solver", values="resolved", aggfunc="mean") * 100.0
                st.dataframe(cat_pivot.round(1), width="stretch")
        with col2:
            with st.container(border=True):
                render_section_header("Resolved rate by difficulty (%)", "")
                diff_pivot = df.pivot_table(index="difficulty", columns="solver", values="resolved", aggfunc="mean") * 100.0
                st.dataframe(diff_pivot.round(1), width="stretch")


if __name__ == "__main__":
    main()
