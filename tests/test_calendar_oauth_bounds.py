"""GCH-M1 / GCH-M5 — no sign-in wait is unbounded, and a timeout says so.

Spec: docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1

The bug these cover: ``flow.run_local_server`` was called with no
``timeout_seconds``, so ``wsgiref``'s ``handle_request()`` waited on a redirect
that a closed consent tab never sends — on whichever thread called it. The item
dialog called it on the Tk thread, which froze the whole application for the
life of the process.

Nothing here touches the network or a real credential: the OAuth flow is always
a stand-in, and the only files written are under ``tmp_path``.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from src.getmoredone import google_calendar as gc
from src.getmoredone.google_calendar import GoogleCalendarManager


@pytest.fixture
def auth_paths(tmp_path):
    """Credentials that exist and a token that cannot be loaded.

    The same shape as ``test_google_calendar_export_calls.auth_paths``: nothing
    here is a real credential, ``credentials.json`` only has to exist, and the
    unreadable token is what reaches the sign-in branch — a pickle this build
    cannot load, a revoked grant, a refresh that fails.
    """
    credentials = tmp_path / "credentials.json"
    credentials.write_text("{}")
    token = tmp_path / "token.pickle"
    token.write_bytes(b"not a pickle")
    return str(credentials), str(token)


class _RecordingFlow:
    """Stands in for ``InstalledAppFlow``, recording how it was called."""

    calls: list = []

    @classmethod
    def from_client_secrets_file(cls, *args, **kwargs):
        return cls()

    def run_local_server(self, **kwargs):
        type(self).calls.append(kwargs)
        return "credentials-for-a-test"


class _TimingOutFlow(_RecordingFlow):
    """A consent nobody answers: exactly the reported interruption."""

    def run_local_server(self, **kwargs):
        type(self).calls.append(kwargs)
        raise gc.WSGITimeoutError(
            "Timed out waiting for response from authorization server"
        )


@pytest.fixture
def no_token_saving(monkeypatch):
    """Keep ``_save_token`` and ``_build_service`` off the real plumbing."""
    monkeypatch.setattr(GoogleCalendarManager, "_save_token", lambda self, creds: True)
    monkeypatch.setattr(
        GoogleCalendarManager, "_build_service", lambda self, creds: "service"
    )


# --- GCH-M1.1 — the calendar's consent wait has a ceiling -------------------


def test_gchm11_the_consent_wait_carries_a_timeout(
    auth_paths, no_token_saving, monkeypatch
):
    """GCH-M1.1 — ``run_local_server`` is given ``OAUTH_CONSENT_TIMEOUT_SECONDS``.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    Without the argument the library sets the loopback server's timeout to
    None and blocks forever. The value is asserted against the constant, not
    against a literal, so the two cannot drift.
    """
    credentials, token = auth_paths
    _RecordingFlow.calls = []
    monkeypatch.setattr(gc, "InstalledAppFlow", _RecordingFlow)

    GoogleCalendarManager(credentials_file=credentials, token_file=token)

    assert len(_RecordingFlow.calls) == 1, "the consent flow ran once"
    passed = _RecordingFlow.calls[0]["timeout_seconds"]
    assert passed == gc.OAUTH_CONSENT_TIMEOUT_SECONDS
    assert passed is not None and passed > 0, "None means wait forever"


# --- GCH-M1.2 — running out of it is reported -------------------------------


def test_gchm12_an_abandoned_consent_is_reported_not_waited_on(
    auth_paths, no_token_saving, monkeypatch
):
    """GCH-M1.2 — a timed-out consent raises ``ConsentNotCompleted``.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    The user's report, as a test: the consent tab is closed and nothing comes
    back. The failure has to arrive as a value a caller can report, carrying
    the message that says what to do, and it must be a ``RuntimeError`` so the
    callers that already handle one need no change.
    """
    credentials, token = auth_paths
    _TimingOutFlow.calls = []
    monkeypatch.setattr(gc, "InstalledAppFlow", _TimingOutFlow)

    with pytest.raises(gc.ConsentNotCompleted) as raised:
        GoogleCalendarManager(credentials_file=credentials, token_file=token)

    assert isinstance(raised.value, RuntimeError)
    assert str(raised.value) == gc.consent_timed_out_message()


def test_gchm12a_a_timed_out_consent_saves_no_token(
    auth_paths, monkeypatch
):
    """GCH-M1.2 — and it does not claim a credential it never got (P6).

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    The raise happens before ``_save_token``, so an abandoned sign-in cannot
    leave a token file behind that the next launch would try to use.
    """
    credentials, token = auth_paths
    _TimingOutFlow.calls = []
    monkeypatch.setattr(gc, "InstalledAppFlow", _TimingOutFlow)
    saved = []
    monkeypatch.setattr(
        GoogleCalendarManager, "_save_token",
        lambda self, creds: saved.append(creds) or True,
    )

    with pytest.raises(gc.ConsentNotCompleted):
        GoogleCalendarManager(credentials_file=credentials, token_file=token)

    assert saved == [], "nothing was signed in, so nothing is persisted"


# --- GCH-M1.3 — the console prompt is gone ----------------------------------


def test_gchm13_no_console_prompt_remains():
    """GCH-M1.3 — ``google_calendar.py`` contains no call to ``input()``.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    A source-text guard, which this repo allows only where no behavioural check
    is practical: the behaviour is covered by GCH-M1.2 (the timeout raises
    instead of falling through), and this is what stops the prompt being
    re-added. By AST and at an exact count of zero, never a floor —
    ``input()`` on the Tk thread is a second unbounded wait, and the flow it
    served is Google's out-of-band flow, retired for Desktop clients in 2022
    and unreachable anyway because ``run_local_server`` closes its redirect
    server before it raises.
    """
    source = Path(gc.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    prompts = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "input"
    ]

    assert len(prompts) == 0, (
        "input() blocks whichever thread reaches it, forever, and in a "
        f"--windowed build there is no stdin to read: {len(prompts)} left"
    )


# --- GCH-M1.4 / M1.5 — the Gmail importer's two sign-ins and its transport --


def test_gchm14_the_gmail_consent_wait_is_bounded_on_both_paths(monkeypatch):
    """GCH-M1.4 — both of ``_load_creds``'s sign-in paths go through one helper.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    There were two identical ``run_local_server(port=0)`` calls — one for "no
    token at all" and one for "the refresh failed" — and a ceiling added to one
    of two copies is a ceiling the next copy will not have (P5). Both now call
    ``_consent``, and this asserts the bound arrives from there.
    """
    from src.getmoredone import gmail_importer as gi

    _RecordingFlow.calls = []
    monkeypatch.setattr(gi, "InstalledAppFlow", _RecordingFlow)

    gi._consent(gi.GmailImportConfig())

    assert len(_RecordingFlow.calls) == 1
    assert _RecordingFlow.calls[0]["timeout_seconds"] == gc.OAUTH_CONSENT_TIMEOUT_SECONDS


def test_gchm14a_a_gmail_consent_that_times_out_is_reported(monkeypatch):
    """GCH-M1.4 — and it reports the same way the calendar's does.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test
    """
    from src.getmoredone import gmail_importer as gi

    _TimingOutFlow.calls = []
    monkeypatch.setattr(gi, "InstalledAppFlow", _TimingOutFlow)

    with pytest.raises(gc.ConsentNotCompleted) as raised:
        gi._consent(gi.GmailImportConfig())

    assert str(raised.value) == gc.consent_timed_out_message()


def test_gchm14b_both_load_creds_branches_reach_the_bounded_helper(
    tmp_path, monkeypatch
):
    """GCH-M1.4 — the helper is what ``_load_creds`` calls, on both branches.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    The paired test for the one above: asserting ``_consent`` is bounded proves
    nothing if ``_load_creds`` still calls ``run_local_server`` itself. Both
    branches are driven — no token file, and a token whose refresh raises — and
    both must come back through the helper.
    """
    from src.getmoredone import gmail_importer as gi

    monkeypatch.setattr(gi, "legacy_dot_dir", lambda: tmp_path)
    calls = []

    class _Creds:
        valid = False
        expired = True
        refresh_token = "r"

        def refresh(self, request):
            raise RuntimeError("revoked")

        def to_json(self):
            return "{}"

    def fake_consent(cfg):
        calls.append(cfg)
        return _Creds()

    monkeypatch.setattr(gi, "_consent", fake_consent)

    # Branch one: no token file at all.
    gi._load_creds(gi.GmailImportConfig())
    assert len(calls) == 1, "a missing token signs in through the helper"

    # Branch two: a token that exists and whose refresh fails.
    (tmp_path / "gmail_token.json").write_text("{}")
    monkeypatch.setattr(
        gi.Credentials, "from_authorized_user_file",
        staticmethod(lambda path, scopes: _Creds()),
    )
    gi._load_creds(gi.GmailImportConfig())
    assert len(calls) == 2, "a failed refresh signs in through the helper too"


def test_gchm15_the_gmail_transport_carries_a_timeout(monkeypatch):
    """GCH-M1.5 — the Gmail service is built on a timed-out transport.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    Nothing in ``gmail_importer`` set a socket timeout, so a half-open
    connection to Gmail hung the importer thread — and the launchd run — with
    no ceiling at all. ``build`` takes credentials or an http object, not both,
    so the timeout has to arrive as an authorized http, the way
    ``google_calendar._build_service`` does it.
    """
    import httplib2

    from src.getmoredone import gmail_importer as gi

    seen = {}

    class RecordingHttp(httplib2.Http):
        def __init__(self, *args, timeout=None, **kwargs):
            seen["timeout"] = timeout
            super().__init__(*args, timeout=timeout, **kwargs)

    monkeypatch.setattr(httplib2, "Http", RecordingHttp)
    monkeypatch.setattr(gi, "build", lambda *args, **kwargs: ("service", kwargs))

    service = gi._build_service(creds=None)

    assert seen["timeout"] == gc.REQUEST_TIMEOUT_SECONDS
    assert service[1]["http"] is not None, "the authorized http is what carries it"
    assert "credentials" not in service[1], "build takes one or the other, not both"


# --- GCH-M5.1 — what the user is told ---------------------------------------


def test_gchm51_the_timeout_message_says_what_to_do():
    """GCH-M5.1 — the message names the sign-in, the wait, and the retry.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m5
    Tests: this test

    "Calendar error: Timed out waiting for response from authorization server"
    names none of those. The length of the wait is read from the constant, so a
    changed ceiling cannot leave the message claiming the old one.
    """
    message = gc.consent_timed_out_message()

    assert "sign-in" in message.lower()
    assert "nothing was created" in message.lower()
    assert "try again" in message.lower()
    assert str(gc.OAUTH_CONSENT_TIMEOUT_SECONDS // 60) in message, (
        "the wait the user actually got, from the constant"
    )


# --- GCH-M1.6 — the arm that runs on an older library -----------------------


class _PlainAttributeErrorFlow(_RecordingFlow):
    """A library old enough to have no ``WSGITimeoutError``.

    Before that class existed, ``run_local_server``'s timeout surfaced as the
    plain ``AttributeError`` raised by reading ``last_request_uri`` off a
    request that never arrived. ``timeout_seconds`` is older than the class,
    so the ceiling itself still applies on those releases.
    """

    def run_local_server(self, **kwargs):
        type(self).calls.append(kwargs)
        raise AttributeError("'_RedirectWSGIApp' object has no attribute "
                             "'last_request_uri'")


def test_gchm16_the_import_fallback_still_reports_a_timeout(
    auth_paths, no_token_saving, monkeypatch
):
    """GCH-M1.6 — the ``except ImportError`` arm is not unproven code.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    ``requirements.txt`` pins ``google-auth-oauthlib>=1.2.0``, and the name
    ``WSGITimeoutError`` is newer than that floor, so on a permitted install
    the module falls back to ``AttributeError``. Nothing exercised that arm:
    this does, by standing the alias where the fallback puts it and raising
    what such a library raises.
    """
    credentials, token = auth_paths
    _PlainAttributeErrorFlow.calls = []
    monkeypatch.setattr(gc, "InstalledAppFlow", _PlainAttributeErrorFlow)
    monkeypatch.setattr(gc, "WSGITimeoutError", AttributeError)

    with pytest.raises(gc.ConsentNotCompleted) as raised:
        GoogleCalendarManager(credentials_file=credentials, token_file=token)

    assert str(raised.value) == gc.consent_timed_out_message()
    assert _PlainAttributeErrorFlow.calls == [
        {
            "port": 0,
            "open_browser": True,
            "success_message": "Authentication successful! You can close this window.",
            "prompt": "consent",
            "timeout_seconds": gc.OAUTH_CONSENT_TIMEOUT_SECONDS,
        }
    ], "the ceiling is not passed on a library without the error class"


def test_gchm16a_the_fallback_is_the_base_class_the_library_derives_from(
    monkeypatch
):
    """GCH-M1.6 — the alias is not an arbitrary choice.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    The real class derives from ``AttributeError``, which is what makes the
    fallback catch the same failures on an older release. If upstream ever
    rebases it, the fallback is wrong and this says so.
    """
    from google_auth_oauthlib.flow import WSGITimeoutError as real

    assert issubclass(real, AttributeError)


def test_gchm16b_the_fallback_assigns_the_librarys_own_base_class(
):
    """GCH-M1.6 — the fallback is ``AttributeError``, and only that.

    Spec:  docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m1
    Tests: this test

    A source guard, because the behavioural half cannot reach it: re-importing
    the module with the real name hidden means faking the whole Google import
    graph, and the name is bound once at import time. So this parses the file
    and asserts on the one assignment in the ``except ImportError`` arm --
    exactly one, and its value exactly ``AttributeError``. Any other base and
    the arm stops catching what an older ``run_local_server`` raises, which is
    what ``test_gchm16`` relies on.
    """
    tree = ast.parse(
        Path("src/getmoredone/google_calendar.py").read_text(encoding="utf-8")
    )

    assigned = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        for handler in node.handlers:
            if not (
                isinstance(handler.type, ast.Name)
                and handler.type.id == "ImportError"
            ):
                continue
            for statement in ast.walk(ast.Module(body=handler.body, type_ignores=[])):
                if not isinstance(statement, ast.Assign):
                    continue
                for target in statement.targets:
                    if isinstance(target, ast.Name) and target.id == "WSGITimeoutError":
                        assigned.append(statement.value)

    assert len(assigned) == 1, (
        f"expected one WSGITimeoutError fallback, found {len(assigned)}"
    )
    value = assigned[0]
    assert isinstance(value, ast.Name) and value.id == "AttributeError", (
        "the fallback no longer names the class the library derives from"
    )
