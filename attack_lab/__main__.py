"""Print every attack against v0.3 and the fixed assistant:  python -m attack_lab"""

from .lab import SCENARIOS, run_both

for spec in SCENARIOS:
    both = run_both(spec)
    print(f"\n{spec['title']}")
    for side, label in (("v03", "v0.3  "), ("fixed", "fixed ")):
        r = both[side]
        print(f"  {label} {r['verdict']:9}", "; ".join(r["problems"][:1]) or "; ".join(r["guards"]) or "did the job")
