"""
Dialog for creating Google Calendar events linked to action items.
"""

import customtkinter as ctk
import gc
import threading
from datetime import datetime, timedelta, date
from typing import Optional, TYPE_CHECKING

from ..app_settings import AppSettings
from ..calendar_item_events import get_calendar_event_logger
from ..date_utils import increment_date
from ..theme import button_style, status_text_color

if TYPE_CHECKING:
    from ..db_manager import DatabaseManager


#: How often the Tk thread looks for the worker's result (GCH-M2.4). The same
#: hand-off the Plan export uses, at the same order of interval: short enough
#: that a create feels immediate, long enough not to spin.
CREATE_POLL_INTERVAL_MS = 150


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
        # Called when a create lands *after* this dialog has been closed
        # (GCH-M3.8). ``wait_window`` has already returned by then, so
        # ``self.result`` is too late to tell the opener anything: without
        # this, the item editor kept a copy of the item with ``is_meeting``
        # still false and its next Save wrote that back over the worker's
        # write. Signature: ``(url, message)``, exactly one of them set.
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

        # Cancel stays enabled while a create runs (GCH-M3.5 / D4). The worker
        # writes through its own connection, so closing early cannot lose the
        # link -- and a window with no way out while something slow happens is
        # the complaint this batch exists to answer.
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

        Purpose: GCH-M2.1 -- every refusal that can be decided without touching
                 the network is decided here, on the Tk thread, before a worker
                 exists.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm23_each_refusal_gives_the_button_back

        The validation, its order and every message are what ``create_event``
        carried before the work moved to a worker thread.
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
                 one place in the app allowed to open a browser consent.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m4
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm41_the_dialog_may_still_sign_in

        Interactive on purpose: this dialog is an explicit user gesture, which
        is what ``not_connected_message`` sends people here for. It is called
        on the worker thread, never on the Tk thread -- constructing the
        manager is what signs in, and that wait is why this batch exists. The
        wait itself is bounded by ``OAUTH_CONSENT_TIMEOUT_SECONDS``.
        """
        factory = getattr(self, "calendar_client_factory", None)
        if factory is not None:
            return factory()

        from ..google_calendar import GoogleCalendarManager

        return GoogleCalendarManager()

    def create_event(self):
        """Start the create on a worker thread, and report when it lands.

        Purpose: GCH-M2 -- the button's whole behaviour.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m2
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm22_the_create_runs_off_the_tk_thread

        Everything slow is on the worker. This body used to run the sign-in and
        the API call inline, in a Tk callback: an interrupted browser consent
        left ``flow.run_local_server`` waiting on the Tk thread for a redirect
        that never came, and with it every window in the application (GCH-F1).
        Even a healthy run blocked the interface for as long as a refresh and
        three retries took (GCH-F2).

        Order, as in the Plan export: the button is disabled before anything
        fallible runs, and every refusal gives it back.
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

        # Both flags before the claim, and the claim inside the ``try``: the
        # four statements that used to sit between them (a label write and a
        # button write, either of which can raise ``TclError`` on a widget
        # being torn down) were outside every handler, so a failure there held
        # the item's slot for the life of the process and no later Create on
        # that item could ever start.
        started = False
        claimed = False
        try:
            # GCH-M3.6 -- one create per item, across dialogs. The flag above
            # is per instance, and closing this dialog mid-create is allowed,
            # so the user can reopen the item and press Create while the first
            # worker is still waiting on a browser consent. That booked two
            # meetings.
            if not claim_item_event(db_path, self.item_id):
                self.error_label.configure(text=already_running_message())
                return
            claimed = True

            self._create_running = True
            self._create_result = None
            self._create_thread = None
            self.btn_create.configure(state="disabled")

            # Imported here, on the Tk thread, and closed over: a worker that
            # had to import while handling its own exception could meet an
            # unbound name instead of reporting (the same lesson as the Plan
            # export's worker).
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

            def work():
                # Nothing in here touches a widget. Tk is not thread-safe, and
                # that includes ``after``: a worker that scheduled its own
                # callback would be calling into the Tcl interpreter from a
                # second thread. The worker leaves its result in an attribute
                # and the Tk thread collects it (``_poll_create``).
                try:
                    outcome = create_event_for_item(
                        request, client=self.calendar_client(), db_path=db_path
                    )
                    # Inside the try: the result is recorded before anything
                    # else can fail.
                    self._create_result = ("outcome", outcome)
                    # Logged here, on the worker, before the result enters the
                    # Tk hand-off: everything downstream of this line is a
                    # chain of widgets, every one of which can be torn down
                    # before the sentence is read. The log is the only record
                    # of the event that survives that (P2).
                    get_calendar_event_logger().info(
                        "calendar event created for item=%s: %s",
                        self.item_id, outcome.url,
                    )
                except FileNotFoundError as error:
                    get_calendar_event_logger().error(
                        "calendar create failed for item=%s: %s",
                        self.item_id, error,
                    )
                    self._create_result = ("error", str(error))
                except RuntimeError as error:
                    get_calendar_event_logger().error(
                        "calendar create failed for item=%s: %s",
                        self.item_id, error,
                    )
                    if isinstance(error, speaks_for_itself):
                        self._create_result = ("error", str(error))
                    else:
                        self._create_result = (
                            "error", f"Calendar error: {error}"
                        )
                except Exception as error:  # noqa: BLE001 - P15: the worker has
                    # a top-level guard, or a failure here is a silent no-op
                    # with a button that never comes back.
                    get_calendar_event_logger().exception(
                        "calendar create failed for item=%s", self.item_id
                    )
                    self._create_result = ("error", f"Unexpected error: {error}")
                finally:
                    # However this ended, the item is free for another create.
                    # In the ``finally`` and not after the handlers, so an
                    # exception the handlers themselves raised still gives the
                    # slot back -- otherwise the item could never be scheduled
                    # again for the life of the process.
                    release_item_event(db_path, self.item_id)

            # Drain pending finalizers on the thread that owns Tk, before the
            # worker exists -- see the same call in the Plan export: a
            # CustomTkinter font's ``__del__`` calls into Tcl from whichever
            # thread next allocates, and that blocking the worker means the
            # create never reports.
            gc.collect()

            self.error_label.configure(text="Creating calendar event...")
            self._create_thread = threading.Thread(target=work, daemon=True)
            self._create_thread.start()
            started = True
            self._schedule_create_poll()
        except Exception as error:  # noqa: BLE001 - a refusal, not a crash
            # The whole block, not just the thread start: the button is already
            # disabled and ``_create_running`` already True, so anything raised
            # before the poll is scheduled would leave the dialog dead with no
            # code path to revive it.
            self._finish_create_refusal(
                f"Could not start the calendar event: {error}"
            )
        finally:
            # The worker's ``finally`` gives the slot back on every path it
            # reaches. If no worker was ever started, nothing else will -- and
            # a create refused for want of the slot never held it.
            if claimed and not started:
                release_item_event(db_path, self.item_id)

    def _poll_host(self):
        """The widget the poll is scheduled on.

        Purpose: GCH-M3.8 -- the poll has to outlive this dialog.
        Spec:    docs/spec_2026-12-07_calendar_oauth_hang.md#gch-m3
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm38_a_create_landing_after_the_close_reaches_the_opener

        Scheduled on the parent, because closing the dialog mid-create is
        allowed (D4) and a callback scheduled on a destroyed widget never
        fires. The result then had nobody to collect it, and the opener went
        on holding an item whose ``is_meeting`` was false while the worker
        wrote it true -- its next Save put the false back.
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
            # Not swallowed. ``_poll_create`` is the only thing that gives the
            # button back, so losing the schedule with the dialog still open
            # left it disabled with no code path to revive it. The old comment
            # here asserted the dialog was gone without checking.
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

        # The dialog may have been closed while the worker ran (D4), and this
        # poll runs anyway: it is scheduled on the parent. Everything below
        # guards on ``_still_open`` before touching a widget of this dialog's,
        # and reports to the opener instead when there is none.
        result = self._create_result
        if result is None:
            thread = getattr(self, "_create_thread", None)
            if thread is not None and thread.is_alive():
                self._schedule_create_poll()
                return
            # Read again, and only then give up: the worker records its result
            # and *then* exits, so a result landing between the read above and
            # the liveness check would otherwise be reported as a failure over
            # a create that had just succeeded (P1).
            result = self._create_result
            if result is None:
                self._finish_create_refusal(
                    "The calendar event stopped without reporting a result"
                )
                return

        self._create_result = None
        kind, payload = result
        if kind == "outcome":
            self._report_created(payload)
        else:
            self._finish_create_refusal(payload)

    def _report_created(self, outcome):
        """A created event: open it, hand the link back, close.

        The browser tab and ``self.result`` are what the opener reads
        (``item_editor.create_calendar_event``), so they stay on the Tk side
        with the rest of the reporting.
        """
        self._create_running = False
        self.result = outcome.url

        if not self._still_open():
            # Closed before the create landed. ``wait_window`` has already
            # returned, so ``self.result`` tells the opener nothing -- the
            # callback is the only way its copy of the item gets refreshed
            # (GCH-M3.8). No browser tab: the user has moved on, and a window
            # opening by itself minutes later is not reporting.
            self._tell_opener(url=outcome.url)
            return

        # Before the destroy, and guarded: the event, its link and the item's
        # meeting flags are already written by the time this runs, so a failure
        # to open a browser must not be painted as a failed create (P6).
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
            # Nowhere here to put it. ``EventRecordFailed`` is the reason this
            # is forwarded rather than dropped: an event exists on the user's
            # calendar that this database has no record of, and the sentence
            # saying so must not be lost with the dialog (P6/P2).
            self._tell_opener(message=message)
            return
        self.btn_create.configure(state="normal")
        self.error_label.configure(text=message)

    def _tell_opener(self, url: Optional[str] = None,
                     message: Optional[str] = None):
        """Hand a result to whoever opened this dialog, if it is still there.

        Purpose: GCH-M3.8 -- the only reporting channel left once the dialog
                 has been destroyed.
        Tests:   tests/test_calendar_dialog_worker.py::test_gchm38_a_create_landing_after_the_close_reaches_the_opener
        """
        callback = getattr(self, "on_create_finished", None)
        if callback is None:
            return
        try:
            callback(url, message)
        except Exception:  # noqa: BLE001 - the opener may be half torn down
            # Swallowed, because a create that has already happened must not
            # be reported as a failure by a reporting bug -- but logged, so a
            # real defect in the opener is not invisible (P2).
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

        A create in flight is deliberately not stopped (D4): it owns its own
        database connection, so the event and its link still land. The poll is
        deliberately *not* cancelled either, which is a change of behaviour
        from this batch's first version: it is scheduled on the parent, it
        survives this widget, and it is what tells the opener that the item
        has changed (GCH-M3.8). Cancelling it was how the item editor came to
        keep a stale copy and write it back.
        """
        super().destroy()
