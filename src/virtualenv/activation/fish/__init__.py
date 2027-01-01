import re
from pathlib import Path

from ..via_template import ViaTemplateActivator

_ESCAPED_PATTERN = re.compile(r"[\\']")


class FishActivator(ViaTemplateActivator):
    def templates(self):
        yield Path("activate.fish")

    @staticmethod
    def quote(string):
        """
        Quote the string for fish, wrapping it in single quotes.

        Unlike POSIX shells, fish honors the ``\\'`` and ``\\\\`` escapes within single quotes, so a backslash in the
        value would escape the closing quote of ``shlex.quote``. Escape backslashes and single quotes within the quotes,
        each behind an empty ``''`` pair: this keeps every escape next to an ASCII quote, so a legacy multibyte decoder
        cannot absorb it into a preceding character, and keeps it inside quotes, where the command substitution scanner
        of older fish releases (which does not pair up escapes outside of quotes) still tracks the quoting correctly.
        """
        escaped = _ESCAPED_PATTERN.sub(lambda match: f"''\\{match.group()}", string)
        return f"'{escaped}'"


__all__ = [
    "FishActivator",
]
