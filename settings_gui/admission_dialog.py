"""The window that diagnoses a kept admission record and recovers it (0.8.3).

When a previous host left its record and the next start refuses with
``admission_state_uncertain``, this window shows what the machine found and
performs the same verified recovery as the command line: the record must
still hold the bytes that were inspected, every process still attributable to
the previous host refuses, and the record is archived before it is removed.
The user confirms independently that nothing of the previous host remains.
Nothing is stopped here.
"""

from __future__ import annotations

import getpass
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from comsol_mcp import host_admission

DIALOG_WIDTH = 720
DIALOG_HEIGHT = 460
DIALOG_MARGIN = 48

PHASE_TEXT = {
    "discovery": "answered discovery only; no worker was started",
    "worker": "started a worker",
    "server": "was the server",
}


class AdmissionDialog:
    """One window over the admission record of the ownership domain."""

    def __init__(
        self,
        parent: tk.Tk,
        controller: Any,
        *,
        runtime_dir,
        on_change: Callable[[], None] | None = None,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        self.parent = parent
        self.controller = controller
        self.runtime_dir = runtime_dir
        self.on_change = on_change
        self.on_close = on_close
        self.preview: dict[str, Any] = {}
        text = controller.text
        self.window = tk.Toplevel(parent)
        self.window.title(text("Check and recover"))
        self.window.transient(parent)
        self._size_and_position()
        outer = ttk.Frame(self.window, padding=(14, 12, 14, 12))
        outer.pack(fill="both", expand=True)
        self.view = tk.Text(
            outer,
            height=14,
            wrap="word",
            relief="solid",
            borderwidth=1,
            padx=8,
            pady=6,
            state="disabled",
        )
        self.view.pack(fill="both", expand=True)
        self.status = ttk.Label(outer, text="", wraplength=DIALOG_WIDTH - 60, justify="left")
        self.status.pack(anchor="w", pady=(8, 0))
        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(8, 0))
        self.scan_button = ttk.Button(footer, text=text("Scan again"), command=self.refresh)
        self.scan_button.pack(side="left")
        self.recover_button = ttk.Button(footer, text=text("Recover now"), command=self.recover)
        self.recover_button.pack(side="left", padx=(8, 0))
        self.close_button = ttk.Button(footer, text=text("Close"), command=self.close)
        self.close_button.pack(side="right")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()

    def _size_and_position(self) -> None:
        """Center the window on its parent within the monitor bounds."""
        self.parent.update_idletasks()
        screen_width = max(1, self.window.winfo_screenwidth())
        screen_height = max(1, self.window.winfo_screenheight())
        width = min(DIALOG_WIDTH, max(420, screen_width - DIALOG_MARGIN * 2))
        height = min(DIALOG_HEIGHT, max(240, screen_height - DIALOG_MARGIN * 2))
        parent_x = self.parent.winfo_rootx()
        parent_y = self.parent.winfo_rooty()
        parent_width = max(self.parent.winfo_width(), width)
        parent_height = max(self.parent.winfo_height(), height)
        x = max(0, min(parent_x + (parent_width - width) // 2, screen_width - width))
        y = max(0, min(parent_y + (parent_height - height) // 2, screen_height - height))
        self.window.geometry(f"{width}x{height}+{x}+{y}")

    def _report(self, message: str, *, error: bool = False) -> None:
        self.status.configure(text=message, foreground="#b00" if error else "#070")

    def refresh(self, *, announce: bool = True) -> None:
        """Read the record again and show what the machine found.

        ``announce`` adds the status line that sums the state up. A caller
        that reports its own result leaves it out.
        """
        text = self.controller.text
        try:
            self.preview = host_admission.recovery_preview(self.runtime_dir)
        except host_admission.HostAdmissionError as exc:
            self.preview = {"state": "uncertain", "reason": str(exc)}
        lines = self._lines(self.preview)
        self._render("\n".join(lines))
        ready = (self.preview.get("explicit_recovery") or {}).get("state") == "ready"
        self.recover_button.configure(state="normal" if ready else "disabled")
        if not announce:
            return
        descendants = self._descendants(self.preview)
        if self.preview.get("state") != "stale":
            self._report("")
        elif descendants:
            self._report(
                text("{count} process(es) are still attributed to the previous host.").format(
                    count=len(descendants)
                ),
                error=True,
            )
        elif ready:
            self._report(text("The record can be recovered now."))
        elif (self.preview.get("cleanup") or {}).get("state") == "verified":
            self._report(text("The next start recovers the record on its own."))
        else:
            self._report(
                text("Recovery is refused: {reason}").format(
                    reason=(self.preview.get("cleanup") or {}).get("reason", "")
                ),
                error=True,
            )

    def _descendants(self, preview: dict[str, Any]) -> list[dict[str, Any]]:
        details = (preview.get("explicit_recovery") or {}).get("details") or {}
        found = details.get("descendants") if isinstance(details, dict) else None
        return list(found) if isinstance(found, list) else []

    def _lines(self, preview: dict[str, Any]) -> list[str]:
        text = self.controller.text
        state = preview.get("state")
        if state == "absent":
            return [text("No record is kept.")]
        host = preview.get("previous_host") or {}
        pid = host.get("pid")
        if state != "stale":
            return [
                text(
                    "The previous host is running or cannot be verified. Close its client normally."
                ),
                f"state: {state}; {preview.get('reason', '')}",
            ]
        lines = [
            text("A previous {mode} host (PID {pid}) left its record.").format(
                mode=host.get("transport_mode"), pid=pid
            )
        ]
        phase = host.get("launch_phase")
        if phase in PHASE_TEXT:
            lines.append(text("That host {phase}.").format(phase=text(PHASE_TEXT[phase])))
        lines.append("")
        lines.append(text("What the machine found"))
        cleanup = preview.get("cleanup") or {}
        if cleanup.get("state") == "verified":
            lines.append(
                text(
                    "Nothing of the previous host remains. The next start recovers the "
                    "record on its own."
                )
            )
        else:
            lines.append(
                text("The record could not be proven clean: {reason}").format(
                    reason=cleanup.get("reason", "")
                )
            )
        explicit = preview.get("explicit_recovery") or {}
        if explicit.get("state") == "refused":
            lines.append("")
            lines.append(
                text("Recovery is refused: {reason}").format(reason=explicit.get("reason", ""))
            )
        descendants = self._descendants(preview)
        if descendants:
            lines.append("")
            lines.append(text("Processes still attributable to the previous host:"))
            for item in descendants:
                role = item.get("role") or "process"
                lines.append(f"    PID {item.get('pid')} ({item.get('name', '')}), {role}")
            lines.append(text("Stop these first. Nothing is stopped for you."))
        if explicit.get("state") == "ready":
            lines.append("")
            lines.append(
                text(
                    "The machine could not read the containment of the previous host. "
                    "Your confirmation covers only that."
                )
            )
        return lines

    def _render(self, content: str) -> None:
        self.view.configure(state="normal")
        self.view.delete("1.0", "end")
        self.view.insert("1.0", content)
        self.view.configure(state="disabled")

    def recover(self) -> None:
        """Recover the record after one confirmation."""
        text = self.controller.text
        explicit = self.preview.get("explicit_recovery") or {}
        if explicit.get("state") != "ready":
            self._report(text("Nothing was changed."))
            return
        pid = (self.preview.get("previous_host") or {}).get("pid")
        if not self.controller.dialogs.confirm(
            title=text("Check and recover"),
            message=text(
                "Confirm that nothing from the previous host (PID {pid}) is still "
                "running. Its record is archived, then removed. Nothing is stopped."
            ).format(pid=pid),
        ):
            self._report(text("Nothing was changed."))
            return
        try:
            result = host_admission.recover_after_independent_confirmation(
                self.runtime_dir,
                record_sha256=str(self.preview.get("record_sha256")),
                confirmed_by=f"Settings ({getpass.getuser()})",
            )
        except host_admission.HostAdmissionError as exc:
            self._report(
                text("The record was not recovered: {reason}").format(reason=str(exc)), error=True
            )
            self.refresh()
            return
        archived = (result.get("record") or {}).get("archived_as")
        # The result stays visible: the view is read again, the line is kept.
        self.refresh(announce=False)
        if result.get("outcome") == "recovered":
            self._report(text("Recovered. The record is archived as {name}.").format(name=archived))
        else:
            self._report(
                text("The record was not recovered: {reason}").format(reason=result.get("outcome")),
                error=True,
            )
        if self.on_change is not None:
            self.on_change()

    def close(self) -> None:
        self.window.destroy()
        if self.on_close is not None:
            self.on_close()


__all__ = ["AdmissionDialog", "PHASE_TEXT"]
