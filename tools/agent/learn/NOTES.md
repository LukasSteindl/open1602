# Notes for the next agent

(Each agent adds its own section; do not rewrite the others.)

## War (war.py: conquer an island for its gold) - measured on the late savegame, island 5 "Keln" (player 3)

What was measured, all from a fresh `--load` of the save, windowless, never saved:

- **War with one computer does not bring in the others.** 20 game minutes at war with player 3 (no fighting) against
  20 minutes of peace: players 1 and 2 stayed at "peace signed, trade signed", their mood moved the same as in peace.
  Player 3 lost its trade treaty (`diplomacy 3 peace cancel` also cancels trade), its mood went from 4 to -56
  and later -116. Its ships raid ours: 24 -> 22 ships in 14 game minutes (the ones near its islands). Income did not
  change measurably (balance 465 -> about 0..60 per minute in both runs, money 54.9k -> 55.2k at war vs 51.9k at peace:
  the downward drift is the save's own, not the war's).
- **At peace nothing happens to soldiers landed on a foreign island.** 8 units stood 170 s on Keln's beach, untouched.
  Landing alone starts no war; the first `units-attack`/`diplomacy N peace cancel` does. Stage first, declare after.
- **Ships do not break a computer's Kontor.** 4 armed ships (8 cannons each) ordered `attack SHIP 5 27 15` after the war
  declaration sat at the pier 6 tiles away for about 100 s unharmed (the computer reacts late), then were shot to pieces
  one by one (224 hp per 5 s each = the hit of a cannoneer, from the walled harbour) and all four were sunk by 210 s. The
  Kontor letter `k` never changed. `attack SHIP ISLAND X Y` on a tile inland (market 13,17) is answered "attacking" and
  the ship does not move: out of its range. Do not send ships against a walled computer harbour.
- **A computer city is guarded by a stone tower beside each market, and the tower is what kills.** In the map it is a lone
  `w` that has no other `w` in 8 tiles and no sea within 2 (Keln: 16,17, beside the market). Units that walk into the
  7.5-tile circle around it lose 130-160 hp/s together (a 640 hp swordsman in 4 s). 12 units (3+1+1 swordsmen,
  7 cannoneers, mixed) sent at it from the north beach (landing 18,5 on a 40x40 island, walk 11 tiles) destroyed it at
  game second 24 (the letter turned `x`), losing 7 of 12; the other 5 died by second 45 to what is left of the
  garrison (about 85 hp/s), and the AI put a new `w` on the tile 6 s later. Swordsmen run ahead and die first;
  cannoneers stop about 6-7 tiles from their target and shoot.
- **Walls**: Keln's coast is ringed by `w` (stone walls). `units-land` ignores them: units appear on the nearest walkable
  cell within 6 tiles of the ship, inside the wall. A beach pocket cut off by `w` (SW pocket at 5,34) leaves units
  standing: `units-attack` is answered "ordered" and nobody moves. Check with `units` after 3 s ("on the move").
- **No Kontor can be founded on an island fully inside a computer's circle**: `kontor-sites SHIP 5` lists 0 sites
  everywhere (checked NW and S coasts). So there is no foothold and no `threats` view of enemy soldiers before the
  conquest; the mine can only follow it. `claim` (Kontor + mine) is therefore untested on the real target.
- **Boarding** (`board SHIP ID...`) is always answered "ordered". A unit boards only when it is within 9 cells
  (4.5 tiles) of the ship (soldiers.cpp kBoardRange) or when a walkable way leads there; otherwise it stands. The
  ship's cargo is the only proof (`muster()` checks it). In the save 40 units existed, 12 could be boarded (8 already aboard,
  4 more standing within 4.5 tiles of the berth). The rest stood boxed in by a fisher's hut, a river or the pier: the
  pier cells 13,24-26 are reachable only from the water. `units-land` puts units on the pier, `board` takes them back.
  Plan the castle next to a pier and leave a road to the pier's land end.
- **Weapons**: `recruit` is accepted without weapons and fills a castle slot (3 slots seen at Essix) that never finishes:
  the castle takes swords/muskets/cannons from the city's Kontor stock by pack donkey. Essix had none, so 0 of 3 recruits
  trained in 200 s and further recruits were refused. Recruits cost ~8.8 gold per minute each in the military budget at once.
- **A ship needs 4.5 tiles**: `ship-move SHIP X Y` toward a land tile answers "is land: sailing to the sea tile nearest to
  it, A,B" and the ship goes there; the answer's tile is the right way to find a berth next to a beach. Inside a bay
  or a harbour basin it picks the nearest *reachable* sea, far away (Drisden's south bay: 17 tiles).
- **Mine mechanics work** (checked with an ore mine on own island 12): `build ore_mine ISLAND auto DX DY` near the
  deposit (a plain `build ... DX DY` on the deposit tile is refused: "no rock face"), the answer says "built 1 of 1" and
  lays a road; ore appeared in the Kontor after 150 s and 10 t after 10 minutes. `gold_mine` is in `buildings`
  (1000 gold, 10 t tools, 20 t wood, 5 t bricks) and works the same on a gold deposit.

### What force would be needed (honest estimate)

Not reached with the save's 40 units, of which only 12 can be carried. The tower alone costs about 3,400 hp (7 units of
this mix) and is rebuilt in seconds, so it must be taken together with the garrison in one push. The garrison does 85+ hp/s
on top. Computers keep an army of 1.5 x (x1.25 on difficulty 1) the strongest human army, split over their cities, so
the defenders grow with ours. My guess: 30-40 units landed in one stack (cannoneers first to the tower, swordsmen behind
them), i.e. 10-14 three-hold ships, plus a way to bring reinforcements within a minute. Unmeasured.

### Port problems (exact command and answer)

1. `attack 54 5 1 1` (a sea tile) and `attack 54 5 10 20` (free land) answer "attacking: the ship sails there and fires
   once in range"; `units-attack 5 10 20 99999` answers the generic "refused (unknown units, not yours, or no target
   there)" for every tile. There is no "no building at that tile" for empty ground, so the port cannot tell whether a
   tile holds a building. The `map` letters are the only guide (`b` = beach or any other foreign building, `w` = river
   or wall or tower).
2. `board 54 57 68` after `units-go` -> "board: ordered", nothing happens, no reason given (see Boarding above).
3. `events` -> "no new events" and `advance` does not stop while ships (51, 56, 37) are sunk by the shore guns; the loss
   of a ship with its soldiers is silent. Only `ships` shows it is gone.
4. `recruit 18 37 26 swordsman 2` -> "2 of 2 swordsman recruited" although the city has no swords; no command lists the
   castle's slots/queue, cancels a slot, or shows its weapon stock.
5. `diplomacy 3 peace cancel` also cancels the trade treaty ("peace none, trade none"); there is no way to end only the peace.
6. `ship-move 54 236 108` (a sea tile inside island 17's rectangle, a closed bay) -> "is land (island 17): sailing to the sea
   tile nearest to it, 219,91", 17 tiles away.
7. No command lists foreign soldiers, towers or a building's health on an island where we have no city; there is no way to
   see a garrison or whether shelling hurts a Kontor. (`threats` only covers islands with a city of ours.)
8. `screenshot ISLAND X Y` is written only "with the next frame" and showed neither units nor the camera spot asked for
   in a windowless game; not usable for scouting.
9. `unload SHIP all` at a full Kontor unloads only what fits ("unloaded 5.0 t of wood (15.0 t stay on board: Kontor room
   or money)"), so a ship's holds cannot always be emptied for soldiers.

### How to call it

```python
from war import conquer, claim, prepare, gather, muster
steps = prepare(g, home_island)          # open steps with costs; do one per round
res = conquer(g, 5)                      # {ok, reason, game_s, units_start, units_lost, ships_lost, destroyed, notes}
if res["ok"]:
    claim(g, 5, ship_with_tools_wood_gold)   # Kontor next to the deposit, then the gold mine
```

CLI: `python -I tools/agent/learn/war.py --island 5` (on the savegame copy), `--no-war` only reads the island.

### War, follow-up: cheaper ways to gold (measured on the same save)

- **Kontors on shared islands work** (`kontor-sites 1 N` with a ship lying there, then `found 1 N X Y`, cost 100 gold,
  3 t tools, 6 t wood; the new city gets 30 t room per good and starts with food/tools/wood stock):
  natives-only islands 0 (12 sites, found at 17,5) and 3 (5 sites, found at 14,6); islands with a computer city:
  13 (1 site, 36,8), 15 (1, 21,4), 16 (4, 44,53), 10 (6, 43,36), 14 (16 sites incl. 7,27), all outside the owner's
  territory. Islands 8, 7 (and 19 from the four coast points tried) listed none. Our own territory around a Kontor is
  small (about 2 tiles of `:`); a marketplace (200 gold, 4 t tools, 10 t wood) widens it by about 8 tiles
  (island 14: market at 6,15 turned rows 12-16 to `:`).
- **A mine on a shared island is refused when the deposit lies in the other city's ground.** Island 14, ore 14,23:
  `build ore_mine 14 14 23 0` -> "refused: another player's city x1 (14,23)" (also 13,21 / 14,22 / 13,23 / 15,22);
  tiles in our own ground: "refused: no rock face". Islands 10, 13, 15, 16: the nearest Kontor site is 7-22 tiles
  from the deposit and `build ore_mine I auto DX DY` -> "no free place for ore_mine within 8 tiles of that tile";
  `find-site marketplace` near the Kontor found 0 places on island 10. So ore/gold on an island that has a computer
  city is mineable only if the deposit is outside that city's ground and a market can stand near it. Natives
  islands 0, 3, 6, 7, 8: `islands` lists no deposit there at all in this save (no gold to test), so "gold on the
  natives' island can simply be mined" is untested; the Kontor part is proven.
- **Weak colonies are not weak.** `conquer` on island 8 (Karlsrohe, no lone `w`): 12 units landed on three beaches,
  none could move: forest (`t`) and rivers/walls (`w`) hold them where `units-land` puts them (units-go/units-attack
  answer "ordered", nobody moves). 0 lost, 0 destroyed. Island 13: every beach lies on a lagoon/bay deeper than 6
  tiles from the sea outside the rectangle; no landing. Island 10 (Frenkfurt): one beach landed, units stood.
  Islands 6 (Erford) and 7 (Adfael) each have a lone `w` tower (25,20 / 17,16), like Keln.
- **How Keln really fell**: the real-time agent's logs do not contain the assault: "KELN TAKEN by the user (no city of
  White left there)" (reviews.md, game ~42:50) after "WAR with White now ... started by the user in the game" (~42:15),
  i.e. a human played it in about 35 game minutes with what the logs list: ship 24 with 3 swordsmen, ship 36 with 3
  cannoneers, recruits stuck without swords. Tower approach tried here: 5 cannoneers alone against the market from
  the beach: all dead in 25 s, cannoneers stop 6-7 tiles away, inside the tower's 7.5 tiles (no out-ranging).
- **Port**: `ship-move SHIP X Y` treats every tile inside an island's rectangle as land, also open sea in bays, and
  redirects the ship to the nearest tile outside (island 13: beach 28,34 -> sea 134,312, 24 tiles away; island 17: 236,108
  -> 219,91). Only `ship-move SHIP city I C` gets a ship into a harbour. Landing is then limited to what lies within 6
  tiles of the rectangle edge.

## Full game from an empty world (full_agent.py, stage 1 and 2) - what the game does, measured

Port facts and traps (exact answers in the report of the agent that wrote this):

- **`sites NAME I MAX` shows at most about 24 places** (`sites forester 17 100` answers `error: sites NAME ISLAND [MAX]`),
  the best by the game's own score, and those are mostly the places far from the town. Filter them yourself
  (distance to a market, own map) or ask `find-site NAME I X Y R` around each market. `sites` works on a discovered
  island before there is a city (all `no-road`); `sites quarry`/`stonemason` answer 0 places there.
- **`build NAME I auto X Y` builds on the free place nearest to X Y within 8 tiles, not at X Y.** A fisher asked for at
  a site you checked came out on a beach tile no road can reach (`road: no way found`), a stonemason went to a spot
  10 tiles from the quarry. Where a `sites` row says `road` (a road touches it) build exactly there: `build NAME I X Y`.
  A fisher needs a land tile beside it that takes a road: check the map, build exactly, lay `road I x1 y1 x2 y2`.
- **Fishing grounds**: the water score of `sites fishers_hut` counts lakes and sea without shoals. `alerts` says
  `fishers_hut at X,Y: N fish-ground tiles in reach` (N < 8: nothing to catch); pull those down.
- **Quarry**: the stonemason's worker walks over the quarry's tiles (logistics.cpp, "works the quarry's tiles as ripe
  fields") inside the stonemason's radius 7 and needs walkable free land from the stonemason to the quarry. A quarry
  that houses have closed in (auto puts it nearest the market) never gives a brick. Pick a quarry site with free land
  around it, build the stonemason next to it at once, check a path over free land on the map. `alerts` says nothing.
- **`economy` has no stone**; bricks show up only when the stonemason works. `production` omits the quarry.
- **Houses eat the meadow**: `build house auto` fills every free tile; sheep farms fell from 70 % to 5 % within 30
  minutes. Place houses yourself from `house-sites I 60` (`x y distance-to-market`), 4 tiles away from any farm.
  `[FULL] ... nobody collects` on a sheep farm or weaving hut means no market within about 9 tiles of it.
- **Wood is spent by rises before you can save it** (3 t each as soon as it arrives): a market (10 t) is hard to pay
  when a town of 100 settlers grows. I tried a wood reserve on the idle ship (`load`/`unload`): no clear gain.
- **A founding costs the opening time.** Looking at five islands cost 8 minutes of game time and the town of a
  1-hour game had 1 resident at minute 13; take the first island that scores well (ship speed about 1.5 tiles/s,
  50 tiles = 35 s). `kontor-sites` lists only the 15 sites nearest the ship: sail to the best listed one (its world
  position is in the row) and ask again until the best site is `ok`. `ship-move SHIP X Y` to a tile in a bay answered
  `... is land: sailing to the sea tile nearest to it` and the ship stayed where it was.
- **A Kontor reveals the crops of its island at once**; other islands need `explore SHIP` (100 s with the ship there).
- **Natives barter**: at a natives' Kontor `load SHIP spices 5` answers `nothing moved` until you `unload SHIP cloth 8`
  there; then 17 t of spices came for 8 t of cloth (`cities I C` shows "sells: spices 22 t at 0; buys: alcohol up to
  10 t at 0; cloth up to 10 t at 0"). Computer players' Kontors sold nothing in the first 40 minutes.
- `cities` lists every player's cities, yours say `owner 0 (you)`. Class counts are in `cities I C`
  (`pioneers: 97 inhabitants, satisfaction ...`). A satisfaction of 45 with `cloth 33%` makes the settlers leave.
- The game is deterministic: same seed, same orders, same result. Any tiny change of a rule moves a 1-hour result by
  +-100 residents on a seed, so judge a change on all three seeds and do not trust one run.

Agent facts (seeds 42, 7, 1602, difficulty 1):

- Home island choice by the map: free land, forest and meadow windows reachable from the Kontor, rock for a quarry.
  Seed 7's two nearest islands, 10 (4 rock tiles) and 17, play very differently; seed 1602's nearest big island has no
  rock at all, island 17 (111 tiles away) has meadow for only a few farms.
- 1-hour results of the agent as left: 130 to 260 settlers+ of which none reaches 300 on all seeds (see report).
  The binding limits were, in this order: wood (forest near the markets used up by minute 30), meadow for 2 full
  sheep farms (cloth), fishing grounds, then money (tools bought at 90 cost 150 to 250 gold a minute).

Results of full_agent.py as left (defaults, seeds 42 / 7 / 1602, 8 game hours, windowless, 90-135 s real each):

- Settlers+ at 1:00: 200 / 146 / 150, at 2:30: 420 / 305 / 139, final 517 / 103 / 324 settlers (+16 citizens on 1602, who
  had 223 citizens at 5:00). Money never below 0, balance at the end +16 / -2 / +47. No merchants anywhere.
- The biggest single lever found: from 3000 gold the Kontor asks the free trader for wood, tools, cloth and food at high
  prices (`rich_at`). Seed 1602 went from 163 to 791 settlers in one variant (12000 gold limit) because the trader
  then brought cloth and food that the island could not make. The trader sells what the computer players bring.
- Regression method that worked: keep a snapshot, the game is deterministic, put every new rule behind a parameter
  and compare the 1:00 numbers of all three seeds (`run3.py HOURS [PARAMS_JSON]`, `FA=module` for a snapshot).
- `advance N fast` stops at a fire/plague message with 0 s progress when the same message is pending: use `nostop`.

### Gates of the citizens task (8 worlds, 8 game hours; full_agent.py, snap_kept.py = the kept file)

- **The "stall" is a bankruptcy.** `advance` answers `error: the game is not running (menu, loading or a video)` for good once
  money has fallen to about -500..-1250 with the settlers gone (seed 7 on bin-v2: 6:00 219 settlers, money 80, balance +10;
  6:30 0 settlers, money -1248, balance -135; `state` and `events` answer the same error). It is the game over after the
  Crown's help, not a hang of the port or a pending fire message. Resume/pause do not bring the game back.
- With bin-v2 the same agent is much less stable than with the old build (mean 2.62, six of eight worlds end in
  bankruptcy with defaults); the collapse comes with stage 1 alone (luxury chains, fire stations off: 3 of 8 still end so).
  What disappears first is cloth (supplied 0 %), then the settlers, then the taxes while the running costs stay.
- Tried and DROPPED against gates/v2-base.json: idle_demolish=1 (mean 2.62 -> 4.65, but three worlds lost: verdict DROP by
  the rule), stage-2 features off (mean 1.63, two worlds lost). Not gated for lack of time: cloth_gate, chain_fix,
  buy_luxury (all in the file as parameters, default 0).

## State after the night of 2026-11-19/20 (written by the session lead; read this first)

Goal: aristocrats after 8 game hours. Reached: settlers only. No world has citizens yet.

What is measured (16 worlds, 8 game hours, `gate.py`, build of 2026-11-20 00:00 with the port fixes):

| version of full_agent.py | mean score | bankrupt worlds | file |
|---|---|---|---|
| reference (fisher thresholds matched to the new site score) | 8.17 | 2 | gates/b0.json |
| + quarry rule that lets the game confirm the stonemason's place | 9.02 | 3 | gates/b1-stone.json |
| + workshop before more plantations, field land >= 22, replanting | 9.78 | 3 | gates/b2-chains.json |

The old Jev driver (tools/agent/jev_driver.py, local decision model, unchanged, speed 8): 28 pioneers, a town in
debt, 30 pioneers after 8 hours on seeds 42, 7, 1602. Not a base to build on without its coach.

How to work on full_agent.py (learned the hard way):

- The game is deterministic on one build, but a change of the port's answers changes play: after the fisher score
  was corrected, the same agent fell from 11.0 to 4.6 because its threshold (`f[2] >= 22`) no longer matched.
  After every engine build, replay the last kept version before judging anything.
- Judge by the mean over 16 worlds and the number of bankrupt worlds. A rule "at most two worlds may lose" throws
  away real gains: single worlds swing by a third on any change.
- "error: the game is not running (menu, loading or a video)" in the middle of a game is the game over screen after
  a bankruptcy, not a hang. full_agent.py ends the game with note "bankrupt at H:MM".
- The free trader fills four buy orders at most and brings little: 8 t of alcohol in 30 minutes, no bricks in an
  hour. Bricks, alcohol, tobacco goods and spices must be made or shipped.

Open defects, in the order they block citizens (each seen in the game's own output):

1. Public buildings find no place in a dense town: `build tavern 17 auto 51 36 -> error: none of the 8 best places
   can be reached by a road within 20 tiles`, `build school ... -> no free place for school within 8 tiles`. On seed
   13 at 7:00, 152 of 225 houses lack a tavern, 96 a school, with 54,000 gold and 140 t of bricks in store. Reserve
   the places before houses fill the land, or pull down two houses for one.
2. Sugar: `build-many sugarcane_field 17 28 39 33 44 -> built 0 of 36, refused: terrain x36` and a rum distillery
   with `no sugar delivered`. Find out what the terrain refusal means for sugarcane (tobacco fields work beside it).
3. Spices on a north island and alcohol/tobacco on a south island need a second island: the agent has no colonies
   and no ship route. Barter with natives brings 10 to 20 t of spices a trip, not a supply.
4. Three to four of 16 worlds die or never start (seeds 5, 77, 500, 4242): opening and money control.
5. Idle producers cost money all game (fishers without fish, sheep farms without meadow).

Gold (for jewellery, needed by aristocrats): a Kontor can be founded on a natives' island and on a shared island
outside the owner's ground; conquest of a computer's walled city failed with 12 units (see the War section).
Claiming a free gold island early is the cheap way where one exists (seed 42: island 5, seed 1602: island 8).

Addendum 01:30: full_agent.py as left plays exactly the kept state (gates/final-2026-11-20.json = gates/b2-chains.json,
mean 9.78). Two more things were tried and are NOT in the default play:

- `make_room=1` (in the file, default 0): when the game finds no free place for a tavern or school, a rectangle of
  houses beside a road is pulled down and the building put there. On seed 13 it brought the houses lacking tavern
  or school from 176 of 225 down to 13 of 215. In the gate it lost (9.38 against 9.78, seed 7 bankrupt): public
  buildings cost 15 to 30 gold a minute each and pay only once citizens come. Switch it on together with the supply
  of alcohol, tobacco goods and spices, not before.
- Clearing trees before planting fields, plantation places counted with forest as field land, and no houses within
  4 tiles of a plantation (snap/b3_room_fields_dropped.py): mean 7.53, two more bankrupt worlds. More plantations at
  35 gold a minute sank towns that could not pay them. `refused: terrain x36` for fields was not trees alone: on
  seed 13 the plantation's whole field area was houses and roads.

So the next step is not another building rule but the money: a town must know what a plantation costs and earns
before it builds one (the planner has the numbers), and switch off or pull down what does not work.

## 2026-11-20 morning: first citizens (rise bundle, now the default) - read this before the section above

Kept state: `full_agent.py` with `rise=1` (default), gate `gates/e0-rise-default.json`: mean score 14.56 (before 9.78),
1 of 16 worlds bankrupt (before 3), citizens on 7 of 16 worlds (1,349 in all), no merchants yet. Snapshot
`snap/rise_2026-11-20.py`; the state before it is `snap/kept_2026-11-20.py`. Game copy for the gates: `O1602_BIN=D:\anno\open1602-bin-v3`
(the build with the new `city` lines; the kept agent replayed on it gave the same 9.78).

The game's rule for rising, read in `engine/sim/src/houses.cpp` and `consumption.cpp` and confirmed in play:

- A full house rises when the food supply is exactly 100 %, the NEXT class would be fully content (128), its public
  buildings reach the house and the Kontor holds the materials (citizens 2 tools, 2 wood, 6 bricks).
- A class is content when the sum of the supply levels of its goods reaches curve[tax] * share * goods / 128. At the
  normal tax that is 0.94 of 2 goods for settlers, 2.81 of 4 for citizens, 3.87 of 5 for merchants, 5.02 of 6 for
  aristocrats. At tax 64 (the lowest) it is 1.89 of 4, 2.60 of 5, 3.37 of 6. An empty class is at the normal tax.
- A good nobody asks for yet counts as fully supplied, but a house waiting to rise already asks for the next class's
  goods. So before the first citizen, tobacco goods and spices are at 0 % unless a few tons lie in the Kontor; with a
  few tons they are at 100 % (only the waiting house uses them). The same holds for cocoa before the first merchant
  and for clothes and jewellery before the first aristocrat.
- Building a castle or cathedral lowers what every class asks for, for about half an hour (satisfaction bonus).
- `city I C` now prints this: `next class citizens: would be at satisfaction 93 of 128 ...; wants 2.81 of its 4 goods
  fully supplied, now: cloth 100% alcohol 5% tobacco_goods 100% spices 0%`, and for every class `wants N of its M goods`.

What the rise bundle does (each seen to work in play):

- accepts the trade treaties the computer players offer (`diplomacy N trade accept`); their Kontors sell spices,
  tobacco goods, alcohol, cocoa, cloth (25), food (13) and buy tobacco goods (75), alcohol (60), bricks (33);
- the ship buys there what the next class or the highest class lacks, and cloth when the town runs short of it;
- asks the free trader for the goods only the next class wants (he only resells what players sell: unreliable);
- citizens, merchants and aristocrats pay tax 64, so they ask for fewer goods;
- keeps 4 t of wood for rising houses once tavern and school stand and the next class would be content;
- pulls down houses for a tavern or school that finds no free place (`make_room`, part of rise);
- a ship that cannot reach a natives' Kontor (it may lie 9 tiles inland) comes home and skips it from then on.

Tried and dropped (switches in the file, off):

- `tax_dyn=1`, the highest tax each class's supply still contents: citizens mean 28 against 84, 4 worlds bankrupt.
  The supply swings with every ship load; a tax set by the best moment leaves the class discontent in the next.
- `rise_pubs=1` (public buildings at their unlock count, paid down to 300 gold) together with `rise_buy=1` (the ship
  also buys food and bricks): 9 of 16 worlds bankrupt. Spending the gold reserve starves fishers, sheep and weavers.
  Not gated apart yet.

`gate.py --why` prints per world what holds the next class back and when each step was first reached (the result's
`marks`). On the kept state: the school comes 1.5 to 4 hours after the 100th settler (it waits for 150 settlers,
2,300 gold and bricks), five worlds have no bricks at the end, the supply by one ship is lumpy (citizens fall back),
food below 100 % blocks rising on several worlds, and three worlds never start (seeds 500, 999, 4242).

### Single changes gated against the kept state (2026-11-20, 16 worlds, 8 hours; reference 14.56, 1 bankrupt)

Every change sits behind a number in `PARAMS` that defaults to off; the replay with all of them off gives the
reference again (`gates/e2-default.json`).

| change (`--set`) | mean score | bankrupt | verdict and what was seen |
|---|---|---|---|
| `pub_scale=1.0` (tavern, school at their unlock count) | 9.93 | 5 | drop: their running costs come before citizens pay |
| `rise_buy=1` (ship buys food and bricks) | 10.95 | 3 | drop |
| `rise_pubs=1` (public buildings from the gold reserve) | lower on 10 worlds | | drop: the reserve is what fishers, sheep and weavers are built from |
| `tax_dyn=1` (highest tax the supply contents) | citizens 28 against 84 | 4 | drop: the supply swings with every ship load |
| `weavers_on=1` (an empty purse does not switch off weaving huts) | 13.81 | 1 | within the noise here; it is the cause of the collapses when money is tight (seed 42 with `pub_scale=1.0`: huts off at 4:26, 70 t of wool piled up, cloth gone at 6:00, bankrupt) |
| `weavers_on=1 trade_sync=1` (refused buy orders asked again) | 8.98 | 5 | drop: the orders that now stand cost more gold than the town has |
| `weavers_on=1 cloth_ship=12` (ship keeps 12 minutes of cloth) | 13.01 | 2 | drop |
| `weavers_on=1 save_up=1` (no houses while a key building waits for wood) | 8.05 | 6 | drop: fewer houses, fewer taxes; one world broke after 59 minutes |
| `weavers_on=1 max_houses=80` | 10.97 | 3 | drop: a small town does not pay its fixed costs |
| `weavers_on=1 open_fix=1` (Kontor only where sea is near; sail up to it to unload) | 14.11 | 1 | no world lower, seed 500 plays now: keep |
| `barter_every=601`, `houses_first_until=13` | 14.56 | 1 | no effect at all (the numbers do not bind): no measure of the noise |

What these say together: money decides. A town lives on the taxes of many houses, the houses on wood and cloth.
Whatever slows the early houses or adds running costs before the next class pays ends in bankruptcy. Findings on the
money side, each read in the engine and seen in play:

- The Kontor pays its own bid to the free trader, and he sells as soon as the bid is above his cost, which is half
  the base price or less (`trader.cpp`). The agent bids the full base price (wood 30, cloth 50, food 26): twice what
  is needed. `bid_pct` sets the bids in percent of the base price.
- A felled forest tile grows again by itself (13 minutes), and planting forest there is refused ("terrain"). The
  foresters go bare because houses are built on the felled land. `forest_keep=1` keeps houses out of their reach.
- Taxes are linear in the rate (`tax_income`): citizens at tax 64 pay half.
- Computer players sell wood at 15, food at 13, cloth at 25, bricks at 22 a ton to a ship with a trade treaty.
- A natives' village takes 10 t of cloth and of alcohol and uses about 0.2 t a minute: one barter trip an hour.
- `kontor-sites` offers beaches that no sea touches (an inland shore): a Kontor there cannot be reached by ship
  (seed 500). The port should not list them.

### Later on 2026-11-20: faster games, how noisy a gate is, why towns die

**Games are four times faster.** Measured: of the real time of a game, 30 % was the game running ahead and the rest
waiting, not computing. Every command had to wait for the next frame, and a frame without a window still drew the
whole picture in software (19 ms); and Python's timed `connect` waits for the next tick of the Windows timer (15 ms).
Now a game started with SDL's dummy video driver draws nothing unless a screenshot is asked for, is not held back to a
screen refresh, and waits up to 40 ms for the next command instead of spinning; `Game.ctl` connects without a
timeout. A question costs 0.3 ms instead of 19 to 45. Every command still gets a frame of its own (an order is
carried out before the next command is read: a first try that skipped the frame changed play). Check: the kept agent
gives 15.78 again, 15 of 16 worlds end the same (seed 999 wavers by minutes with or without the change). A gate of 16
worlds over 8 hours: 71 s instead of about 300 s. Game copy with it: `O1602_BIN=D:\anno\open1602-bin-v4`.

What is left: a game holds 1.4 GB, so 16 run at once on 32 threads (61 GB, most of it taken by other programs).
A GPU would not help: nothing is drawn, and the game's logic is a chain of small dependent steps, not one sum over
many independent items.

**One gate is noise.** Changing the purse's floor from 2,000 to 1,990 or 2,010 (a change that should not matter)
gives means of 12.3 and 19.0 against 15.8. One run of 16 worlds is good to about +-3 points. All single gates above
between 11 and 19 say nothing; only the clear ones stand (rise: citizens on 7 worlds against none; `forest_keep`,
`save_up`, `rise_pubs`: 6 to 9 worlds bankrupt). `triple.py` runs a configuration three
times with the floor jittered (48 games, 3.5 minutes) and counts dead worlds and collapses (`drops.py`: half an hour
in which settlers and citizens fall by a quarter).

| configuration (three runs each) | mean | dead of 48 | collapses (cloth) | citizens |
|---|---|---|---|---|
| kept state (tax 96, open_fix, weavers_on) | 15.68 | 7 | 63 (37) | 4,082 |
| `barter_fix=1` | 13.67 | 10 | 50 (25) | 2,524 |
| `barter_fix=1 cloth_buy=40` (standing cloth order at the free trader) | 10.02 | 18 | 66 (39) | 2,487 |
| the same with `cloth_ship=15` | 12.66 | 15 | 58 (30) | 2,471, and the first 42 merchants |

**Why towns die.** All seven dead worlds of the kept state went the same way: cloth runs out (often with thousands
of gold in the purse), the settlers fall back to pioneers within half an hour, taxes halve while the running costs
stay, and the purse sinks by 20 to 190 a minute to the bankruptcy at -1,000. The town never recovers because the
agent's cloth rules ask for settlers: with none left, no cloth is bought. Two causes of the cloth running out were
found in the logs: the barter trips to the natives carry off 10 t of cloth every ten minutes, also when the Kontor is
full of what the natives give (seed 314: 39 t of cloth gone, 360 settlers down to 160, 20,000 gold in the purse); and
the cloth in store is small against what a town uses (see the cloth order below).

Port problems seen (not fixed): `off` is accepted for taverns, schools and churches, which the game's own panel
cannot stop, and a stopped one costs nothing and still serves its houses: the port should refuse it (the agent does
not use it). `kontor-sites` lists beaches no sea touches.

More triple runs (48 games each; the kept state stands at 15.68, 7 dead, 63 collapses of which 37 by cloth):

| configuration | mean | dead of 48 | collapses (cloth) | citizens | merchants |
|---|---|---|---|---|---|
| `cloth_ship=15` (ship keeps 15 minutes of cloth, buys it for a fallen town too) | 14.63 | 9 | 56 (32) | 3,819 | 0 |
| `sheep_v2=1` | 11.03 | 14 | 53 (18) | 2,242 | 0 |
| `cloth_gate=1` (no houses while cloth is short) | 12.04 | 11 | 67 (34) | 2,732 | 0 |
| `sheep_keep=4` (no house within 4 tiles of a sheep farm) | 11.45 | 18 | 68 (38) | 2,783 | 0 |
| `sheep_keep=4 min_meadow_alert=8` | 11.92 | 17 | 71 (44) | 3,021 | 153 |

None beats the kept state; everything that takes house places away ends with more dead worlds. Where the cloth of
a town really comes from (seed 4242, read from the log): not from its sheep (one farm at 0 %, no weaver left) but
from the free trader, through a buy order of 40 t at 50 that the agent places in the first minutes, when the purse
is still above `rich_at`, and never withdraws. The trader keeps the stock near 38 t for hours; when he stays away the
stock is gone in 15 minutes (400 settlers use 2.4 t a minute), the computer players' Kontors hold no cloth either
(`load cloth 10 -> nothing moved`), and the town falls. A town of 400 settlers needs three sheep farms with 18 meadow
tiles each in reach and two weaving huts; the agent's farms stand where houses then cover the meadow.

So the next real step is a town that keeps its own cloth: the places of sheep farms (and later plantations) fixed
before the houses come, and the houses built around them, instead of rules that forbid single house places
afterwards. Until then the kept state stays as it is: `rise=1`, `tax_up=96`, `open_fix=1`, `weavers_on=1`, every
other switch off; reference `gates/f0-v4.json` (15.78) and the triple run `gates/r0-*.json`.

### The cloth order (2026-11-20, late morning): the one change of the day that cut the deaths

The two rows above with `cloth_buy=40` were misread at first. `cloth_buy` does not add an order: below a purse of
`min_money + 1500` the agent's buy loop asks for a third of the amount, so `cloth_buy=40` shrank the standing order
from 40 t to 13 t. Those rows measured a smaller store of cloth, not dear cloth. The test that followed holds the
order at a fixed level whatever the purse (`cloth_hold`, three runs each):

| cloth order held at | mean (the three runs) | dead of 48 | collapses (cloth) |
|---|---|---|---|
| 40 t (what the kept state did by accident) | 15.72 (12.3 15.8 19.1) | 6 | 63 (36) |
| 80 t | 15.16 (15.2 14.5 15.8) | 2 | 54 (25) |
| 120 t | 14.84 (14.8 14.6 15.1) | 2 | 54 (25) |

The mean is the same within the noise, but two worlds die instead of six or seven and the three runs lie within 1.3
points instead of 6.7. `cloth_hold=80` is the default now. Kept state: `rise=1`, `tax_up=96`, `open_fix=1`,
`weavers_on=1`, `cloth_hold=80`; reference triple `gates/r4-hold80-*.json`, snapshot `snap/hold80_2026-11-20.py`.

Of the defaults, `rise` rests on a clear result (citizens on 7 of 16 worlds against none), `cloth_hold` on the
deaths above, `open_fix` on seed 500 (it could not unload and now plays). `tax_up=96` and `weavers_on=1` rest on
their mechanism only: their single gates lay inside the noise. The steps of the night before (8.17, 9.02, 9.78)
lay inside it too.

The headless speed-up was also checked outside `advance ... fast`: `advance 600` at speed 8 takes 75.0 s on the old
and the new build, a running game left alone gains the same game time (85 s in 10.7 s), a screenshot is the same
file size, and an idle game uses 0.03 s of CPU in 5 s instead of 5.7 s (the old build kept a core busy drawing).

### 2026-11-20, noon: more triple runs on the kept state (15.16, 2 dead of 48, 54 collapses of which 25 by cloth)

| configuration | mean (the three runs) | dead | collapses (cloth) | citizens | merchants |
|---|---|---|---|---|---|
| `hut_near=10` (a weaving hut within 10 tiles of every farm that gives wool) | 13.67 (15.4 12.7 12.9) | 5/48 | 61 (30) | 3,299 | 0 |
| `hut_near=10 sheep_keep=4` | 13.65 (15.6 12.2 13.2) | 12/48 | 53 (35) | 2,460 | 375 |
| `hut_near=10 sheep_keep=3 min_meadow_alert=6` | 7.92 | 14/48 | 70 (42) | 576 | 0 |
| `pub_scale_up=1.0` (church at 150 citizens, bathhouse at 210) | 14.23 (14.6 12.6 15.4) | 2/48 | 57 (26) | 2,997 | 0 |
| `tools_hold=30` (tools order of 30 t at 90 whatever the purse) | 7.55 (7.1 8.1 7.5) | 7/48 | 41 (12) | 1,364 | 0 |
| `tools_hold=60` | 4.88 (3.8 5.6 5.2) | 10/48 | 57 (20) | 390 | 0 |
| `tools_hold=30 wood_hold=40` (two runs) | 7.93 | 4/32 | | 1,170 | 0 |

None is kept. What they show:

- Tools from the free trader are what a town cannot afford: a standing order of 30 t at 90 halves the score. The
  kept state asks for 10 t while the purse is below 3,500, and its towns stand at 0 to 10 t of tools most of the
  time (seen in the watched game: tools 0 at 2:30 with 5 t of wood and 70 t of bricks waiting). Tools of one's own
  (ore mine, smelter, toolmaker: `own_tools`, in the file, tried on one world only) are the way out, as the strategy
  skill says; they need 20 t of wood and 10 t of tools at once.
- Why the sheep farms give no cloth, read from `production` and `alerts`: a market cart takes wool only from a full
  store, the weaver's carrier walks 15 tiles, and the agent puts every weaving hut beside the first farm; farms
  further off fill up (8.8 t "nobody collects") and stop. With `hut_near` the wool is fetched, but then the meadow
  is what lacks: 1 to 13 of the 18 tiles a farm needs, the rest covered by houses or grown over by forest.
  Keeping houses 4 tiles away (`sheep_keep`) again costs worlds (12 dead of 48).
- The whole ladder to merchants works when the purse allows it. Seed 23 with `hut_near=10 sheep_keep=4`: citizens at
  2:08, 150 citizens at 4:58, bathhouse and church at 5:43 with 16,000 gold, merchants at 6:09, 125 merchants at
  8:00, and the aristocrats would have been at 96 of 128 at 7:30. Seed 99 once held 613 citizens with church and
  bathhouse from 4:06 and no merchant until 7:51: cocoa and alcohol at 0 % (no Kontor in reach sold them).
- The barter trips still carry cloth to the natives when the Kontor is full of spices (watched game: 63 t of spices
  in store, a trip every ten minutes). `barter_fix=1` stops that; it was measured before `cloth_hold` only.

A game to watch: `python -I tools/agent/learn/full_agent.py --seed 42 --watch 8` plays in a window at speed 8 and
writes on the screen what the town waits for (`say`). It waits when the watcher pauses and leaves the window open at
the end.

### 2026-11-20, afternoon: what a town runs out of, and fire

More triple runs on the kept state (15.16, 2 dead of 48):

| configuration | mean | dead | citizens | what it showed |
|---|---|---|---|---|
| `barter_fix=1` | 10.45 | 8/48 | 1,349 | the barter trips are where most towns get their spices or tobacco goods from; cutting them cuts the citizens |
| `own_tools=1` (first version) | 15.09 | 5/48 | 4,543 | not a test of own tools: no game ended with a toolmaker (5 had a mine, none a smelter, 17 islands have no ore in reach) |
| `food_hold=30` (food order of 30 t whatever the purse) | 7.32 (two runs) | 8/32 | 920 | a town cannot pay its food at the free trader's price |

Buying at the free trader's price only works for the little a town needs of it (cloth: 80 t held is the kept
state; tools 30 t, food 30 t and wood were each tried and each sank the towns). What a town eats and builds with it
has to make.

What stands in the way of that, each read from the game:

- **Fire.** `disasters.cpp`: with 80 pioneers or more a fire breaks out at 15 % of the city's events (every 30 to 40
  seconds), at 21 % from 120 and 31 % from 150 pioneers; below 80 pioneers and below 250 pioneers and settlers
  together there is no fire at all. The agent's towns hold 80 to 270 pioneers for hours (no tools to let them rise),
  and its fire station is the last thing a round asks for, when the wood is gone. Seed 42 at 2:27: more than twenty
  fires, no fire station, houses down from 102 to 68, markets from 5 to 0, foresters from 5 to 1, with 10,000 gold
  in the purse. `fire_first=1` and `pioneer_cap` are in the file, being measured.
- **Land.** After 90 minutes the city's ground is nearly full: seed 42 has 93 free tiles left, 175 of forest and 97
  houses. Houses, forest and meadow share what the markets' circles cover; a new market costs 10 t of wood.
- **Wool.** A market cart takes wool only from a full store, a weaver's carrier walks 15 tiles; the huts stand by
  the first farm (`hut_near` puts one by every farm that gives wool). Then the meadow lacks.
- **Forest.** It can be planted on every free tile of the city (44 of 44 tried), not where trees stand already.
  Felled forest grows back by itself; no house place is offered on tree tiles. `forest_plant=1` plants the free
  land in a forester's reach. In two single games the towns then had 354 inhabitants after an hour (240 and 156
  without), and lost their foresters and markets to fire afterwards like the others.
- **Tools.** The chain now gets as far as iron: mine by a road, smelter and toolmaker at the game's own free places
  near a market (beside the mine there is no place with a road). Seed 13: mine at 2:45, smelter at 3:00, 120 t of
  iron by 6:30, and no toolmaker, because that game's stonemason gave 4 t of bricks in all and a toolmaker needs 5.

### 2026-11-20, 13:30: the citizens phase costs more than it pays (read this before testing growth rules)

Triple runs on the kept state (15.16, 2 dead of 48):

| configuration | mean | dead | of them after citizens / never any |
|---|---|---|---|
| `fire_first=1` | 9.30 | 19/48 | 8 / 11 |
| `pioneer_cap=76` | 11.64 | 12/48 | 10 / 2 |
| `fire_first=1 pioneer_cap=76` | 6.64 | 25/48 | |
| `cloth_floor=50` (no houses while the cloth store is under half) | 10.62 | 14/48 | 9 / 5 |
| `cloth_floor=75` | 5.44 (two runs) | 15/32 | |

Worlds compared half hour by half hour with the kept state (seeds 7, 314, 13 with `fire_first=1`): up to hour 4 they
do better (20,000 gold against 2,500, the markets and foresters stand), and the fall begins with the first citizens.
Seed 314, from the log:

- 4:21: 337 inhabitants, taxes 508, running costs 165, purchases 150, 20,793 gold;
- by 6:21: 3 taverns, 3 schools, a church and a bathhouse; running costs 450, taxes 660 to 740, purchases 360 to 410
  (every rise takes 2 t of tools, bought at 120 with a full purse), 926 gold left;
- the stored spices (70 t, from barter) and tobacco goods (38 t) are used up by 369 citizens within an hour, the
  citizens fall back, the running costs stay: bankrupt at 7:45.

So a rule that makes a town grow faster brings it to this phase sooner, and many of the "worse" rows above and
before are towns that reached citizens and died of them (see the split of the dead). Two things follow: the citizens
phase has to carry itself before growth rules can be judged (`pub_pace=1`: a public building only when the balance
carries its running cost and 15 minutes of the upper classes' goods lie in store; `rich_tools`: the price offered
for tools with a full purse), and the goods of the citizens have to be made at home, which needs land: seed 314's
island (40 x 40, spices at half speed) has five plantation places left after four hours, none with more than 9 of
the 19 fields a plantation needs.

`fire_first=1` as written also kills 11 worlds before any citizen: a fire station at 15 settlers costs 15 gold a
minute when the balance is still negative, and houses wait for its wood. Fires themselves are real (20 in two hours
on seed 42 without a station); the rule needs a later start, not dropping.

### 2026-11-20, 14:00: measured on 48 different worlds from now on (the jittered triple was not independent)

The triple run with the purse's floor moved (1990, 2000, 2010) plays the same game three times on every world that
is far above the floor; its three means agree and say less than they seem to (`pub_pace=1` gave 11.2, with
`rich_tools=90` 16.9, `rich_tools=90` alone 11.8). `triple.py` now plays three sets of sixteen different worlds
(a: the sixteen the agent was built on; b and c: thirty-two it had never seen); `--jitter` is the old way. All rows
above this section were measured the old way: the clear ones stand (what killed a third of the worlds), the close
ones do not.

On the 48 worlds (mean of the three sets, dead worlds, citizens):

| configuration | mean (a b c) | dead | citizens |
|---|---|---|---|
| state kept until 13:55 (`rise=1 tax_up=96 open_fix=1 weavers_on=1 cloth_hold=80`) | 9.64 (14.5 6.6 7.8) | 8/48 | 1,872 |
| without the rise bundle (`rise=0`) | 6.98 (8.7 5.5 6.8) | 9/48 | 0 |
| `cloth_hold=0` (the cloth order as it was) | 9.90 (15.8 4.9 9.0) | 8/48 | 2,104 |
| `tax_up=64` | 6.15 (7.3 5.2 6.0) | 15/48 | 532 |
| `pub_pace=1 rich_tools=90` | 12.14 (16.9 10.4 9.1) | 4/48 | 2,884 |

What this settles: the rise bundle is real (no citizens without it); tax 96 for the upper classes is better than 64
(a third of the worlds die at 64); the held cloth order is not shown to help the score on new worlds (it halves the
cloth collapses, 15 against 32, and stays); and pacing the public buildings with tools offered at 90 is better on
each of the three sets, with half the dead. The agent was built on set a and does worse on b and c (14.5 against 6.6
and 7.8): judge by all three.

**Kept state since 13:55:** `rise=1 tax_up=96 open_fix=1 weavers_on=1 cloth_hold=80 pub_pace=1 rich_tools=90`;
reference `gates/s1-pace-tools90-{a,b,c}.json` (12.14, 4 dead of 48), snapshot `snap/pace_2026-11-20.py`.

What the 32 new worlds show (kept state before pacing, end of game):

- Ten of them end with 20,000 to 157,000 gold and no citizens, all for want of bricks (0 to 5 t): the stonemason's
  store is full (8 t) and nobody collects. Either no road touches it (`[ROAD]` alert; the agent's own road search
  finds no road nearby: `road_fix=1` lets the game lay one to the nearest market) or no market is in reach and the
  10 t of wood for one never come together (seed 10946: 156,821 gold, 1 t of wood). `ship_base=1` buys wood, bricks,
  tools and food from the computer players.
- Three never start: the Kontor stands on a beach the ship cannot come within 5 tiles of (sea within 4 tiles on
  the map, but a lake or behind a reef). `open_fix=2` sails to the place before founding and takes only one the
  game says the ship comes within 4 tiles of; all three then play (184, 309 and 391 inhabitants after two hours).

### 2026-11-20, 14:30: ship purchases kept; the stages of the agent on the same 48 worlds

On the 48 worlds, against the state with paced public buildings (12.14, 4 dead):

| configuration | mean (a b c) | dead | citizens | merchants |
|---|---|---|---|---|
| `ship_base=1 road_fix=1` | 16.20 (16.6 13.3 18.7) | 6/48 | 4,640 | 25 |
| `open_fix=2` | 10.26 (6.6 11.0 13.2) | 9/48 | 1,830 | 0 |
| `open_fix=2 ship_base=1 road_fix=1` | 15.69 (18.4 10.7 17.9) | 5/48 | 4,074 | 194 |

`ship_base=1 road_fix=1` is kept: better on the two new sets by 3 and 10 points, the same on set a. `open_fix=2` is
not kept although it does what it was built for (the three worlds that never started now play): the sums with it
are not better, and set a alone moved from 16.9 to 6.6 with it, which is the size of the chance in one set of
sixteen. It stays in the file for a later look (it delays every opening by one sail to the Kontor's place).

**Kept state since 14:15:** `rise=1 tax_up=96 open_fix=1 weavers_on=1 cloth_hold=80 pub_pace=1 rich_tools=90
ship_base=1 road_fix=1`; reference `gates/s2-ship-{a,b,c}.json` (16.20, 6 dead of 48, citizens at the end on 22
worlds, merchants on one), snapshot `snap/ship_2026-11-20.py`.

The stages of the day, each played again on the same 48 worlds (8 game hours):

| stage | mean score | worlds with citizens at the end | bankrupt | runs |
|---|---|---|---|---|
| after the first night (settlers only) | 8.36 | 1 | 8 | `h0-night` |
| + rise rules (treaties, shopping by ship, tax 64) | 8.22 | 9 | 10 | `h1-rise` |
| + tax 96, cloth order 80 t, founding fix, weavers stay on | 9.64 | 14 | 8 | `s0-kept` |
| + paced public buildings, tools offered at 90 | 12.14 | 20 | 4 | `s1-pace-tools90` |
| + ship buys wood, bricks, tools, food; road for cut-off buildings | 16.20 | 22 | 6 | `s2-ship` |

The rise rules alone did not raise the score on 48 worlds (citizens on nine worlds, but two more dead): what they
gave only showed once the towns stopped dying of their citizens.

## 2026-11-29: a ledger instead of the final score; the meadows grow over

Until here every change was judged by the score after eight hours on 48 worlds: one number a game, good to
about +-3. That says whether a change helped, never why not. Since today every game also records

- **the ledger** (`ledger` in the result): for every game second, which class the houses would rise to next and
  what that step waited for (food, a public building and why it is not built, goods, materials), and
- **the flow** (`flow` in every timeline sample): per good, the tons a minute the town makes itself (full speed
  times how busy each producer is) against the tons it uses.

`python -I tools/agent/learn/triple.py --ledger NAME` prints both for a stored run, with the times the steps of
the ladder were reached. Neither is read by a rule; the reference plays the same with them (16.20).

What the ledger of the reference (`p0-ledger`, 48 games, 384 game hours) said:

- 226 game hours were spent on the step up to citizens, and 91 of them at gates of the agent's own: the school
  or tavern waited for 15 t of luxury goods in store (43 h), for 150 settlers although the game unlocks the school
  at 100 (22 h), for a balance above its running cost (22 h, with 5,000 gold in the purse and a tavern costing 15
  a minute), for ten minutes since the last one (4 h). Each of these gates had raised the score when it came in.
- Once tavern and school stood, the goods kept the houses from rising for only about 12 hours.
- The towns made 24% of the cloth they used and 60% of the food; the rest was bought.

`pub_first=1` (the first public building of each kind when the game unlocks it) alone: tavern at 1:01 instead of
2:17 (median), citizens on 36 worlds instead of 29, but the mean fell to 11.68: the towns lost the citizens again.
Looking at single games showed why, and it was not the citizens: settlers and pioneers swing (424 settlers, then
80, then 301 ...) with the cloth in the Kontor. On seed 1602 the town had one weaving hut 0-35% busy and no
sheep farm at all from 4:00; it lived on the 80 t order of cloth until 480 settlers used 2.4 t a minute and the
store was empty in half an hour.

**The meadows grow over.** The game says it in its alert: "0 meadow tiles, 22 forest tiles in reach: animals need
open meadow". A farm placed on 32 meadow tiles at 1:00 had none at 3:00: forest grows on the town's free land, and
markets, roads and houses are built into the farm's reach. Felling the forest in reach (the demolish tool on own
forest, free of charge) took three farms from 0-4% busy to 55-80% within twelve minutes, wool from 0.08 to 4.1
t/min (seed 1602, minute 120).

On the 48 worlds (reference 16.20, 6 dead, 68 collapses, cloth made 24%):

| configuration | mean (a b c) | dead | collapses | cloth made | citizens | merchants | run |
|---|---|---|---|---|---|---|---|
| `sheep_v2=1 sheep_keep=4 hut_near=6` | 15.79 (18.3 14.2 14.9) | 10 | 52 | 37% | 4,450 | 143 | `p2-zone` |
| `meadow_clear=1` | 16.90 (18.1 17.4 15.2) | 6 | 44 | 32% | 3,908 | 264 | `p3-clear` |
| both, and `sheep_plan=1` | 19.61 (20.0 17.7 21.1) | 6 | 32 | 75% | 5,560 | 125 | `p3-clear-zone` |
| the same and `pub_first=1` | 20.60 (18.5 19.7 23.6) | 7 | 36 | 75% | 5,762 | 406 | `p4-first` |

- `meadow_clear`: every five minutes the own forest in a sheep or cattle farm's reach is felled. The game's own demolish tool does this too (its hint: "drag: roads, fields, trees; click: buildings",
  `engine/app/src/build_tool.cpp`), with the same order the port gives. Since the evening the fields of a plantation or
  grain farm in a sheep farm's reach are left standing: the map draws them with the forest's sign.
- `sheep_plan`: sheep farms by the town's use of cloth (0.6 t a minute a farm, a third more than is used, ten at
  most), a weaving hut for every two farms.
- `sheep_v2`, `sheep_keep`, `hut_near` were built and dropped on 2026-11-20 on single runs of sixteen worlds;
  together with the felling they triple the cloth the towns make.

Kept: all five. The land rules are better on all three sets (+3.4, +4.4, +2.4) and by their mechanism (cloth made,
collapses halved). `pub_first` on top is inside the noise by the mean (-1.5, +2.0, +2.5) and is kept for the
ladder: church on 15 worlds instead of 6, bathhouse on 10 instead of 4, merchants on 3 (406 people) instead of 2.

**Kept state:** `rise=1 tax_up=96 open_fix=1 weavers_on=1 cloth_hold=80 pub_pace=1 rich_tools=90 ship_base=1
road_fix=1 meadow_clear=1 sheep_plan=1 sheep_v2=1 sheep_keep=4 hut_near=6 pub_first=1`; reference
`gates/q0-land-{a,b,c}.json` (20.60, 7 dead of 48, citizens at the end on 28 worlds, merchants on three), snapshot
`snap/land_2026-11-29.py`. No aristocrats on any world yet.

What the ledger of the kept state says next (`q0-land`): of 190 game hours before citizens, 50 wait for the 6 t of
bricks of the first tavern, 19 for food, 13 for the school's wood, 12 for a chapel; before merchants the second
school and tavern wait at the balance gate (27 h), and 11 h pass with no place for a house below 150 citizens.

Also measured that day:

- The simulation alone (`o1602-tool bench`, four players, all computers, only as a measure of time): 27 s and 34
  MB for eight game hours; a game of the agent takes about 59 s and 1.4 GB. A lean runner would give a factor of
  two to four, not more: half the time is the computer players' thinking.
- Four computer players in eight hours on seed 42 (bench, outside any scored game): the best has 575 merchants and
  200 aristocrats in 46 houses with a colony, the second 750 merchants and 100 aristocrats, the third stays at
  citizens, the fourth fails. They are given money whenever their purse falls below 3,791 gold, so this is a
  yardstick for the ladder fitting into eight hours, not a target. Their build order is not read (Lukas,
  2026-11-29: the agent's plan comes from the rules and the game data, not from the computer players' code).

### 2026-11-29, evening: the fields stay; what one world's score is worth

Fields of plantations are forest to the game (`kind::kForest`: "fields and trees placed for them") and the map
draws them `T` on own land, so `meadow_clear` felled the fields of a plantation standing in a sheep farm's reach.
Now it leaves the tiles in reach 2 of a plantation or grain farm alone. Played again (`q1-fields`): 18.32 (15.2
18.2 21.5), 9 dead, 37 collapses. 23 of the 48 worlds end in the very same state as before; on the other 25 the
score moves by -42 to +21 a world, thirteen down and twelve up (mean 30.8 before, 26.4 now, the reference 20.0 on
these worlds). So the two versions cannot be told apart by the score, and the kept state is "18 to 21 against
16.2", not 20.6. The correction stays because felling one's own fields is a mistake whatever the score says.

A lesson for judging: one world's end score swings by tens of points on a change that should not matter. What a
rule is for (cloth made, collapses, the hour a step of the ladder is reached) is measured far more sharply than
the mean score, and is what a change should be judged by first.

What the ledger names next, looked at world by world: on 28 of the 48 worlds the first tavern waits more than 24
minutes for its 6 t of bricks. On about ten of them the town has no stonemason and never tried to build one
(likely no rock in reach: bricks must be bought there); on the others a stonemason stands and makes nothing.
The ledger's lines for the step up to merchants name school and tavern: those are settlers' houses out of reach,
counted because the line takes the largest group of houses lacking a building whatever their class. To be put
right before that block is used to steer.

### 2026-11-29, night: the bricks, and what comes after them

The ledger now also says why no bricks come while a public building waits for them, and every timeline sample
holds the gold a minute by kind (taxes, running costs, sales, purchases; `triple.py --ledger` prints the means).
Neither changes the play (`r0-stone`: 18.32 again).

Why the first tavern waited for bricks (kept state, 50 game hours of 190 before citizens): the quarry and
stonemason never had their 8 t of wood and 12 t of tools together, because houses and everything else take the
wood round by round (19 h wood alone, 13 h more with tools or gold short as well); a stonemason stood idle (10 h);
no place for quarry and stonemason was found (6 h).

`crit_save=1`: while the first stonemason or the first tavern, school, church ... is short of wood or tools and
the gold is there, no house and nothing else that takes them is built (fifteen minutes, then as long a rest),
and these buildings are paid from the reserve down to 500 gold (without that the towns stayed small and poor
and tavern and school waited 58 game hours for gold, with 2,000 gold of reserve lying in the purse).

| on 48 worlds | kept state (`r0-stone`) | `crit_save=1` (`r2-crit-gold`) |
|---|---|---|
| tavern, median | 1:35 on 40 worlds | 0:33 on 42 |
| school, median | 2:31 on 39 | 0:54 on 42 |
| citizens, median | 2:58 on 35 | 1:54 on 38 |
| church, median | 7:00 on 13 | 4:12 on 21 |
| bathhouse, median | 5:30 on 11 | 3:56 on 19 |
| merchants reached | 4 worlds | 8 worlds (first at 3:06) |
| college | never | 2 worlds (first at 4:16) |
| game hours waited before citizens | 186 | 145 |
| bankrupt | 9 | 14 |
| mean score (a b c) | 18.32 (15.2 18.2 21.5) | 15.36 (19.9 8.8 17.4) |
| merchants at the end | 275 on 3 worlds | 499 on 5 worlds |

Not kept as the default yet: the ladder is climbed twice as fast, but five more towns go bankrupt. It is the
state to work on next (`crit_save=1`), because it shows what stops the towns after the bricks. Read from the last
hours of the fourteen bankrupt towns and from the gold records:

- A town of citizens takes 614 gold a minute in taxes, pays 357 in running costs and 211 for purchases: 46 left.
  Running costs eat 58% of the taxes (settlers' towns: 61%); nothing at all is ever sold.
- Alcohol stands at 0% in almost every sample of every town: the towns make 4% of what they would use, and the
  class above always lacks it. Citizens then live on tobacco goods and spices bought by the ton (200 to 450 gold
  a minute in the towns that die), and fall back to settlers the moment one of them runs out.
- The cloth order of 80 t stands whatever the purse holds, also at 400 gold and with the town making its own.

So after the bricks it is the citizens' economy: alcohol of the town's own (on the home island where it grows,
else on a second island), running costs (producers standing idle are paid in full), buying by what the purse
carries, and selling what is left over.

## 2026-11-29: the town is to make everything itself; north and south islands

Lukas, 2026-11-29: the agent has to produce what its towns use; buying is no long-term strategy. The gold records
had just said the same: a town of citizens keeps 46 of 614 gold a minute, and what it buys kills it.

Three more records, none read by a rule: `stands` (how many of each building, how busy), `buying` (the standing
buy orders) and `chain` (per luxury good, why the town does not make it itself) in every timeline sample.

What they showed (`r3-econ`, 48 worlds, the state with `crit_save=1`):

- No single building eats the gold: in a town of citizens (396 residents, 345 gold a minute of running costs)
  markets cost 43, schools 42, fishers 42 (8.4 of them, 46% busy), taverns 32, six chapels 30, fire stations 28.
- Plantations hardly exist: 0.3 spice plantations, 0.2 distilleries (6% busy) in the average town of citizens.
- **Why: the islands come in two kinds.** A north island grows grain, tobacco, sugar cane and wine; a south island
  grain, spices, cotton and cocoa (each crop at full or at half speed). The agent took the nearest good island,
  mostly a south one: in 235 of 322 game hours with 40 settlers or more the home grew neither alcohol nor
  tobacco at all. Crops are only known once the ship has explored the island (the ship panel's order, 105 s).

`home_crops=300`: every island looked at for the home is explored first, and its crops count in its score (300
for alcohol, 200 for tobacco, 100 for spices, half for a crop at half speed); an island is taken without looking
further only when it grows alcohol at full speed.

`field_keep=1`: no house within a plantation's reach, and the forest there is felled before the first fields are
planted. Plantations stood a quarter busy, the game's alert saying "7 fields in reach (radius 2): plant more
fields": houses, roads, markets and the plantation's own workshop stand where the fields should be.

`chain_plan=1`: the chains start when the game unlocks them (40 settlers), also on half-speed crops, plantations
by what the town uses, workshops by what the plantations give and set five tiles off.

All with `crit_save=1`, on the 48 worlds:

| configuration | mean (a b c) | dead | citizens at 8 h | merchants | alcohol made | tobacco goods made | run |
|---|---|---|---|---|---|---|---|
| `crit_save=1` alone | 15.36 (19.9 8.8 17.4) | 14 | 3,657 | 499 | 4% | 1% | `r3-econ` |
| and `home_crops=300` | 23.49 (18.1 19.9 32.4) | 9 | 6,074 | 757 | 11% | 10% | `r4-north` |
| and `field_keep=1` | 21.43 (19.7 19.1 25.5) | 8 | 6,921 | 99 | 14% | 9% | `r5-fields` |
| and `chain_plan=1` | 21.12 (19.0 19.6 24.8) | 11 | 5,740 | 419 | 22% | 4% | `r6-chain` |

Kept: `crit_save=1`, `home_crops=300`, `field_keep=1`. With a north home the fast ladder no longer costs towns
(8 or 9 bankrupt, as before `crit_save`), and citizens stand on 41 worlds after 2:26 (median). `field_keep` is
kept for what it does, not for its numbers (wineries 26% -> 37% busy, the rest inside the noise). `chain_plan` is
not kept: alcohol rose, tobacco fell (it only gets its turn when alcohol wants nothing), three more towns died.

**Kept state:** `rise=1 tax_up=96 open_fix=1 weavers_on=1 cloth_hold=80 pub_pace=1 rich_tools=90 ship_base=1
road_fix=1 meadow_clear=1 sheep_plan=1 sheep_v2=1 sheep_keep=4 hut_near=6 pub_first=1 crit_save=1 home_crops=300
field_keep=1`; reference `gates/s3-north-{a,b,c}.json` (21.43, 8 dead of 48), snapshot `snap/north_2026-11-29.py`.
No aristocrats on any world; merchants at the end on few.

How far the towns are from making everything themselves (kept state, share of use made at home): food 63%, cloth
68%, alcohol 14%, tobacco goods 9%, spices 5%, cocoa 0%, tools 0%. What stands in the way, in the order to take:

1. **Land.** Plantations, like the sheep farms before, are set into the town and lose their fields to it; one
   plantation gives a quarter to a half of full speed. The town needs a plan of its land made at the founding
   (where houses go, where fields, meadow and forest stay), instead of every rule placing its building by `auto`.
2. **A second island.** Spices and cocoa do not grow on a north home at all (267 of 329 game hours: "the island
   does not grow it"). They need a Kontor on a south island, plantations there and the ship carrying the goods
   home; merchants cannot be kept without them.
3. **Food and cloth to 100%**, by the town's use as `sheep_plan` does for sheep (fishers stand 46% busy).
4. **Tools**: ore mine, smelter and toolmaker (`own_tools`, built on 2026-11-20, never finished).
5. Before merchants the ledger now names food (29 h), the luxury gate of the second tavern (21 h) and the
   balance gate of the second school and tavern (26 h).

### 2026-11-29: a plan of the land; farms on the place chosen for them

Two things about where buildings come to stand, both found by reading how the agent gives its orders and then
looking at single towns:

- **The chosen place was not the place built on.** A sheep farm, plantation or forester was built on the place
  picked for its meadow, fields or trees only when a road touched that place already. Otherwise the order went
  out as "the nearest place to it" (`auto`), and the game's nearest place with a road lies in the town.
  `exact_farms=1` builds on the very place and lays a road to it.
- **The field land was gone before the plantation's turn came.** Seed 13: a town of 492 settlers had no
  plantation after 150 minutes; the one it got later had a market in its fields (which the agent itself asks
  for, to bring the place into a market's reach).

`land_plan=1`: every five minutes, for alcohol, tobacco goods and spices the island grows (also at half speed),
the best places for their plantations in a market's reach are set aside: two for alcohol, one each for the
others, one more per 250 settlers, four at most. No house in their reach, no market within seven tiles, the
workshop five tiles off, one workshop for four plantations. Forest counts as field land (it is felled before
planting). The chains start when the game unlocks them (40 settlers; tobacco and spices at 80) and are built on
that land; a good that finds no place no longer holds up the next one.

On the 48 worlds, against the kept state of the day before (`s3-north`: 21.43, 8 dead):

| configuration | mean (a b c) | dead | collapses | citizens at 8 h | merchants | alcohol | tobacco goods | cloth | run |
|---|---|---|---|---|---|---|---|---|---|
| `exact_farms=1` | 21.53 (17.8 17.6 29.2) | 8 | 27 | 4,821 | 652 | 17% | 7% | 70% | `t1-exact` |
| and `land_plan=1`, first version | 23.05 (23.6 22.5 23.2) | 8 | 23 | 6,572 | 275 | 16% | 5% | 67% | `t2-plan` |
| forest counts, no good holds up the next, half speed | 28.47 (28.2 21.2 36.0) | 5 | 26 | 7,420 | 756 | 17% | 18% | 61% | `t3-plan` |
| the same with `field_min=16` | 26.20 (24.5 17.0 37.1) | 9 | 33 | 6,769 | 854 | 25% | 33% | 56% | `t4-min16` |

(The last four columns: share of the town's use it makes itself.)

Kept: `exact_farms=1` and `land_plan=1` (`t3-plan`): the fewest bankrupt towns of any state so far, citizens at
the end on 34 worlds, merchants on five, and tobacco goods made at home for the first time. `field_min=16` (a
plantation also where only half its fields have room) is not kept: more alcohol and tobacco goods, but less
cloth (plantations take the sheep's land) and four more bankrupt towns; to be looked at again once the sheep's
land is planned the same way.

**Kept state:** as on 2026-11-29 and `exact_farms=1 land_plan=1`; reference `gates/s4-land-{a,b,c}.json` (28.47,
5 dead of 48), snapshot `snap/landplan_2026-11-29.py`. No aristocrats on any world.

Where it stands against "make everything yourself": food 67%, cloth 61%, alcohol 17%, tobacco goods 18%, spices
21%, cocoa 0%, tools 0%. Still open, by what the records say:

- Alcohol: on 56 game hours of 330 the home grows none (no north island found), 70 h "no place with enough
  field land", 46 h plantations standing idle. One plantation runs 35 to 45% busy.
- Cloth fell from 68% to 61% as plantations came: the sheep's meadow is not set aside in the plan yet.
- Spices and cocoa need the second island.
- Before merchants the ledger names the balance gate of the second school and tavern (44 h), food (24 h) and the
  luxury gate (33 h): gates of the agent's own again, as before citizens.

### 2026-11-29, later: the sheep's meadow in the plan; what did not work; the colony by hand

`sheep_zone=1` (with `land_plan`): the meadow of the next two sheep farms is set aside like the plantations'
land (34 of 60 tiles of ground or forest in reach, in a market's reach, eight tiles from other farms, seven from
the plantations' land); sheep farms are built there first. Kept: cloth made at home 61% -> 73%, sheep farms 39%
-> 45% busy, tobacco goods 18% -> 27%. By the score it is inside the noise (25.44 (24.7 33.2 18.4), 8 dead,
against 28.47 (28.2 21.2 36.0), 5 dead: the high and the low set have swapped places).

**Kept state:** as before and `sheep_zone=1`; reference `gates/s5-zone-{a,b,c}.json`, snapshot
`snap/sheepzone_2026-11-29.py`. Made at home: food 69%, cloth 73%, alcohol 19%, tobacco goods 27%, spices 26%.
Citizens on 37 worlds after 2:27, merchants reached on six, no aristocrats.

The ledger's lines for a step now count only the houses that would take that step, by what each of them lacks
(before, settlers' houses out of reach of a school showed up as the merchants' problem).

Tried on the kept state and not kept (switches in `PARAMS`, off):

| configuration | mean (a b c) | dead | what it showed | run |
|---|---|---|---|---|
| `core=11` (houses only within 11 tiles of the first market) | 5.46 | 23 | bathhouse after 2:54, cloth 109% made at home, and no taxes: the wide town of pioneers and settlers is what pays | `u2-core11` |
| `core=14` | 11.91 | 11 | the same, milder | `u2-core14` |
| `pub_purse=4000` (a further school or tavern from 4,000 gold) | 17.70 | 11 | 150 citizens on 25 worlds, as without it | `u3-purse` |
| `grain=1` (one line of bread from 75 settlers) | 22.63 | 9 | food 69% -> 79%, but cloth 61%, alcohol 11%, tobacco goods 4%: grain farms 32% busy, their fields and the other chains' land and bricks taken | `v1-grain1` |
| `grain=2` | 19.72 | 8 | grain farms 16% busy | `v1-grain2` |

What keeps towns below the church's 150 citizens (219 samples of towns with 1 to 149 citizens): 80 houses of
which five are citizens'; 57% of the settlers' houses out of reach of school or tavern although the towns have 1.6
schools and 2.2 taverns; bricks below the 6 t of one rise in 43% of the samples, with 0.6 stonemasons a town; a
purse of 7,800 gold.

Lukas, 2026-11-29, two hints the game data bear out:

- Cotton plantations beat sheep: 3.53 t of wool a minute in reach 2 against 2.0 in reach 3, and the weaving mill
  3.53 t of cloth against the hut's 2.0. Both unlock at 200 citizens; cotton grows on south islands only.
- Grain farms, mills and bakers beat fishers and hunters: a bakery makes 3.16 t of food a minute, a fisher 0.76
  (and stands half idle). Unlocked at 75 settlers; grain grows on every island.

Both need their land in the plan before they pay (see `grain=1` above).

**A colony, by hand** (seed 42, minute 100; the home is north island 12, the free south island 2 lies 48 game
seconds away): the ship loads wood, tools and bricks at home, `found SHIP 2 14 17` builds the Kontor from the
cargo (100 gold, 3 t tools, 6 t wood), `unload SHIP all` puts the rest into it (30 t of room a good), and
plantations are then built from that stock (2 t of tools each). `build-many spice_field` on a place the game
scored 25 for field land built 16 of 36 fields: "does not grow here x15". **A crop does not grow on every tile
of an island** (at half speed on about half of them), and the `sites` score does not know it. That is likely
what keeps the home's plantations at a third of full speed, and it means a plantation's place has to be judged
by the fields that can really be planted there.

Next, in this order:

1. Plantations (and grain farms) judged by the fields that grow at the place; grain in the land plan.
2. The colony on a south island: spices and cocoa when citizens come, cotton at 200 citizens, the ship carrying
   the goods home (`route`).
3. Bricks of the town's own on every world (four of ten stuck towns have no stonemason).
4. Reach: what a wide town needs so that its settlers' houses can rise.

### 2026-11-29, evening: the fields' land guarded, a felling bug, the colony

(The sections above dated 2026-11-30 were written on 2026-11-29 as well; the dates are put right.)

**Why the plantations stood a third busy.** Three worlds looked at in minute 300 (`production`, `alerts`, the map
round each plantation, planting its reach again): the plantations had 9 to 18 of their 28 fields. Of the 32
tiles round a plantation 7 to 13 lay under roads and 2 to 8 under a chapel, a sheep farm, a weaving hut, a
workshop, a market. Barren tiles ("does not grow here") were 0 to 12 of 36 on a crop the island grows fully:
the smaller part. The land had been free when it was set aside (`field_min` 22); it was built over afterwards,
by the game's own choice of place (`build NAME ISLAND auto X Y`) and by the game's own way for a road between
two points, which runs straight through.

`zone_guard=1` (kept): the reach of every plantation and grain farm, standing, ordered or set aside, takes
nothing else. A road is laid piece by piece along a way found round it; a building given to the game as "near
this point" is put by the agent on the nearest place `find-site` lists outside it, with its road; foresters and
sheep farms keep off it.

`fell_safe=1` (kept), a bug: trees were felled by a map up to 150 seconds old, and the demolish tool pulls down
whatever stands on the tile. A plantation or sheep farm built on forest in that time had its own tiles felled and
was gone, with its 300 gold and 8 t of bricks. The map is now read anew before anything is felled.

| configuration | mean (a b c) | dead | 150 citizens on | merchants on | winery / sugar cane busy | alcohol, cloth, tobacco goods made at home | run |
|---|---|---|---|---|---|---|---|
| before (`sheep_zone`) | 25.44 (24.7 33.2 18.4) | 8 | | 6 | 46% / 38% | 19% 73% 27% | `s5-zone` |
| `zone_guard=1` | 24.61 (18.9 25.9 29.0) | 7 | 23 | 3 | 56% / 56% | 32% 74% 19% | `x1-guard` |
| and `fell_safe=1` | 26.18 (25.7 21.6 31.2) | 10 | 31 | 8 | 68% / 62% | 38% 80% 7% | `t1-guard` |

Tobacco goods fell to 7%: "no place with enough field land" in twice as many samples. The land round the
guarded places fills faster, and the plan sets one place aside for tobacco, late. Open.

The games are deterministic: the same parameters give the same 48 results to the digit (`x2-fell`, `x3-ship`
and `t1-guard` are one run made three times). So two runs can be compared world by world
(`triple.py --pairs A B`), and a world the change never touched comes out identical. But any change of the
ship's schedule changes the whole game after it, and one world's result then moves by as much as the whole range
(seed 606: 119, 35 or bankrupt; seed 89: 0, 44 or 85).

**The colony** (`colony=1`, kept on Lukas's word of 2026-11-29: "Behalte die Kolonien, du brauchst Gewürze. Und
du willst sie nicht kaufen!"). What the home does not grow at all (wine for alcohol, spices, cocoa) is grown on a
second island: from 120 settlers, with a stonemason, 3,000 gold, a balance of +100 and 8 t of tools, 13 t of wood
and 16 t of bricks in store, the ship loads them, founds a Kontor on the best island of known crops that has free
land and no city of a computer player or the pirates, unloads, and plantations are built from that stock with a
road to the Kontor and their fields: two a good, then as many as the home's use of the good asks for (six at
most) once those that stand are 40% busy and the balance is above +40 or the purse above 4,000. The ship fetches
the goods when 8 t wait (every seven minutes at most) and brings what the next plantation lacks. A good that
fills the colony's Kontor (27 of 30 t) has its plantations switched off until 15 t are left. Islands of unknown
crops are explored when the ship has no shopping to do and an empty hold.

What the game and the port taught, each found by a run that failed:

- A Kontor may be founded from 16 tiles away, the ship unloads within 5, and a shore can be one the ship cannot
  come near: the Kontor is founded only where the ship already lies within 5 tiles of the place.
- The Kontor ordered now takes nothing in the same moment: the cargo is unloaded a round later.
- `load SHIP WARE 4.0` is refused: whole tons.
- The game takes the city of a build order from its first tile. `build-many` over a plantation's reach whose
  corner lies outside the city is refused as a whole ("outside the city x36"): fields are ordered row by row
  from the first tile of own land. (The home's planting still uses the one rectangle.)
- The round's own `unload SHIP all`, queued when the ship came home with cargo, ran after the colony's cargo was
  loaded in the same round and took it off again; so did it while the ship was still in reach on its way out.
- Roads only over the colony's own land (`:` and `T`); the game's way crosses another city's land and is refused.
- Islands with a city of a computer player: in the first version (`y1`), two of ten colonies lost the ship
  within four minutes of the founding (seeds 606 and 13; seed 13's Kontor was the third city on its island). With
  such islands left alone, none of the colonies of the later runs did; one ship was lost in `y6`, at 7:55, on a
  world without a colony.
- A crop an island grows at half speed bears on about half the tiles (14 of 36 cocoa fields). The game shows a
  player where (the fertility view of the build tool); the port does not, yet.

| run | what was new | mean (a b c) | dead | colony / with goods | ships lost |
|---|---|---|---|---|---|
| `y1-colony` | first version | 21.87 (25.6 14.4 25.6) | 16 | 10 / 6 | 3 |
| `y4-colony` | cargo arrives, no computer players' islands | 19.60 (22.5 14.3 22.1) | 14 | 12 / 11 | 0 |
| `y6-colony` | no building freeze for the cargo, exploring after shopping | 20.93 (25.0 18.0 19.8) | 15 | 8 / 6 | 1 |
| `y7-colony` | Kontor within the ship's reach, islands with free land only | 23.26 (25.4 24.0 20.3) | 14 | 6 / 6 | 0 |
| `y8-colony` (**kept**) | exploring with an empty hold, plantations by the home's use | 25.92 (27.8 22.1 27.8) | 12 | 6 / 6 | 0 |

**Kept state:** `zone_guard=1 fell_safe=1 colony=1`; reference `gates/y8-colony-{a,b,c}.json` (and
`gates/t1-guard-*`, the same without the colony), snapshot `snap/colony_2026-11-29.py`. 150 citizens on 29
worlds, merchants on 9 (median 5:21, against 6:34), a college on 4, 1,073 merchants in all (789), no aristocrats.
The ledger's "made by the towns themselves" now counts what the colony's plantations make where they stand, not
what reached the town: spices 48% (27% without the colony), cocoa 54% (2%), alcohol 45%, tobacco goods 19%,
cloth 82%, food 65%. On the six colony worlds the home's standing order for 6 t of spices still stands, and the
town still buys the part the colony does not make (seed 42: one spice plantation for a town that uses 2.6 t a
minute, spices 3% to 67% supplied).

World by world against `t1-guard`: 24 worlds identical. On the six worlds with a colony the score rose by 12.2
on average (seed 42 from 58 to 125, seed 1515 from 34 to 91, seed 500 from 32 to 61; seed 123 went bankrupt at
6:45 with four plantations delivering, seed 4181 fell from 90 to 64). The 18 other worlds that changed lost 93
points together (seed 606 from 119 to bankrupt, seed 202 from 69 to 120). What they have in common is that the
ship explored for the colony; seed 987, looked at in the log, parts from its twin at minute 83 with the first
exploring trip and is bankrupt at 4:25 in every run with the colony, a town whose taxes (169) were below its
costs (185) either way. More than that is not established. By the mean the colony costs nothing (25.9 against
26.2) and gains nothing yet.

Not done, and open:

1. A colony on more worlds: 14 know no island with free land that grows what they lack (the ship explores only
   islands already seen), 15 have no stonemason.
2. Cotton and tobacco from the colony: both need a workshop there (weaving mill from 200 citizens). Not built.
3. Grain (farms, mills, bakery) in the land plan. Not built; `grain` is still the old switch, off.
4. Tobacco at home (7 to 19%): more land set aside, earlier, and farther from the markets.
5. The colony large enough that nothing of its goods is bought, and the standing orders for them ended then.
6. The colony world that went bankrupt (seed 123): what the colony costs against what it saves.
7. A lost ship is never replaced (no shipyard); the fertility view on the port, for half-speed crops.

### 2026-11-29, night: bread as a whole line, workshops in the colony

Commit `ae3a1bf2` holds the state above (field guard, felling fix, colony).

**What the old bread rule did** (`grain=1` on the committed state, `g1-grain1`: 21.86 (22.4 14.5 28.7), 13 dead;
food made at home 65% -> 77%, cloth 82% -> 72%, alcohol 45% -> 32%). Looked at on seeds 314 and 4242:

- From 75 settlers, with a purse of 1,900 and a balance of -62, it built two farms and a mill, and then nothing
  for an hour or more: every further building waited while something else was saved for (the stonemason, two
  hours on seed 314), which fishers do not. The mill filled with flour, the Kontor with 60 to 150 t of grain.
- Beside it the fishers went on being built by the number of residents, so when the bakery came at last the food
  store stood full and farms, mills and bakery worked at a third.
- Not the land: a grain farm sows its own twelve fields within 90 seconds, on free ground and over forest alike
  (tried by hand: two farms built on the port, nothing planted, 12 fields each, 6 t of grain after four minutes).
  `build-many grain_field` round a farm is refused ("terrain x16") because the fields are already there. A farm
  needs a road at its side, which takes one of the twelve tiles; ten fields are full speed.
- Buildings of the line that disappeared (a mill, two farms on seed 4242) were not pulled down by the agent:
  "A fire has broken out!" at their place, out of a fire station's reach. Fires take plantations the same way;
  not counted yet.

**What the towns eat** (`y8-colony`, 691 samples): fishers work at half speed in towns of every size (46 to 64%
busy, 36 to 46% where food is short), so a fisher gives 0.37 t a minute, not 0.76. A town of 400 to 700 residents
has 11 fishers, makes 3.9 t of the 6.3 it uses and buys the rest; one of 700 to 1,000 has 16 and makes 5.3 of
9.9. Food was what the step to merchants waited for during 19.7 game hours, the third largest reason. By gold a
fisher at full speed is cheaper than bread (6.6 gold for a ton a minute against 11), at the half speed measured
it is dearer (13.5), and a ton bought costs 26 to 40: Lukas's hint holds for the towns as they are.

`bread_plan=1` with `grain=3` (kept):

- Lines by need: one more line when the town uses 60% of a bakery's 3.16 t (`bread_gap`) beyond what its fishers
  and butchers give at half speed. No line below that, however many settlers.
- The line as a whole, in the order farm, farm, mill, bakery, farm, farm, mill, one building a minute; once a line
  is begun its buildings pass what is being saved for, like fishers. A new line is not begun in the red with a
  purse below 3,000.
- Land: the places of a line's four farms are set aside in the land plan (after the plantations'), close together,
  five tiles apart, judged by the tiles round the farm with forest counted; mills and bakery go on the nearest
  place off field land. Houses keep two tiles off a grain farm (three off a plantation).
- Fishers: once a line is wanted, none by the number of residents; one more only when food runs short, or when no
  place for a farm is found.

| run | what | mean (a b c) | dead | merchants in all | food made at home |
|---|---|---|---|---|---|
| `y8-colony` | no bread | 25.92 (27.8 22.1 27.8) | 12 | 1,073 | 65% |
| `g1-grain1` | the old rule | 21.86 (22.4 14.5 28.7) | 13 | 573 | 77% |
| `b1-bread` | the line as a whole | 35.75 (51.0 19.1 37.1) | 11 | 2,603 | 81% |
| `b2-gap4` | lines earlier (`bread_gap=0.4`) | 35.99 (47.3 17.7 43.0) | 11 | 2,853 | 83% |
| `b3-forest` | places in forest count, the next line's land set aside ahead | 28.94 (39.6 12.9 34.3) | 14 | 1,438 | 82% |
| `b4-near` | places in forest count, nothing ahead, houses two tiles off | 33.32 (38.9 22.1 38.9) | 12 | 2,366 | 81% |
| `c1-work` (**kept**) | and workshops in the colony (below) | 32.69 (37.0 14.9 46.1) | 13 | 2,650 | 82% |

Five runs with the new rule lie between 28.9 and 36.0, three without bread between 25.4 and 26.2: the bread is
worth about seven points, and the five do not tell its variants apart (a single world moves by 80 points either
way between two of them: seed 42 from 132 to bankrupt, seed 123 from 108 to 176). Setting land aside for a line
not yet wanted (`bread_ahead`) is left off. World by world against `y8-colony`: the eight worlds with a colony,
the large towns, gained 46 points each, the others lost 39 together. A bakery stands on 29 worlds, a whole line
on 22 (median 2:59); theatres on 2 to 5 worlds (1 before). Game hours waited for food, `y8-colony` against
`c1-work`: the step to citizens 6.9 -> 6.4, to merchants 19.7 -> 4.8, to aristocrats 6.4 -> 0.4. No aristocrats.

What the bread costs, by the same two runs: in the step to merchants "no houses while saving for" the
stonemason or the church rose from 27 to 41 game hours (a line takes 16 t of tools and 38 t of wood past what
is being saved for); tobacco plantations work on 2 worlds instead of 6 and alcohol runs on 17 instead of 20
("no place with enough field land" 12 against 11 for tobacco, "short of bricks" on 5 worlds where it was on
none), so alcohol made at home is 32 to 40% in the five runs against 45%, tobacco goods 10 to 23% against 19%.
Set b fell from 22.1 to 14.9 in the kept run.

Open in the bread: on 16 worlds the next farm finds no place (mostly the second line on an island full of
houses: seed 23 had 544 tiles of houses, 236 of free land); the fishers the bread makes idle still stand and
cost 5 gold each; fires.

**Workshops in the colony** (`col_work=1`, kept; Lukas: cotton instead of sheep, colonies stay). The colony also
makes tobacco goods where the home grows no tobacco (plantations and a tobacco workshop), and cloth from cotton
from 200 citizens (plantations and a weaving mill): one workshop for every two plantations of the good, before
the next plantation, on the nearest place off field land towards the Kontor, built from the colony's stock; the
ship fetches the finished goods. Seed 13, minute 400: two cotton plantations (100 and 70% busy), a weaving mill
at 80%, cloth in the colony's Kontor; the mill waited an hour for its 7 t of bricks with 30 t of wool lying
there. `c1-work` against `b4-near`: 39 worlds identical, the nine others lost 30 points together (seed 6765 from
124 to bankrupt, seed 505 from 104 to 197); cloth made by the player 79% -> 83%, tobacco goods 10% -> 12%. By
the mean it costs nothing and gains nothing yet; cotton needs 200 citizens and a colony on a south island, which
few worlds have. Tobacco in the colony is built and was not seen in play: tobacco goods made by the player did
not rise, and a home in the north that lacks tobacco needs a second colony in the north (the agent has one).
`col_work` is on by Lukas's rule for colonies, not by a measured gain.

**Kept state:** `grain=3 bread_plan=1 col_work=1`; reference `gates/c1-work-{a,b,c}.json` (and `gates/b4-near-*`,
the same without the colony's workshops), snapshot `snap/bread_2026-11-29.py`. Made by the player: food 82%,
cloth 83%, alcohol 32%, tobacco goods 12%, spices 46%, cocoa 66%.

Not done, and open:

1. Tobacco: at home "no place with enough field land" on 11 of 34 living worlds, not grown at all on 7, at half
   speed on 4. Land for it earlier at home; a second colony in the north.
2. A place for the second bread line; fishers until the first bakery works, and idle ones pulled down once
   the bread feeds the town.
3. Fires out of a fire station's reach (bread buildings, plantations): how much they take is not measured.
4. The colony on more worlds (8 of 48); the weaving mill's bricks sooner; the standing buy orders for the
   colony's goods.
5. Towns still wait longest for houses: no place, no wood, or nothing built while the stonemason or the church
   is saved for.

### 2026-11-29, late night: what the first aristocrats need; clothes, gold, exploring

Commit `2c7b7d9c` holds the state above (bread, the colony's workshops). Lukas, after the report that no world has
aristocrats: clothes and jewellery next, "erobere wenn nötig Inseln von Konkurrenten um an das Gold zu kommen ...
das Ziel [ist] so viele Aristokraten wie möglich, d.h. alle anderen Spieler zu besiegen", and later "rechne auch
damit, dass du angegriffen wirst, wenn du die Goldmine hast".

**The game's rule** (`engine/sim/src/consumption.cpp`, `construction.cpp`): a class asks for
curve[tax] x share x goods / 128 of its goods fully supplied. For aristocrats at the normal tax that is 642 of
768, 5.02 of 6 goods; an empty class is always at the normal tax. Five goods at 100% are 640: 127 of 128, no
house rises. **The first aristocrat needs a little jewellery** (2% with the other five full; a few tons in the
Kontor count as 100% while only waiting houses use them). Once aristocrats exist their tax can be set: at 64 they
and the houses that follow ask for 3.4 of 6. The bonus that lowers what a class asks for belongs to the palace
(1,500 aristocrats) and the cathedral (2,500), not to the military castle: no way round. Aristocrats' houses need
college and theatre in reach (250 and 300 merchants), 3 t tools, 3 t wood, 12 t bricks.

**Where the six merchant worlds of `c1-work` stood**: jewellery 0% on all six, clothes 0% on four; the nearest
(seed 13) at 102 of 128 with the four luxury goods at 100%. Purses of 13,000 to 43,000 gold unused on three of them; bricks at 0
with one stonemason on seed 13, wood or tools at 0 on seeds 505 and 606; 40 to 50 settlers' houses out of reach
of school or tavern on every one of them.

**Where the gold lies** (the ship sent round every island right after the home is chosen, minute 20, all 48
worlds; `survey_gold.py`, shown by `survey_show.py`): gold at home on 4 worlds, on an
island with no city on 34, on a natives' island on 8, only where a computer player has a city on 2. Every deposit
is "small", most on 40x40 islands. Later in the game the free islands are taken: seed 606's was a computer
player's by minute 330.

**The whole way works by hand** (seed 42, minute 421, the agent not playing): `found` a Kontor 6 tiles from the
deposit (100 gold, 3 t tools, 6 t wood), unload, `build gold_mine I auto DX DY` built at once (1,000 gold, 10 t
tools, 20 t wood, 5 t bricks), 8 t of gold in ten minutes, shipped home, `build goldsmith` at home (1,500 gold,
7 t tools, 2 t wood, 10 t bricks; 250 merchants) works the gold from the home's Kontor: 13 t of jewellery in
twelve minutes.

**Exploring was half broken.** `ship-move SHIP X Y` to the middle of an island not seen yet stops outside the
island's rectangle and `explore` is refused ("the ship must lie still at an island ..."). Sailing to a tile just
inside the rectangle's edge (x+1, y+h/2 and the three others) works from every side; exploring takes under a
minute; one ship knows the whole world 18 minutes after it left.

Built (switches in `PARAMS`):

- `tailor=1`: from the first merchants (and 200 citizens) a tailor, with 30 t of cloth in store; off above 12 t of
  clothes or below 15 t of cloth. `tax_arist=64`: the aristocrats' tax once there are some.
- `tour`: 1 = the ship explores every island in one go (from `tour_at` settlers); 2 = one island at a time when the
  ship has no errand.
- `gold=1`: with merchants in town, a gold mine at home where the home has gold, else a Kontor beside a known
  deposit on an island without a computer player's or pirates' city, Kontor and mine in one trip (13 t tools,
  26 t wood, 5 t bricks; a marketplace towards the deposit where the mine is refused), the gold fetched from 6 t,
  a goldsmith at home from 250 merchants, switched off at 20 t of jewellery (a reserve: the mine may be lost).
  A purse of 8,000 does not wait for the balance or keep a tool reserve, and the ship's shopping takes the tools,
  wood and bricks the mine waits for. Every minute `threats` is read for the mine's island: marks
  `ships off the gold`, `gold attacked` (with the player), `gold lost`; a lost Kontor is founded again.
  `gold_claim=1` founds the Kontor from 150 citizens already.

| run | what | mean (a b c) | dead | merchants in all | notes |
|---|---|---|---|---|---|
| `c1-work` | before (commit `2c7b7d9c`) | 32.69 (37.0 14.9 46.1) | 13 | 2,650 | |
| `d1-gold` | tailor, tax, tour in one go from minute 8, gold (strict) | 29.66 (29.0 13.8 46.2) | 14 | 2,379 | world known on 46 worlds at 0:30, colony on 11 (8); no mine: the purse rule and the tool reserve never let it start; seed 606 at 125 of 128 with bought jewellery |
| `d2-claim` | gold claimed from 150 citizens, also beside computer players' cities | 23.42 (27.3 10.8 32.1) | 16 | 1,467 | claimed on 15 worlds, no mine; the ship lost on 3, on one of them (seed 7) four minutes after a claim beside a computer player's city. The two changes were made together: what the early claim alone costs is not known |
| `d3-mine` | claim with merchants, marketplace, watching | 27.41 (29.7 12.9 39.7) | 14 | 1,960 | first mine (seed 202, 7:33, 10 t of gold at home by 8:00); seed 606: Kontor beside a computer player's city at 5:28, armed ships off it at 5:29, the agent's ship sunk at 5:30, 414 merchants gone |
| `d4-later` | tour from 150 settlers, no Kontor beside computer players | 23.93 (27.9 19.4 24.5) | 15 | 1,132 | no claim (short of tools or wood); on 3 merchant worlds gold only where a computer player has a city |
| `e1-tailor` | tailor and tax only (`tour=0 gold=0`) | 29.12 (26.2 14.9 46.2) | 14 | 2,005 | 43 worlds identical to `c1-work`; of the five others seed 123 went bankrupt (144 to 0), seed 606 rose to 232 |
| `e2-tour` | the tour in one go only (`tailor=0 gold=0`) | 26.33 (21.3 24.1 33.6) | 16 | 1,664 | the tour costs about six points: the ship is away for half an hour when the town needs its shopping |
| `f1-step` | tailor, tax, `tour=2`, gold | 29.43 (27.4 16.9 44.0) | 18 | 2,507 | world known on 12 worlds only (median 5:44), "no gold known" on 6 merchant worlds, no mine; against `e1-tailor` five small towns more bankrupt, none with merchants |
| `g1-gate` (**working tree**) | and: one island at a time only from 150 citizens; the ship buys 4 t of jewellery and 10 t of clothes, not 30 | 32.45 (30.2 16.7 50.5) | 14 | 2,473 | level with `c1-work`. Seed 1010: mine at 6:05, goldsmith, 15 to 20 t of jewellery from 6:49, **"aristocrats would be at 128 of 128" at 7:30**, and no house rose: no theatre (it had 75 merchants left of 475, 300 unlock it) |

**No aristocrats in any run.** Nothing built here beats `c1-work` by the mean. The four runs with the tour in one
go lie at 23.4 to 29.7 (`e2-tour`, the tour alone: 26.3); with the scouting gated the mean is back at 32.5. What
is new and holds: clothes are made (100% on six worlds), the way from the gold to jewellery works in the agent's
own play on one world and brought the next class to full contentment there, and what stands between the best
towns and aristocrats is named:

0. **The nearest misses were not gold.** Seed 606 stood at 125 of 128 in `d1-gold` with clothes at 100% and
   jewellery bought, and cocoa at 0% beside a colony of five plantations (why that colony grows none is not looked
   at). Seed 1010 was fully content and had no theatre. A few tons of jewellery bought where a Kontor sells it is
   a bridge that costs little now (4 t an order); which Kontors sell it is not logged yet.

1. **Time.** Merchants come at 3:40 at the earliest and at 5:12 to 6:52 by the median; the mine came at 7:33.
   Everything for aristocrats has to fit in what is left of eight hours.
2. **Knowing where the gold is, without losing the ship for half an hour.** `tour=2` is too slow (12 worlds). A
   second ship (small shipyard: 1,100 gold, 8 t tools, 12 t wood, 3 t bricks, 100 gold a minute) would explore,
   carry the gold and replace a ship that is sunk.
3. **Attacks.** A Kontor beside a computer player's city costs the ship within two minutes (the colony's lesson,
   repeated). On 3 of 9 merchant worlds of `d4-later` the gold lies only where a computer player has a city by
   then: that gold takes the war (`war.py`; the section "War" at the top: 12 units failed against a walled city,
   30 to 40 are the estimate, with a castle, weapons from iron, and ships). A watchtower at the mine takes 2 t of
   cannons, which the agent neither makes nor buys. Foreign soldiers stood on a claimed island once
   (`d3-mine`, seed 314, an island that was the natives' alone at minute 20): whose they were was not recorded
   (it is now), so that is not shown to be an attack. The attack that is shown is seed 606's.
4. **The four luxury goods at once.** Alcohol, tobacco goods, spices and cocoa swing between 0 and 100% from one
   sample to the next on every merchant world: they arrive by the shipload.
5. Tools: a mine takes 13 t on board, the town holds about 10.

Not built: the war itself, a shipyard, a watchtower, soldiers.

### 2026-11-29, towards morning: what the merchant worlds wait for (nothing kept)

Commit `5a1eac51` holds the state above. The nine merchant worlds of `g1-gate`, followed every half hour
(`why`, `stands`, the ledger):

- **The church comes two to four hours after its 150 citizens** (150 citizens at 2:00 to 2:30, the church at
  4:31 to 6:02 on seven of nine worlds; seed 42 had it at 2:05 and merchants at 3:40). In the step to merchants,
  43 of 155 game hours are the church waiting for tools, wood, tools and wood, or bricks without a stonemason,
  and 67 are towns below 150 citizens with no place or no wood for houses or nothing built while the stonemason
  is saved for. The purses meanwhile hold 6,000 to 26,000 gold.
- **Tools are what cannot be bought.** The town holds 5 to 10 t; every rise takes 2 or 3 t, the church 7. The
  Kontor's order of 30 t at 90 stands the whole game. The computer players' Kontors (seeds 13 and 1010, minutes
  120 to 300) sell food at 13, wood at 15, bricks at 22, cloth at 25, cocoa at 25, spices at 30, tobacco goods at
  50, in lots of 10 to 100 t; tools once (18 t at 70) and iron once (17 t at 65).
- **Bricks**: one stonemason on every world, 71% busy in towns with merchants; the church takes 25 t, a rise to
  merchants 9. `stone_round` never builds a second one.
- **30 to 50 settlers' houses out of reach of the one school** on every merchant world for hours; a second
  school waits for "luxury goods in store" or "balance below its running cost" (`pub_pace`).
- The four luxury goods swing from 0 to 100% between two samples; alcohol stands at 0% for hours on seeds 606,
  1010 and 1515.
- The bread line fills the Kontor: 100 to 116 t each of grain, flour and food on both worlds looked at.

Tried, not kept:

| run | what | mean (a b c) | dead | merchants in all | what it showed |
|---|---|---|---|---|---|
| `g1-gate` | the committed state | 32.45 (30.2 16.7 50.5) | 14 | 2,473 | |
| `h1-tools` | `own_tools=1` (ore mine, smelter, toolmaker from 120 settlers) | 20.95 (15.5 18.9 28.5) | 16 | 1,183 | the chain stood on 4 worlds only and made tools there (60 to 90 t at times), but the smelter stood at 0% for hours, the mine takes the town's 10 t of tools when the church needs them (seed 606: church at 5:19 instead of 4:31), and 14 worlds without a chain lost 350 points together (the wood and tools held back for the mine); the four with one lost 207 |
| `i1-shop` | `rich_shop=4000` (the ship buys wood, bricks and tools for a full purse) | 28.20 (29.2 17.5 37.9) | 16 | 1,993 | merchants on 7 worlds, median 4:47 (9 worlds, 5:36); church median 4:36 |

**What a single run can tell.** Eleven runs of 48 worlds tonight; the same rules with one detail changed land
between 23 and 36. One world moves by 100 points when the ship sails a minute earlier. A change worth less than
about eight points cannot be seen in one run of 48. Before the next rule: twice the worlds (sets d, e, f), or
each configuration run with a second, harmless difference (as `b1-bread` and `b2-gap4` were).

Next, in this order:

1. Tools of the town's own, done properly: started when a public building waits for tools and the purse is
   full, not at 120 settlers; the smelter where it gets ore and wood; the chain switched off when 30 t lie in
   store; nothing else stopped for it.
2. A second stonemason; bricks and wood bought where they are sold at 22 and 15.
3. A second school and tavern by the houses that lack them, not by the luxury goods in store.
4. Then: the theatre on every merchant world, a second ship, the war.

### 2026-11-30: 96 worlds, the material lock, the tool chain anew, wood (kept: forest_plant, house_keep)

**Measuring.** `triple.py` has six sets of sixteen worlds now (d, e, f added; a run of 96 takes nine minutes
with 16 games at a time) and skips a set that is stored, so a run of 48 is extended by its name. `--pairs`
prints the mean difference per world, its standard error and on how many worlds the second run is better or
worse. What that showed: the standard error of the difference stays near 4 points on 96 worlds, because a
whole game goes another way after any change (505: 179 to 35, 1019: 0 to 147 under the same switch). The
committed rules on min_money 2000 and 2010 (`g1-gate`, `g2-base`): 43 worlds identical, mean -0.6. So the mean
tells a change of ten points, not of four; the count of worlds better and worse and the bankruptcies tell
more. A switch worth keeping is run twice (the second time with min_money=2010 on both sides).

**Game facts read today** (`logistics.cpp`, `world_generator.cpp`, `trader.cpp`, `houses.cpp`):

- A small ore vein holds 80 t, a big one 240 t. A mine takes 1.5 t a minute: a small vein is dug out in under
  an hour of working on (that was the smelter "at 0% for hours" of `h1-tools`), and then it is gone. In a big
  vein the small mine stops at 120 t left; only the deep mine (450 citizens, 1,800 gold, 15 t tools, 30 t wood,
  7 t bricks) digs on, without an end. `islands mine` says "ore at X,Y (big|small)".
- The free trader is where tools come from: he holds at most about 7 to 10 t (4 t more every restock while he
  holds less than 7) and sells a Kontor what its order asks for. The agent's order stood at 10 t for a purse
  below 3,500. Once someone mines iron he also carries ore.
- A rise takes 1 t of tools (to settlers), 2 t (citizens), 3 t (merchants, aristocrats) the moment they lie in
  store. The city panel has the original's switch "no building material for the houses"
  (`CityOrder::Op::MaterialLock`); the control port had no command for it. Added: `materials ISLAND CITY
  lock|free` (`control_commands.cpp`; the game built anew, copy in `D:/anno/open1602-bin-v5`; sixteen worlds
  played the same games as with the old copy).

**Two mistakes of the agent found on the way.**

- A first Kontor the ship cannot come within 5 tiles of: the ship never unloads, 47 t of tools and 24 t of
  wood stay on board for eight hours, no house is ever built (seeds 8, 1013, 10946: 3 of 96 worlds). Now the
  first Kontor is pulled down and a second one founded where the ship comes near. The three worlds play now
  (1013: 4.2 points; 8 and 10946 go bankrupt near 3:00, they start ten minutes late).
- Towns stand still for hours: 6 of 96 worlds of `g1-gate` had the same houses from 4:00 to 8:00. Three of
  them are the Kontor worlds above; 59, 1313 and 2039 are towns with a purse below min_money and a balance near
  zero (not solved).

`g1-gate` was played before the Kontor was mended: `--pairs` against it shows those three worlds as changed.

**Runs** (96 worlds each; difference per world against `g1-gate` unless said, with its standard error):

| run | switches | mean | dead | difference | better / worse | what it showed |
|---|---|---|---|---|---|---|
| `g1-gate` | the committed state | 25.98 | 24 | | | sets a to c 32.5 as before, d to f 19.5 |
| `m1-lock` | `mat_lock=1` (first form) | 25.32 | 27 | -0.7 +- 4.0 | 30 / 48 | bricks at 0:42 (0:58), church on 33 worlds (28); the hold for the stonemason was never taken back: 13 towns frozen |
| `t1-tools` | `mat_lock=1` and what is now `own_tools=2` | 17.32 | 33 | -8.6 +- 4.4 | 30 / 51 | the mine on 20 worlds; those fell from 64.8 to 41.6 against `m1-lock`, and 17 worlds that only waited for the mine from 43.8 to 26.0: locked 100 to 290 minutes for 20 t of wood that never lay there |
| `hk1-keep` | `house_keep=1` | 29.81 | 21 | +3.8 +- 3.3 | 44 / 31 | |
| `hk2-keep` | the same on min_money=2010 | 26.45 | 25 | +1.1 +- 4.2 (against `g2-base`: 25.34, 26 dead) | 41 / 33 | |
| `n1-lock` | `mat_lock=1 house_keep=1` | 26.88 | 22 | +0.9 +- 4.9 | 48 / 35 | against `hk1-keep`: -3.0 +- 4.2; bricks at 0:43, tavern at 0:58, citizens on 83 worlds (78), church on 32 (25), merchants on 12 as before |
| `o1-tools` | the same and `own_tools=1` | 27.24 | 25 | +1.3 +- 5.3 | 46 / 37 | against `n1-lock`: 78 worlds identical, 9 better, 9 worse; mine ordered on 15 worlds, toolmaker on 10 |
| `fp1-plant` | `forest_plant=1` | 32.35 | 20 | +6.4 +- 4.2 | 58 / 30 | merchants in all 3,943 (2,823) |
| `fp2-plant` | the same on min_money=2010 | 25.76 | 17 | +0.4 +- 3.9 (against `g2-base`) | 53 / 36 | settlers 20,180 (16,125), merchants 2,400 (2,766) |
| `fk1-keep` | `forest_plant=1 forest_keep=1` | 19.76 | 48 | -6.2 +- 4.3 | 25 / 52 | no house in a forester's reach: half the towns go bankrupt |
| `fh1-both` | `forest_plant=1 house_keep=1` | 29.61 | 11 | +3.6 +- 3.4 | 60 / 29 | **the defaults now**, run once; against `fp1-plant` -2.8 +- 4.3 (43 / 34), merchants on 10 worlds (14); settlers 23,379 (16,751), merchants 2,797 (2,823) |

**Kept for now** (the defaults, = `fh1-both`): `forest_plant=1` and `house_keep=1`. forest_plant passed its
two runs: better on 111 worlds and worse on 66, with 37 bankrupt against 50. house_keep alone is weak both times
(44 / 31 and 41 / 33), and the two together were run once (11 of 96 bankrupt against 24, not yet repeated). The
mean is not told apart from chance in any of these, and the merchants are no more: the two make the weak worlds
better, not the best ones. No aristocrats on any world.

**Why wood.** Over the samples of `g1-gate` the towns hold 4.7 foresters in the first ninety minutes, 1.5
until 3:00, 0.9 until 5:00 and 0.6 after: a forester whose trees are gone is pulled down and no dense forest
is left in reach of a market. Wood lies below 5 t in three of ten samples, and "no wood for houses" and "no
houses while saving for stonemason" were 35 and 41 of 321 game hours in the step to merchants. With
house_keep the wait that is left is "no place for a house": 86 hours.

**Not kept, in the file, off:**

- `mat_lock` (1: the lock while the stonemason, or the smelter or toolmaker, waits for tools or wood only, the
  Kontor's order for tools at its full level meanwhile, for the stonemason without an end; 2: also for the
  first public building of a kind). The steps come earlier, the score does not move. It needs the game copy
  with `materials` (not tried with an older game).
- `own_tools` (1: mine, smelter, one toolmaker; the toolmaker rests at `tools_full` 30 t and works again at
  `tools_low` 12, the smelter rests with iron for the next tools, the mine with ore in store; a vein dug out is
  marked "ore dug out", the mine pulled down, and in a big vein the deep mine is built from 450 citizens; ore
  the roads do not reach gets a marketplace towards it first. 2: the lock and the hold also for the mine,
  which was `t1-tools`). Where the toolmaker stood (10 worlds of `o1-tools`) the score did not rise (202: 72 to
  136, 500: 30 to 0, 42: 37 to 16 with its small vein dug out by 7:36). Tools are not what holds these towns:
  the smelter burns a ton of wood for a ton of iron in towns that have none, and the chain costs 110 gold a
  minute working and 40 resting against a margin of some 100.
- Known and open: the mine's order is not read (the mark "ore mine" is set when it is ordered; on 5 of 15
  worlds no mine stood afterwards and the order was given again and again).

Next, in this order (nothing of it begun):

0. The repeat that is owed: `fh2-both forest_plant=1 house_keep=1 min_money=2010` against `g2-base` and
   `fp2-plant`; should house_keep not hold, it goes back to 0.
1. "No place for a house" (86 game hours): why no market opens new ground, on the worlds where it is said.
2. Wood made at home on every world: where foresters go when the town has grown over its forest, and how many
   a town of 60 houses needs; then the smelter can be fed.
3. The towns that stand still for hours with a purse below min_money and a balance near zero (public
   buildings built for too few people).
4. The mine's order read; then the chain again, started from a purse that carries it.
5. As before: second stonemason, second school by need, theatre, second ship, the war.

### 2026-12-02: the repeat holds; "no place for a house" is the sheep's meadow (kept: rock_pen; not kept: sheep_yield, sheep_edge, house_fell, col_full, col_bricks)

**The repeat that was owed.** `fh2-both` (the defaults, min_money=2010) against `g2-base`: 28.58 against 25.34,
12 bankrupt against 26, better on 53 worlds, worse on 37 (+3.2 +- 3.5). Against `fp2-plant` (forest alone):
better on 40, worse on 36. forest_plant and house_keep stay on; no longer "provisional".

**"No place for a house"** is the largest wait in the step to merchants (92 game hours in `fh2-both`), and
forest_plant made it larger (65 to 120 hours over `g1-gate` and `fh1-both`). On three worlds that waited long
(34, 1049, 2718) the game listed 15 to 46 house places at the times the agent said there was none. The agent's
own filters take them; counted on sixteen such worlds (the timeline has a field `places` now: the places left
after each filter): the sheep filter took 2,751, cloth zones 328, the bread line 285, fields 260. A sheep farm
grazes 3 tiles round its 2x2 house, so "no house within 4 tiles" keeps exactly its meadow, about 60 tiles. The
towns have 3 farms (up to 5) working at 15 to 65 %; seed 1049 at 2:30, an island of 40 x 40: four farms at 18 to
95 % and eight markets, all 15 places the game lists on their meadow.

| run | switches | mean | dead | difference against `fh1-both` | better / worse | what it showed |
|---|---|---|---|---|---|---|
| `sy30-yield` | `sheep_yield=30` | 22.26 | 17 | -7.3 +- 3.8 | 36 / 48 | cloth collapses 36 (21), cloth made at home 54 % (65), merchants 1,373 (2,797) |
| `sy45-yield` | `sheep_yield=45` | 24.91 | 14 | -4.7 +- 4.4 | 40 / 49 | cloth collapses 49 |

`sheep_yield` (in the file, 0 = off): a farm working below that share keeps no house places free. Houses on a
weak farm's meadow cost its wool, and the town's cloth goes with it. The meadow is worth more than the houses.

What that leaves: land for cloth. A cotton plantation grazes 2 tiles (about 32 field tiles) and gives 3.5 t of
wool a minute; a sheep farm needs about 60 tiles for 2.0 (game data). The plantation and the weaving mill come
with 200 citizens, after the step where the places are lacking (150 citizens), and only where the home grows
cotton: the homes the agent chooses on the 96 worlds grow it on 14 (9 fully, 5 at half speed); every home grows
grain, 82 sugar, 82 tobacco, 82 wine, 14 spices, 14 cocoa. Cotton at home is not the way; cotton from the colony
(it makes cloth there already, `col_work`, from 200 citizens) or meadow out of the town's centre is.

**Gold**, seen on the way: of 48 worlds of `fh2-both` with 150 citizens or merchants, the gold waits for
merchants on 41; on the best world (13: 721 merchants, 73,000 gold) it says "no gold known" at the end.

**Sheep farms at the edge** (`sheep_edge`, in the file, 0 = off): a farm's place is chosen by its meadow less
N tiles for every house place the game lists within 4 tiles of it.

| run | switches | mean | dead | difference against `fh1-both` | better / worse | "no place for a house" |
|---|---|---|---|---|---|---|
| `fh1-both` | the defaults | 29.61 | 11 | | | 120 game hours |
| `se4-edge` | `sheep_edge=4` | 29.59 | 16 | -0.0 +- 3.2 | 31 / 35 | 130 |
| `se8-edge` | `sheep_edge=8` | 27.63 | 15 | -1.9 +- 3.2 | 40 / 37 | 137 |

Nothing gained, and the wait for house places does not even fall: the farms are placed early (the meadow zones
are set aside from the first markets on), when the game lists few house places anywhere, so every place costs
the same. Moving the meadow would have to happen later, with farms moved, and costs their wool meanwhile.

**Forest felled for houses** (`house_fell`, in the file, 0 = off). Seed 34 at 4:30, an island of 50 x 52: the
whole island is the town's (no free land left), 183 tiles of own forest lie scattered between the houses, the
game lists 17 house places and the sheep filter leaves 2. With fewer than 4 places left, up to N 2x2 blocks of
own forest beside a road within a market's reach are felled every five minutes (not in a working forester's
reach, not on fields, meadow or land set aside).

| run | switches | mean | dead | difference against `fh1-both` | better / worse | "no place for a house" |
|---|---|---|---|---|---|---|
| `hf4-fell` | `house_fell=4` | 25.30 | 18 | -4.3 +- 3.7 | 35 / 44 | 108 game hours (120) |

It starts at a median 0:34, when the town has 8 houses and no places yet, and takes wood the town needs; the
blocks it finds later are few (seed 34: 10 in four hours). Off.

**Sheep farms work at 36 to 38 % in every run** (`g1-gate`, `fp1-plant`, `fh1-both`, `fh2-both`: the mean of
every sample from 2:00 on), with forest planted or not: a grazer eats a tile's grass, which has to grow back
(`logistics.cpp`, `Weidetier`). A farm gives about 0.4 t of cloth a minute for 60 tiles of meadow.

**What three tries say.** The home island is full by 3:00 to 5:00 on the worlds that wait for house places; the
meadow, the forest and the houses share it, and taking land from one of them for another loses as much as it
gains. More houses need more land: a second town. The score counts the residents of all the player's cities,
and the colony island stands already on 18 to 33 worlds of 96.

**Not land: the goods.** Before building houses in the colony, the samples of `se4-edge` (the defaults with the
places counter) where fewer than 4 house places were left, from 1:30 on: 957. In 760 of them the next class is
not content; the goods below 95 % there: alcohol 702, tobacco goods 434, spices 303, cocoa 244, cloth 124. The
houses do not rise, so a full island holds 6 people a house where it could hold 15 or 25. Houses in a colony
would be pioneers and settlers (0.01 and 0.03 a head); the goods are the larger lever. The home makes 19 % of its
alcohol; its alcohol chain says "no plantation: no place with enough field land" on 36 to 41 of 96 worlds from
3:00 on, and runs on 19 to 31.

**The colony does not pay within eight hours.**

| run | switches | mean | dead | difference against `fh1-both` | better / worse | colonies | what it showed |
|---|---|---|---|---|---|---|---|
| `fh1-both` | the defaults | 29.61 | 11 | | | 22 | |
| `cf1-full` | `col_full=1` | 28.22 | 11 | -1.4 +- 2.4 | 11 / 11 | 21 | 74 worlds identical: few colonies start; the colony's gates stop them first |
| `cb1-bricks` | `col_bricks=1` | 27.31 | 16 | -2.2 +- 2.4 | 10 / 13 | 28 | spices made at home 86 % (58) |
| `cb2-both` | both | 25.79 | 16 | -3.7 +- 3.5 | 23 / 22 | 28 | merchants on 9 worlds (10) |

- `col_full` (off): the colony also grows a luxury good the home grows but has no field land for (ten minutes
  "no place with enough field land").
- `col_bricks` (off): the colony is founded with 18 t of bricks in the home's Kontor, a stonemason at home or not.
  34 of 96 towns of `fh1-both` have no stonemason at the end, and most never had one: their island has no place
  for a quarry ("no place found for quarry and stonemason", tries 0), and their bricks are bought.

**A home with rock (kept: `rock_pen=900`).** The towns without a quarry (seeds 11 and 1049 looked at) have no
rock at all on their island; the game lists no quarry place. choose_home took them although an island without
rock lost 300 points: the alcohol bonus of `home_crops` (up to 300) outweighed it. Seed 11: an island with 9
rock tiles, spices and cotton (592) lost to one without rock, with wine and tobacco (603).

| run | switches | mean | dead | difference | better / worse | what it showed |
|---|---|---|---|---|---|---|
| `rp1-rock` | `rock_pen=900` | 32.43 | 14 | +2.9 +- 1.3 against `fh1-both` | 18 / 10 | 68 worlds identical (the same home); towns without a stonemason at the end 22 (34); church on 40 worlds (34); citizens 16,368 (12,767) |
| `rp2-rock` | the same, min_money=2010 | 33.12 | 16 | +4.6 +- 3.0 against `fh2-both` | 15 / 13 | merchants 3,968 (2,773) |
| `rp3-rock` | `rock_pen=1500` | 32.43 | 14 | | | the same 96 games as 900 |

Kept as the default: better on 33 worlds, worse on 23 over the two runs, bankrupt 30 of 192 against 23. The
22 towns left without a stonemason are on worlds where no island near the start has rock.

Next, in this order:

1. Alcohol at home: the plantations' field land set aside earlier (land_plan), before houses take it.
2. Gold for the best worlds (seed 13: 721 merchants, "no gold known").
3. The towns still without a quarry (22 of 96): bricks bought, or a quarry on a second island.
2. The tour for gold on worlds with merchants and a full purse (seed 13).
3. Wood made at home; towns standing still with an empty purse; the mine's order read.
4. Stonemason, school, theatre, second ship, the war.
