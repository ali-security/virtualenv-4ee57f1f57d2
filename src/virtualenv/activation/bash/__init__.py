import shlex
from pathlib import Path

from ..via_template import ViaTemplateActivator


class BashActivator(ViaTemplateActivator):
    def templates(self):
        yield Path("activate.sh")

    def as_name(self, template):
        return template.stem

    @staticmethod
    def quote(string):
        quoted = shlex.quote(string)
        # zsh can expand an unquoted equals sign into a command path.
        if "=" in string and quoted == string:
            return f"'{string}'"
        return quoted


__all__ = [
    "BashActivator",
]
