"""
Dialog for creating Google Calendar events linked to action items.
"""

import customtkinter as ctk
import functools
import gc
import threading
from datetime import datetime, timedelta, date
from typing import Optional, TYPE_CHECKING

from ..app_settings import AppSettings
from ..calendar_item_events import get_calendar_event_logger
from ..date_utils import increment_date
from ..theme import button_style, status_text_color
from .worker_result import WorkerResult

if TYPE_CHECKING:
    from ..db_manager import DatabaseManager


#: How often the Tk thread looks for the worker's result (GCH-M2.4), as in the
#: Plan export: immediate to a user, not a spin.
CREATE_POLL_INTERVAL_MS = 150


def calendar_client_builder(owner):
    """WR-1 -- a callable that builds the dialog's client, holding no widget.

    ``owner.calendar_client_factory`` is the test seam. Without one, the real
    manager, interactive on purpose (see ``CalendarEventDialog.calendar_client``).
    """
    factory = getattr(owner, "calendar_client_factory", None)
    if factory is not None:
        return factory

    from ..google_calendar import GoogleCalendarManager

    return GoogleCalendarManager


def _create_worker(box, request, client_builder, db_path, item_id,
                   create_event_for_item, speaks_for_itself, release_item_event):
    """WR-1 / GCH-M2 -- the create, run on the worker thread.

    Module-level, given only plain values and ``box``, so nothing here can
    reach the dialog or its opener. Nothing here touches a widget: Tk is not
    thread-safe, ``after`` included. The Tk thread collects ``box.value``
    (``CalendarEventDialog._poll_create``). The callables are imported on the
    Tk thread and passed in, so a worker handling its own exception never meets
    an unbound name.
    """
    logger = None
    try:
        # Inside the try, like every other step: the ``finally`` below is the
        # only thing that gives the item's slot back.
        logger = get_calendar_event_logger()
        outcome = create_event_for_item(
            request, client=client_builder(), db_path=db_path
        )
        # Inside the try: the result is recorded before anything else can fail.
        box.value = ("outcome", outcome)
        # Logged on the worker, before the Tk hand-off: every widget downstream
        # can be torn down first, and the log is the only record that survives
        # that (P2).
        logger.info("calendar event created for item=%s: %s", item_id, outcome.url)
    except FileNotFoundError as error:
        logger.error("calendar create failed for item=%s: %s", item_id, error)
        box.value = ("error", str(error))
    except RuntimeError as error:
        logger.error("calendar create failed for item=%s: %s", item_id, error)
        if isinstance(error, speaks_for_itself):
            box.value = ("error", str(error))
        else:
            box.value = ("error", f"Calendar error: {error}")
    except Exception as error:  # noqa: BLE001 - P15: the worker has a top-level
        # guard, or a failure here is a silent no-op with a button that never
        # comes back.
        logger.exception("calendar create failed for item=%s", item_id)
        box.value = ("error", f"Unexpected error: {error}")
    finally:
        # In the ``finally``, so an exception raised by a handler still gives
        # the slot back -- otherwise the item could never be scheduled again.
        release_item_event(db_path, item_id)


def missing_credentials_message() -> str:
    """The text shown when Google credentials are absent.

    Purpose: name the path that was actually checked, not a hardcoded one.
    Spec:    docs/unused-docs/implementation_plan_2026-08-19_backlog_clearance.md#batch-3
    Tests:   tests/test_google_calendar_paths.py::test_bi3_the_dialog_message_names_the_path_that_was_checked

    A module-level function rather than an inline f-string so a test has
    something to disagree with. Asserting on a string the test builds itself is
    a tautology — it passes for every possible path.

    This is the only surface a GUI user reaches: ``has_credentials()`` returns
    first, so the ``FileNotFoundError`` from ``GoogleCalendarManager.__init__``,
    which does interpolate the path, is unreachable from the dialog. README.md
    and INSTALL.md both promise the user that this message names where the app
    looked.
    """
    from .. import paths

    expected = paths.google_auth_dir() / "credentials.json"
    return (
        "Google Calendar credentials not found.\n"
        f"Expected: {expected}\n"
        "See README for instructions."
    )


def not_connected_message() -> str:
    """The text shown when credentials are present but no token has been made.

    Purpose: CE-M4.3 -- name the file that was checked, and say where the one
             interactive connection can be made, because the export cannot
             make it: the OAuth consent flow blocks on a browser and the
             export runs on a worker thread.
    Spec:    docs/unused-docs/implementation_plan_2026-11-08_plan_calendar_export.md#ce-m43
    Tests:   tests/test_plan_screen_calendar_export.py::test_cem434_an_unconnected_account_refuses_rather_than_opening_a_browser

    A module-level function for the same reason as
    ``missing_credentials_message`` above: a test asserting on a string it
    builds itself is a tautology.
    """
    from .. import paths

    expected = paths.google_auth_dir() / "token.pickle"
    return (
        "Google Calendar is set up but not connected yet.\n"
        f"Expected: {expected}\n"
        "Connect once from an item's Add to Calendar dialog, which can open "
        "the browser, then export."
    )


class CalendarEventDialog(ctk.CTkToplevel):
    """Dialog for creating a Google Calendar event."""

    def __init__(self, parent, db_manager: 'DatabaseManager', item_id: str,
                 default_duration_minutes: Optional[int] = None,
                 on_create_finished=None):
        super().__init__(parent)

        self.db_manager = db_manager
        self.item_id = item_id
        self.item = db_manager.get_action_item(item_id)
        self.result = None  # Will store the calendar link if successful
        # Called when a create lands *after* this dialog closed (GCH-M3.8):
        # ``wait_window`` has returned, so ``self.result`` tells the opener
        # nothing and its stale copy overwrote the worker's write on the next
        # Save. Signature ``(url, message)``, exactly one set.
        self.on_create_finished = on_create_finished
        # Pre-fill the event Duration from the item's Work Block when one is
        # chosen (the Priority tab's "Schedule on Calendar" path passes it);
        # None means "leave the default".
        self.default_duration_minutes = default_duration_minutes

        if not self.item:
            self.destroy()
            return

        self.title("Create Calendar Event")
        self.geometry("600x650")

        self.create_form()

        # Make dialog modal
        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 600) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 650) // 2
        self.geometry(f"+{x}+{y}")

    def create_form(self):
        """Create the form layout."""
        main_frame = ctk.CTkFrame(self)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # Title
        ctk.CTkLabel(
            main_frame,
            text="Create Google Calendar Meeting",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(pady=(0, 20))

        # Event Title
        ctk.CTkLabel(main_frame, text="Event Title:").pack(anchor="w", pady=(0, 5))
        self.title_entry = ctk.CTkEntry(main_frame, width=550)
        self.title_entry.insert(0, self.item.title)
        self.title_entry.pack(pady=(0, 15))

        # Date Frame
        date_frame = ctk.CTkFrame(main_frame)
        date_frame.pack(fill="x", pady=(0, 15))

        # Start Date
        ctk.CTkLabel(date_frame, text="Date (YYYY-MM-DD):").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.date_entry = ctk.CTkEntry(date_frame, width=150)
        # Default to item start date or today
        default_date = self.item.start_date or datetime.now().date().isoformat()
        self.date_entry.insert(0, default_date)
        self.date_entry.grid(row=0, column=1, sticky="w", padx=5, pady=5)

        # Quick date buttons
        btn_today = ctk.CTkButton(date_frame, text="Today", width=60,
                                  command=lambda: self.set_date(datetime.now().date()))
        btn_today.grid(row=0, column=2, padx=2, pady=5)

        btn_tomorrow = ctk.CTkButton(date_frame, text="+1", width=50,
                                     command=self.increment_date_by_one)
        btn_tomorrow.grid(row=0, column=3, padx=2, pady=5)

        # Time Frame
        time_frame = ctk.CTkFrame(main_frame)
        time_frame.pack(fill="x", pady=(0, 15))

        # Start Time
        ctk.CTkLabel(time_frame, text="Start Time:").grid(row=0, column=0, sticky="w", padx=5, pady=5)

        self.hour_entry = ctk.CTkEntry(time_frame, width=60, placeholder_text="HH")
        self.hour_entry.insert(0, "09")
        self.hour_entry.grid(row=0, column=1, padx=2, pady=5)

        ctk.CTkLabel(time_frame, text=":").grid(row=0, column=2, padx=2, pady=5)

        self.minute_entry = ctk.CTkEntry(time_frame, width=60, placeholder_text="MM")
        self.minute_entry.insert(0, "00")
        self.minute_entry.grid(row=0, column=3, padx=2, pady=5)

        # AM/PM
        self.ampm_var = ctk.StringVar(value="AM")
        self.ampm_combo = ctk.CTkComboBox(time_frame, values=["AM", "PM"], variable=self.ampm_var, width=70)
        self.ampm_combo.grid(row=0, column=4, padx=5, pady=5)

        # Duration
        default_duration = self.default_duration_minutes if self.default_duration_minutes else 60
        ctk.CTkLabel(time_frame, text="Duration:").grid(row=0, column=5, sticky="w", padx=(20, 5), pady=5)
        self.duration_entry = ctk.CTkEntry(time_frame, width=60, placeholder_text=str(default_duration))
        self.duration_entry.insert(0, str(default_duration))
        self.duration_entry.grid(row=0, column=6, padx=2, pady=5)
        ctk.CTkLabel(time_frame, text="minutes").grid(row=0, column=7, sticky="w", padx=2, pady=5)

        # Description
        ctk.CTkLabel(main_frame, text="Description (optional):").pack(anchor="w", pady=(0, 5))
        self.description_text = ctk.CTkTextbox(main_frame, height=100, width=550)
        if self.item.description:
            self.description_text.insert("1.0", self.item.description)
        self.description_text.pack(pady=(0, 15))

        # Location
        ctk.CTkLabel(main_frame, text="Location (optional):").pack(anchor="w", pady=(0, 5))
        self.location_entry = ctk.CTkEntry(main_frame, width=550)
        self.location_entry.pack(pady=(0, 15))

        # Attendees
        ctk.CTkLabel(main_frame, text="Attendees (comma-separated emails, optional):").pack(anchor="w", pady=(0, 5))
        self.attendees_entry = ctk.CTkEntry(main_frame, width=550)
        self.attendees_entry.pack(pady=(0, 15))

        # Error label
        self.error_label = ctk.CTkLabel(main_frame, text="", text_color=status_text_color("error"), wraplength=550)
        self.error_label.pack(pady=5)

        # Buttons
        btn_frame = ctk.CTkFrame(main_frame)
        btn_frame.pack(pady=(15, 0))

        # Held on the instance, because a create now disables it for the
        # length of the run and the poll gives it back (GCH-M2.1).
        self.btn_create = ctk.CTkButton(
            btn_frame,
            text="Create Calendar Event",
            command=self.create_event,
            **button_style("primary"),
            width=180
        )
        self.btn_create.pack(side="left", padx=5)

        # Cancel stays enabled while a create runs (GCH-M3.5 / D4): the
        # worker writes through its own connection, so closing early cannot
        # lose the link.
        btn_cancel = ctk.CTkButton(btn_frame, text="Cancel", command=self.destroy, width=100)
        btn_cancel.pack(side="left", padx=5)

    def set_date(self, date):
        """Set date in the entry field."""
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, date.isoformat())

    def increment_date_by_one(self):
        """Increment date by 1 day using weekend-aware logic."""
        settings = AppSettings.load()
        current_date = datetime.now().date()

        # Get current date from entry if it has a value
        date_str = self.date_entry.get().strip()
        if date_str:
            try:
                current_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                pass

        # Increment by 1 day using weekend-aware logic
        new_date = increment_date(current_date, 1, settings.include_saturday, settings.include_sunday)
        self.set_date(new_date)

    def read_form(self):
        """The form as a request, or None with the reason on the error label.

        Purpose: GCH-M2.1 -- every refusal decidable without the network is
                 decided here, on the Tk thread, before a worker exists. The
                 validation, its order and its messages are what
                 ``create_event`` carried before the thread move.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm23_each_refusal_gives_the_button_back
        """
        from ..calendar_item_events import ItemEventRequest

        event_title = self.title_entry.get().strip()
        if not event_title:
            self.error_label.configure(text="Event title is required")
            return None

        date_str = self.date_entry.get().strip()
        try:
            event_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            self.error_label.configure(text="Invalid date format. Use YYYY-MM-DD")
            return None

        try:
            hour = int(self.hour_entry.get())
            minute = int(self.minute_entry.get())

            # Convert to 24-hour format
            if self.ampm_var.get() == "PM" and hour != 12:
                hour += 12
            elif self.ampm_var.get() == "AM" and hour == 12:
                hour = 0

            if not (0 <= hour <= 23) or not (0 <= minute <= 59):
                raise ValueError()

        except (ValueError, AttributeError):
            self.error_label.configure(text="Invalid time. Hour: 1-12, Minute: 0-59")
            return None

        try:
            duration = int(self.duration_entry.get())
            if duration <= 0:
                raise ValueError()
        except ValueError:
            self.error_label.configure(text="Invalid duration. Must be a positive number")
            return None

        start_datetime = datetime.combine(event_date, datetime.min.time())
        start_datetime = start_datetime.replace(hour=hour, minute=minute)

        attendees_str = self.attendees_entry.get().strip()
        attendees = [
            email.strip() for email in attendees_str.split(",") if email.strip()
        ] if attendees_str else []

        return ItemEventRequest(
            item_id=self.item_id,
            summary=event_title,
            start=start_datetime,
            duration_minutes=duration,
            description=self.description_text.get("1.0", "end").strip() or None,
            location=self.location_entry.get().strip() or None,
            attendees=attendees or None,
        )

    def calendar_client(self):
        """The calendar client this dialog creates with.

        Purpose: GCH-M4.1 -- the seam that keeps tests off the network, and the
                 one place allowed to open a browser consent. Interactive on
                 purpose: ``not_connected_message`` sends people here. Called
                 on the worker, never on Tk -- constructing the manager is
                 what signs in, bounded by ``OAUTH_CONSENT_TIMEOUT_SECONDS``.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m4
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm41_the_dialog_may_still_sign_in
        """
        # One path for the dialog and the worker (WR-1).
        return calendar_client_builder(self)()

    def create_event(self):
        """Start the create on a worker thread, and report when it lands.

        Purpose: GCH-M2 -- the button's whole behaviour. Everything slow is on
                 the worker; run inline, an interrupted consent left
                 ``run_local_server`` waiting on the Tk thread and froze every
                 window (GCH-F1). Order as in the Plan export: the button is
                 disabled before anything fallible runs, and every refusal
                 gives it back.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm22_the_create_runs_off_the_tk_thread
        """
        if getattr(self, "_create_running", False):
            return

        request = self.read_form()
        if request is None:
            return

        from ..google_calendar import GoogleCalendarManager

        if not GoogleCalendarManager.is_available():
            self.error_label.configure(
                text="Google Calendar libraries not installed.\n"
                     "Run: pip install -r requirements.txt"
            )
            return

        if not GoogleCalendarManager.has_credentials():
            self.error_label.configure(text=missing_credentials_message())
            return

        from ..calendar_item_events import (
            already_running_message, claim_item_event, release_item_event,
        )

        # Captured on the thread that owns them. The worker opens its own
        # database connection from the path; this dialog's belongs to Tk.
        try:
            db_path = self.db_manager.db.db_path
        except Exception as error:  # noqa: BLE001 - a refusal, not a crash
            self.error_label.configure(
                text=f"Could not start the calendar event: {error}"
            )
            return

        # Both flags before the claim, and the claim inside the ``try``: a
        # widget write between them can raise ``TclError``, and outside every
        # handler that held the item's slot for the life of the process.
        started = False
        claimed = False
        try:
            # GCH-M3.6 -- one create per item, across dialogs: the flag above
            # is per instance, and reopening the item mid-create booked two
            # meetings.
            if not claim_item_event(db_path, self.item_id):
                self.error_label.configure(text=already_running_message())
                return
            claimed = True

            self._create_running = True
            self._create_box = None
            self._create_thread = None
            self.btn_create.configure(state="disabled")

            # Imported on the Tk thread and closed over: a worker importing
            # while handling its own exception meets an unbound name instead
            # of reporting.
            from ..calendar_item_events import (
                create_event_for_item, EventLinkMissing, EventRecordFailed,
                ItemMissing,
            )
            from ..google_calendar import ConsentNotCompleted

            # The failures that write their own full sentence, including what
            # to do next. Prefixing these with "Calendar error:" would bury it.
            speaks_for_itself = (
                ConsentNotCompleted, EventLinkMissing, EventRecordFailed,
                ItemMissing,
            )

            # WR-1 -- plain values and a box, never ``self``: see
            # ``_create_worker``.
            box = self._create_box = WorkerResult()
            work = functools.partial(
                _create_worker, box, request, calendar_client_builder(self),
                db_path, self.item_id, create_event_for_item,
                speaks_for_itself, release_item_event,
            )

            # Drain finalizers on the thread that owns Tk, as the Plan export
            # does: a CustomTkinter font's ``__del__`` calls into Tcl from
            # whichever thread next allocates, and blocks the worker.
            gc.collect()

            self.error_label.configure(text="Creating calendar event...")
            self._create_thread = threading.Thread(target=work, daemon=True)
            self._create_thread.start()
            started = True
            self._schedule_create_poll()
        except Exception as error:  # noqa: BLE001 - a refusal, not a crash
            # The whole block, not just the thread start: the button is already
            # disabled, so anything raised before the poll is scheduled left
            # the dialog dead with no path back.
            self._finish_create_refusal(
                f"Could not start the calendar event: {error}"
            )
        finally:
            # The worker's ``finally`` covers every path it reaches; if no
            # worker started, nothing else will.
            if claimed and not started:
                release_item_event(db_path, self.item_id)

    def _poll_host(self):
        """The widget the poll is scheduled on.

        Purpose: GCH-M3.8 -- the poll has to outlive this dialog, so it is
                 scheduled on the parent: closing mid-create is allowed (D4),
                 and a callback on a destroyed widget never fires, leaving the
                 opener to write its stale copy back.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm38_a_create_landing_after_the_close_reaches_the_opener
        """
        parent = getattr(self, "master", None)
        try:
            if parent is not None and parent.winfo_exists():
                return parent
        except Exception:  # noqa: BLE001 - a dead parent is no host
            pass
        return self

    def _schedule_create_poll(self):
        """Ask the Tk thread to look for the worker's result shortly."""
        try:
            self._create_poll_id = self._poll_host().after(
                CREATE_POLL_INTERVAL_MS, self._poll_create
            )
        except Exception as error:  # noqa: BLE001 - reported, not assumed
            # Not swallowed: ``_poll_create`` is the only thing that gives the
            # button back, so a lost schedule left it disabled for good.
            self._create_poll_id = None
            self._finish_create_refusal(
                f"Could not watch for the calendar event: {error}"
            )

    def _poll_create(self):
        """Collect the worker's result on the Tk thread, or come back later.

        Purpose: GCH-M2.4, GCH-M2.5 -- the hand-off, and the case where there
                 is nothing to hand over.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm25_a_worker_that_vanishes_is_reported
        """
        self._create_poll_id = None

        # This runs even if the dialog closed mid-create (D4), so everything
        # below guards on ``_still_open`` before touching a widget and reports
        # to the opener when there is none.
        box = getattr(self, "_create_box", None)
        result = box.value if box is not None else None
        if result is None:
            thread = getattr(self, "_create_thread", None)
            if thread is not None and thread.is_alive():
                self._schedule_create_poll()
                return
            # Read again, and only then give up: the worker records its
            # result and *then* exits, so one landing between the read and the
            # liveness check would be reported as a failed create (P1).
            result = box.value if box is not None else None
            if result is None:
                self._finish_create_refusal(
                    "The calendar event stopped without reporting a result"
                )
                return

        self._create_box = None
        kind, payload = result
        if kind == "outcome":
            self._report_created(payload)
        else:
            self._finish_create_refusal(payload)

    def _report_created(self, outcome):
        """A created event: open it, hand the link back, close.

        The browser tab and ``self.result`` are what the opener reads, so they
        stay on the Tk side with the rest of the reporting.
        """
        self._create_running = False
        self.result = outcome.url

        if not self._still_open():
            # Closed before the create landed, so ``self.result`` is too late
            # and the callback is the only way the opener's copy is refreshed
            # (GCH-M3.8). No browser tab: the user has moved on.
            self._tell_opener(url=outcome.url)
            return

        # Guarded: everything is already written, so a browser that will not
        # open must not be painted as a failed create (P6).
        try:
            import webbrowser

            webbrowser.open(outcome.url)
        except Exception:  # noqa: BLE001 - the event exists either way
            pass

        self.destroy()

    def _finish_create_refusal(self, message: str):
        """Say what went wrong and give the button back."""
        self._create_running = False
        if not self._still_open():
            # Forwarded rather than dropped because of ``EventRecordFailed``:
            # an event exists that this database has no record of, and that
            # sentence must not die with the dialog (P6/P2).
            self._tell_opener(message=message)
            return
        self.btn_create.configure(state="normal")
        self.error_label.configure(text=message)

    def _tell_opener(self, url: Optional[str] = None,
                     message: Optional[str] = None):
        """Hand a result to whoever opened this dialog, if it is still there.

        Purpose: GCH-M3.8 -- the only reporting channel left once the dialog
                 is destroyed.
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm38_a_create_landing_after_the_close_reaches_the_opener
        """
        callback = getattr(self, "on_create_finished", None)
        if callback is None:
            return
        try:
            callback(url, message)
        except Exception:  # noqa: BLE001 - the opener may be half torn down
            # Swallowed, so a reporting bug cannot fail a create that already
            # happened -- but logged, so the defect is not invisible (P2).
            get_calendar_event_logger().exception(
                "the calendar create result could not be handed to the opener"
            )

    def _still_open(self) -> bool:
        """Whether this dialog's widgets are still there to be written to."""
        try:
            return bool(self.winfo_exists())
        except Exception:  # noqa: BLE001 - a dead interpreter counts as gone
            return False

    def destroy(self):
        """Close. A create in flight is neither stopped nor abandoned.

        Not stopped (D4): the worker owns its connection, so the event and its
        link still land. The poll is not cancelled either -- it is scheduled
        on the parent, outlives this widget, and is what tells the opener the
        item changed (GCH-M3.8).
        """
        super().destroy()
