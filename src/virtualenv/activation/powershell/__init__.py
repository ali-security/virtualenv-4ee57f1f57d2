from pathlib import Path

from ..via_template import ViaTemplateActivator


class PowerShellActivator(ViaTemplateActivator):
    def templates(self):
        yield Path("activate.ps1")

    @staticmethod
    def quote(string):
        """
        This should satisfy PowerShell quoting rules [1], unless the quoted
        string is passed directly to Windows native commands [2].

        [1]: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules
        [2]: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing#passing-arguments-that-contain-quote-characters
        """  # noqa: D205
        # PowerShell treats the ASCII apostrophe and the curly single quotes U+2018-U+201B as
        # interchangeable single-quote delimiters, so each must be doubled to stay inert inside the literal.
        for point in (0x27, 0x2018, 0x2019, 0x201A, 0x201B):
            delimiter = chr(point)
            string = string.replace(delimiter, delimiter * 2)
        return f"'{string}'"


__all__ = [
    "PowerShellActivator",
]
