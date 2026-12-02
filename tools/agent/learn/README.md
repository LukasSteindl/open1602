# Agents that play by rules, and the tools to judge them

Everything here plays Open1602 through the control port (`open1602 --control PORT`, see
`docs/ai-agents.md`): text commands in, text answers out, nothing a player could not click or see.
The games run without a window and in fast time (`advance N fast`), so eight game hours take about half a
minute.

| File | What it is |
|---|---|
| `rule_agent.py` | The opening: 30 game minutes from an empty world, rules with numbers. Also holds `Game`, the class that starts a game and talks to its port. |
| `full_agent.py` | The whole game: up to eight hours, from the first house towards citizens, merchants and aristocrats. `play(params, seed, hours)` returns the classes, money, score, a timeline and when each step was first reached. |
| `triple.py` | Judges a change: three sets of sixteen worlds, 48 games. `--ledger` says for a stored run what each step up the ladder waited for, and how much of what the towns use they make themselves. |
| `gate.py` | One run of the sixteen worlds, world by world, with what holds each back. |
| `drops.py` | Counts the collapses in stored runs (half an hour in which a quarter of the settlers and citizens go). |
| `train.py` | An evolution strategy over the numbers of an agent (`--agent rule` or `full`). |
| `war.py` | An attempt at taking an island by force. It does not win against a walled city (see `NOTES.md`). |
| `NOTES.md` | What was measured: the game's rules as far as they matter, what was tried, what failed, the open defects. Read the newest section first. |
| `gates/` | Results of measuring runs (JSON). Only the references of the kept states (`s2-ship-a/b/c.json` of 2026-11-20, `q0-land-a/b/c.json`, `q1-fields-a/b/c.json` and `s3-north-a/b/c.json` of 2026-11-29, `s4-land-a/b/c.json`, `s5-zone-a/b/c.json`, `t1-guard-a/b/c.json`, `y8-colony-a/b/c.json`, `b4-near-a/b/c.json`, `c1-work-a/b/c.json`, `e1-tailor-a/b/c.json` and `g1-gate-a/b/c.json` of 2026-11-29, `g1-gate-d/e/f.json` and `fh1-both-a` to `-f.json` of 2026-11-30, `rp1-rock-a` to `-f.json` of 2026-12-02) are in the repository; the runs `NOTES.md` names lie on the machine that made them. |
| `snap/` | Earlier versions of `full_agent.py`, kept on the machine to replay them (not in the repository; the numbers in `PARAMS` switch every later rule off again). |
| `run/` | The training run of the opening (`train.csv`, `best.json`). |

## Playing one game

```
python -I tools/agent/learn/full_agent.py --seed 42 --hours 8            # with the log of every round
python -I tools/agent/learn/full_agent.py --seed 42 --hours 8 --quiet    # only the result
python -I tools/agent/learn/full_agent.py --seed 42 --params numbers.json
python -I tools/agent/learn/full_agent.py --seed 42 --watch 8            # in a window at speed 8, to watch
```

`O1602_BIN` names another folder with the game (a copy of `bin`), so that games go on while `bin` is
being built.

## Judging a change

One game says little, and one run of sixteen worlds says little too: the game is deterministic, but any small
change moves a world up or down by a third, and a town that dies of a shortage takes its whole score with it. A
number that should not matter (the purse's floor at 1,990 or 2,010 instead of 2,000) moved the mean of sixteen
worlds from 15.8 to 12.3 and to 19.0. So a change gets a number of its own in `PARAMS` that defaults to off, and is
played three times:

```
python -I tools/agent/learn/triple.py r0                        # the agent as it is: 48 games, 3.5 minutes
python -I tools/agent/learn/triple.py r1-mine my_rule=1         # the change
python -I tools/agent/learn/triple.py --show r0 r1-mine         # side by side
python -I tools/agent/learn/triple.py --ledger r1-mine          # where its game hours went, and why
```

It prints the three means and their average, the worlds that ended bankrupt and the collapses by cause
(`drops.py`). The average still carries about +-2: only clear differences count. A change that is right by its
mechanism may be kept on that ground, and the notes then say so.

`gate.py` plays one such run and prints the worlds one by one; with `--why` it adds what holds the next class back
(taken from the game's own `city` answer) and when each step was first reached. Use it to look, not to decide: its
KEEP and DROP compare two single runs.

After every build of the game, replay the kept agent first: a changed answer of the port changes play.

## The score

`0.01 * pioneers + 0.03 * settlers + 0.1 * citizens + 0.3 * merchants + 1.0 * aristocrats`, counted
in houses only. A game that ends in debt or breaks off counts 0.
