"""End-to-end tests: every screen × every persona, plus row-level access checks.

Run:  python test_app.py
"""
from streamlit.testing.v1 import AppTest

import semantic_layer as sl

SCREENS = ("Home", "Investigate", "Forecast")
HIDDEN = {"Nakuru": ["Kisumu", "Westlands"], "Kisumu": ["Nakuru", "Westlands"]}  # must never leak
WEEK = ("2026-12-15", "2026-12-21")


def open_app(persona, screen="Home"):
    at = AppTest.from_file("app.py", default_timeout=60)
    at.session_state["persona"] = persona
    at.session_state["screen"] = screen
    return at.run()


def page_text(at):
    values = [str(getattr(e, "value", "")) for e in at.main if hasattr(e, "value")]
    values += [m.value for m in at.markdown] + [c.value for c in at.caption]
    return " ".join(values)


def record_decision(at):
    next(b for b in at.button if b.label == "Record decision").click().run()


def check_every_screen():
    for persona, own_branch in sl.PERSONAS.items():
        for screen in SCREENS:
            at = open_app(persona, screen)
            assert not at.exception, (persona, screen, at.exception)
            for other in HIDDEN.get(own_branch, []):
                assert other not in page_text(at), (persona, screen, other)
            if screen == "Investigate":
                record_decision(at)
                assert not at.exception and len(at.session_state["log"]) == 1
            print("PASS", persona, "/", screen)


def check_decision_log_is_filtered():
    at = open_app("Nakuru branch manager", "Investigate")
    record_decision(at)
    at.selectbox(key="persona").set_value("Kisumu branch manager").run()
    at.session_state["screen"] = "Home"
    at.run()
    assert "Nakuru" not in page_text(at), "Kisumu can see a Nakuru decision"
    print("PASS decision log only shows your own branch")


def check_spoilage_alert_leads_somewhere():
    at = open_app("Kisumu branch manager")  # cold room OK but spoilage up → still shows Investigate
    assert any(b.label == "Investigate" for b in at.button)
    print("PASS a red spoilage card always comes with Investigate")


def check_sms_link_opens_investigate():
    at = AppTest.from_file("app.py", default_timeout=60)
    at.query_params["screen"] = "Investigate"
    at.run()
    assert not at.exception and any(b.label == "Record decision" for b in at.button)
    print("PASS ?screen=Investigate opens Investigate")


def check_row_access():
    assert set(sl.query("units_sold", "Kisumu branch manager", *WEEK, by=["branch"])["branch"]) == {"Kisumu"}
    assert sl.query("units_sold", "Kisumu branch manager", *WEEK, by=["branch"], branch="Nakuru").empty
    try:
        sl.query("units_sold", "Stranger", *WEEK)
    except KeyError:
        print("PASS row access: other branches and unknown roles are blocked")
    else:
        raise AssertionError("an unknown role got in")


if __name__ == "__main__":
    check_every_screen()
    check_decision_log_is_filtered()
    check_spoilage_alert_leads_somewhere()
    check_sms_link_opens_investigate()
    check_row_access()
