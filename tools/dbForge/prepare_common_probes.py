"""Print read-only official scenario queries for interactive dbForge evaluation.
Does not connect to PostgreSQL, execute SQL or change repository files.
"""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def queries(text):
    # Current repository probes have no semicolons inside strings or comments.
    text = re.sub(r'^\s*--[^\n]*', '', text, flags=re.M)
    for stmt in text.split(';'):
        stmt = stmt.strip()
        if not stmt:
            continue
        explain = re.match(r'EXPLAIN\s*\(ANALYZE,\s*BUFFERS,\s*FORMAT JSON\)\s*', stmt, re.I)
        if explain:
            stmt = stmt[explain.end():].strip()
        if re.match(r'^SELECT\b', stmt, re.I):
            yield ('PROFILE' if explain else 'SQL EDITOR', stmt + ';')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scenario', choices=[f's{i:02}' for i in range(1,9)])
    args = p.parse_args()
    matches = list((ROOT / 'database' / 'scenarios').glob(args.scenario + '_*/probe.sql'))
    if len(matches) != 1:
        p.error('Expected exactly one matching probe.sql')
    print('-- Source:', matches[0].relative_to(ROOT))
    for i, (mode, sql) in enumerate(queries(matches[0].read_text(encoding='utf-8-sig')),1):
        print(f'\n-- {i}: {mode}\n{sql}')
    if args.scenario == 's02':
        print('\n-- The INSERT/ROLLBACK portion is deliberately excluded: use the official probe only if write-overhead evidence is needed; it belongs to Experiment 2.')

if __name__ == '__main__':
    main()
