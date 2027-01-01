import shlex
from pathlib import Path

from ..via_template import ViaTemplateActivator


class CShellActivator(ViaTemplateActivator):
    @classmethod
    def supports(cls, interpreter):
        return interpreter.os != "nt"

    def templates(self):
        yield Path("activate.csh")

    @staticmethod
    def quote(string):
        # csh expands history inside single quotes and parses unquoted percent signs as expression operators.
        # Backslashes outside quotes retain their meaning with tcsh's backslash_quote option.
        quoted = shlex.quote(string)
        return (f"'{quoted}'" if quoted == string else quoted).replace("\\", "'\\\\'").replace("!", "'\\!'")


__all__ = [
    "CShellActivator",
]
