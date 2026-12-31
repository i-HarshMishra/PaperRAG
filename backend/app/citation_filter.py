import re


class CitationStreamFilter:
    def __init__(self, valid_ids: set[str]):
        self.valid_ids = valid_ids
        self.pending = ""

    def feed(self, text: str) -> str:
        output = []
        for char in text:
            if not self.pending:
                if char == "[":
                    self.pending = char
                else:
                    output.append(char)
                continue
            self.pending += char
            if self.pending == "[":
                continue
            if self.pending.startswith("[C"):
                if char == "]":
                    match = re.fullmatch(r"\[(C\d+)\]", self.pending)
                    if match and match.group(1) in self.valid_ids:
                        output.append(self.pending)
                    self.pending = ""
                elif len(self.pending) > 64:
                    output.append(self.pending)
                    self.pending = ""
                continue
            output.append(self.pending)
            self.pending = ""
        return "".join(output)

    def finish(self) -> str:
        remaining = self.pending
        self.pending = ""
        if remaining.startswith("[C"):
            return ""
        return remaining
