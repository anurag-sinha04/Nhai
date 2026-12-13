"""Streamlit demo:  streamlit run app.py

Upload the DPR package files (or point to a folder); the app runs the rule engine and lets the
officer filter, inspect evidence, accept / reject each observation and export the decisions.
"""
import io, os, tempfile
import pandas as pd
import streamlit as st
from dprcheck.pipeline import run
from dprcheck.models import REVIEW_FLAG

st.set_page_config(page_title="NHAI DPR Review Assistant", layout="wide")
st.title("NHAI DPR Review Assistant")
st.warning(REVIEW_FLAG + " - the tool assists the Appraisal Committee; it does not replace it.")

with st.sidebar:
    st.header("1. DPR package")
    up = st.file_uploader("Upload DPR files or ZIP archives (several allowed, nested zips are unpacked)", accept_multiple_files=True, type=["zip", "pdf", "xlsx", "xlsm"])
    folder = st.text_input("...or path of a folder on this machine", "")
    use_ocr = st.checkbox("OCR drawing tables (slower, ~30 s)", True)
    go = st.button("Run validation", type="primary")

if go or st.session_state.pop("rerun", False):
    if up and go:
        work = tempfile.mkdtemp()
        for f in up:
            open(os.path.join(work, f.name), "wb").write(f.getbuffer())
        folder = work
    folder = folder or st.session_state.get("folder", "")
    if not folder or not os.path.isdir(folder):
        st.error("Provide uploaded files or a valid folder."); st.stop()
    bar = st.progress(0.0, text="Starting...")
    if True:
        obs, log, errors, skipped, meta = run(folder, os.path.join(tempfile.gettempdir(), "dprcheck_out"), use_ocr=use_ocr, assign=st.session_state.get("assign") or None,
                                              progress=lambda msg, f: bar.progress(f, text=msg))
    st.session_state["folder"] = folder
    if not meta["Documents analysed"]:
        st.error("None of the files was recognised as a DPR document. File names should contain e.g. 'Schedule A', "
                 "'TCS Schedule', 'Cost Estimate', 'Curve Report'. Files seen but not recognised: " + meta["Files seen but not recognised"])
        st.stop()
    st.session_state.update(obs=obs, log=log, meta=meta, errors=errors, skipped=skipped, out=os.path.join(tempfile.gettempdir(), "dprcheck_out"))

if "obs" in st.session_state:
    obs, log = st.session_state["obs"], st.session_state["log"]
    m = st.session_state["meta"]
    st.success("Documents recognised: " + m["Documents analysed"])
    if m["Documents not found"] != "none":
        st.warning("Documents NOT found (their checks were skipped): " + m["Documents not found"])
    if m.get("_unmatched"):
        with st.expander(f"{len(m['_unmatched'])} file(s) not recognised - assign them manually if they are DPR documents"):
            st.caption("Pick what each file is, then press 'Re-run with these assignments'. Leave 'ignore' for files that are not DPR documents.")
            choice = {f: st.selectbox(f, ["ignore"] + m["_roles"], key="as_" + f) for f in m["_unmatched"][:40]}
            if st.button("Re-run with these assignments"):
                st.session_state["assign"] = {f: r for f, r in choice.items() if r != "ignore"}
                st.session_state["rerun"] = True
                st.rerun()
    c = st.columns(6)
    for col, s in zip(c, ["Critical", "Major", "Minor", "Advisory"]):
        col.metric(s, sum(1 for o in obs if o.severity == s))
    c[4].metric("Checks run", len(log)); c[5].metric("Checks passed", sum(1 for l in log if not l.failed))
    for e in st.session_state["errors"]:
        st.error(f"Rule {e[0]} failed: {e[1]}")
    for s in st.session_state["skipped"]:
        st.info(f"Rule {s[0]} skipped ({s[1]})")
    st.caption("**How serious?**  Critical = must be fixed before approval.  Major = likely to change quantities/cost.  Minor = small, easy fix.  Advisory = ask the consultant to clarify.")
    f1, f2 = st.columns(2)
    sev = f1.multiselect("Severity", ["Critical", "Major", "Minor", "Advisory"], ["Critical", "Major", "Minor", "Advisory"])
    cats = sorted({o.category for o in obs})
    cat = f2.multiselect("Category", cats, cats)
    decisions = st.session_state.setdefault("decisions", {})
    for o in obs:
        if o.severity not in sev or o.category not in cat:
            continue
        with st.expander(f"{o.obs_id} | {o.severity} | {o.title}"):
            st.markdown(f"**What is wrong:** {o.headline}")
            st.markdown("**Exactly what we found:**")
            st.write(o.finding)
            st.markdown("**Where to look:**")
            for w in o.where:
                st.markdown(f"- {w}")
            st.markdown(f"**Why it matters:** {o.why}")
            st.markdown(f"**How to check it yourself:** {o.check}")
            st.markdown(f"**What to do:** {o.action}")
            st.caption(f"{o.severity}: {o.meaning}   |   rule {o.rule_id}, confidence {o.confidence}")
            with st.expander("Technical detail (evidence table and basis)"):
                st.dataframe(pd.DataFrame([dict(Document=e.doc, File=e.file, Page=e.page, Reference=e.ref, Value=e.value) for e in o.evidence]), use_container_width=True, hide_index=True)
                st.markdown(f"**Requirement / basis:** {o.requirement}")
            decisions[o.obs_id] = st.radio("Officer decision", ["Pending", "Accepted", "Rejected", "Needs clarification"], horizontal=True, key="d" + o.obs_id)
    if decisions:
        df = pd.DataFrame([dict(ID=o.obs_id, Severity=o.severity, Title=o.title, Decision=decisions.get(o.obs_id, "Pending")) for o in obs])
        st.download_button("Download officer decisions (CSV)", df.to_csv(index=False), "officer_decisions.csv")
    out = st.session_state["out"]
    for fn, label in (("DPR_review_observations.xlsx", "Excel report"), ("DPR_review_report.html", "HTML report")):
        p = os.path.join(out, fn)
        if os.path.exists(p):
            st.download_button(label, open(p, "rb").read(), fn)
    with st.expander("Checks that were run (including those that passed)"):
        st.dataframe(pd.DataFrame([dict(Rule=l.rule_id, Check=l.description, Checked=l.checked, Passed=l.passed) for l in log]), use_container_width=True, hide_index=True)
