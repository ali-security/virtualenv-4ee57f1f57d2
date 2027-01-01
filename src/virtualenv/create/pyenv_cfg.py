import logging
from collections import OrderedDict

# pyvenv.cfg is a line-based format with no escape syntax, so a value carrying any character that
# str.splitlines() treats as a boundary would be read back as extra config lines. These are exactly
# the boundaries splitlines() recognizes, per the Python string documentation.
_LINE_BOUNDARIES = (
    "\n",
    "\r",
    "\v",
    "\f",
    "\x1c",
    "\x1d",
    "\x1e",
    "\x85",
    chr(0x2028),  # line separator
    chr(0x2029),  # paragraph separator
)


class PyEnvCfg:
    def __init__(self, content, path):
        self.content = content
        self.path = path

    @classmethod
    def from_folder(cls, folder):
        return cls.from_file(folder / "pyvenv.cfg")

    @classmethod
    def from_file(cls, path):
        content = cls._read_values(path) if path.exists() else OrderedDict()
        return PyEnvCfg(content, path)

    @staticmethod
    def _read_values(path):
        content = OrderedDict()
        for line in path.read_text(encoding="utf-8").splitlines():
            equals_at = line.index("=")
            key = line[:equals_at].strip()
            value = line[equals_at + 1 :].strip()
            content[key] = value
        return content

    def write(self):
        logging.debug("write %s", self.path)
        text = ""
        for key, value in self.content.items():
            line = f"{_one_line(key)} = {_one_line(value)}"
            logging.debug("\t%s", line)
            text += line
            text += "\n"
        self.path.write_text(text, encoding="utf-8")

    def refresh(self):
        self.content = self._read_values(self.path)
        return self.content

    def __setitem__(self, key, value):
        self.content[key] = value

    def __getitem__(self, key):
        return self.content[key]

    def __contains__(self, item):
        return item in self.content

    def update(self, other):
        self.content.update(other)
        return self

    def __repr__(self):
        return f"{self.__class__.__name__}(path={self.path})"


def _one_line(text):
    """Collapse line boundaries so a value can never be read back as extra config lines."""
    text = f"{text}"  # values were formatted into the line before, keep accepting non-str ones
    for boundary in _LINE_BOUNDARIES:
        text = text.replace(boundary, " ")
    return text


__all__ = [
    "PyEnvCfg",
]
