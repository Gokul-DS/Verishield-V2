"""Read explicitly labelled numeric dates, preserving the printed value."""

import re
from datetime import date

LABELS = {
    "dob": r"D\.?O\.?B\.?|DATE\s*OF\s*BIRTH|BIRTH(?:\s*DATE)?",
    "issue_date": r"DATE\s*OF\s*ISSUE|ISSUE\s*DATE|ISSUED(?:\s*ON)?",
    "expiry_date": (
        r"(?:DATE\s*OF\s*)?(?:EXPIRY|EXPIRATION)(?:\s*DATE)?|"
        r"VALID\s*(?:UNTIL|TILL|THROUGH|THRU|TO)|EXPIRES(?:\s*ON)?"
    ),
}


CONFUSED_LABEL = re.compile(r"\b(?:D\.?0\.?B|EXPIRES\s*0N)\b", re.IGNORECASE)


def read_dates(text):
    # Only correct a letter in a known label, never mutate the source text or a value.
    text = CONFUSED_LABEL.sub(lambda match: match.group().replace("0", "O"), text)
    text = " ".join(text.split())
    fields, issues = {}, []
    for key, label in LABELS.items():
        pattern = (
            rf"\b(?:{label})(?![A-Za-z])[\s.:–-]*"
            r"(\d{4}|\d{1,2})([./-])(\d{1,2})\2(\d{4}|\d{1,2})(?![\w/.-]\d|\w)"
        )
        seen = {}
        for match in re.finditer(pattern, text, re.IGNORECASE):
            first, sep, middle, last = match.groups()
            a, b, c = map(int, (first, middle, last))
            try:
                if len(first) == 4 and len(last) <= 2:
                    parsed = date(a, b, c)
                elif len(last) == 4 and len(first) <= 2:
                    if a <= 12 and b <= 12 and a != b:
                        raise ValueError
                    parsed = date(c, a, b) if b > 12 else date(c, b, a)
                else:
                    raise ValueError
            except ValueError:
                issues.append(key)
                continue
            seen[parsed] = sep.join((first, middle, last))
        if len(seen) > 1:
            issues.append(key)
        if len(seen) == 1 and key not in issues:
            fields[key] = next(iter(seen.values()))
    return fields, sorted(set(issues))
