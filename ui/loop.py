"""Steps 4-6 of the journey: run one test, log the result, share the report.

Tests here are desk tests: the founder runs them alone, without customers (competitor prices and reviews,
written quotes, ad bids, published benchmarks, timed trial runs). Each result becomes an evidence-ledger record
and the verdict is recalculated at once, so the founder sees what the test changed.
"""
import copy
import datetime as dt

import streamlit as st

from app import desk_tests as DT
from app import store
from ui.common import ss, esc, pct, aed, section, soft, PASTEL, user_id, refresh, can_edit, payback_line
from ui.glossary import gloss

SIMPLE = {"Can I trust this?": "6. Can I trust this?", "Run a test": "7. Run a test", "Share and report": "8. Share", "Nearby competitors": None}
AUTO = {"search_check": lambda s: bool((s.get("search") or {}).get("evidence_id")), "social_listening": lambda s: bool((s.get("social") or {}).get("evidence_id"))}


def goto(page):
    if ss.get("mode", "Simple") == "Simple" and SIMPLE.get(page):
        ss.simple_page = SIMPLE[page]
    else:
        ss.mode = "Full"; ss.section = page
    ss.view = "project"; st.rerun()


def spec(key, state):
    """A built-in desk test or one the founder designed."""
    return DT.TESTS.get(key) or (state.get("custom_tests") or {}).get(key) or dict(name=key, steps=[], fields=[], days=7)


def tests(state):
    """Desk tests with their status; page-based tests count as done once their page saved a record."""
    out = copy.deepcopy(state.get("desk_tests") or {})
    for k, f in AUTO.items():
        if f(state): out[k] = dict(out.get(k) or {}, name=DT.TESTS[k]["name"], status="done", finding=out.get(k, {}).get("finding") or "Saved on its own page.")
    return out


def stages(r, state):
    t = tests(state)
    real = r["evidence"].get("real_records", 0)
    code = r["decision"]["code"]
    return [("Idea set up", True), ("First read", True), ("Test running", bool(t)), ("Result logged", any(x.get("status") == "done" for x in t.values()) or real > 0),
            ("Decided", code == "stop" or (code in ("launch", "pivot") and r["evidence"]["strength"] >= .35)), ("Shared", bool(state.get("shared_report")))]


def progress(r, state):
    """A strip showing where the project is, and one bar with the single next step."""
    sts = stages(r, state)
    cells = "".join(f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:14px;font-size:13px;color:{"#3f8f72" if done else "#8a90a8"}">'
                    f'<span style="width:18px;height:18px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-size:11px;'
                    f'background:{"#d3ecdf" if done else "#eef0f6"}">{"✓" if done else i + 1}</span>{name}</span>' for i, (name, done) in enumerate(sts))
    st.markdown(f'<div style="margin:-6px 0 8px">{cells}</div>', unsafe_allow_html=True)
    label, why, target = next_step(r, state)
    c1, c2 = st.columns([5, 1.3])
    c1.markdown(soft(f"<b>Your next step:</b> {esc(label)} <span class='muted'>· {esc(why)}</span>", "mint"), unsafe_allow_html=True)
    if target and c2.button("Go →", key="nextstep", width="stretch", type="primary"):
        goto(target)


def next_step(r, state):
    t = tests(state); today = dt.date.today().isoformat()
    planned = sorted([(v.get("due") or "9999", k, v) for k, v in t.items() if v.get("status") == "planned"])
    done = {k for k, v in t.items() if v.get("status") == "done"}
    rec = DT.recommend(r, state, done | {k for _, k, _ in planned}, top=1)
    if planned:
        due, k, v = planned[0]
        nice = dt.date.fromisoformat(due).strftime("%d %b") if due != "9999" else "no date"
        return (f"Enter the result of “{v.get('name', k)}”", "overdue since " + nice if due < today else f"finish by {nice}", "Run a test")
    if not t and rec:
        return (f"Start your first test: {rec[0]['name'].lower()}", "no customers needed; it checks " + rec[0]["checks"], "Run a test")
    if r["evidence"]["strength"] < .35 and rec:
        return (f"Next test: {rec[0]['name'].lower()}", "a decision needs the three numbers that move the answer most checked: " + (", ".join(_missing(r)) or "keep going"), "Run a test")
    if not state.get("shared_report"):
        return ("Download the report and share it", "a PDF with the verdict, the evidence and the method", "Share and report")
    return ("Track real results against the plan", "import monthly figures from your tools", "Import results")


def _missing(r):
    rs = r["decision"].get("reasons") or []
    m = next((x for x in rs if x.startswith("Not yet desk-checked: ")), "")
    return [m[len("Not yet desk-checked: "):].split(". ")[0]] if m else []


def importance(share):
    return ("High", "bad") if share >= .15 else ("Medium", "warn") if share >= .05 else ("Low", "info")


def _field(key, f):
    """One clearly labelled box: plain help on hover, an example in the box, the right number format."""
    name, kind, label = f[0], f[1], f[2]
    help_, ex = DT.HELP.get((key, name), (None, ""))
    k = f"dt_{key}_{name}"
    default = f[3] if len(f) > 3 and kind != "choice" else None
    if kind == "lines": return st.text_area(label, key=k, height=100, help=help_, placeholder=f"For example:\n{ex}" if ex else None)
    if kind == "money": return st.number_input(label, min_value=0.0, value=None if default is None else float(default), step=100.0, format="%.0f", key=k, help=help_,
                                               placeholder=f"e.g. {ex}" if ex else "AED")
    if kind == "number": return st.number_input(label, min_value=0.0, value=None if default is None else float(default), step=1.0, format="%.0f", key=k, help=help_,
                                                placeholder=f"e.g. {ex}" if ex else None)
    if kind == "percent": return st.number_input(label, min_value=0.0, max_value=100.0, value=None if default is None else float(default), step=.5, format="%.1f", key=k,
                                                 help=help_, placeholder=f"e.g. {ex}" if ex else "%")
    if kind == "choice": return st.selectbox(label, f[3], key=k, help=help_, format_func=lambda x: {"uae": "UAE", "gcc": "GCC", "global": "Outside the GCC"}.get(x, x))
    return st.text_input(label, key=k, help=help_, placeholder=f"e.g. {ex}" if ex else None)


def _save_tests(state, message, view=None):
    store.save_project(user_id(), ss.pid, state=state); ss.state = state
    store.log(user_id(), ss.pid, "Desk test", message); ss.flash = message
    if view: ss.rt_view = view
    st.rerun()


def _start(key, due, state, name):
    s = copy.deepcopy(state)
    s.setdefault("desk_tests", {})[key] = dict(name=name, status="planned", due=due.isoformat(), started=dt.date.today().isoformat())
    _save_tests(s, f"Test started: {name} (finish by {due:%d %b})", "in progress")


def _card(t, state, i, share=0.0):
    """A test you can start: what it checks, how long, how much it matters, the steps, and a labelled finish date."""
    with st.container(border=True):
        a, b = st.columns([3.2, 1.4])
        imp, tone = importance(share)
        a.markdown(f"**{esc(t['name'])}**  \n<span class='muted'>Checks {esc(t['checks'])}</span><br>"
                   f"<span class='pill p-{tone}'>Importance: {imp}</span> <span class='pill'>⏱ about {t['days']} day{'s' if t['days'] > 1 else ''}</span>"
                   " <span class='pill p-good'>No customers needed</span>", unsafe_allow_html=True)
        with a.expander("What you'll do"):
            st.markdown("\n".join(f"{n + 1}. {esc(x)}" for n, x in enumerate(t["steps"])))
        if t.get("page"):
            b.caption("Done on its own page")
            if b.button(f"Open {t['page']}", key=f"pg{t['key']}{i}", width="stretch"): goto(t["page"])
        elif can_edit():
            due = b.date_input("Finish by", dt.date.today() + dt.timedelta(days=t["days"]), key=f"due{t['key']}{i}", format="DD/MM/YYYY")
            if b.button("Start this test", key=f"st{t['key']}{i}", type="primary", width="stretch"): _start(t["key"], due, state, t["name"])


def _running(k, v, r, state):
    sp_ = spec(k, state); custom = sp_.get("custom")
    overdue = v.get("due") and v["due"] < dt.date.today().isoformat()
    with st.container(border=True):
        st.markdown(f"### {esc(sp_['name'])}" + (" <span class='pill p-info'>Your own test</span>" if custom else ""), unsafe_allow_html=True)
        due_txt = dt.date.fromisoformat(v["due"]).strftime("%d %b %Y") if v.get("due") else "no date"
        st.markdown(f"<span class='pill p-{'bad' if overdue else 'warn'}'>{'Overdue: was due' if overdue else 'Finish by'} {due_txt}</span>", unsafe_allow_html=True)
        c1, c2 = st.columns([1, 1.1], gap="large")
        with c1:
            st.markdown("**Step 1 · Do the test**")
            if custom:
                st.markdown(esc(sp_.get("how") or "Your own method.") + "\n\n" + f"Checks: {esc(DT.TARGETS[sp_['target']][0].lower())} · evidence: {esc(DT.KINDS[sp_['kind']].lower())}"
                            + (f" · success if {sp_['success_dir']} {sp_['success_value']:,.4g}" if sp_.get("success_dir") else ""))
            else:
                st.markdown("\n".join(f"{n + 1}. {esc(x)}" for n, x in enumerate(sp_["steps"])))
                if sp_.get("template"):
                    st.markdown("**A message you can copy and send**"); st.code(DT.fill(sp_["template"], r), language=None, wrap_lines=True)
            if can_edit():
                with st.popover("Change the date or drop this test"):
                    nd = st.date_input("New finish date", dt.date.fromisoformat(v["due"]) if v.get("due") else dt.date.today(), key=f"nd{k}", format="DD/MM/YYYY")
                    if st.button("Save new date", key=f"nds{k}"):
                        s = copy.deepcopy(state); s["desk_tests"][k]["due"] = nd.isoformat(); _save_tests(s, f"New date for {sp_['name']}: {nd:%d %b}")
                    if st.button("Drop this test", key=f"drop{k}"):
                        s = copy.deepcopy(state); s["desk_tests"].pop(k, None); _save_tests(s, f"Test dropped: {sp_['name']}")
        with c2:
            st.markdown("**Step 2 · Enter what you found**")
            if not can_edit():
                st.caption("View-only access: the owner or an editor enters results."); return
            with st.form(f"log_{k}"):
                if custom:
                    unit = DT.TARGETS[sp_["target"]][2]
                    vals = dict(value=st.number_input(f"The number you found{' (' + unit + ')' if unit else ''}", value=None, placeholder="leave empty if your result isn't a number",
                                                      help="The main number your test produced. It replaces the plan's figure when the test checks one of the money numbers."),
                                finding=st.text_area("What you found, in your own words", height=80, placeholder="e.g. All three gyms charge between AED 120 and 160 a month"),
                                sample=st.number_input("How many did you check?", min_value=0, value=None, step=1, placeholder="e.g. 3 quotes, 12 people",
                                                       help="Bigger samples count more as evidence."),
                                url=st.text_input("Link or where the proof is saved (optional)", placeholder="e.g. a link, or 'quotes saved in Google Drive'",
                                                  help="A link makes the result checkable and doubles its evidence weight."))
                else:
                    vals = {f[0]: _field(k, f) for f in sp_["fields"]}
                st.caption("Saving adds the result to your evidence and recalculates the verdict (about 10 seconds). You can undo it later.")
                ok = st.form_submit_button("Save and update the verdict", type="primary", width="stretch")
            if ok:
                try:
                    rec, finding, direction = DT.evaluate_custom(sp_, vals, r) if custom else DT.evaluate(k, vals, r)
                except (ValueError, TypeError) as e:
                    st.error(str(e) if isinstance(e, ValueError) else "Fill in every box (use 0 where nothing applies)."); return
                before = dict(decision=r["decision"]["label"], payback=r["finance"]["payback"].get("typical"), confidence=r["evidence"]["strength"])
                eid = store.add_evidence(user_id(), ss.pid, rec)
                s = copy.deepcopy(state)
                s["desk_tests"][k].update(status="done", finding=finding, direction=direction, evidence_id=eid, before=before, done_on=dt.date.today().isoformat())
                ss.rt_view = "results"
                refresh(f"Result saved: {finding}", s)


def _results(done, r, state):
    for k, v in done.items():
        tone = {"better": "good", "worse": "bad"}.get(v.get("direction"), "info")
        word = {"better": "Better than the plan", "worse": "Worse than the plan", "in line": "In line with the plan"}.get(v.get("direction"), "Done")
        b = v.get("before"); now = dict(decision=r["decision"]["label"], payback=r["finance"]["payback"].get("typical"), confidence=r["evidence"]["strength"])
        pm = lambda x: f"month {x}" if x else "beyond the plan"
        change = (f"<br><span class='muted' style='font-size:13px'>Before this test: {esc(b['decision'])}, money back {pm(b['payback'])}, evidence {pct(b['confidence'])} → "
                  f"now: {esc(now['decision'])}, money back {pm(now['payback'])}, evidence {pct(now['confidence'])}</span>") if b else ""
        with st.container(border=True):
            a, c = st.columns([5, 1])
            a.markdown(f"<span class='pill p-{tone}'>{word}</span> **{esc(v.get('name', k))}**<br>{esc(v.get('finding', ''))}{change}", unsafe_allow_html=True)
            if can_edit() and k not in AUTO and c.button("Undo", key=f"undo{k}", width="stretch", help="Removes the result and its evidence, and recalculates."):
                if v.get("evidence_id"):
                    try: store.delete_evidence(user_id(), ss.pid, evidence_id=v["evidence_id"])
                    except store.NotFound: pass
                s = copy.deepcopy(state); s["desk_tests"].pop(k, None); refresh(f"Result removed: {v.get('name', k)}", s)


def _create(state):
    st.markdown("Design a test for anything the built-in ones don't cover: calling suppliers, counting people walking past at lunchtime, "
                "comparing menus, checking a regulation. It is saved, tracked and counted as evidence like the others.")
    with st.form("custom_test"):
        name = st.text_input("1 · Name your test", placeholder="e.g. Count people passing the shop at lunchtime")
        target = st.selectbox("2 · Which number or question does it check?", list(DT.TARGETS), format_func=lambda x: DT.TARGETS[x][0], index=None, placeholder="Choose one",
                              help="If you pick one of the money numbers, the number you find replaces the plan's figure in the forecast.")
        how = st.text_area("3 · How will you do it?", height=90, placeholder="e.g. Stand outside the two nearest cafés from 12:00 to 14:00 on Monday and Wednesday and count customers")
        kind = st.selectbox("4 · What kind of evidence will it give?", list(DT.KINDS), format_func=DT.KINDS.get, index=1,
                            help="This sets how much the result counts: real sales count most; published figures and your own counts count less; simulations count nothing.")
        a, b, c = st.columns([1.3, 1, 1])
        sd = a.selectbox("5 · Success line (optional)", ["No success line", "at least", "at most"], help="Decide before you test what result would count as good news.")
        sv = b.number_input("Value", value=None, placeholder="e.g. 100", disabled=False)
        due = c.date_input("Finish by", dt.date.today() + dt.timedelta(days=7), format="DD/MM/YYYY")
        go_ = st.form_submit_button("Create and start this test", type="primary")
    if go_:
        try:
            sp_ = DT.custom_spec(name, target, how, kind, None if sd == "No success line" else sd, sv if sd != "No success line" else None, (due - dt.date.today()).days)
        except ValueError as e:
            st.error(str(e)); return
        s = copy.deepcopy(state); key = f"my_{len(s.get('custom_tests') or {}) + 1}_{dt.datetime.now():%H%M%S}"
        s.setdefault("custom_tests", {})[key] = sp_
        s.setdefault("desk_tests", {})[key] = dict(name=sp_["name"], status="planned", due=due.isoformat(), started=dt.date.today().isoformat(), custom=True)
        _save_tests(s, f"Your test was created: {sp_['name']}", "in progress")


def page(r, state):
    st.header("Run a test")
    t = tests(state)
    planned = {k: v for k, v in t.items() if v.get("status") == "planned"}
    done = {k: v for k, v in t.items() if v.get("status") == "done"}
    steps = [("1", "Pick a test", "Suggested shows what matters most for your plan"), ("2", "Do it", "alone, from your desk: no customers needed"),
             ("3", "Enter what you found", "the verdict updates straight away")]
    cols = st.columns(3)
    for col, (n, a, b) in zip(cols, steps):
        col.markdown(f'<div class="kpi k{int(n) - 1}"><div class="l">Step {n}</div><div style="font-weight:700;font-size:17px">{a}</div>'
                     f'<div class="muted" style="font-size:13px">{b}</div></div>', unsafe_allow_html=True)
    views = {"in progress": f"▶ In progress ({len(planned)})", "suggested": "💡 Suggested for you", "all": "📋 All tests", "create": "✏️ Create your own",
             "results": f"✅ Results ({len(done)})"}
    cur = ss.get("rt_view") or ("in progress" if planned else "suggested")
    pick = st.segmented_control("View", list(views), format_func=views.get, default=cur, label_visibility="collapsed")
    if pick and pick != cur:
        ss.rt_view = pick; st.rerun()
    view = pick or cur

    if view == "in progress":
        if not planned:
            st.info("No test in progress. Pick one in **Suggested for you**, or design your own in **Create your own**.")
        for k, v in planned.items(): _running(k, v, r, state)
    elif view == "suggested":
        st.caption("The tests that would change your answer most, given what is still unchecked. Each checks one number the forecast depends on.")
        share = {x["key"]: x["uncertainty_share"] for x in DT.recommend(r, state, set(), top=len(DT.TESTS))}
        rec = DT.recommend(r, state, set(t), top=3)
        if not rec: st.success("Every suggested test is started or done. See Results, or create your own.")
        for i, x in enumerate(rec): _card(x, state, i, share.get(x["key"], 0))
    elif view == "all":
        share = {x["key"]: x["uncertainty_share"] for x in DT.recommend(r, state, set(), top=len(DT.TESTS))}
        for i, (k, x) in enumerate(DT.TESTS.items()):
            if k in t:
                st.markdown(f"<span class='pill p-{'good' if t[k].get('status') == 'done' else 'warn'}'>{'Done' if t[k].get('status') == 'done' else 'In progress'}</span> "
                            f"**{esc(x['name'])}**", unsafe_allow_html=True)
            else:
                _card(dict(key=k, **x), state, 100 + i, share.get(k, 0))
        with st.expander("Tests that need customers (optional)"):
            st.markdown("If you can reach a few customers later, the Validation lab runs landing-page, pricing, interview and pilot tests. "
                        "They are never required: the verdict works from desk tests alone.")
            if st.button("Open the Validation lab"): goto("Validation lab")
    elif view == "create":
        if can_edit(): _create(state)
        else: st.caption("View-only access: the owner or an editor creates tests.")
    else:
        if not done: st.info("No results yet. Results appear here once you save what a test found.")
        _results(done, r, state)
