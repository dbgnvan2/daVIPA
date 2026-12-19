"""Pytest path setup for the whole repository.

Purpose: make every test importable regardless of collection order or which
         subset of the suite is invoked.
Spec:    docs/spec_2026-08-18_downloadable_release.md#r-m3d
Tests:   tests/test_ci_contract.py::test_rm3d_every_test_file_is_importable_on_its_own

Two import styles coexist in this suite: `from src.getmoredone...` (needs the
repo root on sys.path) and `from getmoredone...` (needs src/). Several test
files used to insert src/ themselves — and two of them imported `getmoredone`
*before* their own insert ran, so they only worked when an alphabetically
earlier file had already done it. Running either alone was an error.

Putting both roots on the path once, here, removes that ordering dependency:
pytest imports conftest.py before collecting anything.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

for path in (ROOT, ROOT / "src"):
    entry = str(path)
    if entry not in sys.path:
        sys.path.insert(0, entry)


# ---------------------------------------------------------------------------
# Keep the test suite out of the user's real application data directory.
# ---------------------------------------------------------------------------

import gc
import logging
import threading
import weakref

import pytest


def _user_data_fingerprint():
    """(mtime, size, sha256) for each real file a stray run could rewrite.

    Three files: ``settings.json``, ``getmoredone.db`` and
    ``weekly_tactic_debug.log``. The log joined on 2026-11-12 (RLS-M2), after a
    render helper was found opening the real one.

    ``app.lock`` is deliberately excluded: the packaged app holds an ``flock``
    on it while running, so its state would track whether the user has daVIPA
    open rather than whether the suite touched anything.

    Content as well as mtime, because the app rewriting the same values on a
    window move is not the same event as a test corrupting the file, and the
    two deserve different words (P1: a transient condition must not be reported
    as a terminal one).

    Both files are hashed. The database was compared by size alone until
    2026-11-11, and an in-place UPDATE of existing rows changes no bytes of
    size -- measured on a throwaway SQLite file in journal_mode delete, which
    is what this app runs: 400 same-length updates moved mtime and left the
    size identical. The guard then called that "nothing was rewritten".

    Built without ``paths.default_settings_path()``, which calls
    ``app_data_dir_path()`` and *creates* the directory — a read-only guard
    should not bring the user's data directory into existence on a machine
    where the app has never run.
    """
    import hashlib

    from platformdirs import user_data_dir

    from src.getmoredone.paths import APP_AUTHOR, APP_NAME

    # Test-only seam: the guard's own test points a nested pytest run at a fake
    # data directory, so exercising the guard does not require touching the real
    # files it exists to protect. This lives in conftest, not in the app.
    override = os.environ.get("GETMOREDONE_TEST_GUARD_DIR")
    if override:
        base = Path(override)
    else:
        # user_data_dir() computes the path; app_data_dir_path() would also
        # create it, and a read-only guard must not.
        base = Path(user_data_dir(APP_NAME, APP_AUTHOR)).expanduser().resolve()

    fingerprint = {}
    for key, name in (
        ("settings", "settings.json"),
        ("database", "getmoredone.db"),
        ("weekly_log", "weekly_tactic_debug.log"),
    ):
        target = base / name
        if not target.exists():
            fingerprint[key] = None
            continue
        stat = target.stat()
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        fingerprint[key] = (stat.st_mtime_ns, stat.st_size, digest, str(target))
    return fingerprint


def _preattach_weekly_tactic_log(session):
    """Point the weekly-tactic logger at a temp file before collection imports.

    Purpose: RLS-M8 -- six modules call ``get_weekly_tactic_logger()`` at
             *module scope* (``db_manager.py``, ``vps_schema.py``,
             ``weekly_tactic.py``, ``weekly_tactic_migrations.py``,
             ``weekly_tactic_maintenance.py``, ``screens/weekly_items.py``),
             and ``logging.FileHandler`` creates its file on construction,
             so the real ``weekly_tactic_debug.log`` existed as soon as
             collection imported any of them. ``_isolate_weekly_tactic_log``
             below cannot prevent it -- a fixture runs after collection, as its
             own docstring says. Found by CI run 43286853100, invisible locally
             because the file already exists here. Works through
             ``get_weekly_tactic_logger``'s documented idempotence: a logger
             that already has handlers is returned untouched.
    Spec:    docs/unused-docs/implementation_plan_2026-11-12_test_harness_isolation.md#rls-m8
    Tests:   tests/test_settings_isolation.py::test_rlsm8_a_preattached_handler_stops_the_real_log_being_created
    """
    import tempfile

    from src.getmoredone.weekly_tactic_logging import LOGGER_NAME

    workspace = Path(tempfile.mkdtemp(prefix="gmd-test-weekly-log-"))
    handler = logging.FileHandler(
        workspace / "weekly_tactic_debug.log", encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    # As get_weekly_tactic_logger does, so tests see production's routing.
    logger.propagate = False
    session.config._gmd_weekly_log_handler = handler
    session.config._gmd_weekly_log_dir = workspace


def remove_test_db_dir(path) -> bool:
    """Delete the temp directory sessionstart made. Returns whether it went.

    Purpose: ``tempfile.mkdtemp`` does not clean up after itself and nothing
             here did either, so every run left one behind for good.
    Tests:   tests/test_settings_isolation.py::test_the_temp_database_directory_is_removed_at_the_end_of_a_run
             tests/test_settings_isolation.py::test_remove_test_db_dir_refuses_a_directory_it_did_not_make

    Refuses anything not named like one of ours. This runs at the end of every
    test session on a developer's machine, and a mis-set attribute pointing at
    a real directory would take it with no way back — the guard is cheap and
    the failure it prevents is not recoverable.
    """
    import shutil

    if not path:
        return False
    target = Path(path)
    if not target.name.startswith("gmd-test-db-"):
        print(f"[WARN] refusing to remove {target}: not a gmd-test-db- directory")
        return False
    try:
        shutil.rmtree(target)
        return True
    except OSError as exc:
        # A leftover directory is untidy; a run that goes red at the last hook
        # over one is worse, and the message would land on top of the report.
        print(f"[WARN] could not remove {target}: {exc}")
        return False


def pytest_sessionstart(session):
    """Stamp the user's real data files so an escape is detected, not assumed.

    The redirect fixture below patches class objects. That is exactly the kind
    of guard that can be defeated without anyone noticing — the suite once
    imported `getmoredone.*` and `src.getmoredone.*` in different files, which
    Python loads as two distinct modules with two distinct classes, so patching
    one left the other writing the user's real file while a test asserting "the
    redirect is in force" passed against the patched twin.

    This checks the artifacts instead of the mechanism (P6). It also points
    GETMOREDONE_DB at a temporary file: an environment variable has one
    identity, so it cannot be defeated the way a patched class was.
    """
    import tempfile

    # GETMOREDONE_DATA_DIR redirects the whole data directory, and both guards
    # in this file compute "the real data directory" from platformdirs
    # directly — deliberately, because app_data_dir_path() mkdirs what it
    # returns. An override exported in the shell (by `start-demo.sh`, in the
    # same terminal) would split the two: app_data_dir_path() would resolve
    # into the demo directory while the fingerprint and the resolve_db_path
    # guard kept watching a directory nothing touched. The suite would report
    # isolation it was no longer enforcing (P6 — a status checked against the
    # wrong artifact). So the suite always runs with the variable unset.
    #
    # It would NOT have reached the demo *database*: the block below points
    # GETMOREDONE_DB at a temp file, and that variable outranks this one in
    # resolve_db_path. An earlier version of this comment claimed otherwise.
    # The database case that is genuinely open is the one just below — an
    # ambient GETMOREDONE_DB is honoured rather than replaced — and it is
    # recorded in BACKLOG.md.
    # Tests: tests/test_demo_install.py::test_d1_the_suite_runs_with_no_data_dir_override
    if "GETMOREDONE_DATA_DIR" in os.environ:
        session.config._gmd_data_dir_env = os.environ.pop("GETMOREDONE_DATA_DIR")

    # Before the fingerprint, and before collection imports anything: see
    # _preattach_weekly_tactic_log. Taking the fingerprint first would record
    # a file this process had already created.
    _preattach_weekly_tactic_log(session)

    session.config._user_data_before = _user_data_fingerprint()

    # DatabaseManager() with no path resolves to the real database and runs
    # migrations on it. paths.resolve_db_path honours this variable first.
    if not os.environ.get("GETMOREDONE_DB"):
        handle = tempfile.mkdtemp(prefix="gmd-test-db-")
        os.environ["GETMOREDONE_DB"] = str(Path(handle) / "test.db")
        session.config._gmd_db_env_set = True
        # Remembered so sessionfinish can remove it. mkdtemp does not clean up
        # after itself, and nothing else did either: 1449 of these had
        # accumulated here since 2026-08-19, one per run, most of them empty.
        # Same shape as P30 — the directory was isolated, which was mistaken
        # for it being released.
        session.config._gmd_db_dir = handle


#: Verdicts the real-data guard can reach. The warning text is built from
#: these, so a test can assert which case fired without reading the sentence.
GUARD_CONTENT_CHANGED = "content_changed"
GUARD_CONTENT_APP_RUNNING = "content_changed_app_running"
GUARD_CONTENT_APP_UNKNOWN = "content_changed_app_unknown"
GUARD_APP_RUNNING = "app_running"
GUARD_TIMESTAMP_ONLY = "timestamp_only"
GUARD_APP_UNKNOWN = "app_unknown"

#: The packaged build's executable, and only that. A source launch reads as
#: "no app process" deliberately: the suite spawns `run.py --selftest` itself
#: (tests/test_first_run.py, tests/test_selftest_cli.py), so a pattern wide
#: enough to see a real source launch would hand the guard an alibi for a
#: write one of those subprocesses had made.
APP_PROCESS_PATTERN = r"daVIPA\.app/Contents/MacOS/daVIPA"

#: Test-only seam, like GETMOREDONE_TEST_GUARD_DIR: "running", "absent" or
#: "unknown". Without it the guard's own tests would pass or fail depending on
#: whether the packaged app happened to be open on the machine running them.
TEST_GUARD_APP_ENV = "GETMOREDONE_TEST_GUARD_APP"
TEST_GUARD_APP_STATES = {"running": True, "absent": False, "unknown": None}


def app_is_running(timeout=2.0):
    """True / False / None (cannot tell) — is an app instance up right now?

    Measured 2026-11-11 (CIG-A4): with the packaged app running and no tests
    running at all, the real database's digest moved across a 50-second idle.
    The guard blamed a test for that.

    Reports what was observed, never why: pgrep can say a process matching the
    app exists, and nothing more.
    """
    import shutil
    import subprocess

    forced = os.environ.get(TEST_GUARD_APP_ENV)
    if forced:
        if forced not in TEST_GUARD_APP_STATES:
            raise ValueError(
                f"{TEST_GUARD_APP_ENV}={forced!r}: expected one of "
                f"{sorted(TEST_GUARD_APP_STATES)}"
            )
        return TEST_GUARD_APP_STATES[forced]

    exe = shutil.which("pgrep")
    if exe is None:
        return None
    try:
        found = subprocess.run(
            [exe, "-f", APP_PROCESS_PATTERN],
            capture_output=True, text=True, timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if found.returncode == 0:
        return bool(found.stdout.strip())
    if found.returncode == 1:
        return False
    return None


def guard_verdicts(before, after, app_state):
    """Per-key ``(key, verdict, path)`` for the changed files. Pure.

    No process lookup of its own: ``app_state`` is passed in, so every case is
    reachable from a test.
    """
    verdicts = []
    for key in before:
        old, new = before[key], after[key]
        if old == new:
            continue
        content_changed = (
            old is None or new is None
            or old[1] != new[1] or (old[2] is not None and old[2] != new[2])
        )
        if content_changed:
            # An app process rewriting the user's own file is what the app is
            # for. With none found -- the suite was the only thing running --
            # the same change is an escape.
            verdict = (GUARD_CONTENT_APP_RUNNING if app_state is True
                       else GUARD_CONTENT_APP_UNKNOWN if app_state is None
                       else GUARD_CONTENT_CHANGED)
        elif app_state is True:
            verdict = GUARD_APP_RUNNING
        elif app_state is None:
            verdict = GUARD_APP_UNKNOWN
        else:
            verdict = GUARD_TIMESTAMP_ONLY
        path = (new or old)[3] if (new or old) else key
        verdicts.append((key, verdict, path))
    return verdicts


#: The accusation lives in the content case alone. Until 2026-11-11 it was
#: appended outside the branch, so the line written to say "harmless" ended by
#: blaming a test anyway (CIG-A4).
#: The accusation itself. Named, because the test that checks which verdicts
#: blame a test used to find them by grepping this dict's prose, so a reword
#: would have reported the exit status and the accusation as out of step --
#: and this repo asserts on code, not on English.
GUARD_ACCUSATION = "bypassed the isolation in conftest.py"

GUARD_EXPLANATIONS = {
    GUARD_CONTENT_CHANGED: (
        "  Its CONTENT changed and no packaged app process was running, so a "
        f"test wrote it: something {GUARD_ACCUSATION}."
    ),
    GUARD_CONTENT_APP_UNKNOWN: (
        "  Its CONTENT changed and whether the app was running could not be "
        "determined here. Treated as a test write: something may have "
        f"{GUARD_ACCUSATION}. Re-run with the app closed."
    ),
    GUARD_CONTENT_APP_RUNNING: (
        "  Its CONTENT changed while a process matching the packaged app was "
        "running, which is that app saving. Re-run with the app closed to be "
        "sure it was not a test."
    ),
    GUARD_APP_RUNNING: (
        "  Only its timestamp moved, and a process matching the packaged app "
        "was running. Its bytes are unchanged, so nothing wrote to it."
    ),
    GUARD_TIMESTAMP_ONLY: (
        "  Only its timestamp moved. Its bytes are unchanged, so nothing "
        "wrote to it."
    ),
    GUARD_APP_UNKNOWN: (
        "  Only its timestamp moved. Its bytes are unchanged, so nothing "
        "wrote to it, whatever was running."
    ),
}

#: A verdict blames a test exactly when it fails the run. Asserted, so the two
#: cannot drift apart the way the accusing line drifted out of its branch.
GUARD_FAILING_VERDICTS = frozenset(
    {GUARD_CONTENT_CHANGED, GUARD_CONTENT_APP_UNKNOWN})


def guard_report(verdicts):
    """The lines the guard prints, one pair per changed file."""
    lines = []
    for key, verdict, path in verdicts:
        lines.append(
            f"GUARD: the user's real {key} file changed during this run: {path}"
        )
        lines.append(GUARD_EXPLANATIONS[verdict])
    return lines


def guard_should_fail(verdicts) -> bool:
    """A content change fails the run unless the packaged app was running.

    A timestamp alone never does: with both files hashed, equal bytes mean
    nothing was written.
    """
    return any(verdict in GUARD_FAILING_VERDICTS for _, verdict, _ in verdicts)


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    """Report an escape without destroying the test report.

    Raising here aborts the hook chain before the terminal reporter writes its
    summary: the run goes red, but with no FAILURES section and no counts —
    only this message, which may not even be the real problem. So it writes a
    line and sets the exit status instead (P24: the human must be shown the
    real cause, not a substituted one).
    """
    if getattr(session.config, "_gmd_db_env_set", False):
        os.environ.pop("GETMOREDONE_DB", None)
        remove_test_db_dir(getattr(session.config, "_gmd_db_dir", None))

    data_dir_env = getattr(session.config, "_gmd_data_dir_env", None)
    if data_dir_env is not None:
        os.environ["GETMOREDONE_DATA_DIR"] = data_dir_env

    weekly_handler = getattr(session.config, "_gmd_weekly_log_handler", None)
    if weekly_handler is not None:
        import shutil

        from src.getmoredone.weekly_tactic_logging import LOGGER_NAME

        logging.getLogger(LOGGER_NAME).removeHandler(weekly_handler)
        weekly_handler.close()
        shutil.rmtree(
            getattr(session.config, "_gmd_weekly_log_dir", None), ignore_errors=True
        )

    before = getattr(session.config, "_user_data_before", None)
    if before is None:
        return
    after = _user_data_fingerprint()

    if not [key for key in before if before[key] != after[key]]:
        return

    # The process lookup happens only once something moved.
    verdicts = guard_verdicts(before, after, app_is_running())
    lines = guard_report(verdicts)

    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        for line in lines:
            reporter.write_line(line, red=True)
    else:
        print("\n".join(lines))

    if guard_should_fail(verdicts):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture(autouse=True, scope="session")
def _forbid_resolving_the_real_database():
    """Fail the test that reaches for the real database, at the moment it does.

    Purpose: turn a silent write to production data into an immediate error.
    Spec:    docs/unused-docs/implementation_plan_2026-08-19_backlog_clearance.md
    Tests:   tests/test_live_data_guard.py

    ``GETMOREDONE_DB`` (set in ``pytest_sessionstart``) already redirects the
    default, and the fingerprint check at session end *detects* an escape. Both
    are worth keeping, but neither says WHICH test did it: the fingerprint fires
    after the run, naming a file rather than a test.

    This raises inside ``resolve_db_path`` instead, so the traceback points at
    the offending line. It is the third layer on purpose — the incident in
    `3892159` was ``DatabaseManager()`` with no path, whose ``__init__`` runs
    migrations, a row-deleting dedupe and a date-moving repair against the
    user's real data.

    Patched on both import spellings: ``getmoredone.paths`` and
    ``src.getmoredone.paths`` are different module objects, and patching one
    leaves the other live — the trap this file already documents for
    ``AppSettings``.
    """
    import importlib

    from platformdirs import user_data_dir

    from src.getmoredone.paths import APP_AUTHOR, APP_NAME

    real_dir = Path(user_data_dir(APP_NAME, APP_AUTHOR)).expanduser().resolve()

    patched = []
    for module_name in ("src.getmoredone.paths", "getmoredone.paths"):
        module = importlib.import_module(module_name)
        original = module.resolve_db_path

        def _guarded(db_path=None, __original=original):
            resolved = __original(db_path)
            # An in-memory target is a string, not a path — always fine.
            if isinstance(resolved, Path):
                try:
                    inside_real = resolved.resolve().is_relative_to(real_dir)
                except (OSError, ValueError):
                    inside_real = False
                if inside_real:
                    raise AssertionError(
                        f"a test resolved the REAL application database: "
                        f"{resolved}\n"
                        "Pass an explicit tmp_path database. Constructing a "
                        "DatabaseManager with no path runs migrations, a "
                        "row-deleting dedupe and a date-moving repair against "
                        "the user's own data."
                    )
            return resolved

        module.resolve_db_path = _guarded
        patched.append((module, original))
    try:
        yield real_dir
    finally:
        for module, original in patched:
            module.resolve_db_path = original


@pytest.fixture(autouse=True, scope="session")
def _isolate_user_settings(tmp_path_factory):
    """Keep the suite out of the user's real settings.json.

    Purpose: several tests call ``AppSettings.load()`` and ``.save()`` with no
             path. ``get_settings_path`` resolves to the real application data
             directory, so a test run rewrote the user's settings file — and
             ``save()`` writes ``asdict(self)`` while ``load()`` filters to the
             dataclass fields, so any key the file carried that the dataclass no
             longer has would be destroyed by a test. One of those tests
             (``test_list_view_setting``) flips a value with no try/finally, so
             a failing assert left the real setting flipped.
    Spec:    docs/unused-docs/implementation_plan_2026-08-19_backlog_clearance.md#batch-1
    Tests:   tests/test_settings_isolation.py

    Session-scoped and autouse, the same shape as the log fixture below: this
    has to be in place before the first test that touches settings, whichever
    file that turns out to be.
    """
    import importlib

    settings_path = tmp_path_factory.mktemp("settings") / "settings.json"
    redirect = classmethod(lambda cls: settings_path)

    # Both import spellings, because they are two different class objects and
    # patching one leaves the other pointed at the user's real file.
    originals = []
    for module_name in ("src.getmoredone.app_settings", "getmoredone.app_settings"):
        module = importlib.import_module(module_name)
        cls = module.AppSettings
        originals.append((cls, cls.__dict__.get("get_settings_path")))
        cls.get_settings_path = redirect
    try:
        yield settings_path
    finally:
        for cls, original in originals:
            if original is not None:
                cls.get_settings_path = original
            else:
                # Inherited rather than defined here: removing the override
                # restores the inherited one. Silently skipping would leave the
                # redirect installed on that class for the rest of the process.
                delattr(cls, "get_settings_path")


@pytest.fixture(autouse=True, scope="session")
def _isolate_weekly_tactic_log(tmp_path_factory):
    """Redirect the weekly-tactic log away from the real app data directory.

    Purpose: `weekly_tactic_debug.log` is where the migration records which rows
             it merged, deleted and moved — the file a human reads to audit an
             automatic data change. A test run appending its own tracebacks to
             it makes that audit harder, and one of those tracebacks is
             deliberately raised by a test.
    Spec:    docs/spec_2026-08-18_weekly_tactic_scheduling.md#wt-m7b

    Session-scoped and autouse because the logger is built at import time, so
    the handler is already attached before any test runs.
    """
    from src.getmoredone.weekly_tactic_logging import LOGGER_NAME

    logger = logging.getLogger(LOGGER_NAME)
    original = list(logger.handlers)
    for handler in original:
        logger.removeHandler(handler)

    handler = logging.FileHandler(
        tmp_path_factory.mktemp("logs") / "weekly_tactic_debug.log", encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    try:
        yield
    finally:
        logger.removeHandler(handler)
        handler.close()
        for restored in original:
            logger.addHandler(restored)


# Every DatabaseManager / VPSManager built during the run, weakly held.
#
# The same question the window leak forced (P30): who gives this back, and when?
# Each one holds an open SQLite connection and its file descriptor. Twelve test
# functions build one and never close it — several of them helpers called from
# many tests, so the real count is higher than twelve.
#
# A net rather than twelve edits, for the same reason as the window sweeper: it
# covers the helpers, the failure paths, and the thirteenth one somebody adds.
_LIVE_CONNECTIONS = weakref.WeakSet()


def close_connections_created_since(snapshot):
    """Close every manager not in ``snapshot``. Returns how many.

    Tests: tests/test_connection_leak.py::test_a_manager_left_open_is_closed_at_teardown
    """
    closed = 0
    for manager in list(_LIVE_CONNECTIONS):
        if manager in snapshot:
            continue
        try:
            manager.close()
            closed += 1
        except Exception:
            pass          # already closed, or its Database went first
    return closed


@pytest.fixture(autouse=True, scope="session")
def _track_open_connections():
    """Register every manager at construction so teardown can close it."""
    from src.getmoredone.db_manager import DatabaseManager
    from src.getmoredone.vps_manager import VPSManager

    patched = []
    for cls in (DatabaseManager, VPSManager):
        original = cls.__init__

        def _init(self, *args, __original=original, **kwargs):
            __original(self, *args, **kwargs)
            try:
                _LIVE_CONNECTIONS.add(self)
            except TypeError:
                pass

        patched.append((cls, original))
        cls.__init__ = _init

    try:
        yield
    finally:
        for cls, original in reversed(patched):
            cls.__init__ = original


@pytest.fixture(autouse=True, scope="session")
def _no_connection_may_outlive_the_run(_track_open_connections):
    """P30 — assert the release, not the concealment.

    Tests: tests/test_connection_leak.py proves the sweeper this depends on.

    Would have caught the twelve unclosed managers on the run that introduced
    them, instead of leaving them to be found by counting file descriptors.
    """
    yield
    survivors = []
    for manager in list(_LIVE_CONNECTIONS):
        try:
            manager.db.conn.execute("SELECT 1")
            survivors.append(type(manager).__name__)
        except Exception:
            pass          # closed, which is what we want
    assert not survivors, (
        f"{len(survivors)} database connection(s) outlived the run: "
        f"{sorted(set(survivors))}. Each holds a file descriptor until the "
        "process exits."
    )


@pytest.fixture(autouse=True)
def _close_connections_left_open_by_this_test(_track_open_connections):
    """Function-scoped net under every test that opens a database."""
    before = set(_LIVE_CONNECTIONS)
    try:
        yield
    finally:
        close_connections_created_since(before)


# Set while a test has explicitly asked for a mapped window (see the
# ---------------------------------------------------------------------------
# tkinter.messagebox blocks a run until someone clicks it.
# ---------------------------------------------------------------------------

# Every messagebox raised during the run, newest last:
# (function name, title, message).
_MESSAGEBOXES: list = []

# What each returns when nothing has said otherwise. The ask* answers are all
# the negative one: an unanswered question during a test must not authorise
# anything, and no test can currently depend on a different answer because an
# unpatched ask* would have blocked the run rather than returning at all.
_MESSAGEBOX_DEFAULTS = {
    "showerror": "ok", "showwarning": "ok", "showinfo": "ok",
    "askyesno": False, "askokcancel": False, "askretrycancel": False,
    "askyesnocancel": False, "askquestion": "no",
}


@pytest.fixture(autouse=True, scope="session")
def _messageboxes_never_block(request):
    """Record what would have been shown; never show it.

    Purpose: the timer's endings wrap their body in ``except Exception`` and
             call ``_show_error_dialog``, so a test that raises inside one
             opened a real blocking modal and the run stopped until someone
             clicked it. Measured: a two-minute hang during a review pass, on
             a machine nobody was watching.
    Tests:   tests/test_tk_offscreen.py::test_b51_a_messagebox_records_instead_of_blocking
             tests/test_tk_offscreen.py::test_b52_a_failing_timer_ending_does_not_hang_the_run

    conftest already silences ``grab_set``, ``lift``, ``focus_force`` and
    ``-topmost`` — this is the same class and was the hole in it (P5): a guard
    that stops windows being *seen* while leaving one that seizes the run.

    Patched on ``tkinter.messagebox`` itself, which is the single module object
    every ``screens/*.py`` imports, so one patch covers all 147 call sites. A
    test that patches it locally still wins: monkeypatch sets the same
    attribute on the same object and restores it afterwards.
    """
    import tkinter.messagebox as messagebox

    originals = {}
    for name, default in _MESSAGEBOX_DEFAULTS.items():
        original = getattr(messagebox, name, None)
        if original is None:
            continue
        originals[name] = original

        def recorder(*args, __name=name, __default=default, **kwargs):
            title = args[0] if args else kwargs.get("title")
            message = args[1] if len(args) > 1 else kwargs.get("message")
            _MESSAGEBOXES.append((__name, title, message))
            return __default

        setattr(messagebox, name, recorder)
    try:
        yield
    finally:
        # Unobservable from inside the run — this is session teardown and the
        # process ends with it, so no mutation of these two lines can fail a
        # test. Kept because the standing rule is to restore every patched
        # module-level name, and because a nested in-process pytest would
        # otherwise inherit the patch from a session that had finished.
        for name, original in originals.items():
            setattr(messagebox, name, original)


@pytest.fixture
def messageboxes():
    """The messageboxes this test would have shown, as (func, title, message).

    So a test can assert what the user was told without patching its own stub.

    Tests:   tests/test_tk_offscreen.py::test_b51d_the_record_starts_empty_for_each_test

    Emptied on the way in, not only on the way out. The recorder is installed
    for the whole session and appends whether or not a test asked for this
    fixture, so trimming the tail on teardown left behind everything an
    unrequesting test had recorded -- and this fixture yields the list itself,
    so every later test saw all of it. Measured:
    ``test_pdm8_a_work_day_asks_nothing`` asserting ``messageboxes == []``
    failed on a dialog raised two tests earlier, and passed when run on its
    own. A fixture documented as "this test" has to mean it, or an equality
    assertion against it is unusable and a membership assertion is only
    accidentally right.
    """
    del _MESSAGEBOXES[:]
    yield _MESSAGEBOXES
    del _MESSAGEBOXES[:]


# ``mapped_windows`` fixture). Everything else is withdrawn on creation.
_WINDOWS_MAY_BE_MAPPED = False


# Every Tk window built during the run, weakly held.
#
# The guard below already intercepts every window at construction, so it knew
# about all of them — it just never owned them. Withdrawing a window hides it;
# it does not release it. A run leaked 37 live windows (measured with
# CGWindowList: climbing monotonically through the run, dropping to zero only
# at exit), because five helpers built a root, withdrew it, and returned it
# with nothing anywhere to destroy it. Tk drives one UI thread, so the
# WindowServer work those windows keep alive is what made the machine crawl.
#
# Weak, so registration itself can never be the thing keeping a window alive.
_LIVE_WINDOWS = weakref.WeakSet()


def destroy_windows_created_since(snapshot):
    """Destroy every live window not in ``snapshot``. Returns how many.

    Purpose: WL-1 — make a leak impossible regardless of any one test's
             hygiene, including a test that fails its assertion before it
             reaches its own ``destroy()``.
    Tests:   tests/test_tk_offscreen.py::test_a_leaked_window_is_destroyed_at_teardown
             tests/test_tk_offscreen.py::test_the_sweeper_leaves_earlier_windows_alone

    Membership is by object identity and deliberately not by ``id()``: ids are
    recycled after a collection, so an id-based snapshot can mistake a new
    window for an old one, or the reverse.

    Errors are swallowed. Destroying a root destroys its children, so a child
    still in the registry raises when its turn comes — the normal case, not a
    fault.
    """
    destroyed = 0
    for window in list(_LIVE_WINDOWS):
        if window in snapshot:
            continue
        try:
            window.destroy()
            destroyed += 1
        except Exception:
            pass
    return destroyed


@pytest.fixture(autouse=True, scope="session")
def _no_window_may_outlive_the_run():
    """WL-7 — assert the release, not the concealment.

    Purpose: P30 was written from this very bug: a guard that hides a resource
             gets mistaken for one that frees it. The 37-to-0 result that proved
             this fix is a manual CGWindowList measurement in a handoff note,
             which nothing re-runs. This is the automated half.
    Tests:   this is itself the check; tests/test_tk_offscreen.py proves the
             registry and the sweeper it depends on.

    It would have caught the original leak on the run that introduced it.
    """
    yield
    survivors = []
    for window in list(_LIVE_WINDOWS):
        try:
            if window.winfo_exists():
                survivors.append(type(window).__name__)
        except Exception:
            pass          # its interpreter is gone, which is what we want
    assert not survivors, (
        f"{len(survivors)} window(s) outlived the run: {sorted(set(survivors))}. "
        "Withdrawing a window hides it; it does not release it, and the "
        "WindowServer resources are held until the process exits."
    )


@pytest.fixture(autouse=True)
def _destroy_windows_left_behind_by_this_test():
    """Function-scoped net under every test that builds a window.

    Purpose: WL-1 — a window a test creates must not outlive it.
    Tests:   tests/test_tk_offscreen.py::test_a_leaked_window_is_destroyed_at_teardown

    Every window fixture in this suite is function-scoped, so nothing a later
    test needs can be swept away here. That was checked before this was written
    rather than assumed — a module- or session-scoped window fixture would make
    this actively wrong.

    The snapshot holds strong references for the length of one test, which is
    what stops a pre-existing window being collected and its identity reused.
    """
    before = set(_LIVE_WINDOWS)
    started = _hold_thread_targets()
    try:
        yield
    finally:
        _release_thread_targets(started)
        destroy_windows_created_since(before)
        # The windows just destroyed are garbage now; collect them here, on
        # the Tk thread, because automatic collection is off for the run
        # (``_no_collection_on_a_worker_thread`` below).
        gc.collect()


# Targets of threads still running when their test ended, kept for the rest of
# the run rather than released, for the reason in ``_hold_thread_targets``.
_UNFINISHED_THREAD_TARGETS = []


def _hold_thread_targets():
    """GC-T2 — a worker thread never drops the last reference to a widget.

    Purpose: the second half of GC-T1. ``Thread.run`` ends with ``del
             self._target`` on the worker. A Plan or calendar worker's target
             is a closure over its screen, so when the test has already let
             go of the screen, that ``del`` frees the screen and its Tcl
             objects by reference counting, on the worker -- which turning
             the collector off does not prevent.
    Tests:   tests/test_gc_on_tk_thread.py

    Every thread started during the test has its target, args and kwargs
    held in the returned list, so the worker's ``del`` is never the last
    reference. ``_release_thread_targets`` lets them go on the Tk thread.
    """
    original_start = threading.Thread.start
    started = [original_start]

    def start(thread):
        started.append(
            (thread, getattr(thread, "_target", None),
             getattr(thread, "_args", None), getattr(thread, "_kwargs", None))
        )
        return original_start(thread)

    threading.Thread.start = start
    return started


def _release_thread_targets(started):
    """Restore ``Thread.start``, wait for the test's threads, drop their targets.

    A thread still running after the wait keeps its target for the rest of
    the run (``_UNFINISHED_THREAD_TARGETS``): releasing it here would put the
    last reference back on the worker.
    """
    threading.Thread.start = started[0]
    for held in started[1:]:
        thread = held[0]
        if thread.ident is not None:
            thread.join(timeout=5)
        if thread.is_alive():
            _UNFINISHED_THREAD_TARGETS.append(held)
    started.clear()


@pytest.fixture(autouse=True, scope="session")
def _no_collection_on_a_worker_thread():
    """GC-T1 — the cyclic collector never runs on a worker thread.

    Purpose: stop the native crash (SIGSEGV or a Tcl_Panic abort inside
             Tk_DestroyWindow or update) that failed 18 of 90 CI jobs,
             measured 2026-12-19; 3 of 48 with GC-T1 and GC-T2.
    Tests:   tests/test_gc_on_tk_thread.py

    Automatic collection runs on whichever thread happens to allocate. When
    that is a Plan or calendar worker, it finalizes the garbage left by
    earlier tests' destroyed screens there: CustomTkinter fonts and
    ``_tkinter`` Tcl_Obj wrappers, whose release calls into Tcl with no
    thread check, while the Tk thread is inside Tcl with the GIL released.
    That race corrupts Tcl/Tk's heap, and the crash surfaces later, in
    whichever test next destroys a window. The ``gc.collect()`` each worker
    runs before it starts covers only the garbage that exists at that
    moment, not what the Tk thread makes while the worker runs.

    With automatic collection off, the only collections are explicit ones
    on the Tk thread: after every test (above) and in those workers' own
    pre-start calls. ``gc.freeze()`` moves everything alive at the start of
    the run (imports, collection) out of every later collection, which keeps
    the per-test collection cheap.
    """
    gc.collect()
    gc.freeze()
    gc.disable()
    try:
        yield
    finally:
        gc.enable()
        gc.unfreeze()


# Setting this makes ``mapped_windows`` skip instead of mapping, for running
# the suite on a machine someone is working on. It is deliberately an opt-IN
# with a loud skip reason rather than a default: the 29 tests it disables are
# the only ones that read real geometry, and a silent skip would let them rot.
# tests/test_ci_contract.py asserts no workflow ever sets it, and asserts that
# count against the suite -- it said "three" while nineteen tests took the
# fixture, which is how a test that no longer needed a real window kept one
# and was skipped in the documented local workflow for nothing.
NO_MAPPED_WINDOWS_ENV = "GETMOREDONE_NO_MAPPED_WINDOWS"

# Values that mean "off". Exported so tests/test_ci_contract.py can import it
# rather than keeping a second copy that silently drifts from this one (P5).
NO_MAPPED_WINDOWS_OFF_VALUES = ("", "0", "false", "no", "off", "n")


def mapped_windows_suppressed() -> bool:
    """Is the opt-out on? The single reader of the variable."""
    return (
        os.environ.get(NO_MAPPED_WINDOWS_ENV, "").strip().lower()
        not in NO_MAPPED_WINDOWS_OFF_VALUES
    )


@pytest.fixture
def mapped_windows():
    """Let this test's windows actually appear.

    Only for tests that read real geometry — ``winfo_width`` on a withdrawn
    window returns 1, so the sash-drag contract cannot be checked without a
    laid-out window. Everything else stays withdrawn, so a full run puts one
    window on screen briefly instead of dozens of modals over the user's work.

    A mapped window on macOS takes keyboard focus, which interrupts whoever is
    using the machine. Set ``GETMOREDONE_NO_MAPPED_WINDOWS=1`` to skip these
    tests during local iteration; the skip names the variable so a run that
    disabled them cannot be mistaken for a run that passed them.
    """
    # Not a bare truthiness check: os.environ.get() is true for "0" and
    # "false", so someone setting GETMOREDONE_NO_MAPPED_WINDOWS=0 to turn the
    # opt-out OFF would have turned it on.
    if mapped_windows_suppressed():
        pytest.skip(
            f"{NO_MAPPED_WINDOWS_ENV} is set: this test needs a real on-screen "
            "window and would take keyboard focus. Unset it to run the "
            "geometry tests."
        )

    global _WINDOWS_MAY_BE_MAPPED
    # Mapped, and — like every other window in the suite — fully transparent.
    # Tk still lays it out, so winfo_width()/winfo_x() return real numbers and
    # event_generate works, but nothing is drawn. Moving it off-screen does not
    # work here (macOS clamps it back onto the display); alpha does.
    _WINDOWS_MAY_BE_MAPPED = True
    try:
        yield
    finally:
        _WINDOWS_MAY_BE_MAPPED = False


def withdrawn_root(geometry="1400x900+0+0"):
    """A withdrawn CustomTkinter root, or a skip when there is no display.

    VTF-A3: eight test files each carried their own copy of this. Every
    window is already withdrawn at creation by ``_keep_tk_windows_off_screen``;
    the ``withdraw()`` here is a second layer, not the protection. What the
    helper owns is the skip and the size: the VSP tab tests lay out at
    1400x900, and ``geometry=None`` leaves the size to Tk, as the date-picker
    tests want.

    Teardown is owned by ``_destroy_windows_left_behind_by_this_test``, which
    destroys any window still alive at a test's end, so a caller that returns
    the root to many call sites need not destroy it.
    """
    import customtkinter as ctk

    try:
        root = ctk.CTk()
    except Exception as exc:  # Headless without a display.
        pytest.skip(f"Tk display unavailable: {exc}")
    if geometry:
        root.geometry(geometry)
    root.withdraw()
    return root


def reapply_transparency(window) -> None:
    """Re-assert alpha 0 on a window that has just been (re-)mapped.

    Purpose: keep the transparency invariant across a deiconify, on every
             platform rather than only the one the author was sitting at.
    Tests:   tests/test_tk_offscreen.py::test_reapply_transparency_sets_alpha_to_zero
             tests/test_tk_offscreen.py::test_a_mapped_window_is_invisible_but_still_measurable

    Setting alpha once at creation is not enough. On X11 the attribute is the
    ``_NET_WM_WINDOW_OPACITY`` property, and re-mapping a window drops it, so
    ``deiconify()`` restores full opacity. On macOS it is a window property
    that survives, which is why the suite was green on the author's machine
    and red on CI for five consecutive runs against the same assertion.

    Swallows errors on purpose: a window destroyed between the deiconify and
    this call must not turn into a test error.
    """
    try:
        window.attributes("-alpha", 0.0)
    except Exception:
        pass


def wrap_reapplying_transparency(original):
    """Call through to ``original``, then put the transparency back.

    Purpose: keep a window invisible across every call that can map it or
             settle its layout, without stopping any of them happening.
    Tests:   tests/test_tk_offscreen.py::test_the_wrapper_reapplies_after_calling_through

    Wraps ``deiconify``, ``update_idletasks`` and ``update``. Setting alpha
    once at construction is not enough on X11: the attribute is the
    ``_NET_WM_WINDOW_OPACITY`` property and **every** map drops it, the first
    one included — so a window created under the ``mapped_windows`` fixture
    was already opaque by the time a test measured it, not merely after a
    deiconify.

    The layout calls rather than a ``<Map>`` binding, because ``<Map>`` is a
    real event and ``update_idletasks()`` processes only idle callbacks: the
    binding would not have fired by the time a test reads the attribute. Every
    test that reads geometry or opacity settles the window first, so wrapping
    those calls is deterministic where the event is not.

    A named factory rather than a closure inside the fixture, so a test can
    build one over a stub and prove it both calls through AND reapplies —
    neither of which is observable from the installed wrapper without a real
    mapped window, which is what this module exists to avoid.
    """
    def _wrapped(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        reapply_transparency(self)
        return result

    _wrapped._gmd_reapplies_transparency = True
    return _wrapped


_PROCESS_ACTIVATION_PROHIBITED = []


def _never_let_this_process_come_forward() -> None:
    """macOS: stop the test process itself from taking the keyboard.

    Purpose: withdraw, alpha 0, and the silenced ``lift``, ``focus_force``,
             ``grab_set`` and ``-topmost`` below are all about *windows*, and a
             run still stole focus, repeatedly, from whoever was using the
             machine. On Aqua it is the **process** that comes forward: Tk
             initialises an ``NSApplication`` (its own ``TkApplication``
             subclass) and that activates the app, whatever its windows do or
             do not do. No Tk or Tcl call changes that. The NSApplication
             activation policy does, and ``Prohibited`` means this process
             cannot become the active application at all.
    Tests:   tests/test_tk_offscreen.py::test_the_process_cannot_come_forward

    Called after Tk has built the application object -- before that,
    ``sharedApplication()`` would create a plain one and Tk would replace it.

    Only while windows are withdrawn (``GETMOREDONE_NO_MAPPED_WINDOWS``). The
    ``mapped_windows`` tests read real geometry off a window the window server
    has laid out, and are not asked to do it from a process that cannot come
    forward. CI never sets that variable, and ``AppKit`` is macOS-only, so this
    is a no-op there both ways.

    Best-effort by design: a missing or changed AppKit must not fail a run that
    is otherwise fine, so every failure here is swallowed. pyobjc is already a
    declared macOS dependency (requirements.txt) for the Dock icon.
    """
    if sys.platform != "darwin" or _PROCESS_ACTIVATION_PROHIBITED:
        return
    _PROCESS_ACTIVATION_PROHIBITED.append(True)
    try:
        from AppKit import (  # pyobjc, macOS only
            NSApplication,
            NSApplicationActivationPolicyProhibited,
        )

        NSApplication.sharedApplication().setActivationPolicy_(
            NSApplicationActivationPolicyProhibited
        )
    except Exception:  # pragma: no cover - AppKit runtime dependent
        pass


@pytest.fixture(autouse=True, scope="session")
def _keep_tk_windows_off_screen():
    """No test may put a window over the user's work or take their keyboard.

    Purpose: several tests build a real ``CTk`` root or ``CTkToplevel`` because
             that is the only way to prove a control is wired to the database
             rather than merely rendered (P25). On macOS every one of those
             appears, raises itself and grabs focus, so a full run threw dozens
             of modals over whatever the user was doing.
    Tests:   tests/test_tk_offscreen.py

    Windows are withdrawn on creation. Moving them off-screen instead does not
    work here: macOS clamps a window back onto the display (``+12000+12000``
    lands at the bottom-right corner), so it would still be visible.

    Session-scoped and autouse because the classes are patched once, at import
    time, and a window built at module scope has to be covered too.
    """
    import customtkinter as ctk
    import tkinter as tk

    patched = []

    def _silence(cls, name, replacement):
        if hasattr(cls, name):
            patched.append((cls, name, getattr(cls, name)))
            setattr(cls, name, replacement)

    # tk.Tk and tk.Toplevel as well as the ctk pair. customtkinter's classes
    # subclass them, so patching only the ctk two left raw tkinter windows with
    # neither the alpha nor the withdraw — tests/test_app_icon.py builds three
    # of those and each one flashed a real window on screen.
    for cls in (ctk.CTk, ctk.CTkToplevel, tk.Tk, tk.Toplevel):
        original_init = cls.__init__

        def _init(self, *args, __original=original_init, **kwargs):
            __original(self, *args, **kwargs)
            # Once per run, as soon as Tk's NSApplication exists: the process
            # may not come forward. Window-level hiding never covered this.
            if not _WINDOWS_MAY_BE_MAPPED and mapped_windows_suppressed():
                _never_let_this_process_come_forward()
            # Registered before anything else can fail. A window that raises
            # while being hidden is exactly the one that most needs sweeping.
            try:
                _LIVE_WINDOWS.add(self)
            except TypeError:
                pass
            # Transparent FIRST, unconditionally. withdraw() happens after the
            # window already exists and has been mapped, so every one of the
            # hundreds of window-building tests flashed a visible frame in the
            # gap — withdrawing later removes the window, not the flash. Alpha
            # closes the gap; the withdraw below still does the real work.
            try:
                self.attributes("-alpha", 0.0)
            except Exception:
                pass
            if _WINDOWS_MAY_BE_MAPPED:
                # Stays mapped and transparent, so geometry resolves.
                return
            try:
                self.withdraw()
            except Exception:
                pass

        patched.append((cls, "__init__", original_init))
        cls.__init__ = _init

        # The calls that would show a window, raise it, or seize the keyboard.
        _silence(cls, "lift", lambda self, *a, **k: None)  # noqa: E731
        _silence(cls, "focus_force", lambda self, *a, **k: None)
        _silence(cls, "grab_set", lambda self, *a, **k: None)

        # -topmost was the hole in the three above. Silencing lift() but not
        # this one meant any code that raised a modal by re-asserting -topmost
        # still forced hundreds of window-server round-trips during a run, and
        # the machine beachballed while the suite was going. The alpha the
        # wrapper above sets is passed straight through; only -topmost is
        # dropped, and only for the run.
        # Both spellings. tkinter.Wm.attributes IS tkinter.Wm.wm_attributes —
        # the same function under two names — so patching one leaves the other
        # as an unguarded way to raise a window, and the guard's own test would
        # stay green because it exercises the patched spelling.
        _original_attributes = cls.attributes

        def _attributes(self, *args, __original=_original_attributes, **kwargs):
            # BSF-M4 (CGH-A1): one call can set several attributes, so the
            # -topmost pair is dropped wherever it sits and the rest pass
            # through. Python 3.13 also takes ``topmost=True`` as a keyword.
            # A lone "-topmost" is a read, and is passed through.
            kept, dropped = [], "topmost" in kwargs
            kwargs.pop("topmost", None)
            for index in range(0, len(args), 2):
                pair = args[index:index + 2]
                if pair[0] == "-topmost" and len(pair) == 2:
                    dropped = True
                else:
                    kept.extend(pair)
            if dropped and not kept and not kwargs:
                return None
            return __original(self, *kept, **kwargs)

        for _name in ("attributes", "wm_attributes"):
            patched.append((cls, _name, getattr(cls, _name)))
            setattr(cls, _name, _attributes)
        # deiconify is WRAPPED, not silenced. Silencing it hung
        # tests/test_item_editor_sash.py — verified by bisection — because the
        # window never maps and its geometry never resolves.
        #
        # Wrapping is needed because the old reasoning here was wrong. It said
        # silencing was "unnecessary: the alpha above is applied at creation,
        # so a window that deiconifies is mapped and still fully transparent".
        # That holds on macOS, where alpha is a window property that survives a
        # re-map. On X11 it is the _NET_WM_WINDOW_OPACITY property, which the
        # re-map drops — so deiconify restored full opacity and
        # test_a_mapped_window_is_invisible_but_still_measurable failed on all
        # three Python versions in CI while passing on the author's Mac. The
        # comment was the claim; CI was the measurement.
        # deiconify maps the window; update_idletasks/update are where the
        # first map actually settles. X11 drops the opacity on every one of
        # them, so all three call through and then put it back.
        for call in ("deiconify", "update_idletasks", "update"):
            original_call = getattr(cls, call, None)
            if original_call is None:
                continue
            patched.append((cls, call, original_call))
            setattr(cls, call, wrap_reapplying_transparency(original_call))

        # deiconify additionally RE-WITHDRAWS, which the transparency wrapper
        # alone did not do.
        #
        # Application code calls deiconify: ItemEditorDialog._finalize_dialog_window
        # does it on every dialog it builds. So a window conftest withdrew at
        # construction mapped itself again moments later and stayed mapped —
        # invisible at alpha 0, but a real on-screen window as far as the
        # WindowServer is concerned. Measured with CGWindowList: 30 of them
        # alive at once mid-run, `onscreen=True, alpha=0.0`, named "Edit Action
        # Item" and "New Action Item".
        #
        # The withdraw happens AFTER the call through, so the layout the
        # deiconify was needed for has already resolved. That is the difference
        # from silencing deiconify outright, which hung test_item_editor_sash
        # because the geometry never settled.
        original_deiconify = getattr(cls, "deiconify", None)
        if original_deiconify is not None:
            wrapped_deiconify = getattr(cls, "deiconify")

            def _deiconify(self, *args, __wrapped=wrapped_deiconify, **kwargs):
                result = __wrapped(self, *args, **kwargs)
                if not _WINDOWS_MAY_BE_MAPPED:
                    try:
                        self.withdraw()
                    except Exception:
                        pass
                return result

            # Keeps the marker the installed-ness guard looks for: this
            # wrapper still reapplies transparency, through the wrapper it
            # calls. It carries its own marker as well, so the re-withdraw is
            # checkable in its own right rather than implied.
            _deiconify._gmd_reapplies_transparency = True
            _deiconify._gmd_rewithdraws = True
            setattr(cls, "deiconify", _deiconify)

    try:
        yield
    finally:
        for cls, name, original in reversed(patched):
            setattr(cls, name, original)
