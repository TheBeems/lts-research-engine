"""In-memory diagnostic fixtures."""
from dataclasses import dataclass
from lts_research.config import check, fields
from lts_research.ledger import digest


@dataclass(frozen=True)
class Project:
    revision: str
    toolchain: str
    permitted: bool = False


class Diagnostics:
    """Simulation seam only. There is no executable backend in this distribution."""
    def __init__(self, adapter):
        self.adapter = adapter
        self.session = None

    def stop(self):
        if self.session is not None:
            self.session = None
            try:
                self.adapter.cancel()
            finally:
                self.adapter.shutdown()

    def configure(self, settings, role, project, *, start=False):
        selected = (role, project, settings["backend"])
        if settings["enabled"] is not True:
            status = "off"
        elif project.permitted is not True or role not in settings["roles"]:
            status = "blocked"
        elif (not project.toolchain or not project.revision or settings["backend"] != "lean-lsp-mcp"
              or not self.adapter.ready):
            status = "unavailable"
        else:
            status = "available"
        if status != "available" or self.session != selected:
            self.stop()
        if status == "available" and start is True and self.session is None:
            self.adapter.start(project)
            self.session = selected
        return "simulated" if self.session else status

    def inspect(self, role, text):
        check(self.session and self.session[0] == role, "No diagnostic grant.")
        project = self.session[1]
        return dict(kind="local-diagnostic", revision=project.revision, toolchain=project.toolchain,
                    digest=digest(text.encode()), messages=self.adapter.inspect(text))


def changes(before, after):
    """For the same pinned project retain exact added and removed messages."""
    fields = ("kind", "toolchain", "revision")
    check(after["kind"] == "local-diagnostic" and all(before[k] == after[k] for k in fields),
          "Start a new diagnostic baseline.")
    return dict({k: after[k] for k in fields}, digest=after["digest"], previous=before["digest"],
                added=[m for m in after["messages"] if m not in before["messages"]],
                removed=[m for m in before["messages"] if m not in after["messages"]])
