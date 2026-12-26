"""Sum up a battle log from the game (battle_log.jsonl, written beside the
saves in Pythonista's Documents/ashen_frontier_saves/).

    python tools/battle_log.py path/to/battle_log.jsonl [last_n]

Prints per-stage clear rates and averages, then per-hero averages (damage
dealt and taken per battle, healing, falls), then the full text report of
the last battle. The same text the game copies to the clipboard can be
made with engine.recorder.report_text.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from engine.recorder import overview_text, read_records, report_text  # noqa


def hero_averages(records):
    stats = {}
    for r in records:
        for u in r['units']:
            if u['side'] != 'hero':
                continue
            s = stats.setdefault(u['id'], {'n': 0, 'dealt': 0, 'taken': 0,
                                           'healed': 0, 'fell': 0,
                                           'crits': 0, 'turns': 0})
            s['n'] += 1
            for k in ('dealt', 'taken', 'healed', 'crits', 'turns'):
                s[k] += u[k]
            s['fell'] += u['fell_round'] is not None
    lines = ['Heroes (per battle): hero | battles | dealt | taken | healed | '
             'crit/turn | fell %']
    for hid, s in sorted(stats.items(), key=lambda kv: -kv[1]['dealt']):
        n = float(s['n'])
        lines.append('{} | {} | {:.0f} | {:.0f} | {:.0f} | {:.2f} | {:.0f}%'
                     .format(hid, s['n'], s['dealt'] / n, s['taken'] / n,
                             s['healed'] / n, s['crits'] / max(1, s['turns']),
                             100 * s['fell'] / n))
    return '\n'.join(lines)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    records = read_records(sys.argv[1])
    if len(sys.argv) > 2:
        records = records[-int(sys.argv[2]):]
    if not records:
        print('No battles in', sys.argv[1])
        return
    print(overview_text(records))
    print()
    print(hero_averages(records))
    print()
    print(report_text(records[-1:]))


if __name__ == '__main__':
    main()
