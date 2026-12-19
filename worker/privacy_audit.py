"""Run the privacy audit and write ../docs/privacy_audit_report.md.

    python privacy_audit.py
Exit code 0 = all checks pass.
"""
import sys
from pathlib import Path

from safesight_worker.audit import run_all, write_report

results = run_all()
for name, ok, detail in results:
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + ("" if ok else f"\n       -> {detail}"))
out = Path(__file__).resolve().parent.parent / "docs" / "privacy_audit_report.md"
all_ok = write_report(results, out)
print(f"\nReport written to {out}")
sys.exit(0 if all_ok else 1)
