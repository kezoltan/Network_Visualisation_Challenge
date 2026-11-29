from collections import Counter
from pathlib import Path

import libsbml


file_path = Path(__file__).resolve().parent / "MASLD_network.sbml"
document = libsbml.readSBMLFromFile(str(file_path))

if document.getModel() is not None:
    document.checkConsistency()

issue_counts = Counter()
errors = 0
warnings = 0

for index in range(document.getNumErrors()):
    issue = document.getError(index)
    severity = issue.getSeverity()

    if severity in (libsbml.LIBSBML_SEV_ERROR, libsbml.LIBSBML_SEV_FATAL):
        errors += 1
    elif severity == libsbml.LIBSBML_SEV_WARNING:
        warnings += 1

    key = (issue.getSeverityAsString(), issue.getErrorId(), issue.getShortMessage())
    issue_counts[key] += 1

for (severity_name, code, message), count in issue_counts.most_common():
    print(f"{severity_name} {code} ({count:,} occurrences) — {message}")

print(f"\nErrors: {errors:,}")
print(f"Warnings: {warnings:,}")