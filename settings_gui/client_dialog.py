"""The dialog that brings client configurations to the one entry point (0.8.3).

The dialog shows the COMSOL MCP entry of each known client with the change
that brings it to the one entry point. One confirmation applies every change.
Each applied edit keeps a backup copy beside the file, and one button restores
the newest backup while the file is still as written.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Any, Callable

from . import client_config

DIALOG_WIDTH = 780
DIALOG_HEIGHT = 520
DIALOG_MARGIN = 48

STATE_TEXT = {
    "missing": "No configuration file",
    "unparseable": "The file cannot be read",
    "not_configured": "Not configured for COMSOL MCP",
    "current": "Already up to date",
    "legacy": "Needs the update",
    "unrecognized": "The entry has a shape this window does not edit",
}


class ClientConfigDialog:
    """One window over the client configurations of this computer."""

    def __init__(
        self,
        parent: tk.Tk,
        controller: Any,
        *,
        shim_path: str,
        settings_path: str,
        on_close: Callable[[], None] | None = None,
        home: Path | None = None,
    ) -> None:
        self.parent = parent
        self.controller = controller
        self.shim_path = shim_path
        self.settings_path = settings_path
        self.home = home
        self.on_close = on_close
        self.statuses: list[client_config.ClientStatus] = []
        self.results: list[client_config.ApplyResult] = []
        self.window = tk.Toplevel(parent)
        self.window.title(self.controller.text("Update client configurations"))
        self.window.transient(parent)
        self._size_and_position()
        outer = ttk.Frame(self.window, padding=(14, 12, 14, 12))
        outer.pack(fill="both", expand=True)
        ttk.Label(
            outer,
            text=self.controller.text(
                "Each agent client names the server in its own configuration "
                "file. The change below brings the COMSOL MCP entry to the one "
                "entry point. Each edit keeps a backup copy beside the file."
            ),
            wraplength=DIALOG_WIDTH - 60,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))
        self.view = tk.Text(
            outer,
            height=16,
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
        self.scan_button = ttk.Button(
            footer, text=self.controller.text("Scan again"), command=self.refresh
        )
        self.scan_button.pack(side="left")
        self.apply_button = ttk.Button(
            footer, text=self.controller.text("Apply with backup"), command=self.apply
        )
        self.apply_button.pack(side="left", padx=(8, 0))
        self.restore_button = ttk.Button(
            footer, text=self.controller.text("Restore last backup"), command=self.restore
        )
        self.restore_button.pack(side="left", padx=(8, 0))
        self.close_button = ttk.Button(
            footer, text=self.controller.text("Close"), command=self.close
        )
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

    def _scan(self) -> list[client_config.ClientStatus]:
        return client_config.scan(
            home=self.home, shim_path=self.shim_path, settings_path=self.settings_path
        )

    def _report(self, message: str) -> None:
        self.status.configure(text=message)

    def _plans(self) -> list[client_config.MigrationPlan]:
        plans = []
        for item in self.statuses:
            plan = client_config.plan(
                item, shim_path=self.shim_path, settings_path=self.settings_path
            )
            if plan is not None:
                plans.append(plan)
        return plans

    def _backups(self) -> list[client_config.ApplyResult]:
        records: list[client_config.ApplyResult] = []
        for item in self.statuses:
            if item.state in {"current", "legacy"}:
                records.extend(client_config.history(item.path))
        return records

    def refresh(self, *, announce: bool = True) -> None:
        """Read every client configuration again and show what each holds.

        ``announce`` adds the line that counts the files that need the
        update. A caller that reports its own result leaves it out.
        """
        try:
            self.statuses = self._scan()
        except client_config.ClientConfigError as error:
            self._report(
                self.controller.text("The client configurations cannot be read: {detail}").format(
                    detail=str(error)
                )
            )
            return
        lines: list[str] = []
        for item in self.statuses:
            state = self.controller.text(STATE_TEXT.get(item.state, item.state))
            lines.append(f"{item.client.label} — {state}")
            if item.state != "missing":
                lines.append(f"    {item.path}")
            if item.detail:
                lines.append(f"    {item.detail}")
            if item.state == "legacy":
                plan = client_config.plan(
                    item, shim_path=self.shim_path, settings_path=self.settings_path
                )
                if plan is not None:
                    lines.extend(
                        "    " + line for line in client_config.preview_text(plan).splitlines()[1:]
                    )
        self._render("\n".join(lines))
        count = len(self._plans())
        self.apply_button.configure(state="normal" if count else "disabled")
        self.restore_button.configure(state="normal" if self._backups() else "disabled")
        if announce:
            self._report(
                self.controller.text("{count} configuration file(s) need the update.").format(
                    count=count
                )
            )

    def _render(self, content: str) -> None:
        self.view.configure(state="normal")
        self.view.delete("1.0", "end")
        self.view.insert("1.0", content)
        self.view.configure(state="disabled")

    def apply(self) -> None:
        """Apply every planned edit after one confirmation."""
        plans = self._plans()
        if not plans:
            self._report(self.controller.text("Nothing needs an update."))
            return
        names = ", ".join(plan.client.label for plan in plans)
        if not self.controller.dialogs.confirm(
            title=self.controller.text("Update client configurations"),
            message=self.controller.text(
                "Update {count} configuration file(s): {clients}? A backup copy "
                "is written beside each file before the edit."
            ).format(count=len(plans), clients=names),
        ):
            self._report(self.controller.text("Nothing was changed."))
            return
        updated: list[str] = []
        failures: list[str] = []
        for plan in plans:
            try:
                self.results.append(client_config.apply(plan))
                updated.append(plan.client.label)
            except client_config.ClientConfigError as error:
                failures.append(f"{plan.client.label}: {str(error)}")
        message = (
            self.controller.text(
                "Updated: {clients}. Each file has a backup copy beside it."
            ).format(clients=", ".join(updated))
            if updated
            else self.controller.text("Nothing was changed.")
        )
        self._report(message + ("\n" + "\n".join(failures) if failures else ""))
        self.refresh(announce=False)
        if updated:
            self.controller.restart_pending = True

    def restore(self) -> None:
        """Restore the newest backup of each file that is still as written."""
        newest: dict[Path, client_config.ApplyResult] = {}
        for record in self._backups():
            known = newest.get(record.path)
            if known is None or record.applied_at > known.applied_at:
                newest[record.path] = record
        if not newest:
            self._report(self.controller.text("No backup to restore."))
            return
        restored: list[str] = []
        failures: list[str] = []
        for record in newest.values():
            label = next(
                (item.client.label for item in self.statuses if item.path == record.path),
                record.client_key,
            )
            try:
                client_config.rollback(record)
                restored.append(label)
            except client_config.ClientConfigError as error:
                failures.append(f"{label}: {str(error)}")
        message = (
            self.controller.text("Restored the backup of: {clients}.").format(
                clients=", ".join(restored)
            )
            if restored
            else self.controller.text("Nothing was restored.")
        )
        self._report(message + ("\n" + "\n".join(failures) if failures else ""))
        self.refresh(announce=False)

    def close(self) -> None:
        self.window.destroy()
        if self.on_close is not None:
            self.on_close()


__all__ = ["ClientConfigDialog", "STATE_TEXT"]
