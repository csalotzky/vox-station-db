"""What a Wikipedia build accepted, rejected and could not decide, for human review."""

from collections import Counter
from dataclasses import dataclass, field


@dataclass
class Report:
    country_code: str
    pages: int = 0
    prefiltered: list = field(default_factory=list)
    tables: Counter = field(default_factory=Counter)
    unrecognised_tables: list = field(default_factory=list)
    unrecognised_columns: Counter = field(default_factory=Counter)
    rows: Counter = field(default_factory=Counter)
    flags: Counter = field(default_factory=Counter)
    quarantine: list = field(default_factory=list)
    overrides: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)
    name_variants: list = field(default_factory=list)
    imported: Counter = field(default_factory=Counter)
    unmatched: list = field(default_factory=list)
    disagreements: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def add_page(self, record, result):
        """Fold the tables and rows of one parsed article into the report."""
        self.pages += 1
        for table in result.tables:
            label = f"{table.kind}: accepted" if table.accepted else f"{table.kind}: rejected, {table.reason}"
            self.tables[label] += 1
            where = f"{record.lang}:{record.title}"
            if table.reason in {"unrecognised", "unrecognised_columns", "no_frequency_column"}:
                self.unrecognised_tables.append({
                    "page": where, "table": table.table_index + 1, "headings": " > ".join(table.heading_path),
                    "headers": table.headers, "reason": table.reason, "permalink": record.permalink})
            if table.accepted:
                for header in table.unrecognised_columns:
                    self.unrecognised_columns[(record.lang, header)] += 1
                for reason, count in table.skipped.items():
                    self.rows[f"skipped, {reason}"] += count
            for flag in table.flags:
                self.flags[flag.split(":")[0]] += 1
            if table.override is not None:
                self.overrides.append({"page": where, "table": table.table_index + 1, "override": table.override})
        for candidate in result.candidates:
            self.rows["candidates"] += 1
            for flag in candidate.flags:
                self.flags[flag.split(":")[0]] += 1
        for candidate in result.quarantine:
            self.rows["quarantined"] += 1
            self.quarantine.append({
                "page": f"{record.lang}:{record.title}", "locator": candidate.locator, "permalink": record.permalink,
                "programme": candidate.programme_name, "frequencies_hz": candidate.frequencies_hz,
                "raw": candidate.raw, "flags": candidate.flags})

    def render(self):
        lines = [f"Wikipedia import report for {self.country_code}"]
        lines.append(f"Pages: {self.pages} parsed, {len(self.prefiltered)} skipped without a number in the FM band")
        lines.append("Tables:")
        lines.extend(f"  {count:4d}  {label}" for label, count in sorted(self.tables.items()))
        lines.append("Rows:")
        lines.extend(f"  {count:4d}  {label}" for label, count in sorted(self.rows.items()))
        if self.imported:
            lines.append("Imported:")
            lines.extend(f"  {count:4d}  {label}" for label, count in sorted(self.imported.items()))
        for title, entries in (
            ("Unrecognised tables (candidates for a dictionary entry or an override)", [
                f"{item['page']} table {item['table']} [{item['reason']}] {item['headings']}: {item['headers']}"
                for item in self.unrecognised_tables]),
            ("Unrecognised columns in accepted tables", [f"{lang}: {header} (x{count})"
                                                         for (lang, header), count in sorted(self.unrecognised_columns.items())]),
            ("Quarantined rows (no transmission was created)", [
                f"{item['page']} {item['locator']}: {item['programme']} {item['frequencies_hz']} {item['flags']}"
                for item in self.quarantine]),
            ("Applied overrides", [f"{item['page']} table {item['table']}: {item['override']}" for item in self.overrides]),
            ("PI conflicts between pages", self.conflicts),
            ("Same frequency, site and PI under different programme names", self.name_variants),
            ("Wikipedia rows without an official transmission", self.unmatched),
            ("Wikipedia values that differ from the official source (not applied)", self.disagreements),
            ("Notes", self.notes),
            ("Flags", [f"{count:4d}  {flag}" for flag, count in sorted(self.flags.items())]),
        ):
            if entries:
                lines.append(f"{title}:")
                lines.extend(f"  {entry}" for entry in entries)
        if self.prefiltered:
            lines.append("Skipped pages (no FM numbers in any table):")
            lines.extend(f"  {title}" for title in self.prefiltered)
        return "\n".join(lines) + "\n"
