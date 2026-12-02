#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""An agent that plays a whole single-player game of Open1602 by rules, windowless, up the class ladder.

It starts from the logic of rule_agent.py (the opening of the first half hour) and goes on: it picks
a home island by what the map shows, grows the city to settlers, then reaches for citizens and
merchants with a quarry and stonemason, supply colonies and a ship route.  It sees only what a player
sees and gives only orders a player could click; time passes with `advance N fast`.

    python -I tools/agent/learn/full_agent.py --seed 42 --hours 8 [--params FILE] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rule_agent import Game, apart, clock, figures  # noqa: E402

# name: (lowest, highest, default, whole number?)
PARAMS: dict[str, tuple[float, float, float, bool]] = {
    "interval": (20, 90, 30, True),            # game seconds between rounds in the first two hours
    "interval_late": (30, 300, 60, True),      # and later
    "wood_buy": (0, 60, 30, True),             # the Kontor buys wood up to this stock (0: not)
    "tools_buy": (0, 60, 30, True),
    "tools_price": (60, 140, 90, True),
    "cloth_buy": (0, 40, 0, True),
    "food_buy": (0, 30, 10, True),
    "foresters_start": (2, 8, 5, True),
    "foresters_per_min": (0.0, 1.0, 0.4, False),
    "foresters_max": (6, 30, 18, True),
    "bare_pct": (0, 40, 10, True),
    "min_trees": (10, 50, 20, True),
    "fishers_start": (1, 4, 2, True),
    "residents_per_fisher": (25, 200, 80, True),
    "chapel_at": (2, 25, 8, True),
    "houses_per_chapel": (10, 40, 20, True),
    "sheep_at": (0, 30, 3, True),
    "sheep_farms": (1, 6, 3, True),
    "min_meadow": (8, 60, 18, True),
    "market2_min": (3, 20, 6, False),
    "market3_min": (8, 40, 16, False),
    "market_ring": (9, 15, 13, True),
    "market_turn": (20, 90, 60, True),
    "houses_per_round": (2, 12, 6, True),
    "houses_first_until": (0, 30, 12, True),
    "wood_reserve": (0, 12, 0, True),
    "tools_reserve": (0, 10, 4, True),
    "tax_settlers": (112, 176, 128, True),
    "tax_citizens": (112, 160, 128, True),
    "tax_merchants": (112, 160, 128, True),
    "wood_ship": (0, 1, 0, True),              # keep a wood reserve for markets on the ship (1) or not (0)
    "min_meadow_alert": (0, 24, 0, True),     # a sheep farm with fewer open meadow tiles in reach is pulled down
    "fish_site_min": (2, 30, 10, True),        # a fisher only where the place's score (fish ground in reach) is this
    "min_fish": (2, 20, 4, True),              # a fisher with fewer fish-ground tiles in reach is pulled down
    "good_island": (300, 700, 420, True),      # an island scoring this much is taken without looking further
    "chain_eff": (0.3, 1.0, 0.6, False),       # share of full speed a plantation or workshop is planned at
    "alcohol_at": (20, 1000, 120, True),         # settlers before the alcohol chain is built
    "luxury_at": (40, 1000, 150, True),         # settlers before tobacco and spices are built
    "fire_at": (15, 1000, 120, True),            # settlers before the first fire station
    "houses_per_fire": (15, 80, 35, True),
    "pub_scale": (0.8, 2.5, 1.5, False),       # tavern, school ... come at this multiple of their unlock count
    "barter_every": (300, 1800, 600, True),     # game seconds between ship trips to a natives' Kontor
    "food_v2": (0, 1, 0, True),                # 1: two fishers a round, one per 45 residents
    "sheep_v2": (0, 1, 1, True),               # 1: meadow counted on the map, farms 7 apart, houses 4 away
    "alert_fix": (0, 1, 1, True),              # 1: a market beside producers nobody collects from, roads for huts
    "rich_at": (1500, 40000, 12000, True),     # from this much gold the Kontor asks the free trader for everything
    "cloth_gate": (0, 1, 0, True),             # 1: no new houses while the settlers lack cloth
    "chain_fix": (0, 1, 1, True),              # 1: workshop before more plantations, none while the plantations idle
    "make_room": (0, 1, 0, True),              # 1: pull down houses for a public building that finds no free place
                                               # (off: the gate of 2026-11-20 lost 0.4 with it, one more bankrupt world)
    "field_min": (8, 32, 22, True),            # a plantation only where so much free field land is in reach
    "buy_luxury": (0, 1, 0, True),             # 1: Kontor buy orders for alcohol, tobacco goods, spices not grown at home
    "idle_demolish": (0, 1, 0, True),          # 1: fishers, sheep farms, plantations idle 10 minutes are pulled down
    "rise": (0, 1, 1, True),                   # 1: play for the next class (the game's rule: a house rises when the
                                               # next class would be fully content): the goods only the next class
                                               # asks for are ordered from the free trader (a few tons do, nobody
                                               # uses them yet), wood is kept back for rising houses, the classes
                                               # above settlers pay tax_up (at a low tax a class asks for fewer
                                               # goods), houses make room for public buildings
    "tax_up": (64, 128, 96, True),             # with rise: the tax of citizens, merchants and aristocrats
    "tax_arist": (64, 128, 64, True),          # the aristocrats' tax once there are some (an empty class is at the
                                               # normal tax in the game: the first house needs 5.02 of the six goods
                                               # fully supplied; at 64 the class and the houses that follow ask for
                                               # 3.4)
    "rich_shop": (0, 20000, 0, True),          # from this purse the ship buys wood below 25 t in store (40 t), tools
                                               # below 15 t (20 t, where a Kontor sells any) and, from 100 settlers,
                                               # bricks below 30 t (40 t); 0: only when they have run out (ship_base).
                                               # At 4,000 (i1-shop): 28.2 against 32.5, merchants 50 minutes earlier
                                               # on 7 worlds instead of 9: not told apart from the noise, left off
    "tailor": (0, 1, 1, True),                 # 1: a tailor once merchants live in town (clothes are one of the six
                                               # goods of the aristocrats; 200 citizens unlock it). It takes 2 t of
                                               # cloth a minute: built with 30 t of cloth in store, switched off
                                               # above 12 t of clothes or below 15 t of cloth
    "rise_pubs": (0, 1, 0, True),              # with rise: public buildings at their unlock count, paid down to 300 gold
    "rise_buy": (0, 1, 0, True),               # with rise: the ship also buys food and bricks
    "tax_dyn": (0, 1, 0, True),                # with rise: each class pays the highest tax its supply still contents
    "cloth_ship": (0, 30, 0, True),            # minutes of cloth the ship keeps in store (0: it buys cloth only once
                                               # the town is short); cloth is bought down to 300 gold in the purse
    "weavers_on": (0, 1, 1, True),             # 1: an empty purse does not switch off the weaving huts (without cloth
                                               # the settlers go back to pioneers and the taxes with them)
    "trade_sync": (0, 1, 0, True),             # 1: a buy order the Kontor refused is forgotten (and asked again), and
                                               # the four buy places are counted by the orders that stand
    "max_houses": (0, 400, 0, True),           # no more houses than this (0: no limit)
    "open_fix": (0, 2, 1, True),               # 1: after founding, the ship sails up to the Kontor until it can unload
    "ship_base": (0, 1, 1, True),              # 1: the ship also buys wood, tools, food and bricks when they run low
    "pub_scale_up": (0.8, 2.5, 1.5, False),    # like pub_scale, for church, bathhouse, college, theatre
    "idle_work": (0, 1, 0, True),              # 1: a rum distillery, tobacco workshop or weaving hut that got no raw
                                               # good for 15 minutes is pulled down (it costs gold every minute), and
                                               # workshops are built only for plantations that work
    "forest_keep": (0, 1, 0, True),            # 1: no house within a forester's reach (felled forest grows again
                                               # unless something is built on it; planting more is refused there),
                                               # and a forester is given 25 minutes before it counts as bare
    "bid_pct": (0, 100, 0, True),              # the price of every buy order, in percent of the good's base price
                                               # (0: the old prices, mostly the full base price). The Kontor pays
                                               # what it offers, and the free trader sells above his own cost,
                                               # which is half the base price or less
    "ess_floor": (0, 2000, 0, True),           # fishers, foresters, sheep farms and weaving huts are built while the
                                               # purse holds more than this (0: only above min_money, like the rest)
    "grain": (0, 3, 3, True),                  # bread lines at most (0: none): a line is four grain farms with their
                                               # fields, two mills and a bakery, 3.2 t of food a minute for 35 gold;
                                               # from 75 settlers, when the fishers do not feed the town
    "bread_plan": (0, 1, 1, True),             # 1 (with grain and land_plan): the bread line as a whole. A grain farm
                                               # sows its own twelve fields (reach 1, forest or not) and wants a road
                                               # at its side; the old rule built two farms and a mill, never the
                                               # bakery, and fishers beside them. Now: lines by the food the town
                                               # uses beyond what its fishers give (they work at half speed
                                               # everywhere), the land of four farms set aside close together, the
                                               # line built in the order farm, farm, mill, bakery, farm, farm, mill
                                               # without waiting for what is being saved for, and no more fishers by
                                               # the number of residents once a line is wanted
    "bread_ahead": (0, 1, 0, True),            # bread_plan, 1: once the lines wanted stand, the land of the next
                                               # one is set aside as well
    "bread_gap": (0.2, 1.5, 0.6, False),       # bread_plan: a line is wanted when the town uses this share of a
                                               # bakery's 3.16 t a minute more than its fishers and butchers give
    "own_tools": (0, 2, 0, True),              # 1: from 120 settlers an ore mine, a smelter and a toolmaker are built
                                               # (1,350 gold, 16 t tools, 23 t wood, 14 t bricks), after the
                                               # stonemason and a public building that waits for material. The
                                               # chain works in bursts (110 gold a minute working, 40 resting): a
                                               # mine that works on digs a small vein (80 t) out in an hour
    "tools_full": (15, 60, 30, True),          # own_tools: the toolmaker rests with this many tons of tools in store
    "tools_low": (4, 30, 12, True),            #            and works again at this many
    "mat_lock": (0, 2, 0, True),               # 1: the city panel's switch "no building material for the houses" is
                                               # set while the stonemason or the tool chain waits for tools or wood
                                               # only: a rise takes 1 to 3 t of tools the moment they lie in store.
                                               # Meanwhile the Kontor's order for tools stands at its full level
                                               # whatever the purse. 2: also for the first public building of a
                                               # kind. Needs a game with the control command `materials` (2026-11-30)
    "lock_max": (300, 7200, 1800, True),       # mat_lock: seconds the lock stays at a stretch; then ten minutes free
    "rock_pen": (0, 2000, 900, True),          # choose_home: a home island with fewer than 4 rock tiles (no quarry:
                                               # every brick bought) loses this many points. 900 since 2026-12-02
                                               # (300 before, outweighed by the alcohol bonus of home_crops):
                                               # rp1-rock 32.4 against 29.6, rp2-rock 33.1 against 28.6; better on
                                               # 33 worlds, worse on 23, bankrupt 30 of 192 against 23; 1500 plays
                                               # the same games
    "col_bricks": (0, 1, 0, True),             # 1: the colony is founded with bricks in the home's Kontor (18 t), a
                                               # stonemason at home or not (34 of 96 homes have no place for a
                                               # quarry); 0: only with a stonemason at home. 2026-12-02: 27.3
                                               # against 29.6, colonies on 28 worlds (22): off
    "col_full": (0, 1, 0, True),               # 1: the colony also grows a luxury good the home grows but has no field
                                               # land left for (ten minutes "no place with enough field land").
                                               # 2026-12-02: 28.2 against 29.6, 74 of 96 worlds unchanged: off
    "house_fell": (0, 12, 0, True),            # fewer than 4 house places left: up to this many 2x2 blocks of own
                                               # forest beside a road within a market's reach are felled, every five
                                               # minutes (not in a working forester's reach, not on fields, meadow,
                                               # land set aside or guarded); 0: none. At 4 (2026-12-02): 25.3
                                               # against 29.6, starts at 0:34 and takes the town's wood: off
    "sheep_edge": (0, 12, 0, True),            # a sheep farm's place: its meadow less this many tiles for every house
                                               # place the game lists within its meadow (4 tiles); 0: meadow alone.
                                               # At 4 and 8 (2026-12-02): 29.6 and 27.6 against 29.6, the wait for
                                               # house places unchanged: off
    "sheep_yield": (0, 100, 0, True),          # a sheep or cattle farm working below this many percent keeps no
                                               # house places free; 0: every farm does. At 30 and 45 (2026-12-02):
                                               # 22.3 and 24.9 against 29.6, cloth collapses doubled: off
    "house_keep": (0, 1, 1, True),             # 1: while a building is saved for, houses (3 t of wood, no tools) are
                                               # still built with the wood beyond what the buildings saved for cost
                                               # (on since 2026-11-30 with forest_plant: fh1-both 29.6 against
                                               # 26.0, bankrupt 11 of 96 against 24; repeated 2026-12-02, fh2-both
                                               # 28.6 against 25.3, bankrupt 12 against 26)
    "tools_money": (2500, 20000, 4500, True),  # own_tools: the purse the mine is started with
    "barter_fix": (0, 2, 0, True),             # 1: a barter trip only for a good the town holds less than 8 t of, and
                                               # paid only from cloth beyond 15 minutes of the town's own need (the
                                               # trips took 10 t of cloth every ten minutes: seed 314 lost its cloth
                                               # and half its settlers with a Kontor full of spices)
    "sheep_keep": (0, 6, 4, True),             # no house within this many tiles of a sheep or cattle farm (0: houses
                                               # may fill its meadow, and the farm then gives no wool)
    "cloth_hold": (0, 150, 80, True),           # tons of cloth the Kontor asks the free trader for at all times (0: the
                                               # old way, which in fact leaves an order of 40 t standing from the
                                               # first minutes, when the purse is above rich_at)
    "hut_near": (0, 15, 6, True),              # a sheep farm that gives wool gets a weaving hut within this many tiles
                                               # (0: the huts all stand by the first farm, out of reach of the others)
    "tools_hold": (0, 100, 0, True),           # tons of tools the Kontor asks the free trader for at all times (0: 30 t
                                               # with a full purse, 10 t below min_money + 1500)
    "tools_hold_price": (70, 140, 90, True),   # what it offers for them (the base price is 140, his cost 70)
    "wood_hold": (0, 100, 0, True),            # the same for wood, at 30
    "food_hold": (0, 100, 0, True),            # the same for food, at 26 (0: 10 t with a full purse, 3 t below it)
    "forest_plant": (0, 1, 1, True),           # 1 (kept 2026-11-30: better on 111 of 192 worlds, worse on 66, bankrupt
                                               # 37 against 50; the mean +6.4 and +0.4 in two runs of 96; towns held
                                               # 0.6 foresters after five hours and lived on bought wood; with
                                               # forest_keep it sinks: 48 of 96 bankrupt): forest (5 gold a tile; it
                                               # grows back after felling and no house
                                               # is built on it) is planted on the free land in every forester's
                                               # reach, again every ten minutes; a forester without enough trees gets
                                               # 25 minutes for them to grow; and with no dense forest left in reach
                                               # a forester goes where trees and free land together fill its reach
    "fire_first": (0, 1, 0, True),             # 1: fire stations are the first thing a round pays for, from 15
                                               # settlers on (their unlock), and houses wait up to five minutes
                                               # for the wood of one. The game's rule: with 80 pioneers or more a
                                               # fire breaks out at every third to seventh city event
    "pioneer_cap": (0, 400, 0, True),          # no new house while so many pioneers live in town (0: no limit); new
                                               # houses only add pioneers, and pioneers are what burns
    "cloth_floor": (0, 100, 0, True),          # no new house while the cloth in store is below this share (percent)
                                               # of what the Kontor is asked to hold (cloth_hold, or its room if
                                               # that is less), from 60 settlers on (0: houses come whatever the
                                               # cloth). A town that outgrows its cloth loses its settlers at once
    "meadow_clear": (0, 1, 1, True),           # 1: every five minutes the forest standing in a sheep or cattle farm's
                                               # reach is felled (the demolish tool on own forest, free of charge).
                                               # Seen 2026-11-29: the farms' meadow grows over with forest (32 meadow
                                               # tiles at 1:00, none at 3:00) and the towns then make a quarter of
                                               # the cloth they use; felling took three farms from 0-4% busy to
                                               # 55-80% in twelve minutes
    "sheep_plan": (0, 1, 1, True),             # 1: as many sheep farms as the town's use of cloth asks for (0.6 t of
                                               # cloth a minute from a farm on open meadow, a third more than is
                                               # used now, ten at most), and a weaving hut for every two farms
    "home_crops": (0, 400, 300, True),           # what an island's crops add to its score when the home is chosen:
                                               # this much for alcohol (wine or sugar cane), two thirds of it for
                                               # tobacco, a third for spices; half of each for a crop at half speed.
                                               # 2026-11-29: on three quarters of the homes neither alcohol nor
                                               # tobacco grows at all, and the towns buy what the citizens ask for
    "chain_plan": (0, 1, 0, True),             # 1: the town makes what it uses of alcohol, tobacco goods and spices:
                                               # the chain starts when the game unlocks it (40 settlers; tobacco and
                                               # spices at 60), also on a crop the island grows at half speed;
                                               # plantations are planned at 45% of full speed for a fifth more than
                                               # is used, another one six minutes after the last unless those that
                                               # stand are under 12% busy; one workshop for what the plantations give
                                               # (never more workshops than plantations), set five tiles off so that
                                               # it does not stand in the fields
    "pub_purse": (0, 20000, 0, True),          # from this much gold in the purse a further tavern or school is built
                                               # where eight settlers' houses lack one, five minutes after the last
                                               # public building, whatever the balance and the luxury store say (0:
                                               # the gates of pub_pace). Towns stuck below 150 citizens had 63% of
                                               # their settlers' houses out of reach of school or tavern and 7,800
                                               # gold in the purse (2026-11-29)
    "core": (0, 30, 0, True),                  # houses only within this many tiles of the town's first market (0: any
                                               # place the game offers). A tavern and a school reach 12 tiles, a
                                               # college 15. 2026-11-29: towns stuck below the 150 citizens of the
                                               # church had 80 houses, five of them citizens', and 63% of the
                                               # settlers' houses out of reach of school or tavern
    "col_hold": (0, 1, 0, True),               # 1: while the colony's cargo is short of wood or tools nothing else
                                               # takes them (fifteen minutes, then as long a rest)
    "tour_at": (0, 600, 150, True),            # tour: the settlers (and above) the town has when the ship leaves; with 0,
                                               # from minute 8, merchants came an hour and a half later (d1, d3)
    "tour": (0, 2, 2, True),                   # 2: one island at a time, when the ship has no errand and the town has
                                               # 150 citizens (it looked at four islands before, and stopped outside
                                               # those it had not seen). 1: all in one go, from
                                               # tour_at settlers; six points lost (e2-tour), the ship is away for
                                               # half an hour when the town needs its shopping.
                                               # 1: from minute 8 the ship sails to every island whose crops are not
                                               # known, the nearest first, and explores it (it sails to the edge of
                                               # the island's rectangle on its side: a ship sent to the middle of an
                                               # island not seen yet stops outside and "explore" is refused). The
                                               # crops and the ore and gold of the whole world are known after it
    "gold": (0, 1, 1, True),                   # 1: jewellery. Once merchants live in town: a gold mine where gold is
                                               # known and no computer player or pirate has a city (at home, at the
                                               # colony's Kontor, or at a Kontor founded for it beside the deposit:
                                               # 13 t of tools, 26 t of wood, 5 t of bricks on board), the ship
                                               # fetches the gold, and from 250 merchants a goldsmith at home works
                                               # it (the first aristocrat's house needs a little jewellery)
    "gold_claim": (0, 1, 0, True),             # gold, 1: the Kontor beside the deposit is founded from 150 citizens,
                                               # before a computer player takes the island (0: with the first
                                               # merchants, Kontor and mine in one trip). Tried only together with
                                               # Kontors beside computer players' cities (d2-claim): on free islands
                                               # alone it is not measured
    "col_work": (0, 1, 1, True),               # 1 (with colony): the colony also makes what needs a workshop there:
                                               # tobacco goods where the home grows no tobacco, and cloth from
                                               # cotton once 200 citizens unlock the plantation and the weaving
                                               # mill. One workshop for every two plantations, built from the
                                               # colony's stock like them; the ship fetches the finished goods
    "colony": (0, 1, 1, True),                 # 1: what the home island does not grow at all (wine for alcohol,
                                               # spices, cocoa) is grown on a second island of the player's own. From
                                               # 120 settlers, with a stonemason, 3,000 gold, a balance of +100 and
                                               # 8 t of tools, 13 t of wood, 16 t of bricks in store: the ship loads
                                               # them, founds a Kontor on the best island of known crops with free
                                               # land and no city of a computer player or the pirates (where it
                                               # already lies within unloading reach of the place), and unloads; two
                                               # plantations a good are built from that stock, with a road to the
                                               # Kontor and their fields, two more once those work. The ship fetches
                                               # the goods when 8 t wait and brings what the next plantation lacks;
                                               # islands of unknown crops are explored when it has no shopping to
                                               # do. What needs a workshop there: col_work. Colonies are kept on
                                               # Lukas's word (2026-11-29): spices are grown, not bought
    "fell_safe": (0, 1, 1, True),              # 1: before trees are felled (for a new plantation's fields, on a sheep
                                               # farm's meadow) the map is read anew. The demolish tool pulls down
                                               # whatever stands on the tile, and the agent's map is up to 150
                                               # seconds old: a plantation built on forest in that time had its own
                                               # tiles felled, and was gone with the 300 gold and 8 t of bricks it
                                               # cost (seen 2026-11-29 when a colony was founded by hand)
    "zone_guard": (0, 1, 1, True),             # 1 (with land_plan): the fields of a plantation or grain farm, and the
                                               # land set aside for them, stay free of everything else. A road is
                                               # laid along a way that goes round them (the game's own way between
                                               # two points runs straight through), and a building given to the game
                                               # as "near this point" is put on the nearest place outside them, with
                                               # its road. Seen 2026-11-29 on three worlds at minute 300: plantations
                                               # with 9 to 18 of their 28 fields, 7 to 13 tiles of their reach under
                                               # roads, the rest under a chapel, a sheep farm, a workshop, a market
    "sheep_zone": (0, 1, 1, True),             # 1 (with land_plan): the meadow of the next two sheep farms is set
                                               # aside as well (a place with 34 of 60 tiles of ground or forest in
                                               # reach, in a market's reach, eight tiles from other farms and seven
                                               # from the plantations' land): no house within four tiles, no market
                                               # within seven; sheep farms are built there first
    "land_plan": (0, 1, 1, True),              # 1: the town's land is planned before the town takes it. Every five
                                               # minutes, for alcohol, tobacco goods and spices the island grows: the
                                               # best places for their plantations in a market's reach are set aside
                                               # (two for alcohol, one each for the others, one more per 250
                                               # settlers, four at most): no house in their reach, no market within
                                               # seven tiles, the workshop five tiles off. The chains start when the
                                               # game unlocks them (40 settlers; tobacco and spices at 80) and are
                                               # built on that land. Seen 2026-11-29: a town of 492 settlers had no
                                               # plantation after 150 minutes, its field land built over, and the
                                               # one it got later had a market in its fields
    "exact_farms": (0, 1, 1, True),            # 1: sheep farms, plantations, grain farms and foresters are built on the
                                               # very place chosen for its meadow, field land or forest, with a road
                                               # laid to it. Before, a place no road touched yet was given to the
                                               # game as "the nearest place to it" (auto), and the game's nearest
                                               # place with a road lay in the town: the farm then stood among houses
    "field_keep": (0, 1, 1, True),             # 1: no house within a plantation's or grain farm's reach (radius 2:
                                               # its fields), also not round a place a plantation was ordered for in
                                               # the last five minutes; and before a new plantation's fields are
                                               # planted the forest in its reach is felled. 2026-11-29: plantations
                                               # stood a quarter busy with 7 to 21 of their 32 fields ("plant more
                                               # fields"), houses all around them
    "crit_save": (0, 1, 1, True),              # 1: what the ladder cannot go on without gets the wood and tools
                                               # first: while the first stonemason (with its quarry) or the first
                                               # tavern, school, church ... is short of wood or tools and the gold
                                               # is there, no house and nothing else that takes them is built, for
                                               # fifteen minutes at most, then fifteen minutes' rest. The ledger of
                                               # 2026-11-29: the first tavern waits 50 game hours of 190 for its
                                               # bricks, most of them because the stonemason never had 8 t of wood
    "pub_first": (0, 1, 1, True),              # 1: the first tavern, school, church, bathhouse, college and theatre
                                               # are built the moment the game unlocks them (50 settlers, 100
                                               # settlers, 150 citizens ...), whatever pub_scale, pub_pace and the
                                               # balance say: the ledger of 2026-11-29 showed 91 of the 226 game
                                               # hours before citizens spent waiting at these gates of the agent's
                                               # own, with 5,000 gold in the purse (a tavern costs 15 a minute)
    "pub_pace": (0, 1, 1, True),               # 1: a tavern, school, church, bathhouse, college or theatre is built
                                               # only when the balance stays above zero with its running cost, ten
                                               # minutes after the last one, and (beyond the first of its kind)
                                               # while the goods of the class above settlers last 15 minutes. Seen
                                               # 2026-11-20: towns with 20,000 gold went bankrupt within two hours
                                               # of their first citizens (three taverns, three schools, a church
                                               # and a bathhouse for 450 gold a minute, and the stored spices gone)
    "rich_tools": (70, 140, 90, True),         # what a full purse offers the free trader for a ton of tools
    "road_fix": (0, 1, 1, True),               # 1: a building the game reports without a road gets one to the nearest
                                               # market also when no road lies near it
    "save_up": (0, 1, 0, True),                # 1: while a market, quarry, stonemason or public building waits for
                                               # wood or tools, no house and no other building takes them
    "rise_wood": (0, 12, 4, True),             # with rise: tons of wood kept for rising houses
    "min_money": (300, 6000, 2000, True),      # no new building below this much gold
}


def defaults() -> dict[str, float]:
    return {k: v[2] for k, v in PARAMS.items()}


def clamp(params: dict[str, float]) -> dict[str, float]:
    out = {}
    for k, (lo, hi, default, whole) in PARAMS.items():
        v = min(hi, max(lo, float(params.get(k, default))))
        out[k] = int(round(v)) if whole else round(v, 3)
    return out


ROOT = Path(__file__).resolve().parents[3]
DATA = json.loads((ROOT / "tools" / "planner" / "game_data.json").read_text(encoding="utf-8"))
COST: dict[str, tuple[float, float, float, float]] = {
    n: (b["build_cost"]["gold"], b["build_cost"]["tools_t"], b["build_cost"]["wood_t"], b["build_cost"]["bricks_t"])
    for n, b in DATA["buildings"].items()}


# building -> (the good it makes, tons a minute at full speed)
MAKES: dict[str, tuple[str, float]] = {
    n: (b["production"]["ware"], b["production"]["t_per_min_at_full_speed"])
    for n, b in DATA["buildings"].items() if (b.get("production") or {}).get("ware")}

# good -> options of (plantation, field, workshop or None, crop name in the island's crop list)
CHAINS: dict[str, list[tuple[str, str, str | None, str]]] = {
    "alcohol": [("winery", "vines", None, "wine"), ("sugarcane_plantation", "sugarcane_field", "rum_distillery", "sugar")],
    "tobacco_goods": [("tobacco_plantation", "tobacco_field", "tobacco_products", "tobacco")],
    "spices": [("spice_plantation", "spice_field", None, "spices")],
    "cocoa": [("cocoa_plantation", "cocoa_field", None, "cocoa")],
}


# plantation -> its field
FIELD_OF: dict[str, str] = {o[0]: o[1] for opts in CHAINS.values() for o in opts}

# colony: the goods a second island gives: good -> (plantation, field, crop in the island's list, workshop or None)
COLONY: dict[str, tuple[str, str, str, str | None]] = {
    "alcohol": ("winery", "vines", "wine", None), "spices": ("spice_plantation", "spice_field", "spices", None),
    "cocoa": ("cocoa_plantation", "cocoa_field", "cocoa", None),
    "tobacco_goods": ("tobacco_plantation", "tobacco_field", "tobacco", "tobacco_products"),
    "cloth": ("cotton_plantation", "cotton_field", "cotton", "weaving_mill")}
FIELD_OF.update({v[0]: v[1] for v in COLONY.values()})


# exact_farms: the buildings that live on the land in their reach (meadow, fields, forest)
EXACT = ("sheep_farm", "cattle_farm", "winery", "sugarcane_plantation", "tobacco_plantation", "spice_plantation",
         "cocoa_plantation", "cotton_plantation", "grain_farm", "forester")
# meadow_clear: the farms whose fields stand around them (reach 2) and are not felled as forest
FIELD_FARMS = ("winery", "sugarcane_plantation", "tobacco_plantation", "spice_plantation", "cocoa_plantation",
               "cotton_plantation", "grain_farm")
# ess_floor: what a town lives on (food, cloth, wood)
ESSENTIAL = ("fishers_hut", "forester", "sheep_farm", "weaving_hut")
# bread_plan: a bread line's buildings
BREAD = ("grain_farm", "grain_mill", "bakery")
# own_tools: the chain, in the order it is built
TOOL_CHAIN = ("ore_mine", "ore_smelter", "toolmaker", "deep_ore_mine")
# save_up: the buildings wood and tools are saved for
SAVE_FOR = ("marketplace", "quarry", "stonemason", "tavern", "school", "church", "bathhouse", "college", "theatre",
            "fire_station")
# with rise: the producers that get a market beside them when nobody collects their goods
FULL_RISE = ("stonemason", "tobacco_plantation", "sugarcane_plantation", "winery", "spice_plantation",
             "cocoa_plantation", "tobacco_products", "rum_distillery")
# public building, the class whose inhabitants unlock it, and how many (in this city)
PUBLIC = [("tavern", "settlers", 50), ("school", "settlers", 100), ("church", "citizens", 150),
          ("bathhouse", "citizens", 210), ("college", "merchants", 250), ("theatre", "merchants", 300)]


def gold_island_wanted(islands_text: str) -> int | None:
    """Hook for the jewellery part of the game (another agent's): the island whose gold deposit the city wants, or
    None. Gold mines need a known deposit (`islands` lists them after `explore`), a city on that island and 150
    citizens; the goldsmith needs 250 merchants. Not played here."""
    return None


TAX_KNOTS = ((0, 76), (76, 89), (102, 102), (115, 108), (128, 128), (140, 147), (166, 213), (179, 256), (192, 352),
             (254, 640))


def tax_curve(rate: int) -> float:
    """How much supply a class asks for at a tax rate (128 = normal -> 128): the game's curve, straight lines
    between its knots."""
    for (x0, y0), (x1, y1) in zip(TAX_KNOTS, TAX_KNOTS[1:]):
        if x0 <= rate <= x1:
            return y0 + (y1 - y0) * (rate - x0) / (x1 - x0)
    return 640.0


BASE_PRICE = {"wood": 30, "tools": 140, "food": 26, "cloth": 50, "bricks": 45, "alcohol": 80, "spices": 60,
              "cocoa": 50, "tobacco_goods": 100, "clothes": 200, "jewellery": 900}


def rate_of(name: str) -> float:
    """Tons a minute a building makes at full speed (planner data)."""
    return DATA["buildings"][name]["production"]["t_per_min_at_full_speed"]


def class_need(cls: str, good: str) -> float:
    """Tons a minute 100 inhabitants of a class consume of a good (planner data)."""
    for c in DATA["classes"]:
        if c["name"] == cls:
            for n in c["needs"]:
                if n["ware"] == good:
                    return n["t_per_100_inhabitants_per_min"]
    return 0.0


# ---------------------------------------------------------------- the map

WALK = set(".:tT,")   # tiles a road may cross (free land, own land, forest, foreign land)


def parse_map(text: str) -> list[str]:
    """Rows of an island map (row y at index y); empty when the island is not discovered."""
    rows: dict[int, str] = {}
    for line in text.splitlines():
        head = line[:4].strip()
        if head.isdigit() and len(line) > 5 and line[4] == " ":
            rows[int(head)] = line[5:]
    if not rows:
        return []
    return [rows.get(y, "") for y in range(max(rows) + 1)]


def tile(rows: list[str], x: int, y: int) -> str:
    if 0 <= y < len(rows) and 0 <= x < len(rows[y]):
        return rows[y][x]
    return "~"


def reach_region(rows: list[str], x: int, y: int, radius: int) -> set[tuple[int, int]]:
    """Tiles a road from beside (x, y) can reach on land within `radius` (Chebyshev) of it."""
    seen: set[tuple[int, int]] = set()
    todo = [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx or dy)]
    todo = [t for t in todo if tile(rows, *t) in WALK]
    seen.update(todo)
    while todo:
        cx, cy = todo.pop()
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if (nx, ny) not in seen and max(abs(nx - x), abs(ny - y)) <= radius and tile(rows, nx, ny) in WALK:
                seen.add((nx, ny))
                todo.append((nx, ny))
    return seen


def site_quality(rows: list[str], x: int, y: int, radius: int = 15) -> float:
    """How good the land is around a Kontor at (x, y): free reachable land, forest, meadow windows."""
    region = reach_region(rows, x, y, radius)
    free = sum(1 for t in region if tile(rows, *t) in ".:")
    trees = sum(1 for t in region if tile(rows, *t) in "tT")
    meadow = 0
    forest = 0
    for cx in range(x - radius, x + radius + 1, 2):
        for cy in range(y - radius, y + radius + 1, 2):
            if (cx, cy) not in region:
                continue
            win = [tile(rows, cx + dx, cy + dy) for dx in range(-3, 4) for dy in range(-3, 4)]
            meadow += win.count(".") >= 24
            forest += sum(1 for c in win if c in "tT") >= 20
    return min(free, 450) + min(trees, 200) * 0.6 + min(meadow, 12) * 12 + min(forest, 12) * 8


ROADS = set("=#+")


def road_distance(rows: list[str]) -> dict[tuple[int, int], int]:
    """Steps over land from the nearest road, square, market or Kontor to every tile a road can reach."""
    dist: dict[tuple[int, int], int] = {}
    todo: list[tuple[int, int]] = []
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in "=#+MK":
                dist[(x, y)] = 0
                todo.append((x, y))
    k = 0
    while k < len(todo):
        x, y = todo[k]
        k += 1
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (nx, ny) not in dist and tile(rows, nx, ny) in WALK | ROADS:
                dist[(nx, ny)] = dist[(x, y)] + 1
                todo.append((nx, ny))
    return dist


def sea_near(rows: list[str], pt: tuple[int, int]) -> tuple[int, int]:
    """The tile of the open sea (reachable from the map's border over sea tiles) nearest to pt."""
    h = len(rows)
    w = max(len(r) for r in rows)
    seen = {(x, y) for x in range(w) for y in range(h) if (x in (0, w - 1) or y in (0, h - 1)) and tile(rows, x, y) == "~"}
    todo = list(seen)
    while todo:
        x, y = todo.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and tile(rows, nx, ny) == "~":
                seen.add((nx, ny))
                todo.append((nx, ny))
    return min(seen, key=lambda t: apart(t, pt)) if seen else pt


def island_score(rows: list[str]) -> float:
    """What an island is worth as a home: usable land, meadow, forest, rock and ore."""
    flat = "".join(rows)
    land = flat.count(".") + flat.count("t")
    rock = flat.count("^")
    ore = flat.count("O")
    return land + (150 if rock >= 4 else -400) + (100 if ore >= 4 else 0)


# ---------------------------------------------------------------- the agent

def way(rows: list[str], x: int, y: int, w: int, h: int, blocked: set = frozenset(),
        walk: str = ".:tT,") -> list[tuple[int, int]] | None:
    """The tiles of a road from a building of w x h at (x, y) to the nearest road, market or Kontor, not over
    `blocked` and not over the building's own place; [] when a road touches it already, None when there is no way."""
    ring = [(x + dx, y - 1) for dx in range(w)] + [(x + dx, y + h) for dx in range(w)] + \
        [(x - 1, y + dy) for dy in range(h)] + [(x + w, y + dy) for dy in range(h)]
    if any(tile(rows, *t) in ROADS for t in ring):
        return []
    own = {(x + dx, y + dy) for dx in range(w) for dy in range(h)}
    seen = {st: None for st in ring if tile(rows, *st) in walk and st not in blocked}
    todo = list(seen)
    k = 0
    while k < len(todo) and k < 1500:
        cx, cy = todo[k]
        k += 1
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if (nx, ny) in seen or (nx, ny) in own:
                continue
            ch = tile(rows, nx, ny)
            if ch in ROADS or ch in "MK":
                path = [(cx, cy)]
                while seen[path[-1]] is not None:
                    path.append(seen[path[-1]])
                path.reverse()
                return path + ([(nx, ny)] if ch in ROADS else [])
            if ch in walk and (nx, ny) not in blocked:
                seen[(nx, ny)] = (cx, cy)
                todo.append((nx, ny))
    return None


def field_orders(island: int, rows: list[str], field: str, x: int, y: int) -> list[str]:
    """The orders that plant the reach (radius 2) of the plantation at (x, y), row by row, each from the first to
    the last tile of the player's own land (ground or forest) in it: the game takes the city of an order from its
    first tile, and refuses the whole order when that tile lies outside."""
    out = []
    for ty in range(y - 2, y + 4):
        own = [tx for tx in range(x - 2, x + 4) if tile(rows, tx, ty) in ":T"]
        if own:
            out.append(f"build-many {field} {island} {own[0]} {ty} {own[-1]} {ty}")
    return out


def road_pieces(island: int, path: list[tuple[int, int]]) -> str:
    """The orders that lay a road along `path`, one for every straight piece."""
    if len(path) == 1:
        return f"road {island} {path[0][0]} {path[0][1]} {path[0][0]} {path[0][1]}"
    cmds, start = [], path[0]
    for i in range(1, len(path)):
        if i == len(path) - 1 or (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]) != (
                path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]):
            cmds.append(f"road {island} {start[0]} {start[1]} {path[i][0]} {path[i][1]}")
            start = path[i]
    return " ; ".join(cmds)


def first_line(text: str) -> str:
    """The first line of an answer; empty when the port answered nothing."""
    lines = text.splitlines()
    return lines[0] if lines else ""


def hd(a: dict, b: dict) -> int:
    """Distance between two houses of a `houses` listing."""
    return max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"]))


class Stalled(Exception):
    """The game makes no progress in game time."""


class Bankrupt(Exception):
    """The game ended: the player was bankrupt."""


class Agent:
    """One game, played from an empty world."""

    def __init__(self, g: Game, params: dict, seed: int, hours: float, verbose: bool, home: int | None = None):
        self.g = g
        self.p = clamp(params)
        self.seed = seed
        self.end = int(hours * 3600)
        self.verbose = verbose
        self.force_home = home
        self.log: list[str] = []
        self.timeline: list[dict] = []
        self.next_sample = 1800
        self.note = "ok"
        self.ship = 1
        self.island = -1
        self.city = 0
        self.kontor = (0, 0)
        self.size = (0, 0)
        self.rows: list[str] = []
        self.now = 0
        self.last_progress = time.time()
        self.last_clock = -1
        self.built_at: dict[tuple[int, int], int] = {}
        self.taxed: set[str] = set()
        self.last_market = -999
        self.market_pos: list[tuple[int, int]] = []
        self.map_at = -999
        self.idle_since: dict = {}
        self.last_any_pub = -999
        self.fire_wait: int | None = None
        self.forest_at: dict = {}        # forester -> when forest was last planted in its reach
        self.forest_new = -999
        self.last_hut = -999
        self.tools_at = -999             # own_tools: when the last building of the chain was ordered
        self.mine_site: tuple | None = None
        self.hold: set = set()           # buildings wood and tools are kept for over the rounds
        self.hold_since = -999
        self.hold_off = -9999
        self.no_ore = False
        self.tools_try = 0
        self.tools_wait = ""             # own_tools: what the chain waits for (timeline)
        self.tools_lock = ""             # own_tools: the chain's building that waits for tools or wood only
        self.tools_off = False           # own_tools: the toolmaker rests (tools_full in store)
        self.smelt_off = False           # own_tools: the smelter rests (iron for the next tools in store)
        self.ore_off = False             # own_tools: the mine rests (ore in store)
        self.ore_on_at = -999            # own_tools: since when the mine works
        self.ore_idle = 0                # own_tools: rounds in a row the working mine stood idle and empty
        self.vein = ""                   # own_tools: "gone" (dug out), "deep" (a big vein: the deep mine digs on)
        self.locked = False              # mat_lock: the houses get no building material
        self.lock_at = -9999             # mat_lock: when the lock was set
        self.lock_rest = -9999           # mat_lock: when a lock ran out (ten minutes free follow)
        self.lock_seen = 0
        self.lock_total = 0              # mat_lock: seconds locked in all (timeline)
        self.lock_why = ""
        self.house_kept = ""             # house places left after each filter (timeline)
        self.fell_at = -999              # house_fell: when forest was last felled for houses
        self.no_land: dict = {}          # col_full: good -> since when its chain at home finds no field land
        self.fell_n = 0                  # house_fell: blocks felled in all (timeline)
        self.tools_asked = False         # mat_lock: a key building waits for tools (the Kontor's order stands full)
        self.ore_market = False          # own_tools: a marketplace was built towards ore out of the roads' reach
        self.lock_held = False           # mat_lock: the lock holds wood and tools for the stonemason
        self.last_grain = -999
        self.bread_lines = 0              # bread_plan: the lines the town's food asks for
        self.bread_begun = False          # bread_plan: a line is begun and not finished (want() lets it pass)
        self.bread_stuck = False          # bread_plan: no place for the next grain farm
        self.bread_wait = ""              # bread_plan: what the bread waits for (for the timeline)
        self.guard_of: dict[tuple[int, int], tuple[int, int]] = {}   # zone_guard: tile of field land -> its farm
        self.col: dict | None = None      # colony: the second island once its Kontor stands
        self.col_bad: set[int] = set()    # islands where founding failed
        self.col_probed: set[int] = set()
        self.col_wait = ""                # what the colony waits for (for the timeline)
        self.tour_done = False            # tour: the ship has been round the world
        self.gold: dict | None = None     # gold: the city with the gold mine away from home (isl, city, dep, mine, stock)
        self.gold_wait = ""               # gold: what the jewellery waits for (for the timeline)
        self.gold_at = -9999              # gold: the last look for a place
        self.gold_fetch_at = -9999
        self.gold_bad: set[int] = set()   # gold: islands where no Kontor could be founded
        self.gold_mine = False            # gold: a mine of the player's works somewhere
        self.gold_off = False
        self.smith_off = False
        self.last_smith = -9999
        self.col_at = -9999
        self.fetch_at = -9999
        self.col_hold_at = -9999
        self.col_land: dict[int, int] = {}   # island -> free tiles on its map when first looked at
        self.ways: dict = {}                                         # zone_guard: (first, last) of a road -> its tiles
        self.starved_since: dict = {}    # workshop -> since when the game reports it without its raw good
        self.switched_off: set = set()
        self.bad_sheep: set = set()
        self.scouted: set = set()
        self.scout_max = 4
        self.trip: dict | None = None
        self.trip_at = -9999
        self.natives: dict = {}
        self.natives_at = -9999
        self.native_owner = None
        self.quarry_pos = None
        self.stone_at = -999
        self.bad_quarry: set = set()
        self.keep_wood = 0.0             # wood kept back for rising houses (rise)
        self.why = ""                    # what holds the next class back (timeline)
        self.watch = 0                   # the speed of a game someone watches (0: nobody watches, time runs at once)
        self.said = ""
        self.marks: dict[str, str] = {}  # step -> game time it was first reached (result)
        self.ledger: dict[str, int] = {}  # "class the houses rise to | what it waits for" -> game seconds (result)
        self.ledger_at: int | None = None
        self.pub_wait: dict[str, str] = {}  # public building not built this round -> why
        self.house_wait = ""             # why no house was ordered this round
        self.stone_wait = ""             # why the town has no working stonemason
        self.stands: dict = {}           # building -> [how many, how busy on average] (timeline)
        self.chain_wait: dict = {}       # luxury good -> why the town does not make it itself (timeline)
        self.chain_note: dict = {}       # luxury good -> why its plantation was not built when its turn came
        self.plant_pending: dict = {}    # place a plantation was ordered for -> when (field_keep)
        self.plan_at = -9999             # land_plan: when the land was last planned
        self.core: tuple[int, int] | None = None   # core: the market the town's houses stay around
        self.plan_sites: dict[str, list] = {}   # land_plan: luxury good -> places set aside for its plantations
        self.plan_tried: dict = {}       # land_plan: place set aside -> how often its plantation was ordered
        self.buying: dict = {}           # good -> [tons, price] of the standing buy orders (timeline)
        self.held: dict[str, int] = {}   # crit_save: building -> when wood and tools were first kept for it
        self.cleared_at: dict = {}       # sheep or cattle farm -> when the forest in its reach was last felled
        self.flow: dict[str, list[float]] = {}  # good -> [tons a minute the town makes, tons a minute it uses]
        self.can_rise = False            # tavern and school stand and the next class would be content (last round)
        self.lux: list[str] = []         # goods ordered from the free trader for the next class (rise)
        self.lux_victims: set = set()    # the buy orders that gave their place to them
        self.natives_bad: set = set()    # natives' Kontors the ship could not reach
        self.shops: dict = {}            # foreign Kontors with a trade treaty: (island, city) -> {good: (tons, price)}
        self.shops_at = -9999
        self.shop_no: dict = {}          # (island, city, good) a Kontor listed but did not sell -> when
        self.treaty_at = -9999
        self.short: dict = {}            # goods the next class or the highest class lacks -> its supply in percent
        self.pub_blocked: set = set()   # public buildings the game found no free place for
        self.replanted: dict[tuple[int, int], int] = {}   # plantation -> game second its fields were last planted
        self.stone_tries = 0   # quarries tried so far
        self.home_crops: dict[str, bool] = {}
        self.crops_at = -999
        self.planted: set = set()
        self.market_request = None
        self.chain_at: dict[str, int] = {}
        self.road_tried: dict = {}
        self.fish_taken: set = set()
        self.bad_fish: set[tuple[int, int]] = set()
        self.has_road: set[tuple[int, int]] = set()
        self.unload_flag = False
        self.bad_market: set[tuple[int, int]] = set()
        self.pending_market = None
        self.trade_state: dict[str, tuple] = {}
        self.rdist: dict[tuple[int, int], int] = {}
        self.last_report = -999
        self.last_food = -999
        self.last_sheep = -999
        self.last_tailor = -999
        self.tailor_off = False
        self.food_k = 0
        self.quarry = ""
        self.last_pub: dict[str, int] = {}
        self.market_no_place = 0
        self.hut_by_market = False

    # -- plumbing

    def say(self, text: str) -> None:
        if self.verbose:
            self.log.append(text)
            print(text, flush=True)

    def advance(self, seconds: float, extra: str = "") -> str:
        seconds = max(1, int(seconds))
        if self.watch:   # a game someone watches runs at the game's own speed, not at once
            answer = self.g.ctl(" ".join(f"advance {seconds} nostop {extra}".split()),
                                timeout=seconds / self.watch * 3 + 120)
            target = None if extra else self.last_clock + seconds
            while not answer and self.g.proc.poll() is None:
                # The watcher paused the game or slowed it down: wait with them until the game time has
                # passed, as long as the window is open.
                time.sleep(2)
                state = self.g.ctl("state", timeout=30)
                m = re.search(r"time (\d+):(\d+):(\d+)", state)
                if m and (target is None or int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) >= target - 1):
                    answer = state
            self.last_progress = time.time()
        else:
            answer = self.g.ctl(" ".join(f"advance {seconds} nostop {extra} fast".split()))
        if "the game is not running" in answer and self.last_clock > 600:
            # The game over screen: the city went bankrupt and the Crown's help is spent. Nothing brings it back.
            raise Bankrupt(f"at {self.last_clock // 3600}:{self.last_clock // 60 % 60:02d}")
        m = re.search(r"time (\d+):(\d+):(\d+)", answer)
        if m:
            t = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
            if t != self.last_clock:
                self.last_clock = t
                self.last_progress = time.time()
        if time.time() - self.last_progress > 120:
            raise Stalled("no progress in game time for 120 s of real time; last answer: " + answer[:300].replace(chr(10), " | "))
        return answer

    # -- the opening

    def best_center(self, rows: list[str], w: int, h: int, sheep: list, forest: list) -> tuple[tuple[int, int] | None, float]:
        """The walkable point where meadow for sheep, forest and free land lie together."""
        best_c, best_q = None, -1.0
        for cx in range(6, w - 5, 3):
            for cy in range(6, h - 5, 3):
                if tile(rows, cx, cy) in WALK:
                    q = self.value((cx, cy), rows, sheep, forest)
                    if q > best_q:
                        best_c, best_q = (cx, cy), q
        return best_c, best_q

    def value(self, pt: tuple[int, int], rows: list[str], sheep: list, forest: list) -> float:
        """What a town centre at pt is worth: meadow sites and forest sites within reach, land to build on."""
        region = reach_region(rows, pt[0], pt[1], 16)
        n_sheep = sum(1 for s in sheep if s[2] >= self.p["min_meadow"] and apart(s, pt) <= 14 and (s[0], s[1]) in region)
        n_forest = sum(1 for s in forest if s[2] >= 25 and apart(s, pt) <= 14 and (s[0], s[1]) in region)
        return 40 * min(n_sheep, 5) + 12 * min(n_forest, 8) + 0.25 * site_quality(rows, pt[0], pt[1], 12)

    def choose_home(self) -> bool:
        """Discover the nearest big islands, pick the best by their maps, found the first city."""
        g = self.g
        m = re.search(r"ship (\d+) .*? at world (\d+),(\d+)", g.ctl("ships"))
        if not m:
            return False
        self.ship, sx, sy = int(m[1]), int(m[2]), int(m[3])
        cands = []
        for im in re.finditer(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), (\w+),", g.ctl("islands")):
            i, x, y, w, h = (int(im[k]) for k in range(1, 6))
            if min(w, h) < 40 and i != self.force_home:
                continue
            if self.force_home is not None and i != self.force_home:
                continue
            tx, ty = min(max(sx, x), x + w - 1), min(max(sy, y), y + h - 1)
            cands.append((max(abs(tx - sx), abs(ty - sy)), i, tx, ty, w, h))
        cands.sort()
        best = None
        best_alcohol = False
        p_good = self.p["good_island"]
        free_seen = 0
        for d, i, tx, ty, w, h in cands[:8]:
            if free_seen >= 5:
                break
            g.ctl(f"ship-move {self.ship} {tx} {ty}")
            self.advance(900, f"until ship {self.ship}")
            info = re.search(rf"island {i}: .*?cities of: (\w+)", g.ctl("islands"))
            if info and info[1] not in ("nobody", "unknown"):
                continue
            rows = parse_map(g.ctl(f"map {i}"))
            if not rows:
                continue
            free_seen += 1
            sheep = self.places(g.ctl(f"sites sheep_farm {i} 24"))
            forest = self.places(g.ctl(f"sites forester {i} 24"))
            centre, q = self.best_center(rows, w, h, sheep, forest)
            flat = "".join(rows)
            n_sheep = sum(1 for x in sheep if x[2] >= self.p["min_meadow"])
            score = q + (60 if flat.count("^") >= 4 else -self.p["rock_pen"]) + (30 if flat.count("O") >= 4 else 0) - 0.7 * d
            if centre and not any(x[2] >= self.p["min_meadow"] and apart(x, centre) <= 14 for x in sheep):
                score -= 400
            crops = {}
            if self.p["home_crops"]:
                # the ship lies at the island and explores it (the ship panel's order, 105 seconds): what grows there
                if not g.ctl(f"explore {self.ship}").startswith("error"):
                    self.advance(110)
            cm = re.search(rf"island {i}: .*?crops: (.*?); cities", g.ctl("islands"))
            if cm and "unknown" not in cm[1]:
                crops = {w_.replace("(half)", ""): 0.5 if "(half)" in w_ else 1.0 for w_ in cm[1].split() if w_ != "none"}
            if self.p["home_crops"]:
                score += self.p["home_crops"] * (max(crops.get("wine", 0), crops.get("sugar", 0))
                                                 + crops.get("tobacco", 0) * 2 / 3 + crops.get("spices", 0) / 3)
            self.say(f"island {i}: distance {d}, quality {q:.0f}, sheep sites {n_sheep}, rock {flat.count('^')}, "
                     f"ore {flat.count('O')}, crops {crops}, score {score:.0f}")
            if centre and (best is None or score > best[0]):
                best = (score, i, w, h, rows, centre, sheep, forest)
                best_alcohol = max(crops.get("wine", 0), crops.get("sugar", 0)) >= 1.0
            # good enough: taken without looking further (with home_crops only an island that grows alcohol)
            if best is not None and best[0] >= p_good and (best_alcohol or not self.p["home_crops"]):
                break
        if best is None:
            return False
        _, self.island, w, h, self.rows, self.centre, self.sheep0, self.forest0 = best
        self.size = (w, h)
        return self.found_city()

    def found_city(self) -> bool:
        """Found the Kontor at the coast site whose surroundings are best."""
        g = self.g
        i = self.island
        info = re.search(rf"island {i}: world (\d+),(\d+)", g.ctl("islands"))
        ox, oy = int(info[1]), int(info[2])
        best_c = self.centre
        site = None
        tried: set[tuple[int, int]] = set()

        def val(r) -> float:
            return self.value((r[0], r[1]), self.rows, self.sheep0, self.forest0) - 1.5 * apart(r, best_c)

        for attempt in range(7):
            sites = g.ctl(f"kontor-sites {self.ship} {i}")
            rows = [(int(m[1]), int(m[2]), m[3].startswith("ok"), int(m[4]) if m[4] else 0, int(m[5]) if m[5] else 0)
                    for m in re.finditer(r"^\s+(\d+) (\d+): (ok|the ship is too far away)(?: \(world (\d+),(\d+)\))?",
                                         sites, re.M)]
            if self.p["open_fix"]:
                # a beach without sea beside it (an inland shore) takes a Kontor no ship can reach: only sites
                # with sea within 4 tiles
                rows = [r for r in rows if any(tile(self.rows, r[0] + dx, r[1] + dy) == "~"
                                               for dx in range(-4, 5) for dy in range(-4, 5))]
            oks = [r for r in rows if r[2]]
            far = [r for r in rows if not r[2] and (r[0], r[1]) not in tried]
            top = max(oks, key=val) if oks else None
            site = (top[0], top[1]) if top else None
            nxt = max(far, key=val) if far else None
            if nxt is None or attempt == 6 or (top is not None and val(nxt) <= val(top) + 1.0):
                break
            tried.add((nxt[0], nxt[1]))
            before = first_line(g.ctl("ships"))
            g.ctl(f"ship-move {self.ship} {nxt[3]} {nxt[4]}")
            self.advance(900, f"until ship {self.ship}")
            self.say(f"ship {before[-40:]} -> {first_line(g.ctl('ships'))[-40:]} towards site {nxt}")
        if site is None:
            return False
        def sail_up(skip: tuple | None = None) -> tuple | None:
            """The best Kontor place the ship comes within 4 tiles of (the game says how near), sailed up to."""
            oks = [(r[0], r[1]) for r in rows if r[2]]
            far_rows = [(r[0], r[1]) for r in rows if not r[2]]
            ranked = sorted(oks, key=lambda q: -val(q)) + sorted(far_rows, key=lambda q: -val(q))
            seen: set = set()
            for cand in ranked:
                if len(seen) >= 12 or any(apart(cand, t) < 5 for t in seen) or (skip and apart(cand, skip) < 8):
                    continue   # places apart from each other: a neighbour of a refused one is refused too
                seen.add(cand)
                reply = g.ctl(f"ship-move {self.ship} {ox + cand[0]} {oy + cand[1]}")
                m_ = re.search(r"\((\d+) tiles away", reply)
                if m_ is None or int(m_[1]) <= 4:
                    self.advance(900, f"until ship {self.ship}")
                    return cand
                self.say(f"Kontor place {cand} is {m_[1]} tiles from the nearest sea the ship reaches: not taken")
            self.say("no Kontor place the ship comes near")
            return None

        if self.p["open_fix"] >= 2:
            # the ship sails up to the place first
            site = sail_up() or site
        kx, ky = site
        answer = g.ctl(f"found {self.ship} {i} {kx} {ky}")
        m = re.search(r"new city: island (\d+) city (\d+)", answer)
        if not m:
            self.say(f"found failed: {answer.strip()[:200]}")
            return False
        self.city = int(m[2])
        self.kontor = (kx, ky)
        self.advance(300, f"until ship {self.ship}")
        answer = g.ctl(f"unload {self.ship} all")
        if self.p["open_fix"]:
            # a Kontor may be founded from 16 tiles away, but the ship unloads only within 5: sail up to it
            for _ in range(3):
                if not answer.startswith("error"):
                    break
                g.ctl(f"ship-move {self.ship} city {i} {self.city}")
                self.advance(600, f"until ship {self.ship}")
                answer = g.ctl(f"unload {self.ship} all")
            self.say(f"unload: {first_line(answer)[:120]}")
            if answer.startswith("error") and self.p["open_fix"] < 2:
                # The ship cannot come within 5 tiles of this Kontor: its tools and wood would stay on board for
                # the whole game. A second Kontor where the ship does come near; the first one is pulled down.
                second = sail_up(skip=(kx, ky))
                if second:   # a city has one Kontor: the first goes before the second is founded
                    self.say(f"the first Kontor pulled down: {first_line(g.ctl(f'demolish {i} {kx} {ky}'))[:100]}")
                reply = g.ctl(f"found {self.ship} {i} {second[0]} {second[1]}") if second else "error: no place"
                m = re.search(r"new city: island (\d+) city (\d+)", reply)
                self.say(f"second Kontor at {second}: {first_line(reply)[:120]}")
                if m:
                    self.city, self.kontor = int(m[2]), second
                    kx, ky = second
                    self.advance(300, f"until ship {self.ship}")
                    answer = g.ctl(f"unload {self.ship} all")
                    self.say(f"unload at the second Kontor: {first_line(answer)[:120]}")
        self.say(f"city {i}/{self.city} at {kx},{ky}")
        return True

    # -- looking

    def look(self) -> dict | None:
        """Everything the rules need from one batch of answers; None when the game gave no clock."""
        island, city = self.island, self.city
        cmds = {"state": "state", "cities": f"cities {island} {city}", "eco": f"economy {island} {city}",
                "prod": f"production {island}", "houses": f"houses {island} problems 80",
                "hsites": f"house-sites {island} {200 if self.p['core'] else 60}", "fish": f"sites fishers_hut {island} 40", "ships": "ships",
                "alerts": f"alerts {island}", "forest": f"sites forester {island} 24",
                "sheep": f"sites sheep_farm {island} 24"}
        if self.quarry == "built":
            cmds["stone"] = f"sites stonemason {island} 12"
        look = list(cmds.values())
        key = {v: k for k, v in cmds.items()}
        raw = self.g.batch(look)
        a = {key[k]: v for k, v in raw.items() if k in key}
        state = a.get("state", "")
        now = clock(state)
        if now < 0:
            return None
        self.now = now
        c: dict = {"state": state, "now": now, "minute": now / 60.0, "fig": figures(state)}
        self.fig = c["fig"]
        c["cities"] = a.get("cities", "")
        eco = a.get("eco", "")
        c["stock"] = {m[1]: float(m[2]) for m in re.finditer(r"^([a-z_]+) ([\d.]+)/[\d.]+ t", eco, re.M)}
        c["room"] = {m[1]: float(m[2]) for m in re.finditer(r"^([a-z_]+) [\d.]+/([\d.]+) t", eco, re.M)}
        c["need"] = {m[1]: float(m[2]) for m in re.finditer(r"^([a-z_]+) [\d.]+/[\d.]+ t, need ([\d.]+)/min", eco, re.M)}
        c["trend"] = {m[1]: float(m[2]) for m in
                      re.finditer(r"^([a-z_]+) [\d.]+/[\d.]+ t, need [\d.]+/min, trend ([+-]?[\d.]+)", eco, re.M)}
        # supplied percentages per class: "settlers: 168 inhabitants, ..., supplied: cloth 100% alcohol 0%"
        supplied: dict[str, dict[str, int]] = {}
        people: dict[str, int] = {}
        for m in re.finditer(r"^(pioneers|settlers|citizens|merchants|aristocrats): (\d+) inhabitants.*?supplied:(.*)$",
                             c["cities"], re.M):
            people[m[1]] = int(m[2])
            supplied[m[1]] = {w: int(pc) for w, pc in re.findall(r"([a-z_]+) (\d+)%", m[3])}
        c["people"], c["supplied"] = people, supplied
        m = re.search(r"houses by class: ([\d/]+)", c["cities"])
        c["houses_by"] = [int(x) for x in m[1].split("/")] if m else [0] * 5
        c["houses_n"] = sum(c["houses_by"])
        m = re.search(r"food supplied (\d+)%", c["cities"])
        c["food_pct"] = int(m[1]) if m else 100
        m = re.search(r"Kontor at (\d+),(\d+)", c["cities"])
        have: dict[str, list[tuple[int, int, int]]] = {}
        for m in re.finditer(r"^([a-z_0-9]+) at (\d+),(\d+) \(\d+\): [a-z ]+, (\d+)%", a.get("prod", ""), re.M):
            have.setdefault(m[1], []).append((int(m[2]), int(m[3]), int(m[4])))
        c["have"] = have
        c["prod"] = a.get("prod", "")
        houses = []
        for m in re.finditer(r"^\s+(\d+) (\d+) (\w+) (\d+) (road|no-road) (market|no-market) have:(\S*) lacks:(\S*)",
                             a.get("houses", ""), re.M):
            houses.append({"x": int(m[1]), "y": int(m[2]), "cls": m[3], "have": set(m[7].split(",")),
                           "lacks": set(m[8].split(","))})
        c["houses"] = houses
        c["houses_head"] = a.get("houses", "").split("\n", 1)[0]
        c["alerts"] = a.get("alerts", "")
        shiptext = a.get("ships", "")
        c["ship_idle"] = " idle," in shiptext
        c["ship_lost"] = bool(shiptext.strip()) and "ship " not in shiptext
        m = re.search(r"lies at the Kontor of island (\d+) city (\d+)", shiptext)
        c["ship_at"] = (int(m[1]), int(m[2])) if m else None
        # at the home's Kontor (a colony's is "yours" as well)
        c["ship_home"] = "lies at the Kontor" in shiptext and "(yours)" in shiptext and c["ship_at"] == (island, city)
        cargo = re.search(r"cargo: (.*?)\(", shiptext)
        c["ship_other"] = bool(cargo) and any(w != "wood" for w, _ in re.findall(r"([a-z_]+) ([\d.]+) t", cargo[1]))
        m = re.search(r"wood ([\d.]+) t", shiptext)
        c["ship_wood"] = float(m[1]) if m else 0.0
        c["fish_sites"] = [x for x in self.places(a.get("fish", "")) if self.near_road(x[0], x[1])
                           and any(tile(self.rows, x[0] + dx, x[1] + dy) in WALK | ROADS
                                   for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        c["m_sites"] = self.places(a.get("stone", ""))
        c["f_sites"] = [x for x in self.places(a.get("forest", "")) if self.near_road(x[0], x[1], 19)]
        c["s_sites"] = [x for x in self.places(a.get("sheep", "")) if self.near_road(x[0], x[1], 19)]
        c["house_sites"] = [(int(m[1]), int(m[2]), int(m[3]))
                            for m in re.finditer(r"^\s+(\d+) (\d+) (\d+)", a.get("hsites", ""), re.M)]
        return c

    def fresh_rows(self) -> list[str]:
        """The map as it is now (fell_safe): what the demolish tool is pointed at must still be a tree."""
        if self.p["fell_safe"] and self.map_at != self.now:
            rows = parse_map(self.g.ctl(f"map {self.island}"))
            if rows:
                self.rows, self.map_at = rows, self.now
                self.rdist = road_distance(rows)
        return self.rows

    def near_road(self, x: int, y: int, limit: int = 16) -> bool:
        """Can a road of at most `limit` tiles join a building at (x, y) to the existing roads?"""
        if not self.rdist:
            return True
        return any(self.rdist.get((x + dx, y + dy), 99) <= limit for dx in range(-1, 3) for dy in range(-1, 3))

    def window(self, x: int, y: int, chars: str) -> int:
        """How many tiles of `chars` lie in the radius-3 window of a 2x2 building at (x, y)."""
        return sum(1 for dx in range(-3, 5) for dy in range(-3, 5) if tile(self.rows, x + dx, y + dy) in chars)

    def places(self, answer: str) -> list[tuple[int, int, int]]:
        """The places of a `sites` answer: (x, y, score), the best first. Places with a road touching them are
        remembered in `has_road`: those can be built exactly there, without the game choosing another place."""
        out = []
        for m in re.finditer(r"^\s+(\d+) (\d+) \d+ (road|no-road) (-?\d+)(?: \(short: [a-z, ]+\))?\s*$", answer, re.M):
            x, y = int(m[1]), int(m[2])
            if m[3] == "road":
                self.has_road.add((x, y))
            out.append((x, y, int(m[4])))
        return out

    def connect(self, x: int, y: int, w: int = 1, h: int = 1) -> tuple[tuple[int, int], tuple[int, int]] | None:
        """A road that joins the building at (x, y) of size w x h to the nearest road: (its first tile beside the
        building, its last tile); None when no free tile beside the building can take a road."""
        ring = [(x + dx, y - 1) for dx in range(w)] + [(x + dx, y + h) for dx in range(w)] +                [(x - 1, y + dy) for dy in range(h)] + [(x + w, y + dy) for dy in range(h)]
        starts = [t for t in ring if tile(self.rows, *t) in WALK | ROADS]
        if not starts:
            return None
        for st in starts:
            if tile(self.rows, *st) in ROADS or self.rdist.get(st, 99) == 0:
                return st, st
        own = self.guard_of.get((x, y))   # the building's own field land may be crossed
        for closed in ((True, False) if self.guard_of else (False,)):   # round the field land first, then any way
            seen = {st: None for st in starts if not (closed and self.guard_of.get(st, own) != own)}
            todo = list(seen)
            k = 0
            while k < len(todo) and k < 900:
                cx, cy = todo[k]
                k += 1
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if (nx, ny) in seen:
                        continue
                    ch = tile(self.rows, nx, ny)
                    if ch in ROADS or ch in "MK":
                        path = [(cx, cy)]
                        while seen[path[-1]] is not None:
                            path.append(seen[path[-1]])
                        path.reverse()
                        end = (cx, cy) if ch in "MK" else (nx, ny)
                        if end != path[-1]:
                            path.append(end)
                        self.ways[(path[0], end)] = path
                        return path[0], end
                    if ch in WALK and not (closed and self.guard_of.get((nx, ny), own) != own):
                        seen[(nx, ny)] = (cx, cy)
                        todo.append((nx, ny))
        return None

    def road_cmd(self, link: tuple[tuple[int, int], tuple[int, int]]) -> str:
        """The order for the road `connect` found. With zone_guard it is laid piece by piece along that way: the
        game's own way between the two ends would cut through the field land."""
        a, b = link
        path = self.ways.get(link) if self.p["zone_guard"] and self.guard_of else None
        if not path or len(path) < 3:
            return f"road {self.island} {a[0]} {a[1]} {b[0]} {b[1]}"
        cmds, start = [], path[0]
        for i in range(1, len(path)):
            turn = i == len(path) - 1 or (path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]) != (
                path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1])
            if turn:
                cmds.append(f"road {self.island} {start[0]} {start[1]} {path[i][0]} {path[i][1]}")
                start = path[i]
        return " ; ".join(cmds)

    def in_guard(self, x: int, y: int, w: int = 2, h: int = 2) -> bool:
        """zone_guard: does a building of w x h at (x, y) stand on field land?"""
        return any((tx, ty) in self.guard_of for tx in range(x, x + w) for ty in range(y, y + h))

    def set_guard(self, c: dict) -> None:
        """zone_guard: the tiles of the field land: the reach of every plantation and grain farm that stands or
        was ordered in the last five minutes, and of every place set aside for one."""
        self.guard_of = {}
        if not (self.p["zone_guard"] and self.p["land_plan"]):
            return
        spots = [((q[0], q[1]), 1 if name == "grain_farm" else 2) for name in FIELD_FARMS for q in c["have"].get(name, [])]
        spots += [(pos, 2) for pos, t0 in self.plant_pending.items() if c["now"] - t0 < 300]
        spots += [(z, 1 if good == "bread" else 2) for good, zs in self.plan_sites.items() if good != "cloth" for z in zs]
        for (x, y), r in spots:
            for ty in range(y - r, y + 2 + r):
                for tx in range(x - r, x + 2 + r):
                    self.guard_of.setdefault((tx, ty), (x, y))

    def guarded(self, name: str, cmd: str | None) -> str | None:
        """zone_guard: an order 'build NAME ISLAND auto X Y' as an order for the nearest place to X Y that is not
        field land, with its road; unchanged when the game lists no such place."""
        m = re.fullmatch(rf"build {name} (\d+) auto (\d+) (\d+)", cmd or "")
        if not (m and self.guard_of):
            return cmd
        w, h = DATA["buildings"][name]["size"]
        rows = re.findall(r"^\s+(\d+) (\d+) (\d+) (road|no-road)\s*$",
                          self.g.ctl(f"find-site {name} {m[1]} {m[2]} {m[3]}"), re.M)
        for x, y, rot, road in rows:
            x, y, rot = int(x), int(y), int(rot)
            fw, fh = (h, w) if rot % 2 else (w, h)
            if self.in_guard(x, y, fw, fh):
                continue
            if road == "road":
                return f"build {name} {m[1]} {x} {y} {rot}"
            link = self.connect(x, y, fw, fh)
            if link:
                return f"build {name} {m[1]} {x} {y} {rot}" + ("" if link[0] == link[1] else " ; " + self.road_cmd(link))
        return cmd

    def at(self, name: str, x: int, y: int) -> str:
        """The order that builds `name` at (x, y): exactly there when a road touches it, else the nearest place."""
        if (x, y) in self.has_road:
            return f"build {name} {self.island} {x} {y}"
        if self.p["exact_farms"] and name in EXACT:
            # what lives on the land around it stands on the place chosen for that land, and gets a road laid to it
            w_, h_ = DATA["buildings"][name]["size"]
            link = self.connect(x, y, w_, h_)
            if link:
                road = "" if link[0] == link[1] else " ; " + self.road_cmd(link)
                return f"build {name} {self.island} {x} {y}{road}"
        return f"build {name} {self.island} auto {x} {y}"

    def lux_needed(self, good: str, settlers_up: int) -> bool:
        """Does the city need `good` from outside: the classes are near and the home island does not grow it fully."""
        if settlers_up < self.p["luxury_at"] * 0.7:
            return False
        return not any(self.home_crops.get(o[3]) for o in CHAINS[good])

    def read_crops(self) -> None:
        """The crops the home island grows: name -> True when at full speed ('(half)' marks the slow ones)."""
        m = re.search(rf"island {self.island}: .*?crops: (.*?); cities", self.g.ctl("islands"))
        if m:
            self.home_crops = {w.replace("(half)", ""): "(half)" not in w for w in m[1].split() if w != "unknown"}

    def chain_round(self, c: dict, near_market) -> None:
        """Plantations, their fields and workshops for the goods the next classes need, as far as the home island
        grows the crop fully. One step a round, in the order alcohol, tobacco goods, spices, cocoa."""
        g, p, island = self.g, self.p, self.island
        have, stock, orders = c["have"], c["stock"], self.orders
        people = c["people"]
        settlers_up = sum(people.get(k, 0) for k in ("settlers", "citizens", "merchants", "aristocrats"))
        # fields of every plantation that has none yet
        for name, field in (("tobacco_plantation", "tobacco_field"), ("spice_plantation", "spice_field"),
                            ("winery", "vines"), ("sugarcane_plantation", "sugarcane_field"),
                            ("cocoa_plantation", "cocoa_field")):
            for x, y, _ in have.get(name, []):
                if (name, x, y) not in self.planted:
                    self.planted.add((name, x, y))
                    self.replanted[(x, y)] = c["now"]
                    if p["field_keep"]:   # no field is planted yet: what the map draws as forest here is forest
                        rows_ = self.fresh_rows()
                        orders.extend(f"demolish {island} {tx} {ty}" for ty in range(y - 2, y + 4)
                                      for tx in range(x - 2, x + 4) if tile(rows_, tx, ty) == "T")
                    orders.append(f"build-many {field} {island} {x - 2} {y - 2} {x + 3} {y + 3}")
            # a plantation the game says has too few fields: plant again (land may have become free), every 5 minutes
            for m in re.finditer(rf"{name} at (\d+),(\d+) \(island \d+\): \d+ fields in reach", c["alerts"]):
                x, y = int(m[1]), int(m[2])
                if c["now"] - self.replanted.get((x, y), -999) > 300:
                    self.replanted[(x, y)] = c["now"]
                    orders.append(f"build-many {field} {island} {x - 2} {y - 2} {x + 3} {y + 3}")
        triggers = {"alcohol": p["alcohol_at"], "tobacco_goods": p["luxury_at"], "spices": p["luxury_at"],
                    "cocoa": 10 ** 6}
        if p["chain_plan"]:
            triggers.update(alcohol=40, tobacco_goods=60, spices=60)
        if p["land_plan"]:
            triggers.update(alcohol=40, tobacco_goods=80, spices=80)

        def beside(px: int, py: int) -> str:
            """Where a plantation's workshop is asked for: five tiles towards the nearest market (land_plan)."""
            if not p["land_plan"]:
                return f"{px} {py}"
            mk = min(self.market_pos, key=lambda m_: apart(m_, (px, py)))
            dx, dy = mk[0] - px, mk[1] - py
            far = max(abs(dx), abs(dy), 1)
            return f"{px + round(5 * dx / far)} {py + round(5 * dy / far)}"
        if people.get("citizens", 0) + people.get("merchants", 0) > 150:
            triggers["cocoa"] = 0
        self.chain_wait = {}
        for good, options in CHAINS.items():
            grows = [o[3] + ("" if self.home_crops[o[3]] else " (half)") for o in options if o[3] in self.home_crops]
            built = [(o[0], have[o[0]]) for o in options if have.get(o[0])]
            if built:
                busy = sum(q[2] for _, v in built for q in v) // sum(len(v) for _, v in built)
                works = [o[2] for o in options if o[2] and have.get(o[0])]
                self.chain_wait[good] = (f"plantations stand idle ({busy}% busy)" if busy < 30 else
                                         "no workshop" if works and not any(have.get(w) for w in works) else "runs")
            elif not grows:
                self.chain_wait[good] = "the island does not grow it"
            elif all(g_.endswith("(half)") for g_ in grows):
                self.chain_wait[good] = "the island grows it at half speed only"
            elif settlers_up < triggers[good]:
                self.chain_wait[good] = f"waits for {triggers[good]:.0f} settlers"
            else:
                self.chain_wait[good] = "no plantation: " + (self.chain_note.get(good) or "its turn has not come")
        for good, options in CHAINS.items():
            if settlers_up < triggers[good]:
                continue
            opt = next((o for o in options if self.home_crops.get(o[3])), None)
            if opt is None and (p["chain_plan"] or p["land_plan"]):   # a crop at half speed: twice the plantations
                opt = next((o for o in options if o[3] in self.home_crops), None)
            if opt is None:
                continue
            plant, field, work, crop = opt
            demand = max(settlers_up, 120) * 1.2 * class_need("citizens" if good != "cocoa" else "merchants", good) / 100
            eff = p["chain_eff"]
            n_work = math.ceil(demand / (rate_of(work) * eff)) if work else 0
            raw_per = (DATA["buildings"][work]["production"]["raw"][0]["t_per_min_at_full_speed"] / rate_of(work)
                       if work else 1.0)
            n_plant = math.ceil(demand * raw_per / (rate_of(plant) * eff))
            plants = have.get(plant, [])
            if p["chain_plan"]:
                speed = 0.45 * (1.0 if self.home_crops.get(crop) else 0.5)
                n_plant = min(8, math.ceil(demand * raw_per / (rate_of(plant) * speed)))
                given = sum(rate_of(plant) * q[2] / 100 for q in plants)   # tons of the crop a minute, as busy as they are
                n_work = min(len(plants), max(1, math.ceil(given / (rate_of(work) * raw_per)))) if work and plants else 0
                works = have.get(work, []) if work else []
                if work and len(works) < n_work and c["now"] - self.chain_at.get(good + " work", -999) > 120:
                    px, py = plants[len(works) % len(plants)][0], plants[len(works) % len(plants)][1]
                    mk = min(self.market_pos, key=lambda m_: apart(m_, (px, py)))
                    dx, dy = mk[0] - px, mk[1] - py
                    far = max(abs(dx), abs(dy), 1)
                    if self.want(work, f"build {work} {island} auto {px + round(5 * dx / far)} {py + round(5 * dy / far)}"):
                        self.chain_at[good + " work"] = c["now"]
                    return
                busy = sum(q[2] for q in plants) / len(plants) if plants else 100
                if len(plants) >= n_plant or busy < 12 or c["now"] - self.chain_at.get(good, -999) <= 360:
                    continue
                sites = [x for x in self.places(g.ctl(f"sites {plant} {island} 40"))
                         if self.near_road(x[0], x[1], 19) and x[2] >= p["field_min"]]
                near = [x for x in sites if near_market(x, 13) and all(apart(x, (q[0], q[1])) >= 6 for q in plants)]
                if near:
                    if self.want(plant, self.at(plant, near[0][0], near[0][1])):
                        self.chain_at[good] = c["now"]
                        self.plant_pending[(near[0][0], near[0][1])] = c["now"]
                    else:
                        b_ = self.budget
                        self.chain_note[good] = "short of " + ("+".join(
                            k for k, v in zip(("gold", "tools", "wood", "bricks"), COST[plant]) if b_[k] < v)
                            or "nothing, but something else is being saved for")
                elif sites:
                    self.market_request = (sites[0][0], sites[0][1])
                    self.chain_note[good] = "the places for it are out of a market's reach"
                else:
                    self.chain_note[good] = "no place with enough field land"
                return
            if p["land_plan"] and work:   # a workshop takes what four plantations give at half speed
                n_work = min(n_work, 1 + len(plants) // 4) if plants else 0
            if p["idle_work"] and work:   # one workshop for every two plantations that work
                n_work = min(n_work, max(1, sum(1 for q in plants if q[2] >= 30) // 2) if plants else 0)
            if p["chain_fix"]:
                if work and plants and len(have.get(work, [])) < n_work and c["now"] - self.chain_at.get(good, -999) > 120:
                    if self.want(work, f"build {work} {island} auto {beside(plants[0][0], plants[0][1])}"):
                        self.chain_at[good] = c["now"]
                    return
                if plants and sum(q[2] for q in plants) / len(plants) < 30:
                    continue   # the plantations we have do not work yet: more of them would not either
            if len(plants) < n_plant and c["now"] - self.chain_at.get(good, -999) > 180:
                sites = [x for x in self.places(g.ctl(f"sites {plant} {island} 40"))
                         if self.near_road(x[0], x[1], 19) and x[2] >= p["field_min"]]
                near = [x for x in sites if near_market(x, 13) and all(apart(x, (q[0], q[1])) >= 5 for q in plants)]
                if p["land_plan"]:   # the land set aside first; a place ordered twice in vain is given up
                    for z in list(self.plan_sites.get(good, [])):
                        if any(apart(z, (q[0], q[1])) <= 1 for q in plants):
                            continue
                        if self.plan_tried.get(z, 0) >= 2:
                            self.plan_sites[good].remove(z)
                            continue
                        near = [(z[0], z[1], 99)]
                        self.plan_tried[z] = self.plan_tried.get(z, 0) + (1 if self.budget["gold"] >= COST[plant][0] else 0)
                        break
                if near:
                    if self.want(plant, self.at(plant, near[0][0], near[0][1])):
                        self.chain_at[good] = c["now"]
                        self.plant_pending[(near[0][0], near[0][1])] = c["now"]
                        return
                    b_ = self.budget
                    self.chain_note[good] = "short of " + ("+".join(
                        k for k, v in zip(("gold", "tools", "wood", "bricks"), COST[plant]) if b_[k] < v)
                        or "nothing, but something else is being saved for")
                elif sites:
                    self.market_request = (sites[0][0], sites[0][1])
                    self.chain_note[good] = "the places for it are out of a market's reach"
                else:
                    self.chain_note[good] = "no place with enough field land"
                if p["land_plan"]:
                    continue   # the next good gets its turn
                return
            if work and plants and len(have.get(work, [])) < n_work and c["now"] - self.chain_at.get(good, -999) > 120:
                px, py = plants[0][0], plants[0][1]
                if self.want(work, f"build {work} {island} auto {beside(px, py)}"):
                    self.chain_at[good] = c["now"]
                return

    def field_land(self, x: int, y: int) -> int:
        """Tiles around a 2x2 plantation at (x, y) that can carry its fields (radius 2): free land and forest,
        which is cleared before planting."""
        return sum(1 for tx in range(x - 2, x + 4) for ty in range(y - 2, y + 4) if tile(self.rows, tx, ty) in ".:Tt")

    def plant_orders(self, field: str, x: int, y: int) -> list[str]:
        """The orders that plant the fields of the plantation at (x, y): the trees in the way go first, a field
        cannot be planted on forest (the game answers 'refused: terrain')."""
        island = self.island
        out = [f"demolish {island} {tx} {ty}" for tx in range(x - 2, x + 4) for ty in range(y - 2, y + 4)
               if tile(self.rows, tx, ty) in "Tt"]
        return out + [f"build-many {field} {island} {x - 2} {y - 2} {x + 3} {y + 3}"]

    def room_for(self, pub: str, lack: list[dict]) -> tuple[int, int] | None:
        """A place for a public building in a town that houses have filled: a rectangle of its size that holds
        only houses and free land and touches a road, near as many houses lacking it as possible and costing as
        few house tiles as possible. The houses in it are pulled down for it."""
        w, h = DATA["buildings"][pub]["size"]
        best, best_key = None, None
        for hs in lack:
            near = sum(1 for o in lack if hd(o, hs) <= 9)
            for ox in range(-(w - 1), 2):
                for oy in range(-(h - 1), 2):
                    x0, y0 = hs["x"] + ox, hs["y"] + oy
                    chars = [tile(self.rows, x0 + dx, y0 + dy) for dx in range(w) for dy in range(h)]
                    if any(ch not in "H.:" for ch in chars):
                        continue
                    ring = [(x0 + dx, y0 - 1) for dx in range(w)] + [(x0 + dx, y0 + h) for dx in range(w)] + \
                           [(x0 - 1, y0 + dy) for dy in range(h)] + [(x0 + w, y0 + dy) for dy in range(h)]
                    if not any(tile(self.rows, *t) in ROADS for t in ring):
                        continue
                    key = near - 0.75 * chars.count("H")
                    if best_key is None or key > best_key:
                        best, best_key = (x0, y0), key
        return best

    def open_land(self, x: int, y: int, w: int, h: int, r: int = 3) -> int:
        """Free tiles minus houses within r tiles of a w x h building: room for the worker's way to a quarry."""
        free = houses = 0
        for dx in range(-r, w + r):
            for dy in range(-r, h + r):
                ch = tile(self.rows, x + dx, y + dy)
                free += ch in ".:"
                houses += ch == "H"
        return free - 3 * houses

    def way_exists(self, a: tuple[int, int], b: tuple[int, int], limit: int = 9) -> bool:
        """Is there a walk over free land from beside the 2x2 building at a to beside the 1x2 quarry at b?"""
        ring_a = [(a[0] + dx, a[1] + dy) for dx in range(-1, 3) for dy in range(-1, 3)]
        goal = {(b[0] + dx, b[1] + dy) for dx in range(-1, 2) for dy in range(-1, 3)}
        seen = {t for t in ring_a if tile(self.rows, *t) in WALK | ROADS}
        todo = list(seen)
        k = 0
        while k < len(todo):
            cx, cy = todo[k]
            k += 1
            if (cx, cy) in goal:
                return True
            for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if (nx, ny) not in seen and max(abs(nx - a[0]), abs(ny - a[1])) <= limit and \
                        tile(self.rows, nx, ny) in WALK | ROADS:
                    seen.add((nx, ny))
                    todo.append((nx, ny))
        return False

    def tools_round(self, c: dict) -> None:
        """Tools of the town's own: an ore mine where the game says one fits (an ore deposit in the mountain), a
        smelter and one toolmaker at the game's own free places near a market (beside the mine there is seldom a
        place with a road; their carriers fetch ore and iron from the city's stores).

        The chain works in bursts. The toolmaker rests with tools_full tons of tools in store, the smelter with
        iron for the next tools, the mine with ore in store: a mine that works on digs a small vein (80 t) out in
        an hour, and the three cost 110 gold a minute working and 40 resting. A vein dug out: the mine is pulled
        down; in a big vein (the small mine stops at 120 t) the deep mine digs on, from 450 citizens."""
        g, island, have, now, stock, fig, p = self.g, self.island, c["have"], c["now"], c["stock"], c["fig"], self.p
        deep = have.get("deep_ore_mine", [])
        mines, smelters, makers = have.get("ore_mine", []) + deep, have.get("ore_smelter", []), have.get("toolmaker", [])
        tools, iron, ore = stock.get("tools", 0), stock.get("iron", 0), stock.get("ore", 0)
        stamp = f"{now // 3600}:{now // 60 % 60:02d}"
        self.tools_lock = ""
        for name in ("ore_mine", "deep_ore_mine", "ore_smelter", "toolmaker"):
            self.hold.discard(name)      # held anew below, as long as the building waits for tools or wood only
            self.saving.discard(name)

        def switch(flag: str, off: bool, on: bool, where: list) -> None:
            cur = getattr(self, flag)
            if not where:
                setattr(self, flag, False)   # nothing stands: what is built next works
            elif (off and not cur) or (on and cur and not off):
                setattr(self, flag, off)
                self.orders.extend(f"{'off' if off else 'on'} {island} {x} {y}" for x, y, _ in where)

        spent = not mines and iron < 0.5 and ore < 0.5   # no mine and nothing left to work
        switch("tools_off", tools >= p["tools_full"] or spent, tools <= p["tools_low"] and not spent, makers)
        switch("smelt_off", iron >= 14 or (self.tools_off and iron >= 6) or (not mines and ore < 0.5),
               iron < 5 and not self.tools_off, smelters)
        switch("ore_off", ore >= 12 or (self.smelt_off and ore >= 4), ore < 4 and not self.smelt_off, mines)
        if makers:
            self.marks.setdefault("toolmaker", stamp)
        if self.ore_off or not mines:
            self.ore_on_at, self.ore_idle = now, 0
        elif now - self.ore_on_at > 600 and ore < 1:
            # the vein dug out: the mine stands idle with nothing in it, round after round, though switched on
            mx, my = mines[0][0], mines[0][1]
            state = re.search(r"^(?:deep_)?ore_mine at %d,%d \(\d+\): ([a-z ]+), \d+%%, stock ([\d.]+) t" % (mx, my),
                              c["prod"], re.M)
            self.ore_idle = self.ore_idle + 1 if state and state[1] == "idle" and float(state[2]) < 1 else 0
            if self.ore_idle >= 6:
                line = next((ln for ln in g.ctl("islands mine").splitlines() if ln.startswith(f"island {island}:")), "")
                self.vein = "deep" if re.search(r"ore at \d+,\d+ \(big\)", line) and not deep else "gone"
                self.marks.setdefault("ore dug out", stamp + (" (a big vein: the deep mine digs on)"
                                                              if self.vein == "deep" else ""))
                self.orders.extend(f"demolish {island} {x} {y}" for x, y, _ in mines)
                self.ore_idle, self.tools_at = 0, now
                return
        if self.no_ore or self.vein == "gone":
            self.tools_wait = "no ore in reach on this island" if self.no_ore else \
                f"the vein is dug out, {tools:.0f} t of tools and {iron:.0f} t of iron left"
            return
        if mines and smelters and makers:
            self.tools_wait = f"{'rests' if self.tools_off else 'works'}, {tools:.0f} t of tools, {iron:.0f} t of iron"
            return
        if now - self.tools_at < 120:
            return
        step = ("deep_ore_mine" if self.vein == "deep" else "ore_mine") if not mines else \
            "ore_smelter" if not smelters else "toolmaker"
        if not mines:
            citizens_up = sum(c["people"].get(k, 0) for k in ("citizens", "merchants", "aristocrats"))
            if step == "deep_ore_mine" and citizens_up < 450:
                self.tools_wait = "the deep mine waits for 450 citizens"
                return
            if fig["money"] < p["tools_money"] or fig["balance"] < -50:
                self.tools_wait = f"the mine waits for a purse of {p['tools_money']} and a balance above -50"
                return
            if not have.get("stonemason"):
                self.tools_wait = "the stonemason first"
                return
            if self.mine_site is None:
                found = self.places(g.ctl(f"sites ore_mine {island} 8"))
                sites = [x for x in found if self.near_road(x[0], x[1], 22)]
                if found and not sites and not self.ore_market:
                    # ore the roads do not reach: a marketplace towards it first, then the game is asked again
                    self.tools_wait = "the ore lies out of the roads' reach: a marketplace towards it"
                    if self.want("marketplace", f"build marketplace {island} auto {found[0][0]} {found[0][1]}"):
                        self.ore_market, self.tools_at = True, now
                    return
                if not sites:
                    self.no_ore = True   # no deposit in reach on this island
                    return
                self.mine_site = (sites[0][0], sites[0][1])
            cmd = f"build {step} {island} auto {self.mine_site[0]} {self.mine_site[1]}"
        else:
            # the game's own list of free places (nearest to a market or the Kontor first), tried one after another
            mx, my = mines[0][0], mines[0][1]
            spots = sorted(self.market_pos, key=lambda m: apart(m, (mx, my)))
            spot = spots[self.tools_try % len(spots)] if spots else self.kontor
            sites = [x for x in self.places(g.ctl(f"sites {step} {island} 30")) if self.near_road(x[0], x[1], 19)]
            if sites:
                spot = sites[self.tools_try % len(sites)]
            cmd = self.at(step, spot[0], spot[1])
        if self.want(step, cmd):
            self.tools_at = now
            self.hold.discard(step)
            self.tools_wait = f"the {step} is ordered"
            if mines:
                self.tools_try += 1   # the answer is not read here: should it fail, the next place is tried
            else:
                self.marks.setdefault("ore mine", stamp)
            return
        short = [k for k, v in zip(("gold", "tools", "wood", "bricks"), COST[step]) if self.budget[k] < v]
        self.tools_wait = f"the {step}: short of " + ("+".join(short) or "nothing, but something else is being saved for")
        if short and not set(short) - {"tools", "wood"} and (mines or p["own_tools"] >= 2):
            # tools and wood only: the houses get none meanwhile (mat_lock), and the town's other buildings wait
            # fifteen minutes of every thirty (the hold). Not for the mine itself (own_tools=1): it asks for 10 t of
            # tools and 20 t of wood, and towns short of wood stood locked for hours (t1-tools: 100 to 290 minutes)
            self.tools_lock = step
            self.hold_for(step, now)

    def lock_round(self, c: dict) -> None:
        """mat_lock: the city panel's switch. While the stonemason, the first public building of a kind or the tool
        chain waits for tools, wood or bricks only, the houses get no building material: a house that rises takes
        1 to 3 t of tools the moment they lie in store, and a town with a full purse then goes hours without a
        stonemason or a church. At most lock_max seconds at a stretch, then ten minutes free."""
        have, now = c["have"], c["now"]
        why = ""
        if not have.get("stonemason") and self.stone_wait.startswith("no stonemason: short of ") \
                and "gold" not in self.stone_wait:
            why = "stonemason"
        why = why or self.tools_lock
        for pub, _, _ in PUBLIC:
            wait = self.pub_wait.get(pub, "")
            if self.p["mat_lock"] >= 2 and not why and not have.get(pub) and (
                    wait in ("tools", "wood", "tools+wood") or wait == "bricks, the stonemason works"):
                why = pub
        self.tools_asked = bool(why) and "tools" in (self.stone_wait if why == "stonemason" else self.tools_wait
                                                     if why == self.tools_lock else self.pub_wait.get(why, "tools"))
        if why == "stonemason":
            # the gate to everything above settlers, 11 t of tools at once (a free trader brings 7 to 10 t a
            # visit): locked until it stands, and the town's other buildings wait as long
            self.hold.add("stonemason")
            self.lock_held = True
        elif self.locked and why and now - self.lock_at > self.p["lock_max"]:
            why, self.lock_rest = "", now
        elif not self.locked and now - self.lock_rest < 600:
            why = ""
        if why != "stonemason" and self.lock_held:
            self.hold.discard("stonemason")   # it stands, or waits for something else now (a place, gold)
            self.lock_held = False
        if self.locked:
            self.lock_total += now - self.lock_seen
        self.lock_seen = now
        if bool(why) != self.locked:
            self.locked, self.lock_at = bool(why), now
            self.orders.append(f"materials {self.island} {self.city} {'lock' if why else 'free'}")
            if why:
                self.marks.setdefault("material lock", f"{now // 3600}:{now // 60 % 60:02d}")
        self.lock_why = why

    def stone_round(self, c: dict, near_market) -> None:
        """Bricks: a quarry and a stonemason of which the game itself says that it can work the quarry.

        `sites stonemason` lists only places from which the worker walks to a quarry tile. So a quarry is built,
        the game is asked for a stonemason's place, and a quarry that has none is pulled down again and the next
        place tried. A stonemason the game later reports as cut off is pulled down, and the search starts anew.
        These orders are given at once (not with the round's batch): each needs the answer of the one before."""
        g, island, have, now, b = self.g, self.island, c["have"], c["now"], self.budget
        masons = [(x, y) for x, y, _ in have.get("stonemason", [])]
        for pos in masons:
            if not near_market(pos, 9) and self.p["alert_fix"]:
                self.market_request = pos
        for m in re.finditer(r"stonemason at (\d+),(\d+) \(island \d+\): (?:no quarry tile|\d+ quarry tiles in reach"
                             r"[^\n]*no walkable way)", c["alerts"]):
            pos = (int(m[1]), int(m[2]))
            if pos in masons and now - self.built_at.get(pos, -9999) > 300:
                self.orders.append(f"demolish {island} {pos[0]} {pos[1]}")
                masons.remove(pos)
        if masons:
            self.hold.discard("stonemason")
            busy = max((u for _, _, u in have.get("stonemason", [])), default=0)
            said = " ".join(line for line in c["alerts"].splitlines() if "stonemason at" in line)
            self.stone_wait = "the stonemason works" if busy >= 20 else "the stonemason stands idle: " + (
                "nobody collects its bricks" if "[FULL]" in said else "no road" if "[ROAD]" in said else
                "cut off from its quarry" if "quarry" in said else "no alert" if not said else "another alert")
            return
        if self.stone_tries >= 10:
            self.hold.discard("stonemason")
        if now - self.stone_at < 90 or self.stone_tries >= 10:
            self.stone_wait = "no stonemason: ten places tried" if self.stone_tries >= 10 else self.stone_wait
            return
        reserve = max(0, self.p["min_money"] - 500) if self.p["crit_save"] else 0   # the reserve pays what the ladder needs
        if b["gold"] + reserve < 400 or b["tools"] < 12 or b["wood"] < 8:   # quarry and stonemason together
            self.stone_wait = "no stonemason: short of " + "+".join(
                k for k, least in (("gold", 400 - reserve), ("tools", 12), ("wood", 8)) if b[k] < least)
            if self.p["crit_save"] and b["gold"] + reserve >= 400:
                self.hold_for("stonemason", now)
            if self.p["save_up"] and b["gold"] >= 400:
                self.saving.add("stonemason")
            return
        self.stone_at = now
        self.stone_wait = "no stonemason: no place found for quarry and stonemason"

        def pay(name: str) -> None:
            for key, cost in zip(("gold", "tools", "wood", "bricks"), COST[name]):
                b[key] -= cost

        def mason() -> bool:
            """Build a stonemason at a place the game lists (it reaches a quarry from there)."""
            rows = re.findall(r"^\s+(\d+) (\d+) (\d+) (?:road|no-road) -?\d+",
                              g.ctl(f"sites stonemason {island} 12"), re.M)
            for x, y, rot in rows[:3]:
                if "built 1 of 1" in g.ctl(f"build stonemason {island} {x} {y} {rot}"):
                    pay("stonemason")
                    self.built_at[(int(x), int(y))] = now
                    link = self.connect(int(x), int(y), 2, 2)
                    if link and link[0] != link[1]:
                        self.orders.append(self.road_cmd(link))
                    return True
            return False

        if mason():   # a quarry of an earlier try, or one that became reachable
            return
        rows = [(int(x), int(y), int(rot), int(score)) for x, y, rot, score in re.findall(
            r"^\s+(\d+) (\d+) (\d+) (?:road|no-road) (-?\d+)", g.ctl(f"sites quarry {island} 40"), re.M)]
        rows = [r for r in rows if (r[0], r[1]) not in self.bad_quarry]
        rows.sort(key=lambda r: self.open_land(r[0], r[1], 1, 2) + 0.5 * r[3], reverse=True)
        for x, y, rot, _ in rows[:2]:
            self.stone_tries += 1
            self.bad_quarry.add((x, y))
            if "built 1 of 1" not in g.ctl(f"build quarry {island} {x} {y} {rot}"):
                continue
            pay("quarry")
            if mason():
                self.quarry_pos = (x, y)
                return
            g.ctl(f"demolish {island} {x} {y}")   # no stonemason can reach it: useless

    def scan_natives(self, now: int) -> None:
        """Read what the natives' Kontors sell and buy (their cities are known once their island is discovered)."""
        g = self.g
        if self.native_owner is None:
            m = re.search(r"^\s+(\d+): Native\w*, neutral", g.ctl("diplomacy"), re.M)
            self.native_owner = int(m[1]) if m else -1
        if self.native_owner < 0:
            return
        for m in re.finditer(rf"^island (\d+) city (\d+) \".*?\" owner {self.native_owner}\b", g.ctl("cities"), re.M):
            text = g.ctl(f"cities {m[1]} {m[2]}")
            sells = {w: float(t) for w, t in re.findall(r"([a-z_]+) ([\d.]+) t at \d+", re.search(r"sells: (.*)", text)[1])} \
                if re.search(r"sells: (.*)", text) else {}
            buys = re.search(r"buys: (.*)", text)
            self.natives[(int(m[1]), int(m[2]))] = {
                "sells": sells, "buys": [w for w in re.findall(r"([a-z_]+) up to", buys[1])] if buys else []}

    def start_scout(self, c: dict) -> None:
        """Send the idle ship to the nearest island not seen yet: its crops and its natives' Kontor become known."""
        g, now = self.g, c["now"]
        if self.p["tour"] == 2:
            if now >= 480 and not self.tour_done and not c["ship_other"] \
                    and sum(c["people"].get(k, 0) for k in ("citizens", "merchants", "aristocrats")) >= 150:
                self.trip = {"kind": "tour", "t": now, "phase": "next", "seen": set(), "one": True}
                self.trip_at = now
                self.tour_step(c)
            return
        if len(self.scouted) >= self.scout_max or now < 480:
            return
        kx, ky = self.kontor
        home = re.search(rf"island {self.island}: world (\d+),(\d+)", g.ctl("islands"))
        hx, hy = int(home[1]) + kx, int(home[2]) + ky
        near = []
        for m in re.finditer(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), \w+, ([a-z ]+),", g.ctl("islands")):
            i, x, y, w, h = (int(m[k]) for k in range(1, 6))
            if m[6] == "not discovered" and i not in self.scouted:
                d = max(abs(x + w // 2 - hx), abs(y + h // 2 - hy))
                if d <= 120:
                    near.append((d, i, x + w // 2, y + h // 2))
        if not near:
            self.scouted.add(-1)
            self.scout_max = len(self.scouted)
            return
        d, i, tx, ty = min(near)
        self.scouted.add(i)
        g.ctl(f"ship-move {self.ship} {tx} {ty}")
        self.say(f"  scouting island {i} (distance {d})")
        self.trip = {"kind": "scout", "isl": i, "phase": "go", "t": now}

    # -- the colony

    def col_goods(self, c: dict) -> list[str]:
        """colony: the goods the home island does not grow at all and its classes ask for, the first first."""
        people = c["people"]
        up = sum(people.get(k, 0) for k in ("settlers", "citizens", "merchants", "aristocrats"))
        top = sum(people.get(k, 0) for k in ("citizens", "merchants", "aristocrats"))
        work = bool(self.p["col_work"])
        now = c["now"]
        for good in ("alcohol", "tobacco_goods", "spices", "cocoa"):
            if "no place with enough field land" in self.chain_wait.get(good, ""):
                self.no_land.setdefault(good, now)
            else:
                self.no_land.pop(good, None)
        full = {g_ for g_, t0 in self.no_land.items() if self.p["col_full"] and now - t0 >= 600}
        return [good for good, least in (("alcohol", up >= 120), ("tobacco_goods", work and up >= 120),
                                         ("spices", up >= 120), ("cocoa", top > 150), ("cloth", work and top >= 200))
                if least and (good in full or (COLONY[good][2] not in self.home_crops
                                               and not any(o[3] in self.home_crops for o in CHAINS.get(good, []))))]

    def col_islands(self, wanted: list[str]) -> tuple[list, list]:
        """colony: (the islands that grow what is wanted, the best first, as (worth, island, x, y, crops) with the
        world tile of its middle; the islands seen whose crops are not known yet, the nearest first)."""
        text = self.g.ctl("islands")
        home = re.search(rf"island {self.island}: world (\d+),(\d+)", text)
        if not home:
            return [], []
        hx, hy = int(home[1]) + self.kontor[0], int(home[2]) + self.kontor[1]
        # the pirates, and the computer players: an island one of them has a city on is left alone
        foes = set(re.findall(r"^\s+(\d+): [^\n]*?(?:peace none|, computer,)", self.g.ctl("diplomacy"), re.M))
        good, unknown = [], []
        for m in re.finditer(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), \w+, discovered, crops: ([^;\n]*); "
                             r"cities of: ([^;\n]*)", text):
            i, x, y, w, h = (int(m[k]) for k in range(1, 6))
            if i == self.island or i in self.col_bad or foes & set(re.findall(r"\d+", m[7])):
                continue
            far = max(abs(x + w // 2 - hx), abs(y + h // 2 - hy))
            if i not in self.col_land:
                self.col_land[i] = sum(row.count(".") + row.count("t") for row in parse_map(self.g.ctl(f"map {i}")) or [])
            if self.col_land[i] < 400:   # nobody's land for a Kontor and a few plantations
                continue
            if "unknown" in m[6]:
                if i not in self.col_probed:
                    unknown.append((far, i, x + w // 2, y + h // 2))
                continue
            crops = {wd.replace("(half)", ""): "(half)" not in wd for wd in m[6].split()}
            worth = sum((1.0 if crops[COLONY[g_][2]] else 0.4) * (1.0 if k == 0 else 0.6)
                        for k, g_ in enumerate(wanted) if COLONY[g_][2] in crops)
            if worth >= 0.9:   # one of the goods at full speed
                good.append((worth - far / 400 - (0.0 if m[7].strip() == "nobody" else 0.3), i, x + w // 2, y + h // 2, crops))
        return sorted(good, key=lambda t: -t[0]), sorted(unknown)

    def colony_start(self, c: dict, explore: bool = False) -> bool:
        """colony: send the idle ship at home on the colony's next errand (found the Kontor, fetch the goods; with
        `explore`, asked after the shopping, look at an island of unknown crops). True when it sails."""
        p, g, now, stock, ship, fig = self.p, self.g, c["now"], c["stock"], self.ship, c["fig"]
        self.hold.discard("colony")
        if self.col is not None:
            return self.fetch_start(c)
        wanted = self.col_goods(c)
        if not wanted:
            self.col_wait = "nothing asked for that the home does not grow"
            return False
        if now - self.col_at < 300:
            return False
        if not c["have"].get("stonemason") and not (p["col_bricks"] and stock.get("bricks", 0) >= 18):
            self.col_wait = "no stonemason (a plantation takes 8 t of bricks)"
            return False
        islands, unknown = self.col_islands(wanted)
        if not islands:
            self.col_wait = "no island known that grows " + "+".join(wanted)
            if unknown and explore and not c["ship_other"]:   # with an empty hold: what it bought is unloaded first
                _, i, tx, ty = unknown[0]
                self.col_probed.add(i)
                g.ctl(f"ship-move {ship} {tx} {ty}")
                self.say(f"  colony: exploring island {i}")
                self.trip = {"kind": "scout", "isl": i, "phase": "go", "t": now}
                self.col_at = self.trip_at = now
                return True
            return False
        if fig["money"] < 3000 or fig["balance"] < 100:
            self.col_wait = "the purse or the balance does not carry a colony"
            return False
        need = {"tools": 8, "wood": 13, "bricks": 16}
        short = [k for k, v in need.items() if stock.get(k, 0) < v + (p["tools_reserve"] if k == "tools" else 2)]
        if short:
            self.col_wait = "short of " + "+".join(short)
            if "bricks" not in short and p["col_hold"]:
                self.hold_for("colony", now)   # the town saves the wood and tools
                self.col_hold_at = now
            return False
        _, i, tx, ty, crops = islands[0]
        self.orders[:] = [o for o in self.orders if not o.startswith(f"unload {ship} ")]
        g.ctl(f"unload {ship} all")
        for k, v in need.items():
            g.ctl(f"load {ship} {k} {v}")
            self.budget[k] -= v
        g.ctl(f"ship-move {ship} {tx} {ty}")
        self.say(f"  colony: sailing to island {i} ({crops}) with {need}")
        self.trip = {"kind": "colony", "isl": i, "crops": crops, "t": now, "tries": 0}
        self.col_at = self.trip_at = now
        self.col_wait = "the ship is on its way to found it"
        self.hold.discard("colony")
        return True

    # -- the world tour and the gold

    def tour_step(self, c: dict) -> None:
        """tour: the ship lies still: explore the island it reached, then sail to the nearest island whose crops
        are not known; home when none is left (or after 50 minutes)."""
        g, ship, now, trip = self.g, self.ship, c["now"], self.trip
        text = g.ctl("islands")

        def line_of(i: int) -> str:
            return next((ln for ln in text.splitlines() if ln.startswith(f"island {i}:")), "")
        if trip["phase"] == "sail":
            if not g.ctl(f"explore {ship}").startswith("error"):
                trip.update(phase="look", t2=now)
                return
            if trip["edges"]:   # not inside the island's rectangle from this side: the next edge
                tx, ty = trip["edges"].pop(0)
                g.ctl(f"ship-move {ship} {tx} {ty}")
                return
            trip["phase"] = "next"
        if trip["phase"] == "look":
            if "unknown" in line_of(trip["isl"]) and now - trip["t2"] < 180:
                return
            trip["phase"] = "next"
        at = re.search(r"at world (\d+),(\d+)", g.ctl("ships"))
        sx, sy = (int(at[1]), int(at[2])) if at else (0, 0)
        todo = []
        for m in re.finditer(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), [^\n]*", text):
            i, x, y, w, h = (int(m[k]) for k in range(1, 6))
            if i != self.island and i not in trip["seen"] and i not in self.scouted and "unknown" in m[0]:
                todo.append((max(abs(x + w // 2 - sx), abs(y + h // 2 - sy)), i, x, y, w, h))
        if trip.get("one") and todo and trip["seen"]:   # one island a trip: home, the next another time
            g.ctl(f"ship-move {ship} city {self.island} {self.city}")
            self.trip = {"back": True, "t": now}
            return
        if not todo or now - trip["t"] > 3000:
            self.tour_done = True   # what is left is left: the ship has other work
            self.say(f"  tour: done, {len(trip['seen'])} islands visited, {len(todo)} left")
            g.ctl(f"ship-move {ship} city {self.island} {self.city}")
            self.trip = {"back": True, "t": now}
            return
        _, i, x, y, w, h = min(todo)
        trip["seen"].add(i)
        self.scouted.add(i)
        edges = sorted([(x + 1, y + h // 2), (x + w - 2, y + h // 2), (x + w // 2, y + 1), (x + w // 2, y + h - 2)],
                       key=lambda e: max(abs(e[0] - sx), abs(e[1] - sy)))
        g.ctl(f"ship-move {ship} {edges[0][0]} {edges[0][1]}")
        trip.update(isl=i, edges=edges[1:], phase="sail")

    def gold_spots(self, shared: bool = False) -> list[tuple]:
        """gold: the known gold deposits on islands where no computer player and no pirate has a city (with
        `shared`: where a computer player has one and no pirate), as (island, world x, world y, width, height,
        x, y of the deposit on the island)."""
        foes = set(re.findall(r"^\s+(\d+): [^\n]*?(?:peace none|, computer,)", self.g.ctl("diplomacy"), re.M))
        out = []
        for m in re.finditer(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), [^\n]*?cities of:([^;\n]*); "
                             r"known deposits:([^\n]*)", self.g.ctl("islands")):
            theirs = foes & set(re.findall(r"\d+", m[6].replace("(you)", "")))
            if bool(theirs) != shared:
                continue
            for d in re.findall(r"gold at (\d+),(\d+)", m[7]):
                out.append((int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(m[5]), int(d[0]), int(d[1])))
        return out

    def gold_pay(self, c: dict, need: dict) -> bool:
        """gold: can the town give `need` to the ship now? A purse of 8,000 does not wait for the balance or keep
        a reserve of tools. Says what is short in gold_wait."""
        fig, stock = c["fig"], c["stock"]
        rich = fig["money"] >= 8000
        if fig["money"] < 3000 or (fig["balance"] < 80 and not rich):
            self.gold_wait = "the purse or the balance does not carry a gold mine"
            return False
        short = [k for k, v in need.items()
                 if stock.get(k, 0) < v + (0 if rich else self.p["tools_reserve"] if k == "tools" else 2)]
        if short:
            self.gold_wait = "short of " + "+".join(short)
            return False
        return True

    def gold_start(self, c: dict) -> bool:
        """gold: send the idle ship at home on the gold's next errand: found the Kontor that claims the deposit
        (from 150 citizens), carry what the mine takes (once merchants live in town), fetch the gold. True when it
        sails. (A mine at home is gold_round's.)"""
        g, now, ship, people = self.g, c["now"], self.ship, c["people"]
        top = people.get("merchants", 0) + people.get("aristocrats", 0)
        if self.gold is not None:
            gold = self.gold
            if gold["mine"]:
                if gold["stock"] >= 6 and now - self.gold_fetch_at >= 420:
                    g.ctl(f"ship-move {ship} city {gold['isl']} {gold['city']}")
                    self.trip = {"kind": "goldfetch", "isl": gold["isl"], "city": gold["city"], "t": now}
                    self.gold_fetch_at = self.trip_at = now
                    return True
                return False
            if top <= 0:
                self.gold_wait = "the deposit is claimed, the mine waits for merchants"
                return False
            if gold.get("tries", 0) >= 4 or now - self.gold_at < 300:
                return False
            self.gold_at = now
            # what the mine takes, and the marketplace where the mine was refused, less what lies there already
            want = {"tools": 10, "wood": 20, "bricks": 5}
            if gold.get("need_market") and not gold.get("market"):
                want = {"tools": 14, "wood": 30, "bricks": 5}
            need = {k: int(math.ceil(v - gold.get("st", {}).get(k, 0))) for k, v in want.items()
                    if v - gold.get("st", {}).get(k, 0) > 0}
            if not need:
                return False   # it lies there: gold_round builds
            if not self.gold_pay(c, need):
                return False
            self.orders[:] = [o for o in self.orders if not o.startswith(f"unload {ship} ")]
            g.ctl(f"unload {ship} all")
            for k, v in need.items():
                g.ctl(f"load {ship} {k} {v}")
                self.budget[k] -= v
            g.ctl(f"ship-move {ship} city {gold['isl']} {gold['city']}")
            self.say(f"  gold: carrying {need} to island {gold['isl']}")
            self.gold_wait = "the ship carries what the mine takes"
            self.trip = {"kind": "goldfetch", "isl": gold["isl"], "city": gold["city"], "t": now, "mine": True}
            self.trip_at = now
            return True
        if sum(people.get(k, 0) for k in ("citizens", "merchants", "aristocrats")) < 150 \
                or (top <= 0 and not self.p["gold_claim"]):
            self.gold_wait = "waits for merchants"
            return False
        if self.gold_mine or now - self.gold_at < 300:
            return False
        self.gold_at = now
        spots = [t for t in self.gold_spots() if t[0] not in self.gold_bad]
        if any(t[0] == self.island for t in spots):
            return False   # at home: gold_round builds the mine
        if not spots:   # beside a computer player's city the ship is sunk within minutes: that gold takes a war
            self.gold_wait = ("gold only where a computer player has a city: it takes a war" if self.gold_spots(shared=True)
                              else "no gold known")
            return False
        hx, hy = self.home_world()
        i, x, y, w, h, dx, dy = min(spots, key=lambda t: (not (self.col and self.col["isl"] == t[0]),
                                                           max(abs(t[1] + t[5] - hx), abs(t[2] + t[6] - hy))))
        if self.col and self.col["isl"] == i:   # the colony's island has it: no second Kontor
            self.gold = {"isl": i, "city": self.col["city"], "dep": (dx, dy), "mine": False, "stock": 0.0}
            self.gold_at = -9999
            return False
        need = {"tools": 13, "wood": 26, "bricks": 5} if top > 0 else {"tools": 3, "wood": 6}
        if not self.gold_pay(c, need):
            return False
        self.orders[:] = [o for o in self.orders if not o.startswith(f"unload {ship} ")]
        g.ctl(f"unload {ship} all")
        for k, v in need.items():
            g.ctl(f"load {ship} {k} {v}")
            self.budget[k] -= v
        ex, ey = min([(x + 1, y + dy), (x + w - 2, y + dy), (x + dx, y + 1), (x + dx, y + h - 2)],
                     key=lambda e: abs(e[0] - x - dx) + abs(e[1] - y - dy))
        g.ctl(f"ship-move {ship} {ex} {ey}")
        self.say(f"  gold: sailing to island {i}, deposit at {dx},{dy}, with {need}")
        self.gold_wait = "the ship is on its way to claim the gold"
        self.trip = {"kind": "gold", "isl": i, "dep": (dx, dy), "t": now, "closer": False, "mine": top > 0}
        self.trip_at = now
        return True

    def home_world(self) -> tuple[int, int]:
        """The world tile of the home's Kontor."""
        m = re.search(rf"island {self.island}: world (\d+),(\d+)", self.g.ctl("islands"))
        return (int(m[1]) + self.kontor[0], int(m[2]) + self.kontor[1]) if m else (0, 0)

    def gold_trip(self, c: dict) -> None:
        """gold: the ship lies still off the island: found the Kontor at the place nearest to the deposit."""
        g, ship, now, trip = self.g, self.ship, c["now"], self.trip
        i, (dx, dy) = trip["isl"], trip["dep"]
        sites = sorted((abs(int(x) - dx) + abs(int(y) - dy), int(x), int(y), what.startswith("ok"), int(wx), int(wy))
                       for x, y, what, wx, wy in re.findall(r"^\s+(\d+) (\d+): ([a-z_ ]+?) \(world (\d+),(\d+)\)",
                                                            g.ctl(f"kontor-sites {ship} {i} 60"), re.M))
        ok = [t for t in sites if t[3]]
        if not ok and sites and not trip["closer"]:   # the ship lies too far off: up to the place nearest to the gold
            trip["closer"] = True
            g.ctl(f"ship-move {ship} {sites[0][4]} {sites[0][5]}")
            return
        for _, x, y, _, _, _ in ok[:3]:
            m = re.search(r"new city: island (\d+) city (\d+)", g.ctl(f"found {ship} {i} {x} {y}"))
            if m:
                self.gold = {"isl": i, "city": int(m[2]), "dep": (dx, dy), "mine": False, "stock": 0.0}
                self.gold_at = -9999
                self.marks.setdefault("gold claimed", f"{now // 3600}:{now // 60 % 60:02d}")
                self.say(f"  gold: Kontor founded on island {i} at {x},{y}")
                g.ctl(f"ship-move {ship} city {i} {m[2]}")
                self.trip = {"kind": "goldfetch", "isl": i, "city": int(m[2]), "t": now, "mine": trip.get("mine", False)}
                return
        self.gold_bad.add(i)
        self.gold_wait = f"no Kontor could be founded on island {i}"
        self.say(f"  gold: {self.gold_wait} ({len(sites)} places, {len(ok)} in reach)")
        g.ctl(f"ship-move {ship} city {self.island} {self.city}")
        self.trip = {"back": True, "t": now}

    def gold_at_kontor(self, c: dict) -> None:
        """gold: the ship at the Kontor of the gold: unload, build the mine if there is none, load the gold, home."""
        g, ship, now, trip, gold = self.g, self.ship, c["now"], self.trip, self.gold
        if c["ship_at"] == (trip["isl"], trip["city"]):
            g.ctl(f"unload {ship} all")
            if not gold["mine"] and trip.get("mine"):
                dx, dy = gold["dep"]
                answer = first_line(g.ctl(f"build gold_mine {gold['isl']} auto {dx} {dy}"))
                self.say(f"  gold: build gold_mine {gold['isl']} auto {dx} {dy} -> {answer[:110]}")
                if "built 1 of 1" in answer:
                    gold["mine"] = self.gold_mine = True
                    self.gold_wait = "the mine works"
                else:
                    gold["tries"] = gold.get("tries", 0) + 1
                    gold["need_market"] = True   # the Kontor's ground does not reach: a marketplace towards it
                    self.gold_wait = "the mine was refused: " + answer[:60]
            g.ctl(f"load {ship} gold 50")
            g.ctl(f"ship-move {ship} city {self.island} {self.city}")
            self.trip = {"back": True, "t": now}
        elif now - trip["t"] > 900:
            g.ctl(f"ship-move {ship} city {self.island} {self.city}")
            self.trip = {"back": True, "t": now}
        elif now - trip["t"] > 120 and now - trip.get("again", 0) > 240:
            trip["again"] = now
            g.ctl(f"ship-move {ship} city {trip['isl']} {trip['city']}")

    def gold_round(self, c: dict) -> None:
        """gold: every round: the mine at home where the home has gold, the gold waiting at the mine away from
        home, the goldsmith at home and its switch."""
        p, g, now, have, stock, island = self.p, self.g, c["now"], c["have"], c["stock"], self.island
        people = c["people"]
        top = people.get("merchants", 0) + people.get("aristocrats", 0)
        if top <= 0 and not self.gold_mine and self.gold is None:
            return
        if have.get("gold_mine"):
            self.gold_mine = True
        elif top > 0 and not self.gold_mine and self.gold is None and now - self.last_smith > 300:
            spot = next((t for t in self.gold_spots() if t[0] == island), None)
            if spot:   # the home has gold
                self.last_smith = now
                if self.want("gold_mine", f"build gold_mine {island} auto {spot[5]} {spot[6]}"):
                    self.gold_wait = "the mine at home is ordered"
                else:
                    self.gold_wait = "the mine at home: short of " + "+".join(
                        k for k, v in zip(("gold", "tools", "wood", "bricks"), COST["gold_mine"]) if self.budget[k] < v)
        if self.gold is not None and now - self.gold.get("seen", -9999) >= 55:
            gold = self.gold
            gold["seen"] = now
            i, cty = gold["isl"], gold["city"]
            a = g.batch([f"cities {i} {cty}", f"production {i}", "threats"])
            m = re.search(r"^stock: (.*)$", a.get(f"cities {i} {cty}", ""), re.M)
            st = {w: float(t) for w, t in re.findall(r"([a-z_]+) ([\d.]+)", m[1])} if m else {}
            gold["stock"] = st.get("gold", 0.0)
            gold["st"] = st
            stamp = f"{now // 3600}:{now // 60 % 60:02d}"
            # attacks: foreign soldiers on the mine's island, armed ships off it; the Kontor gone
            threats = a.get("threats", "")
            who = sorted(set(re.findall(rf"soldier \d+ of player (\d+) [^\n]* on island {i} ", threats)))
            if who:
                self.marks.setdefault("gold attacked", stamp + " by player " + "+".join(who))
            if re.search(rf"ship \d+ of player \d+ [^\n]* near island {i}\b", threats):
                self.marks.setdefault("ships off the gold", stamp)
            if m is None and not (self.col and self.col["isl"] == i) and a.get(f"cities {i} {cty}", "").startswith("error"):
                self.marks.setdefault("gold lost", stamp)
                self.say(f"  gold: the Kontor on island {i} is gone")
                self.gold, self.gold_mine, self.gold_at = None, bool(have.get("gold_mine")), now
                self.gold_wait = "the Kontor of the gold was lost"
                return
            if top > 0 and not gold["mine"] and gold.get("need_market") and not gold.get("market") \
                    and st.get("tools", 0) >= 4 and st.get("wood", 0) >= 10 and self.budget["gold"] >= 200:
                dx, dy = gold["dep"]
                answer = first_line(g.ctl(f"build marketplace {i} auto {dx} {dy}"))
                self.say(f"  gold: build marketplace {i} auto {dx} {dy} -> {answer[:110]}")
                gold["market"] = True   # tried once, built or not
                if "built 1 of 1" in answer:
                    gold["tries"] = 0
                    self.budget["gold"] -= 200
                    gold["seen"] = now - 50   # the mine in a few seconds, on the new ground
                    return
            mines = re.findall(r"^gold_mine at (\d+),(\d+) ", a.get(f"production {i}", ""), re.M)
            if gold["mine"] and mines:
                full = gold["stock"] >= 27
                if full != self.gold_off and (full or gold["stock"] <= 15):
                    self.gold_off = full
                    g.batch([f"{'off' if full else 'on'} {i} {x} {y}" for x, y in mines])
            if top > 0 and not gold["mine"] and gold.get("tries", 0) < 4 and st.get("tools", 0) >= 10 and st.get("wood", 0) >= 20 \
                    and st.get("bricks", 0) >= 5 and self.budget["gold"] >= 1000:
                dx, dy = gold["dep"]
                answer = first_line(g.ctl(f"build gold_mine {i} auto {dx} {dy}"))
                if "built 1 of 1" in answer:
                    gold["mine"] = self.gold_mine = True
                    self.budget["gold"] -= 1000
                    self.gold_wait = "the mine works"
                else:
                    gold["tries"] = gold.get("tries", 0) + 1
                    gold["need_market"] = True
                    self.gold_wait = "the mine was refused: " + answer[:60]
        # the goldsmith at home, from 250 merchants, once gold lies in the Kontor
        smiths = have.get("goldsmith", [])
        if not smiths and top >= 250 and stock.get("gold", 0) >= 2 and now - self.last_smith > 180:
            self.last_smith = now
            kx, ky = self.kontor
            if not self.want("goldsmith", f"build goldsmith {island} auto {kx} {ky}"):
                self.gold_wait = "the goldsmith: short of " + ("+".join(
                    k for k, v in zip(("gold", "tools", "wood", "bricks"), COST["goldsmith"]) if self.budget[k] < v)
                    or "nothing, but something else is being saved for")
        elif smiths:
            self.gold_wait = f"a goldsmith works, {stock.get('jewellery', 0):.0f} t of jewellery"
            full = stock.get("jewellery", 0) >= 20   # a reserve at home: the mine may be lost
            if full != self.smith_off and (full or stock.get("jewellery", 0) <= 10):
                self.smith_off = full
                self.orders.extend(f"{'off' if full else 'on'} {island} {x} {y}" for x, y, _ in smiths)
        elif self.gold_mine:
            self.gold_wait = f"the mine works, {stock.get('gold', 0):.0f} t of gold at home, " + \
                ("no goldsmith yet" if top >= 250 else "the goldsmith waits for 250 merchants")

    def colony_trip(self, c: dict) -> None:
        """colony: the ship lies still off the island: found the Kontor at a place the game offers, unload."""
        g, ship, now, trip = self.g, self.ship, c["now"], self.trip
        i = trip["isl"]
        # the places the game offers, by the free land within ten tiles of each (the land a Kontor takes)
        rows = parse_map(g.ctl(f"map {i}")) or []
        sites = sorted(((sum(1 for ty in range(int(y) - 10, int(y) + 11) for tx in range(int(x) - 10, int(x) + 11)
                             if tile(rows, tx, ty) in ".t"), x, y, what.startswith("ok"), wx, wy)
                        for x, y, what, wx, wy in re.findall(r"^\s+(\d+) (\d+): ([a-z_ ]+?) \(world (\d+),(\d+)\)",
                                                             g.ctl(f"kontor-sites {ship} {i} 60"), re.M)), reverse=True)
        sites = [t for t in sites if t[0] >= 130 and any(tile(rows, int(t[1]) + dx, int(t[2]) + dy) == "~"
                                                         for dx in range(-4, 5) for dy in range(-4, 5))]
        at = re.search(r"at world (\d+),(\d+)", g.ctl("ships"))
        sx, sy = (int(at[1]), int(at[2])) if at else (-99, -99)
        # only where the ship lies within unloading reach already: it founds from 16 tiles away, also at a
        # shore it cannot come near, and the cargo then never arrives
        near = [t for t in sites if t[3] and max(abs(int(t[4]) - sx), abs(int(t[5]) - sy)) <= 5]
        tried = trip.setdefault("tried", [])
        rest = [t for t in sites if (t[4], t[5]) not in tried]
        if not near and rest and len(tried) < 5 and now - trip["t"] < 1200:
            tried.append((rest[0][4], rest[0][5]))   # sail up to the best place not tried yet
            g.ctl(f"ship-move {ship} {rest[0][4]} {rest[0][5]}")
            return
        if not near:
            self.say(f"  colony: no place for a Kontor on island {i} the ship can lie at ({len(sites)} places with land)")
        for _, x, y, _, _, _ in near[:3]:
            m = re.search(r"new city: island (\d+) city (\d+)", g.ctl(f"found {ship} {i} {x} {y}"))
            if m:
                self.col = {"isl": i, "city": int(m[2]), "kontor": (int(x), int(y)), "crops": trip["crops"], "rows": [],
                            "seen": -9999, "have": {}, "stock": {}, "planted": set(), "replanted": {}, "built_at": -9999,
                            "lacks": {}}
                self.marks.setdefault("colony", f"{now // 3600}:{now // 60 % 60:02d}")
                self.col_wait = "founded"
                self.say(f"  colony: Kontor founded on island {i} at {x},{y}")
                # the cargo is unloaded once the ship lies at the new Kontor: it founds from 16 tiles away and
                # unloads within 5, and the Kontor ordered now takes nothing yet
                g.ctl(f"ship-move {ship} city {i} {m[2]}")
                self.trip = {"kind": "fetch", "isl": i, "city": int(m[2]), "t": now}
                return
        self.col_bad.add(i)
        self.col_wait = f"no Kontor could be founded on island {i}"
        g.ctl(f"ship-move {ship} city {self.island} {self.city}")
        self.trip = {"back": True, "t": now}

    def fetch_start(self, c: dict) -> bool:
        """colony: sail for the colony's goods when 8 t wait there, or with what its next plantation lacks."""
        col, g, now, stock, ship = self.col, self.g, c["now"], c["stock"], self.ship
        if now - self.fetch_at < 420:
            return False
        waiting = sum(t for w, t in col["stock"].items() if w in COLONY)
        bring = {k: v for k, v in col["lacks"].items()
                 if stock.get(k, 0) >= v + (self.p["tools_reserve"] + 2 if k == "tools" else 6)}
        supply = bool(col["lacks"]) and len(bring) == len(col["lacks"]) and now - self.fetch_at > 900
        if waiting < 8 and not supply:
            return False
        self.orders[:] = [o for o in self.orders if not o.startswith(f"unload {ship} ")]
        g.ctl(f"unload {ship} all")
        for k, v in bring.items():
            g.ctl(f"load {ship} {k} {v}")
            self.budget[k] -= v
        g.ctl(f"ship-move {ship} city {col['isl']} {col['city']}")
        self.say(f"  colony: trip for {waiting:.0f} t of goods, bringing {bring}")
        self.trip = {"kind": "fetch", "isl": col["isl"], "city": col["city"], "t": now}
        self.fetch_at = self.trip_at = now
        return True

    def colony_round(self, c: dict) -> None:
        """colony: once a minute: fields for the plantations that stand, the next plantation from the colony's
        own stock. The orders go out at once."""
        col, g, now = self.col, self.g, c["now"]
        if now - col["seen"] < 55:
            return
        col["seen"] = now
        i, cty = col["isl"], col["city"]
        a = g.batch([f"cities {i} {cty}", f"production {i}", f"alerts {i}"])
        m = re.search(r"^stock: (.*)$", a.get(f"cities {i} {cty}", ""), re.M)
        col["stock"] = {w: float(t) for w, t in re.findall(r"([a-z_]+) ([\d.]+)", m[1])} if m else {}
        have: dict[str, list[tuple[int, int, int]]] = {}
        for m in re.finditer(r"^([a-z_0-9]+) at (\d+),(\d+) \(\d+\): [a-z ]+, (\d+)%", a.get(f"production {i}", ""), re.M):
            have.setdefault(m[1], []).append((int(m[2]), int(m[3]), int(m[4])))
        col["have"] = have
        plants = [(name, x, y) for name in FIELD_OF for x, y, _ in have.get(name, [])]
        orders: list[str] = []
        for name, x, y in plants:
            if (x, y) not in col["planted"]:   # the forest in its reach is felled by the map as it is now
                col["planted"].add((x, y))
                col["replanted"][(x, y)] = now
                rows = parse_map(g.ctl(f"map {i}")) or col["rows"]
                col["rows"] = rows
                orders.extend(f"demolish {i} {tx} {ty}" for ty in range(y - 2, y + 4) for tx in range(x - 2, x + 4)
                              if tile(rows, tx, ty) == "T")
                orders.extend(field_orders(i, rows, FIELD_OF[name], x, y))
        for m in re.finditer(r"([a-z_]+) at (\d+),(\d+) \(island \d+\): \d+ fields in reach", a.get(f"alerts {i}", "")):
            pos = (int(m[2]), int(m[3]))
            if m[1] in FIELD_OF and now - col["replanted"].get(pos, -999) > 600 and col["rows"]:
                col["replanted"][pos] = now
                orders.extend(o for o in field_orders(i, col["rows"], FIELD_OF[m[1]], pos[0], pos[1]))
        for good, (plant, _, _, _) in COLONY.items():
            full = col["stock"].get(good, 0) >= 27
            if full != col.setdefault("off", {}).get(good, False) and (full or col["stock"].get(good, 0) <= 15):
                col["off"][good] = full
                orders.extend(f"{'off' if full else 'on'} {i} {x} {y}" for x, y, _ in have.get(plant, []))
        col["lacks"] = {}
        wanted = [g_ for g_ in self.col_goods(c) if COLONY[g_][2] in col["crops"]]
        if wanted and not any(o.startswith(("build", "demolish")) for o in orders) and now - col["built_at"] > 120:
            # a workshop for every two plantations of a good that needs one comes before the next plantation
            work = next((COLONY[g_][3] for g_ in wanted if COLONY[g_][3] and have.get(COLONY[g_][0])
                         and len(have.get(COLONY[g_][3], [])) < math.ceil(len(have[COLONY[g_][0]]) / 2)), None)
            if work:
                gold, tools, wood, bricks = COST[work]
                lacks = {k: int(math.ceil(v)) + 2 for k, v in (("tools", tools), ("wood", wood), ("bricks", bricks))
                         if col["stock"].get(k, 0) < v}
                if lacks:
                    col["lacks"] = lacks
                elif self.budget["gold"] >= gold:
                    served = [(x, y) for x, y, _ in have[next(v[0] for v in COLONY.values() if v[3] == work)]]
                    cmd = self.col_work_place(work, served, [(x, y) for _, x, y in plants])
                    if cmd:
                        orders.append(cmd)
                        self.budget["gold"] -= gold
                        col["built_at"] = now
                wanted = []   # nothing else this round
        if wanted and not any(o.startswith(("build", "demolish")) for o in orders) and now - col["built_at"] > 120:
            good = min(wanted, key=lambda g_: len(have.get(COLONY[g_][0], [])))
            plant = COLONY[good][0]
            mine = have.get(plant, [])
            # as many as the home's use of the good asks for (a fifth more, at 60% of full speed), two at first,
            # six at most; more than two only once those that stand work
            raw = 2.0 if COLONY[good][3] else 1.0   # a workshop takes two tons for one
            limit = min(6, max(2, math.ceil(1.2 * raw * c["need"].get(good, 0.0) / (rate_of(plant) * 0.6))))
            if len(mine) >= 2 and sum(q[2] for q in mine) / len(mine) < 40:
                limit = len(mine)
            gold, tools, wood, bricks = COST[plant]
            st = col["stock"]
            if len(mine) < limit:
                lacks = {k: int(2 * v) for k, v in (("tools", tools), ("wood", wood), ("bricks", bricks)) if st.get(k, 0) < v}
                if lacks:
                    col["lacks"] = lacks
                elif self.budget["gold"] >= gold and (not plants or c["fig"]["balance"] >= 40
                                                      or c["fig"]["money"] >= 4000):
                    cmd = self.col_place(plant, [(x, y) for _, x, y in plants])
                    if cmd:
                        orders.append(cmd)
                        self.budget["gold"] -= gold
                        col["built_at"] = now
        made = sum(len(have.get(COLONY[g_][0], [])) for g_ in COLONY)
        if self.verbose and now - col.get("told", -9999) >= 300:
            col["told"] = now
            self.say(f"  colony: stock {col['stock']} have { {k: [q[2] for q in v] for k, v in have.items()} } "
                     f"lacks {col['lacks']} wanted {wanted}")
        self.col_wait = f"founded, {made} plantations" + (", short of " + "+".join(col["lacks"]) if col["lacks"] else "")
        if orders:
            answers = g.batch(orders)
            if self.verbose:
                for o, v in answers.items():
                    if not o.startswith("demolish"):
                        self.say(f"  colony: {o} -> {first_line(v)[:100]}")

    def col_work_place(self, work: str, served: list[tuple[int, int]], taken: list[tuple[int, int]]) -> str | None:
        """col_work: the order for a workshop of the colony: the nearest place to the plantations it works for,
        towards the Kontor, that is no plantation's field land, with a road over the colony's own land."""
        col, i = self.col, self.col["isl"]
        rows = parse_map(self.g.ctl(f"map {i}")) or col["rows"]
        col["rows"] = rows
        fields = {(tx, ty) for px, py in taken for ty in range(py - 2, py + 4) for tx in range(px - 2, px + 4)}
        kx, ky = col["kontor"]
        px, py = min(served, key=lambda q: apart(q, (kx, ky)))
        far = max(abs(kx - px), abs(ky - py), 1)
        tx, ty = px + round(4 * (kx - px) / far), py + round(4 * (ky - py) / far)
        w, h = DATA["buildings"][work]["size"]
        for x, y, rot, _ in re.findall(r"^\s+(\d+) (\d+) (\d+) (road|no-road)\s*$",
                                       self.g.ctl(f"find-site {work} {i} {tx} {ty} 10"), re.M):
            x, y, rot = int(x), int(y), int(rot)
            fw, fh = (h, w) if rot % 2 else (w, h)
            if any((x + dx, y + dy) in fields for dx in range(fw) for dy in range(fh)):
                continue
            path = way(rows, x, y, fw, fh, fields, ":T")
            if path is not None:
                return f"build {work} {i} {x} {y} {rot}" + (" ; " + road_pieces(i, path) if path else "")
        self.say(f"  colony: no place for {work} near {(tx, ty)}")
        col["built_at"] = self.now + 480
        return None

    def col_place(self, plant: str, taken: list[tuple[int, int]]) -> str | None:
        """colony: the order for the next plantation: the place with the most ground for fields in its reach, six
        tiles from the others, and a road to the Kontor that keeps off their fields."""
        col, i = self.col, self.col["isl"]
        rows = parse_map(self.g.ctl(f"map {i}")) or col["rows"]
        col["rows"] = rows
        found = []
        for m in re.finditer(r"^\s+(\d+) (\d+) \d+ (?:road|no-road) -?\d+\s*$", self.g.ctl(f"sites {plant} {i} 40"), re.M):
            x, y = int(m[1]), int(m[2])
            if any(apart((x, y), t) < 6 for t in taken) or apart((x, y), col["kontor"]) < 4:
                continue
            found.append((sum(1 for ty in range(y - 2, y + 4) for tx in range(x - 2, x + 4)
                              if not (x <= tx <= x + 1 and y <= ty <= y + 1) and tile(rows, tx, ty) in ":T"), x, y))
        fields = {(tx, ty) for px, py in taken for ty in range(py - 2, py + 4) for tx in range(px - 2, px + 4)}
        for room, x, y in sorted(found, reverse=True)[:6]:
            if room < 18:
                break
            path = way(rows, x, y, 2, 2, fields, ":T")   # over the colony's own land only
            if path is not None:
                return f"build {plant} {i} {x} {y}" + (" ; " + road_pieces(i, path) if path else "")
        self.say(f"  colony: no place for {plant} with a road (best field land: {sorted(found, reverse=True)[:3]})")
        col["built_at"] = self.now + 480   # asked again in ten minutes
        return None

    def shop_trip(self, c: dict) -> bool:
        """Send the ship to the foreign Kontor that sells the most of what the classes lack. True when it sails."""
        g, p, now, stock = self.g, self.p, c["now"], c["stock"]
        if now - self.shops_at > 600:
            self.shops_at = now
            self.shops = {}
            for m in re.finditer(r"^island (\d+) city (\d+) \".*?\" owner (\d+)$", g.ctl("cities"), re.M):
                text = g.ctl(f"cities {m[1]} {m[2]}")
                sells = re.search(r"sells: (.*)", text)
                if "trade treaty: yes" in text and sells:
                    offer = {w: (float(t), int(pr)) for w, t, pr in re.findall(r"([a-z_]+) ([\d.]+) t at (\d+)", sells[1])
                             if int(pr) > 0}   # a price of 0 is the natives' barter (ship_step's other trip)
                    if offer:
                        self.shops[(int(m[1]), int(m[2]))] = offer
        purse = c["fig"]["money"] - 1500
        wanted = {w: (40 if w == "alcohol" else 4 if w == "jewellery" else 10 if w == "clothes" else 30) for w in self.short
                  if w in ("alcohol", "tobacco_goods", "spices", "cocoa", "clothes", "jewellery") and stock.get(w, 0) < 6}
        cloth_pct = c["supplied"].get("settlers", {}).get("cloth", 100)
        cloth_need = c["need"].get("cloth", 0.0)
        if c["people"].get("settlers", 0) > 0 and (cloth_pct < 100 or stock.get("cloth", 0) < 8):
            wanted["cloth"] = 40   # the town lives on cloth: the settlers go back to pioneers without it
        if p["cloth_ship"] and c["people"].get("settlers", 0) > 0 and (
                "cloth" in wanted or stock.get("cloth", 0) < p["cloth_ship"] * cloth_need):
            wanted["cloth"] = int(min(60, max(30, 2 * p["cloth_ship"] * cloth_need)))
            purse = max(purse, c["fig"]["money"] - 300)
        if p["cloth_ship"] and c["people"].get("settlers", 0) == 0 and c["houses_n"] >= 8 and stock.get("cloth", 0) < 6:
            # a town fallen back to pioneers: without cloth it never rises again, and its costs outrun its taxes
            wanted["cloth"] = 30
            purse = max(purse, c["fig"]["money"] - 300)
        if p["rise_buy"] and (c["food_pct"] < 100 or stock.get("food", 0) < 6):
            wanted["food"] = 40
        if p["rise_buy"] and stock.get("bricks", 0) < 10 and c["trend"].get("bricks", 0) <= 0.2 \
                and c["people"].get("settlers", 0) >= 50:
            wanted["bricks"] = 30
        if p["ship_base"]:
            # what the town builds and lives with, bought where the computer players sell it cheaply
            settlers_up = sum(c["people"].get(k, 0) for k in ("settlers", "citizens", "merchants", "aristocrats"))
            if stock.get("wood", 0) < 6:
                wanted["wood"] = 40
            if stock.get("tools", 0) < 5:
                wanted["tools"] = 20
            if c["food_pct"] < 100 or stock.get("food", 0) < 6:
                wanted["food"] = 40
            if stock.get("bricks", 0) < 10 and c["trend"].get("bricks", 0) <= 0.2 and settlers_up >= 50:
                wanted["bricks"] = 30
            if settlers_up == 0 and stock.get("cloth", 0) < 6 and c["houses_n"] >= 8:
                wanted["cloth"] = 30   # pioneers rise with cloth
            if wanted.keys() & {"wood", "tools", "food", "cloth"}:
                purse = max(purse, c["fig"]["money"] - 300)
        if p["rich_shop"] and c["fig"]["money"] >= p["rich_shop"]:
            if stock.get("wood", 0) < 25:
                wanted["wood"] = max(wanted.get("wood", 0), 40)
            if stock.get("tools", 0) < 15:
                wanted["tools"] = max(wanted.get("tools", 0), 20)
            if stock.get("bricks", 0) < 30 and sum(c["people"].get(k, 0) for k in ("settlers", "citizens", "merchants",
                                                                                   "aristocrats")) >= 100:
                wanted["bricks"] = max(wanted.get("bricks", 0), 40)
        if p["gold"] and "short of " in self.gold_wait and c["fig"]["money"] >= 8000:
            for k in self.gold_wait.split("short of ", 1)[1].split("+"):   # what the gold mine waits for
                if k in ("tools", "wood", "bricks"):
                    wanted[k] = 30 if k == "wood" else 20
        if not wanted or purse < 300:
            return False
        weight = {"cloth": 3, "food": 2, "wood": 2, "tools": 4 if p["rich_shop"] else 2}
        best = None
        for key, offer in self.shops.items():
            if key in self.natives_bad:
                continue
            cart, cost = {}, 0.0
            for w in sorted(wanted, key=lambda w_: offer.get(w_, (0, 10 ** 6))[1]):   # the cheapest first
                if w in offer and (now - self.shop_no.get((key[0], key[1], w), -9999) > 1200 if p["cloth_ship"]
                                   else (key[0], key[1], w) not in self.shop_no):
                    tons = int(min(wanted[w], offer[w][0], max(0.0, purse - cost) / offer[w][1]))
                    if tons >= 3:
                        cart[w] = tons
                        cost += tons * offer[w][1]
            value = sum(weight.get(w, 1) * 100 + t for w, t in cart.items())
            if cart and (best is None or value > best[2]):
                best = (key, cart, value)
        if best is None:
            return False
        (i, cty), cart, _ = best
        g.ctl(f"ship-move {self.ship} city {i} {cty}")
        self.say(f"  shopping trip to island {i} city {cty}: {cart}")
        self.trip = {"kind": "shop", "isl": i, "city": cty, "list": cart, "t": now}
        self.trip_at = now
        return True

    def ship_step(self, c: dict) -> None:
        """One step of the ship's barter trips to a natives' Kontor: carry what they buy, bring what they sell."""
        g, p, ship, now, stock = self.g, self.p, self.ship, c["now"], c["stock"]
        if not c["ship_idle"]:
            return
        if now - self.natives_at > 600:
            self.natives_at = now
            self.scan_natives(now)
        if self.trip is None and p["tour"] == 1 and not self.tour_done and c["ship_home"] and now >= 480 \
                and sum(c["people"].get(k, 0) for k in ("settlers", "citizens", "merchants", "aristocrats")) >= p["tour_at"] \
                and not c["ship_other"]:
            self.trip = {"kind": "tour", "t": now, "phase": "next", "seen": set()}
            self.trip_at = now
            self.tour_step(c)
            return
        if self.trip is None and p["colony"] and c["ship_home"] and self.colony_start(c):
            return
        if self.trip is None and p["gold"] and c["ship_home"] and self.gold_start(c):
            return
        if self.trip is None and p["rise"] and c["ship_home"] and now - self.trip_at > 240 and self.shop_trip(c):
            return
        if self.trip is None and p["colony"] and c["ship_home"] and now - self.trip_at > 240 \
                and self.colony_start(c, explore=True):
            return
        if self.trip is None:
            settlers_up = sum(c["people"].get(k, 0) for k in ("settlers", "citizens", "merchants", "aristocrats"))
            if not (c["ship_home"] and settlers_up >= p["luxury_at"] and now - self.trip_at > p["barter_every"]):
                return
            wanted = {"spices", "tobacco_goods", "cocoa"} - {g_ for g_ in ("spices", "tobacco_goods", "cocoa")
                                                           if self.home_crops.get(CHAINS[g_][0][3])}
            best = None
            keep = {"cloth": 15 * c["need"].get("cloth", 0.0), "alcohol": 15 * c["need"].get("alcohol", 0.0)}
            for (i, cty), info in self.natives.items():
                if (i, cty) in self.natives_bad:
                    continue
                got = {w: t for w, t in info["sells"].items() if w in wanted and t >= 4}
                pay = [w for w in info["buys"] if stock.get(w, 0) >= 12]
                if p["barter_fix"]:
                    got = {w: t for w, t in got.items() if stock.get(w, 0) < 8}
                    if p["barter_fix"] == 1:   # 2: only the first rule (no trip for a good the Kontor holds)
                        pay = [w for w in pay if stock.get(w, 0) >= 14 + keep.get(w, 0.0)]
                if got and pay and (best is None or sum(got.values()) > best[0]):
                    best = (sum(got.values()), i, cty, pay[0], sorted(got))
            if best is None:
                self.start_scout(c)
                return
            _, i, cty, pay, got = best
            tons = min(10, int(stock.get(pay, 0)) - 4)
            g.ctl(f"load {ship} {pay} {tons}")
            g.ctl(f"ship-move {ship} city {i} {cty}")
            self.say(f"  barter trip: {tons} t {pay} to island {i} city {cty} for {got}")
            self.trip = {"isl": i, "city": cty, "pay": pay, "tons": tons, "got": got, "t": now}
            self.trip_at = now
            return
        trip = self.trip
        if trip.get("kind") == "tour":
            self.tour_step(c)
            return
        if trip.get("kind") == "gold":
            self.gold_trip(c)
            return
        if trip.get("kind") == "goldfetch":
            self.gold_at_kontor(c)
            return
        if trip.get("kind") == "colony":
            self.colony_trip(c)
            return
        if trip.get("kind") == "fetch":
            if c["ship_at"] == (trip["isl"], trip["city"]):
                self.say(f"  colony: at the Kontor, unload: {g.ctl(f'unload {ship} all').strip()[:120]}")
                got = [w for w in COLONY if not g.ctl(f"load {ship} {w} 50").startswith("error")]
                if got:
                    self.marks.setdefault("colony goods", f"{now // 3600}:{now // 60 % 60:02d}")
                self.col["seen"] = -9999
                g.ctl(f"ship-move {ship} city {self.island} {self.city}")
                self.trip = {"back": True, "t": now}
            elif now - trip["t"] > 900:
                self.say(f"  colony: the ship did not reach the Kontor: {c['ship_at']} {first_line(g.ctl('ships'))[:90]}")
                g.ctl(f"ship-move {ship} city {self.island} {self.city}")
                self.trip = {"back": True, "t": now}
            elif now - trip["t"] > 120 and now - trip.get("again", 0) > 240:
                trip["again"] = now   # lying still somewhere else: sail up to the Kontor once more
                g.ctl(f"ship-move {ship} city {trip['isl']} {trip['city']}")
            return
        if trip.get("kind") == "shop":
            if c["ship_at"] == (trip["isl"], trip["city"]):
                for w, tons in trip["list"].items():
                    answer = g.ctl(f"load {ship} {w} {tons}")
                    self.say(f"    load {w} {tons}: {first_line(answer)[:90]}")
                    if answer.startswith("error"):   # not sold after all: this Kontor is not asked for it again
                        self.shop_no[(trip["isl"], trip["city"], w)] = now
                g.ctl(f"ship-move {ship} city {self.island} {self.city}")
                self.trip = {"back": True, "t": now}
            elif now - trip["t"] > 900:
                self.natives_bad.add((trip["isl"], trip["city"]))
                g.ctl(f"ship-move {ship} city {self.island} {self.city}")
                self.trip = {"back": True, "t": now}
            return
        if trip.get("kind") == "scout":
            if trip["phase"] == "go":
                g.ctl(f"explore {ship}")
                trip.update(phase="wait", t2=now)
            elif trip["phase"] == "wait" and now - trip["t2"] >= 105:
                g.ctl(f"ship-move {ship} city {self.island} {self.city}")
                trip["phase"] = "back"
                self.natives_at = -9999
            elif trip["phase"] == "back" and c["ship_home"]:
                self.trip = None
            elif now - trip["t"] > 1200:
                self.trip = None
            return
        if trip.get("back"):
            if c["ship_home"] or now - trip["t"] > 900:
                self.trip = None     # the unloading of the cargo is done at the top of the round
        elif c["ship_at"] == (trip["isl"], trip["city"]):
            g.ctl(f"unload {ship} {trip['pay']} {trip['tons']}")
            for w in trip["got"]:
                g.ctl(f"load {ship} {w} 30")
            g.ctl(f"ship-move {ship} city {self.island} {self.city}")
            self.trip = {"back": True, "t": now}
        elif now - trip["t"] > 900:
            if p["rise"]:
                self.natives_bad.add((trip["isl"], trip["city"]))
                g.ctl(f"ship-move {ship} city {self.island} {self.city}")
                self.trip = {"back": True, "t": now}
            else:
                self.trip = None

    # -- ordering with a budget

    def start_orders(self, c: dict) -> None:
        self.orders: list[str] = []
        if c["now"] - self.col_hold_at > 300:
            self.hold.discard("colony")       # nobody asked for it lately (the ship is away, or the colony stands)
        self.saving: set = set(self.hold)   # key buildings that wait for wood or tools (save_up, own_tools)
        self.budget = {"gold": c["fig"]["money"] - self.p["min_money"],
                       "tools": c["stock"].get("tools", 0.0) - (0 if self.locked else self.p["tools_reserve"]),
                       "wood": c["stock"].get("wood", 0.0) - max(self.p["wood_reserve"], self.keep_wood),
                       "bricks": c["stock"].get("bricks", 0.0)}
        if c["fig"]["money"] < 500 and c["fig"]["balance"] < 0:
            self.budget["gold"] = -10 ** 6   # in debt and still losing: build nothing that costs gold

    def plan_land(self, c: dict) -> None:
        """land_plan: set aside the places of the plantations the town will want (see PARAMS)."""
        p, g, now, have = self.p, self.g, c["now"], c["have"]
        if not p["land_plan"] or now - self.plan_at < 300 or not self.home_crops:
            return
        self.plan_at = now
        settlers_up = sum(c["people"].get(k, 0) for k in ("settlers", "citizens", "merchants", "aristocrats"))
        farms = [(f[0], f[1]) for k in ("sheep_farm", "cattle_farm") for f in have.get(k, [])]
        for good in ("alcohol", "tobacco_goods", "spices"):
            opt = next((o for o in CHAINS[good] if self.home_crops.get(o[3])), None) or \
                next((o for o in CHAINS[good] if o[3] in self.home_crops), None)
            if opt is None:
                continue
            zone = self.plan_sites.setdefault(good, [])
            want_n = min(4, (2 if good == "alcohol" else 1) + settlers_up // 250)
            if len(zone) >= want_n:
                continue
            taken = [z for zs in self.plan_sites.values() for z in zs]
            found = sorted(self.places(g.ctl(f"sites {opt[0]} {self.island} 40")),
                           key=lambda q: -self.field_room(q[0], q[1]))
            for x in found:
                spot = (x[0], x[1])
                if len(zone) < want_n and self.field_room(x[0], x[1]) >= p["field_min"] and self.near_road(x[0], x[1], 19) \
                        and any(apart(spot, m) <= 13 for m in self.market_pos) \
                        and all(apart(spot, m) >= 5 for m in self.market_pos) \
                        and all(apart(spot, z) >= 7 for z in taken) and all(apart(spot, f) >= 8 for f in farms):
                    zone.append(spot)
                    taken.append(spot)
                    self.say(f"  land set aside for {opt[0]} at {spot} ({self.field_room(x[0], x[1])} tiles for fields)")
        if p["bread_plan"] and p["grain"] and settlers_up >= 60 and self.home_crops.get("grain"):
            self.plan_bread(c)
        if p["sheep_zone"]:
            self.plan_sheep(c)

    def plan_bread(self, c: dict) -> None:
        """bread_plan: keep the land of the next bread line's grain farms free (called by plan_land): places close
        together, each with the twelve tiles round the farm, a lane apart from each other and from other fields."""
        have = c["have"]
        farms = [(f[0], f[1]) for f in have.get("grain_farm", [])]
        zone = self.plan_sites.setdefault("bread", [])
        zone[:] = [z for z in zone if all(apart(z, f) > 1 for f in farms) and self.plan_tried.get(z, 0) < 2]
        lines = max(1, self.bread_lines)
        if self.p["bread_ahead"] and len(farms) >= 4 * lines and len(have.get("bakery", [])) >= lines:
            lines = min(lines + 1, int(self.p["grain"]))   # those wanted stand: the land of the next one
        want_n = 4 * lines - len(farms)
        if len(zone) >= want_n:
            return
        fields = [z for good, zs in self.plan_sites.items() if good not in ("cloth", "bread") for z in zs] + \
            [(q[0], q[1]) for name in FIELD_FARMS if name != "grain_farm" for q in have.get(name, [])]
        meadows = list(self.plan_sites.get("cloth", [])) + \
            [(f[0], f[1]) for k in ("sheep_farm", "cattle_farm") for f in have.get(k, [])]
        room = self.farm_room
        found = [(x, y) for x, y, _ in self.places(self.g.ctl(f"sites grain_farm {self.island} 120"))
                 if room(x, y) >= 11 and self.near_road(x, y, 19)
                 and any(apart((x, y), m) <= 13 for m in self.market_pos)
                 and all(apart((x, y), m) >= 4 for m in self.market_pos)
                 and all(apart((x, y), z) >= 6 for z in fields) and all(apart((x, y), z) >= 7 for z in meadows)]
        while len(zone) < want_n:
            taken = farms + zone
            free = [q for q in found if all(apart(q, t) >= 5 for t in taken)]
            if not free:
                break
            if taken:   # the next one beside those that stand or are set aside: a mill reaches its two farms
                spot = min(free, key=lambda q: (min(apart(q, t) for t in taken), -room(*q)))
            else:       # the first one where most others fit round it
                spot = max(free, key=lambda q: sum(1 for o in free if 5 <= apart(q, o) <= 10))
            zone.append(spot)
            self.say(f"  land set aside for a grain farm at {spot}")

    def farm_room(self, x: int, y: int) -> int:
        """bread_plan: the tiles round a grain farm at (x, y) that carry its fields: free ground and forest (the farm
        sows over both). 12 at most; ten fields are full speed."""
        return sum(1 for ty in range(y - 1, y + 3) for tx in range(x - 1, x + 3)
                   if not (x <= tx <= x + 1 and y <= ty <= y + 1) and tile(self.rows, tx, ty) in ".:tT")

    def reach_free(self, x: int, y: int, r: int = 1) -> bool:
        """zone_guard: is the reach r of a 2x2 farm at (x, y) no other farm's field land?"""
        return all(self.guard_of.get((tx, ty), (x, y)) == (x, y)
                   for ty in range(y - r, y + 2 + r) for tx in range(x - r, x + 2 + r))

    def bread_round(self, c: dict, near_market) -> None:
        """bread_plan: how many bread lines the town's food asks for, and the next building of the line."""
        p, g, now, have, island = self.p, self.g, c["now"], c["have"], self.island
        people = c["people"]
        settlers_up = sum(people.get(k, 0) for k in ("settlers", "citizens", "merchants", "aristocrats"))
        farms, mills, bakeries = have.get("grain_farm", []), have.get("grain_mill", []), have.get("bakery", [])
        count = {"grain_farm": len(farms), "grain_mill": len(mills), "bakery": len(bakeries)}
        self.bread_begun = False
        if not self.home_crops.get("grain"):
            self.bread_wait = "the island grows grain at half speed only" if "grain" in self.home_crops else "no grain here"
            return
        if settlers_up < 75 and not farms:
            self.bread_wait = "waits for 75 settlers"
            return
        # the fishers and butchers at half speed, as they work in every town measured
        others = sum(MAKES[n][1] * 0.5 * len(v) for n, v in have.items()
                     if n in MAKES and MAKES[n][0] == "food" and n != "bakery")
        use = c["need"].get("food", 0.0)
        lines = min(int(p["grain"]), int((use - others) / rate_of("bakery") + 1 - p["bread_gap"]))
        self.bread_lines = lines = max(lines, math.ceil(len(farms) / 4), 0)
        step = None
        for k in range(lines):
            for name, n in (("grain_farm", 4 * k + 2), ("grain_mill", 2 * k + 1), ("bakery", k + 1),
                            ("grain_farm", 4 * k + 4), ("grain_mill", 2 * k + 2)):
                if count[name] < n:
                    step = name
                    break
            if step:
                break
        self.bread_begun = bool(step) and (len(farms) % 4 != 0 or step != "grain_farm")
        if not lines:
            self.bread_wait = f"no line asked for (the town uses {use:.1f} t, fishers give {others:.1f})"
            return
        if step is None:
            self.bread_stuck = False
            self.bread_wait = f"{lines} lines stand"
            return
        self.bread_wait = f"{lines} lines wanted, next {step}"
        if now - self.last_grain <= 60:
            return
        if not self.bread_begun and c["fig"]["balance"] < 0 and c["fig"]["money"] < 3000:
            self.bread_wait += ", the balance does not carry a new line"
            return
        if step == "grain_farm":
            spot = None
            zone = self.plan_sites.get("bread", [])
            for z in list(zone):
                if any(apart(z, (f[0], f[1])) <= 1 for f in farms):
                    continue
                if self.plan_tried.get(z, 0) >= 2:
                    zone.remove(z)
                    continue
                spot = z
                break
            if spot is None:   # no land set aside: the best place the game lists that is nobody's field land
                sites = [x for x in self.places(g.ctl(f"sites grain_farm {island} 120"))
                         if self.near_road(x[0], x[1], 19) and self.farm_room(x[0], x[1]) >= 11 and near_market(x, 13)
                         and all(apart(x, (q[0], q[1])) >= 5 for q in farms) and self.reach_free(x[0], x[1])]
                spot = (sites[0][0], sites[0][1]) if sites else None
            self.bread_stuck = spot is None
            if spot is None:
                self.bread_wait += ", no place for it"
            elif self.want("grain_farm", self.at("grain_farm", spot[0], spot[1])):
                self.last_grain = now
                if spot in zone:
                    self.plan_tried[spot] = self.plan_tried.get(spot, 0) + 1
            else:
                self.bread_wait += ", short of " + ("+".join(
                    k_ for k_, v in zip(("gold", "tools", "wood", "bricks"), COST[step]) if self.budget[k_] < v)
                    or "nothing, but something else is being saved for")
            return
        # a mill beside the farm farthest from the mills that stand, the bakery beside the mill farthest from the
        # bakeries: the agent puts it on the nearest place that is not field land, with its road
        src, done = (farms, mills) if step == "grain_mill" else (mills, bakeries)
        near = max(src, key=lambda q: min((apart((q[0], q[1]), (d[0], d[1])) for d in done), default=99))
        if self.want(step, f"build {step} {island} auto {near[0]} {near[1]}"):
            self.last_grain = now
        else:
            self.bread_wait += ", short of " + ("+".join(
                k_ for k_, v in zip(("gold", "tools", "wood", "bricks"), COST[step]) if self.budget[k_] < v)
                or "nothing, but something else is being saved for")

    def fell_for_houses(self, c: dict, farms: list) -> None:
        """house_fell: 2x2 blocks of own forest beside a road within a market's reach, felled for houses."""
        have, island = c["have"], self.island
        rows = self.fresh_rows()
        keep = set()
        for fx, fy, util in have.get("forester", []):   # a working forester keeps its trees
            if util >= 10:
                keep |= {(fx + dx, fy + dy) for dx in range(-3, 5) for dy in range(-3, 5)}
        for name in FIELD_FARMS:
            for qx, qy, _ in have.get(name, []):
                keep |= {(qx + dx, qy + dy) for dx in range(-2, 4) for dy in range(-2, 4)}
        for fx, fy in farms:
            keep |= {(fx + dx, fy + dy) for dx in range(-3, 5) for dy in range(-3, 5)}
        for zs in self.plan_sites.values():
            for zx, zy in zs:
                keep |= {(zx + dx, zy + dy) for dx in range(-3, 5) for dy in range(-3, 5)}
        blocks = []
        for y in range(len(rows)):
            for x in range(len(rows[y])):
                cells = [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]
                if any(tile(rows, a, b) not in ":T" or (a, b) in keep for a, b in cells):
                    continue
                trees = sum(1 for a, b in cells if tile(rows, a, b) == "T")
                if not trees or not any(apart((x, y), m) <= 13 for m in self.market_pos) or self.in_guard(x, y):
                    continue
                if not any(tile(rows, x + dx, y + dy) in ROADS for dx in (-1, 2) for dy in (0, 1)) and \
                        not any(tile(rows, x + dx, y + dy) in ROADS for dx in (0, 1) for dy in (-1, 2)):
                    continue   # the house needs a road at its side
                blocks.append((trees, x, y))
        taken: set = set()
        n = 0
        for trees, x, y in sorted(blocks):   # the blocks with the fewest trees first: least wood lost
            cells = {(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)}
            if n >= self.p["house_fell"] or cells & taken:
                continue
            taken |= cells
            n += 1
            self.orders.extend(f"demolish {island} {a} {b}" for a, b in sorted(cells) if tile(rows, a, b) == "T")
        if n:
            self.fell_at = c["now"]
            self.fell_n += n
            self.marks.setdefault("felled for houses", f"{c['now'] // 3600}:{c['now'] // 60 % 60:02d}")

    def houses_lost(self, c: dict, spot) -> int:
        """sheep_edge: the house places the game lists within a sheep farm's meadow at `spot`."""
        return sum(1 for h in c["house_sites"] if apart(h, spot) <= 4)

    def plan_sheep(self, c: dict) -> None:
        """sheep_zone: keep the meadow of the next two sheep farms free (called by plan_land)."""
        farms = [(f[0], f[1]) for k in ("sheep_farm", "cattle_farm") for f in c["have"].get(k, [])]
        zone = self.plan_sites.setdefault("cloth", [])
        zone[:] = [z for z in zone if all(apart(z, f) > 1 for f in farms) and self.plan_tried.get(z, 0) < 2]
        fields = [z for good, zs in self.plan_sites.items() if good != "cloth" for z in zs]
        edge = self.p["sheep_edge"]
        found = sorted(((x, y, self.window(x, y, ".:tT")) for x, y, _ in c["s_sites"]),
                       key=lambda t: -(t[2] - edge * self.houses_lost(c, t)))
        for x, y, room in found:
            spot = (x, y)
            if len(zone) < 2 and len(zone) + len(farms) < 8 and room >= 34 \
                    and any(apart(spot, m) <= 15 for m in self.market_pos) \
                    and all(apart(spot, m) >= 6 for m in self.market_pos) \
                    and all(apart(spot, f) >= 8 for f in farms + zone) and all(apart(spot, z) >= 7 for z in fields) \
                    and all(apart(spot, (h["x"], h["y"])) >= 4 for h in c["houses"]):
                zone.append(spot)
                self.say(f"  meadow set aside for a sheep farm at {spot} ({room} tiles)")

    def field_room(self, x: int, y: int) -> int:
        """land_plan: tiles in a plantation's reach (radius 2) that can carry fields: free ground, and forest, which
        is felled first. 32 at most."""
        return sum(1 for ty in range(y - 2, y + 4) for tx in range(x - 2, x + 4)
                   if not (x <= tx <= x + 1 and y <= ty <= y + 1) and tile(self.rows, tx, ty) in ".:tT")

    def off_zones(self, t: tuple[int, int]) -> tuple[int, int]:
        """land_plan: the target of a market moved seven tiles off any land set aside."""
        for z in [z for zs in self.plan_sites.values() for z in zs]:
            if apart(t, z) < 7:
                dx, dy = t[0] - z[0], t[1] - z[1]
                if (dx, dy) == (0, 0):
                    dx, dy = self.kontor[0] - z[0], self.kontor[1] - z[1]
                far = max(abs(dx), abs(dy), 1)
                t = (z[0] + round(7 * dx / far), z[1] + round(7 * dy / far))
        return t

    def hold_for(self, name: str, now: int) -> None:
        """crit_save: nothing else takes wood or tools until `name` is built (fifteen minutes, then as long a rest)."""
        t0 = self.held.get(name)
        if t0 is None or now - t0 > 1800:
            self.held[name] = t0 = now
        if now - t0 <= 900:
            self.hold.add(name)
            self.saving.add(name)
        else:
            self.hold.discard(name)

    def bid(self, ware: str, price: int) -> int:
        """The price of a buy order for `ware`: `price`, or bid_pct of the base price when that is set."""
        if self.p["bid_pct"] and ware in BASE_PRICE:
            return max(1, round(BASE_PRICE[ware] * self.p["bid_pct"] / 100))
        return price

    def want(self, name: str, cmd: str | None = None) -> bool:
        """Queue the order `cmd` (default: build NAME auto) when the budget pays the building."""
        gold, tools, wood, bricks = COST[name]
        b = self.budget
        if self.saving and name not in SAVE_FOR and name not in self.hold and name != "fishers_hut" \
                and (wood > 0 or tools > 0) and not (self.p["crit_save"] and name == "forester") \
                and not (self.bread_begun and name in BREAD):
            return False   # a key building is being saved for
        spare = 0   # what a town lives on is paid from the reserve as well, down to ess_floor
        if self.p["ess_floor"] and name in ESSENTIAL:
            spare = max(0, self.p["min_money"] - self.p["ess_floor"])
        if b["gold"] + spare < gold or b["tools"] < tools or b["wood"] < wood or b["bricks"] < bricks:
            if self.p["save_up"] and name in SAVE_FOR and b["gold"] + spare >= gold and b["bricks"] >= bricks:
                self.saving.add(name)
            return False
        b["gold"] -= gold
        b["tools"] -= tools
        b["wood"] -= wood
        b["bricks"] -= bricks
        if self.p["zone_guard"] and self.guard_of:
            cmd = self.guarded(name, cmd)
        self.orders.append(cmd or f"build {name} {self.island} auto")
        return True

    # -- one round of the home city

    def round(self) -> None:
        """Look, decide, order. The rules go in the order of what holds the city back."""
        g, p = self.g, self.p
        if self.now - self.map_at >= 150:
            rows = parse_map(g.ctl(f"map {self.island}"))
            if rows:
                self.rows, self.map_at = rows, self.now
                self.rdist = road_distance(rows)
        if self.unload_flag:
            self.unload_flag = False
            g.ctl(f"unload {self.ship} wood 30")
            self.advance(3)
        c = self.look()
        if c is None:
            return
        island, city, ship = self.island, self.city, self.ship
        iw, ih = self.size
        now, minute, fig = c["now"], c["minute"], c["fig"]
        stock, need, trend, have = c["stock"], c["need"], c["trend"], c["have"]
        people = c["people"]
        residents = sum(people.values())
        settlers_up = sum(people.get(k, 0) for k in ("settlers", "citizens", "merchants", "aristocrats"))
        houses_n = c["houses_n"]
        self.keep_wood = p["rise_wood"] if p["rise"] and self.can_rise else 0.0
        if have.get("ore_smelter"):   # the smelter burns a ton of wood for a ton of iron: houses leave it some
            self.keep_wood = max(self.keep_wood, 8.0)
        self.start_orders(c)
        orders = self.orders
        outbound = self.trip is not None and self.trip.get("kind") in ("colony", "fetch", "gold", "goldfetch")
        if c["ship_home"] and c["ship_other"] and not outbound:   # not the cargo it has just loaded for the colony
            orders.append(f"unload {ship} all")
        for cls, rate_key in (("settlers", "tax_settlers"), ("citizens", "tax_citizens"),
                              ("merchants", "tax_merchants"), ("aristocrats", "tax_merchants")):
            if cls == "aristocrats" and not p["rise"]:
                continue
            if p["rise"] and people.get(cls, 0) == 0:
                self.taxed.discard(cls)   # an empty class goes back to the normal tax in the game
            if p["rise"] and p["tax_dyn"] and people.get(cls, 0) > 0:
                # the highest tax at which the class is still fully content with what it gets (the game's rule:
                # the supply levels of its goods against curve[tax] * share * goods / 128)
                levels = c["supplied"].get(cls, {})
                share = next(k["satisfaction_share_engine"] for k in DATA["classes"] if k["name"] == cls)
                have_sum = sum(1.28 * pc for pc in levels.values()) * 0.96 - 3
                best_rate = 64
                for rate in range(64, 161):
                    if tax_curve(rate) * share * len(levels) / 128 <= have_sum:
                        best_rate = rate
                m = re.search(rf"^{cls}: \d+ inhabitants.*?tax (\d+),", c["cities"], re.M)
                now_rate = int(m[1]) if m else 128
                rate = best_rate if best_rate < now_rate else min(best_rate, now_rate + 6)   # down at once, up slowly
                if rate < now_rate or rate - now_rate >= 3:
                    orders.append(f"tax {island} {city} {cls} {rate}")
                continue
            if cls not in self.taxed and people.get(cls, 0) > 0:
                rate = p["tax_up"] if p["rise"] and cls != "settlers" else p[rate_key]
                if cls == "aristocrats":
                    rate = p["tax_arist"]
                orders.append(f"tax {island} {city} {cls} {rate}")
                self.taxed.add(cls)
        if p["rise"]:
            # trade treaties the computer players offer are accepted: their Kontors sell what the town lacks
            if now - self.treaty_at > 600:
                self.treaty_at = now
                for m in re.finditer(r"^\s+(\d+): .*?, computer, .*?trade they offer", g.ctl("diplomacy"), re.M):
                    orders.append(f"diplomacy {m[1]} trade accept")
            # what the next class and the highest class in town lack (for the ship's shopping)
            self.short = {}
            texts = [m[4] for m in re.finditer(r"^(citizens|merchants|aristocrats): (\d+) inhabitants, satisfaction "
                                               r"(\d+).*?supplied:(.*)$", c["cities"], re.M)
                     if int(m[2]) > 0 and int(m[3]) < 128][-1:]
            m = re.search(r"^next class (\w+): would be at satisfaction (\d+) of 128.*?now:(.*)$", c["cities"], re.M)
            if m and int(m[2]) < 128 and m[1] != "settlers":
                texts.append(m[3])
            for text in texts:
                for w, pc in re.findall(r"([a-z_]+) (\d+)%", text):
                    if int(pc) < 95:
                        self.short[w] = min(int(pc), self.short.get(w, 100))
            # the goods the next class asks for and nobody uses yet: a few tons in the Kontor count as full supply
            m = re.search(r"^next class (\w+): would be at satisfaction (\d+) of 128.*?now:(.*)$", c["cities"], re.M)
            self.can_rise = bool(have.get("tavern") and have.get("school")) and (m is None or int(m[2]) >= 128)
            if m and int(m[2]) < 128 and have.get("tavern"):
                used = {w for cls, n in people.items() if n > 0 for w in c["supplied"].get(cls, {})}
                for w, pc in re.findall(r"([a-z_]+) (\d+)%", m[3]):
                    if w not in used and int(pc) < 100 and w not in self.lux and len(self.lux) < 2:
                        self.lux.append(w)
        farms = [(f[0], f[1]) for k in ("sheep_farm", "cattle_farm") for f in have.get(k, [])]
        # the farms that keep house places free (sheep_yield: not those whose meadow is mostly gone)
        keeps = [(f[0], f[1]) for k in ("sheep_farm", "cattle_farm") for f in have.get(k, [])
                 if f[2] >= p["sheep_yield"] or now - self.built_at.get((f[0], f[1]), now) < 900]
        kept_n = [("game", len(c["house_sites"]))]
        house_sites = [h for h in c["house_sites"] if all(apart(h, f) > 4 for f in keeps)] if p["sheep_v2"] \
            else list(c["house_sites"])
        kept_n.append(("sheep", len(house_sites)))
        if p["forest_keep"]:
            house_sites = [h for h in house_sites if all(apart(h, f) > 4 for f in have.get("forester", []))]
        if p["sheep_keep"]:   # the meadow in a sheep farm's reach (radius 3) stays meadow
            house_sites = [h for h in house_sites if all(apart(h, f) > p["sheep_keep"] for f in keeps)]
        kept_n.append(("forest/sheep_keep", len(house_sites)))
        self.plan_land(c)
        self.set_guard(c)
        if p["field_keep"]:
            kept = [(q[0], q[1]) for name in FIELD_FARMS for q in have.get(name, [])] + \
                [pos for pos, t0 in self.plant_pending.items() if now - t0 < 300] + \
                [z for good_, zs in self.plan_sites.items() if good_ != "cloth" for z in zs]
            house_sites = [h for h in house_sites if all(apart(h, z) > 4 for z in self.plan_sites.get("cloth", []))]
            kept_n.append(("cloth zones", len(house_sites)))
            if p["bread_plan"]:   # a grain farm's reach is one tile: houses two tiles off it
                near_ = [(q[0], q[1]) for q in have.get("grain_farm", [])] + list(self.plan_sites.get("bread", []))
                kept = [q for q in kept if q not in near_]
                house_sites = [h for h in house_sites if all(apart(h, q) > 2 for q in near_)]
                kept_n.append(("bread", len(house_sites)))
            house_sites = [h for h in house_sites if all(apart(h, q) > 3 for q in kept)]
            kept_n.append(("fields", len(house_sites)))
        if p["core"]:
            if self.core is None and have.get("marketplace"):
                self.core = min(((m_[0], m_[1]) for m_ in have["marketplace"]), key=lambda m_: apart(m_, self.kontor))
            if self.core is not None:
                house_sites = [h for h in house_sites if apart(h, self.core) <= p["core"]]
        c["free_house_sites"] = len(house_sites)
        kept_n.append(("core", len(house_sites)))
        self.house_kept = " ".join(f"{k} {n}" for k, n in kept_n) + (f", felled {self.fell_n}" if self.fell_n else "")
        if p["house_fell"] and len(house_sites) < 4 and c["houses_n"] >= 8 and now - self.fell_at >= 300:
            self.fell_for_houses(c, farms)
        if p["meadow_clear"]:
            for fx, fy in farms:
                if now - self.cleared_at.get((fx, fy), -9999) >= 300:
                    self.cleared_at[(fx, fy)] = now
                    # not the fields of a plantation or grain farm: the map draws them like forest
                    fields = {(qx + dx, qy + dy) for name in FIELD_FARMS for qx, qy, _ in have.get(name, [])
                              for dx in range(-2, 4) for dy in range(-2, 4)}
                    rows_ = self.fresh_rows()
                    orders.extend(f"demolish {island} {tx} {ty}" for ty in range(fy - 3, fy + 5)
                                  for tx in range(fx - 3, fx + 5)
                                  if tile(rows_, tx, ty) == "T" and (tx, ty) not in fields)
        kx, ky = self.kontor
        market_list = have.get("marketplace", [])
        self.market_pos = [(kx, ky)] + [(m[0], m[1]) for m in market_list]
        markets = market_list + [(kx, ky, 100)]
        mpos = [(m[0], m[1]) for m in markets]

        def near_market(s, limit=11) -> bool:
            return any(apart(s, m) <= limit for m in mpos)

        if p["fire_first"] and settlers_up >= 15 and now - self.last_pub.get("fire", -999) > 180                 and len(have.get("fire_station", [])) < 1 + houses_n // p["houses_per_fire"]:
            spot = markets[len(have.get("fire_station", [])) % len(markets)]
            if self.want("fire_station", f"build fire_station {island} auto {spot[0]} {spot[1]}"):
                self.last_pub["fire"] = now
                self.fire_wait = None
            elif self.budget["gold"] >= COST["fire_station"][0]:
                # short of wood or tools: nothing else takes them for up to five minutes (then twenty without)
                if self.fire_wait is None or now - self.fire_wait > 1500:
                    self.fire_wait = now
                if now - self.fire_wait <= 300:
                    self.saving.add("fire_station")
        # foresters: few, in dense forest within a market's reach, replaced when bare
        foresters = have.get("forester", [])
        for f in foresters:
            self.built_at.setdefault((f[0], f[1]), now)
        want_f = min(p["foresters_max"], p["foresters_start"] + p["foresters_per_min"] * minute)
        if stock.get("wood", 0) < 8 and trend.get("wood", 0) <= 0.3 and minute > 6:
            want_f = max(want_f, len(foresters) + 2)
        bare_after = 1500 if p["forest_keep"] or p["forest_plant"] else 480
        if p["forest_plant"]:
            for f in foresters:
                pos = (f[0], f[1])
                free = sum(1 for tx in range(pos[0] - 3, pos[0] + 5) for ty in range(pos[1] - 3, pos[1] + 5)
                           if tile(self.rows, tx, ty) == ":")
                if free >= 3 and now - self.forest_at.get(pos, -9999) > 600 and self.budget["gold"] >= 5 * free:
                    self.forest_at[pos] = now
                    self.budget["gold"] -= 5 * free
                    orders.append(f"build-many forest {island} {pos[0] - 3} {pos[1] - 3} {pos[0] + 4} {pos[1] + 4}")
        bare = [f for f in foresters if f[2] < p["bare_pct"] and now - self.built_at[(f[0], f[1])] > bare_after]
        if bare:
            orders.append(f"demolish {island} {bare[0][0]} {bare[0][1]}")
            self.built_at.pop((bare[0][0], bare[0][1]), None)
        good = [s for s in c["f_sites"] if s[2] >= p["min_trees"] and near_market(s, 15)
                and all(apart(s, f) >= 6 for f in foresters) and not self.in_guard(s[0] - 1, s[1] - 1, 4, 4)]
        chosen: list[tuple[int, int, int]] = []
        missing = int(want_f) - len(foresters) + (1 if bare else 0)
        for s in good:
            if len(chosen) < min(2, missing) and all(apart(s, k) >= 6 for k in chosen):
                if self.want("forester", self.at("forester", s[0], s[1])):
                    chosen.append(s)
        if p["forest_plant"] and missing > 0 and not good and not chosen and now - self.forest_new > 300:
            # no dense forest in reach of a market: a place whose reach trees and free land fill together
            def fill(x: int, y: int) -> int:
                return sum(1 for tx in range(x - 3, x + 5) for ty in range(y - 3, y + 5) if tile(self.rows, tx, ty) in ":T")
            mixed = sorted((s for s in c["f_sites"] if near_market(s, 15) and all(apart(s, f) >= 7 for f in foresters)
                            and fill(s[0], s[1]) >= 40), key=lambda s: -fill(s[0], s[1]))
            if mixed and self.budget["gold"] >= 300 and self.want("forester", self.at("forester", mixed[0][0], mixed[0][1])):
                self.forest_new = now
        self.dbg = f"fsites {len(c['f_sites'])} good {len(good)} missing {missing} want {want_f:.1f}"
        # sheep: how many farms are wanted, and where meadow lies
        sheep = have.get("sheep_farm", [])
        for f in sheep:
            self.built_at.setdefault((f[0], f[1]), now)
        cloth_short = (stock.get("cloth", 0) < 6 + 3 * need.get("cloth", 0) and trend.get("cloth", 0) < 0.2
                       ) or c["supplied"].get("settlers", {}).get("cloth", 100) < 90
        sheep_target = p["sheep_farms"]
        if cloth_short and settlers_up > 0:
            sheep_target = len(sheep) + 1
        if p["sheep_plan"] and settlers_up > 0:
            sheep_target = max(sheep_target, math.ceil(1.3 * need.get("cloth", 0) / 0.6))
        sheep_target = min(sheep_target, 10 if p["sheep_plan"] else 8)
        # meadow as the map shows it now (free land in the window), not the game's score; farms keep 7 tiles apart
        if p["sheep_v2"]:
            s_all = sorted(((x, y, self.window(x, y, ".:")) for x, y, _ in c["s_sites"]), key=lambda t: -t[2])
            s_all = [t for t in s_all if t[2] >= p["min_meadow"] and all(apart(t, (f[0], f[1])) >= 7 for f in sheep)
                     and all(apart(t, (h["x"], h["y"])) >= 4 for h in c["houses"])
                     and all(apart(t, b) >= 6 for b in self.bad_sheep)]
        else:
            s_all = [t for t in c["s_sites"] if t[2] >= p["min_meadow"]]
        if self.guard_of:
            s_all = [t for t in s_all if not self.in_guard(t[0], t[1])]
        meadow = [t for t in s_all if near_market(t, 15)]
        if p["sheep_edge"]:   # the meadow that costs the houses least first
            meadow.sort(key=lambda t: -(t[2] - p["sheep_edge"] * self.houses_lost(c, t)))
        far_meadow = [t for t in s_all if not near_market(t, 15)]
        self.dbg2 = f"sheep {len(sheep)}/{sheep_target} ssites {len(c['s_sites'])} meadow {len(meadow)} far {len(far_meadow)} cloth_short {bool(cloth_short)}"
        meadow_market = houses_n >= p["sheep_at"] and len(sheep) < sheep_target and not meadow and far_meadow
        # markets: when the forests in reach are used up, or the town has no free house place left
        market_pending = False
        far_forest = [s for s in c["f_sites"] if s[2] >= p["min_trees"] and not near_market(s)]
        need_market = (missing > 0 and not good and far_forest) or bool(meadow_market) or bool(self.market_request) or \
            (c["free_house_sites"] < 4 and houses_n >= 8 and not p["core"]) or \
            (len(market_list) < 1 + (minute >= p["market2_min"]) + (minute >= p["market3_min"]))
        self.pending_market = None
        self.dbg += f" need_market {bool(need_market)} far {len(far_forest)} last {now - self.last_market} bad {len(self.bad_market)}"
        if market_list and need_market and len(market_list) < 12 and now - self.last_market > 90:
            target = None
            if self.market_request and (self.market_request[0] // 4, self.market_request[1] // 4) not in self.bad_market:
                target = self.market_request
                self.market_request = None
            elif meadow_market:
                spots = [(f[0], f[1]) for f in far_meadow if (f[0] // 4, f[1] // 4) not in self.bad_market]
                target = spots[0] if spots else None
            elif missing > 0 and not good and far_forest:
                spots = [(f[0], f[1]) for f in far_forest if (f[0] // 4, f[1] // 4) not in self.bad_market]
                target = spots[0] if spots else None
            if target is None and not meadow_market:
                bx, by, _ = market_list[0]
                base = math.atan2(ih / 2 - by, iw / 2 - bx)
                for k in range(len(market_list) - 1, len(market_list) + 7):
                    turn = math.radians(p["market_turn"]) * ((k + 1) // 2) * (1 if k % 2 else -1)
                    reach = p["market_ring"] * (1 + k // 5)
                    tx = min(max(int(round(bx + reach * math.cos(base + turn))), 1), iw - 2)
                    ty = min(max(int(round(by + reach * math.sin(base + turn))), 1), ih - 2)
                    if (tx // 4, ty // 4) not in self.bad_market:
                        target = (tx, ty)
                        break
            if target is not None and p["land_plan"]:
                target = self.off_zones(target)
            if target is not None and self.want("marketplace", f"build marketplace {island} auto {target[0]} {target[1]}"):
                market_pending = True
                self.pending_market = target
        if need_market and not market_pending and c["ship_home"] and p["wood_ship"] > 0:
            if stock.get("wood", 0) < 10 and c["ship_wood"] >= 10:
                self.unload_flag = True
            elif c["ship_wood"] < 11 and stock.get("wood", 0) >= 3:
                orders.append(f"load {ship} wood {min(stock.get('wood', 0), 11 - c['ship_wood']):.0f}")
                self.budget["wood"] -= min(stock.get("wood", 0), 11)
        # sheep farms with too little open meadow (the game counts it in its alerts) are pulled down
        for m in re.finditer(r"sheep_farm at (\d+),(\d+) \(island \d+\): (\d+) meadow tiles", c["alerts"]):
            fx, fy, nm = int(m[1]), int(m[2]), int(m[3])
            if nm < p["min_meadow_alert"] and (fx, fy) not in self.bad_sheep and now - self.built_at.get((fx, fy), now) > 240:
                self.bad_sheep.add((fx, fy))
                orders.append(f"demolish {island} {fx} {fy}")
        # fishers whose waters hold no fish (the game says so in its alerts) are pulled down
        for m in re.finditer(r"fishers_hut at (\d+),(\d+) \(island \d+\): (\d+) fish-ground tiles", c["alerts"]):
            fx, fy, nfish = int(m[1]), int(m[2]), int(m[3])
            if nfish < p["min_fish"] and (fx, fy) not in self.bad_fish:
                self.bad_fish.add((fx, fy))
                orders.append(f"demolish {island} {fx} {fy}")
        # producers nobody collects from get a market beside them; buildings without a road get one
        if p["alert_fix"] and not market_pending and market_list and now - self.last_market > 90 and len(market_list) < 14:
            full = []
            for m in re.finditer(r"\[FULL\] ([a-z_]+) at (\d+),(\d+) \(island \d+\): ([\d.]+) t waiting", c["alerts"]):
                if m[1] in ("forester", "sheep_farm", "weaving_hut", "cattle_farm") or (p["rise"] and m[1] in FULL_RISE):
                    pos = (int(m[2]), int(m[3]))
                    if not near_market(pos, 9) and (pos[0] // 4, pos[1] // 4) not in self.bad_market:
                        full.append((float(m[4]), pos))
            if full:
                pos = max(full)[1]
                if p["land_plan"]:
                    pos = self.off_zones(pos)
                if self.want("marketplace", f"build marketplace {island} auto {pos[0]} {pos[1]}"):
                    market_pending = True
                    self.pending_market = pos
        for m in (re.finditer(r"\[ROAD\] ([a-z_]+) at (\d+),(\d+) \(island \d+\)", c["alerts"])
                  if p["alert_fix"] else []):
            pos = (int(m[2]), int(m[3]))
            if now - self.road_tried.get(pos, -9999) < 400:
                continue
            self.road_tried[pos] = now
            size = DATA["buildings"].get(m[1], {}).get("size", [1, 1])
            link = self.connect(pos[0], pos[1], size[0], size[1])
            if link and link[0] != link[1]:
                orders.append(self.road_cmd(link))
            elif p["road_fix"] and not link:
                # no road found nearby: the game lays one from a free tile beside the building to the nearest
                # market (it finds the way itself)
                ring = [(pos[0] + dx, pos[1] - 1) for dx in range(size[0])] + [(pos[0] + dx, pos[1] + size[1]) for dx in range(size[0])]                     + [(pos[0] - 1, pos[1] + dy) for dy in range(size[1])] + [(pos[0] + size[0], pos[1] + dy) for dy in range(size[1])]
                free = [t for t in ring if tile(self.rows, *t) in ".:tT"]
                if free and self.market_pos:
                    target = min(self.market_pos, key=lambda mk: apart(mk, pos))
                    orders.append(f"road {island} {free[0][0]} {free[0][1]} {target[0]} {target[1] - 1}")
        # food
        food_n = len(have.get("fishers_hut", [])) + 2 * len(have.get("butcher", []))
        food_short = c["food_pct"] < 97 or (stock.get("food", 0) < 6 + 3 * need.get("food", 0)
                                           and trend.get("food", 0) < 0.3)
        want_food = p["fishers_start"] + int(residents / p["residents_per_fisher"])
        if p["bread_plan"] and p["grain"] and self.bread_lines and not self.bread_stuck:
            want_food = 0   # bread feeds the town's growth; a fisher more only when food runs short
        n_food = 0
        while n_food < (2 if p["food_v2"] else 1) and ((food_short and now - self.last_food > (100 if p["food_v2"] else 150))
                                                      or food_n + n_food < want_food):
            fish = [f for f in c["fish_sites"] if f[2] >= p["fish_site_min"] and near_market(f, 15)
                    and all(apart(f, (o[0], o[1])) >= 4 for o in have.get("fishers_hut", []))
                    and all(apart(f, b) >= 5 for b in self.bad_fish) and f not in self.fish_taken]
            spot = fish[0] if fish else markets[self.food_k % len(markets)]
            link = self.connect(spot[0], spot[1]) if fish else None
            cmd = f"build fishers_hut {island} {spot[0]} {spot[1]}" if fish else self.at("fishers_hut", spot[0], spot[1])
            if not self.want("fishers_hut", cmd):
                break
            if link and link[0] != link[1]:
                orders.append(self.road_cmd(link))
            self.fish_taken.add(spot)
            self.food_k += 1
            self.last_food = now
            n_food += 1
        # bread: grain farms with fields, mills, a bakery (one building a minute, the farms first)
        if p["grain"] and p["bread_plan"]:
            self.bread_round(c, near_market)
        elif p["grain"] and settlers_up >= 75:
            farms, mills, bakeries = have.get("grain_farm", []), have.get("grain_mill", []), have.get("bakery", [])
            for x, y, _ in farms:   # fields in the farm's reach (radius 1), again where the game says they lack
                if ("grain_farm", x, y) not in self.planted:
                    self.planted.add(("grain_farm", x, y))
                    orders.append(f"build-many grain_field {island} {x - 1} {y - 1} {x + 2} {y + 2}")
            for m in re.finditer(r"grain_farm at (\d+),(\d+) \(island \d+\): \d+ fields in reach", c["alerts"]):
                pos = (int(m[1]), int(m[2]))
                if now - self.replanted.get(pos, -999) > 300:
                    self.replanted[pos] = now
                    orders.append(f"build-many grain_field {island} {pos[0] - 1} {pos[1] - 1} {pos[0] + 2} {pos[1] + 2}")
            fed = c["food_pct"] >= 100 and stock.get("food", 0) >= 10 + 4 * need.get("food", 0)
            lines = 0 if fed and not farms else min(int(p["grain"]), 1 + int(need.get("food", 0) // 5))
            if now - self.last_grain > 60 and lines:
                step = None
                if len(farms) < 4 * lines and (len(farms) % 2 or len(mills) * 2 >= len(farms)):
                    step = "grain_farm"
                elif len(mills) * 2 < len(farms):
                    step = "grain_mill"
                elif len(bakeries) * 4 < len(farms):
                    step = "bakery"
                elif len(farms) < 4 * lines:
                    step = "grain_farm"
                if step == "grain_farm":
                    sites = [x for x in self.places(g.ctl(f"sites grain_farm {island} 40"))
                             if self.near_road(x[0], x[1], 19) and x[2] >= 8 and near_market(x, 13)
                             and all(apart(x, (q[0], q[1])) >= 4 for q in farms)]
                    if sites and self.want("grain_farm", self.at("grain_farm", sites[0][0], sites[0][1])):
                        self.last_grain = now
                elif step:
                    near = farms[0] if step == "grain_mill" or not mills else mills[0]
                    if self.want(step, f"build {step} {island} auto {near[0]} {near[1]}"):
                        self.last_grain = now
        # clothes for the aristocrats to come
        if p["tailor"] and people.get("merchants", 0) + people.get("aristocrats", 0) > 0 \
                and sum(people.get(k, 0) for k in ("citizens", "merchants", "aristocrats")) >= 200:
            tailors = have.get("tailor", [])
            want_t = max(1, math.ceil(1.3 * need.get("clothes", 0.0) / rate_of("tailor")))
            if len(tailors) < want_t and stock.get("cloth", 0) >= 30 and now - self.last_tailor > 300:
                near = (have.get("weaving_hut") or have.get("weaving_mill") or [(kx, ky, 0)])[0]
                if self.want("tailor", f"build tailor {island} auto {near[0]} {near[1]}"):
                    self.last_tailor = now
            full = stock.get("clothes", 0) >= 12 or stock.get("cloth", 0) < 15
            if tailors and full != self.tailor_off and (full or stock.get("clothes", 0) <= 6):
                self.tailor_off = full
                orders.extend(f"{'off' if full else 'on'} {island} {x} {y}" for x, y, _ in tailors)
        # chapels where houses lack one
        lacking = [h for h in c["houses"] if "chapel" in h["lacks"] or "chapel,church" in h["lacks"]]
        if lacking and (len(lacking) >= 3 or not have.get("chapel")) and houses_n >= p["chapel_at"]:
            best = max(lacking, key=lambda h: sum(1 for o in lacking if hd(o, h) <= 6))
            self.want("chapel", f"build chapel {island} auto {best['x']} {best['y']}")
        # cloth
        if houses_n >= p["sheep_at"]:
            spot_ = next((z for z in self.plan_sites.get("cloth", [])
                          if all(apart(z, (f[0], f[1])) > 1 for f in sheep)), None) if p["sheep_zone"] else None
            if spot_ is None and meadow:
                spot_ = (meadow[0][0], meadow[0][1])
            if len(sheep) < sheep_target and spot_ and now - self.last_sheep > 120:
                if self.want("sheep_farm", self.at("sheep_farm", spot_[0], spot_[1])):
                    self.last_sheep = now
                    if spot_ in self.plan_sites.get("cloth", []):
                        self.plan_tried[spot_] = self.plan_tried.get(spot_, 0) + 1
            huts = have.get("weaving_hut", [])
            lone = []
            if p["hut_near"]:
                # a farm whose wool nobody fetches: the weaver's carrier walks 15 tiles at most, and a market
                # cart takes wool only from a full store. Such a farm gets a weaving hut of its own nearby.
                full = {(int(m[1]), int(m[2])) for m in re.finditer(
                    r"\[FULL\] sheep_farm at (\d+),(\d+) \(island \d+\)", c["alerts"])}
                lone = [f for f in sheep if (f[2] >= 15 or (f[0], f[1]) in full)
                        and all(apart(f, h) > p["hut_near"] for h in huts)]
            if lone and now - self.last_hut > 240 and len(huts) < 6:
                if self.want("weaving_hut", f"build weaving_hut {island} auto {lone[0][0]} {lone[0][1]}"):
                    self.last_hut = now
            elif sheep and len(huts) < (math.ceil(len(sheep) / 2) if p["sheep_plan"] else 1 + len(sheep) // 3):
                spot = min(markets, key=lambda mk: apart(mk, sheep[0])) if self.hut_by_market else sheep[0]
                self.want("weaving_hut", f"build weaving_hut {island} auto {spot[0]} {spot[1]}")
        # plantations and workshops for alcohol, tobacco goods, spices
        if c["now"] - self.crops_at > 300:
            self.crops_at = c["now"]
            self.read_crops()
        self.chain_round(c, near_market)
        self.ship_step(c)
        if p["colony"] and self.col is not None:
            self.colony_round(c)
        if p["gold"]:
            self.gold_round(c)
        # tools of our own: mine, smelter, toolmaker (120 settlers unlock them)
        if p["own_tools"] and settlers_up >= 120:
            self.tools_round(c)
        # stone: quarry and stonemason once unlocked (15 settlers)
        if settlers_up >= 15:
            self.stone_round(c, near_market)
        # a purse running empty: switch off the costly producers of luxury goods, on again when it is full
        costly = ("winery", "tobacco_plantation", "spice_plantation", "sugarcane_plantation", "cocoa_plantation",
                  "tobacco_products", "rum_distillery", "weaving_hut")
        if p["weavers_on"]:
            costly = tuple(n for n in costly if n != "weaving_hut")
        if fig["money"] < 400 and fig["balance"] < 0:
            for name in costly:
                for x, y, _ in have.get(name, []):
                    if (x, y) not in self.switched_off:
                        self.switched_off.add((x, y))
                        orders.append(f"off {island} {x} {y}")
        elif fig["money"] > 3000 and self.switched_off:
            for x, y in sorted(self.switched_off):
                orders.append(f"on {island} {x} {y}")
            self.switched_off.clear()
        # public buildings of the next classes, where the houses lack them (unlock by class counts in this city)
        up = {"settlers": settlers_up,
              "citizens": sum(people.get(k, 0) for k in ("citizens", "merchants", "aristocrats")),
              "merchants": sum(people.get(k, 0) for k in ("merchants", "aristocrats"))}
        spare_gold = max(0, p["min_money"] - 300) if p["rise"] and p["rise_pubs"] else 0   # the reserve pays them
        self.budget["gold"] += spare_gold
        pace_ok = True
        if p["pub_pace"]:
            upper = up["citizens"]
            # tons a minute the classes above settlers use of one of their goods (0.44 t per 100 citizens)
            use = 0.0044 * upper
            store = sum(stock.get(w, 0) for w in ("tobacco_goods", "spices", "alcohol", "cocoa"))
            self.last_any_pub = max([self.last_any_pub] + [t for k, t in self.last_pub.items() if k != "fire"])
            pace_ok = now - self.last_any_pub >= 600 and store >= max(15.0, 15 * use)
        self.pub_wait = {}
        for pub, cls, at in PUBLIC:
            scale = p["pub_scale"] if cls == "settlers" else p["pub_scale_up"]
            if p["pub_first"] and not have.get(pub):
                scale = 1.0
            crit_gold = max(0, p["min_money"] - 500) if p["crit_save"] and not have.get(pub) else 0
            self.budget["gold"] += crit_gold
            at_ = at * (1.0 if p["rise"] and p["rise_pubs"] else scale)
            if up[cls] < at:
                self.pub_wait[pub] = f"not unlocked ({at} {cls})"
            elif up[cls] < at_:
                self.pub_wait[pub] = f"the agent waits for {at_:.0f} {cls}"
            elif stock.get("bricks", 0) < COST[pub][3]:
                self.pub_wait[pub] = "bricks, " + (self.stone_wait or "no stonemason: below 15 settlers")
            else:
                b_ = self.budget
                self.pub_wait[pub] = "+".join(k for k, v in zip(("gold", "tools", "wood"), COST[pub]) if b_[k] < v) \
                    or "place or pause"
            by_purse = bool(p["pub_purse"]) and cls == "settlers" and fig["money"] >= p["pub_purse"]                 and now - self.last_any_pub >= 300 and sum(1 for h in c["houses"] if pub in h["lacks"]) >= 8
            if p["pub_pace"] and not (p["pub_first"] and not have.get(pub)) and not by_purse:
                first = not have.get(pub)
                cost = DATA["buildings"][pub]["running_cost_gold_per_min"]
                if fig["balance"] < cost or (not pace_ok and not (first and store >= 15.0 and now - self.last_any_pub >= 180)):
                    if up[cls] >= at_:
                        self.pub_wait[pub] = "balance below its running cost" if fig["balance"] < cost else \
                            "luxury goods in store" if store < max(15.0, 15 * use) else "ten minutes since the last one"
                    self.budget["gold"] -= crit_gold
                    continue
            if up[cls] >= at_ and stock.get("bricks", 0) >= COST[pub][3]:
                lack = [h for h in c["houses"] if pub in h["lacks"]]
                if len(lack) >= 3 and now - self.last_pub.get(pub, -999) > 120:
                    best = max(lack, key=lambda h: sum(1 for o in lack if hd(o, h) <= 9))
                    if (p["make_room"] or p["rise"]) and pub in self.pub_blocked:   # the town is full: houses make room for it
                        self.pub_blocked.discard(pub)   # next time the game is asked for a free place first
                        spot = self.room_for(pub, lack)
                        w_, h_ = DATA["buildings"][pub]["size"]
                        if spot and self.want(pub, f"demolish {island} {spot[0]} {spot[1]} {spot[0] + w_ - 1} "
                                                   f"{spot[1] + h_ - 1} ; build {pub} {island} {spot[0]} {spot[1]}"):
                            self.last_pub[pub] = now
                    elif self.want(pub, f"build {pub} {island} auto {best['x']} {best['y']}"):
                        self.last_pub[pub] = now
                        self.hold.discard(pub)
                    elif p["crit_save"] and not have.get(pub) and self.budget["gold"] >= COST[pub][0]:
                        self.hold_for(pub, now)
            self.budget["gold"] -= crit_gold
        self.budget["gold"] -= spare_gold
        if p["mat_lock"]:
            self.lock_round(c)
        # fire stations: a fire spread to six houses outside the reach of the only one
        if not p["fire_first"] and settlers_up >= p["fire_at"] and len(have.get("fire_station", [])) < 1 + houses_n // p["houses_per_fire"] and now - self.last_pub.get("fire", -999) > 180:
            spot = markets[len(have.get("fire_station", [])) % len(markets)]
            if self.want("fire_station", f"build fire_station {island} auto {spot[0]} {spot[1]}"):
                self.last_pub["fire"] = now
        if p["idle_work"]:
            starved = {(int(m[2]), int(m[3])) for m in re.finditer(
                r"\[\?\] (rum_distillery|tobacco_products|weaving_hut) at (\d+),(\d+) \(island \d+\): no \w+ delivered",
                c["alerts"])}
            for pos in list(self.starved_since):
                if pos not in starved:
                    del self.starved_since[pos]
            n_weavers = len(have.get("weaving_hut", []))
            for pos in sorted(starved):
                t0 = self.starved_since.setdefault(pos, now)
                is_weaver = any((x, y) == pos for x, y, _ in have.get("weaving_hut", []))
                if now - t0 > 900 and now - self.built_at.get(pos, -9999) > 900 and not (is_weaver and n_weavers <= 1):
                    orders.append(f"demolish {island} {pos[0]} {pos[1]}")
                    del self.starved_since[pos]
                    n_weavers -= is_weaver
        # producers that cannot work are pulled down after ten idle minutes
        if p["idle_demolish"]:
            for name in ("fishers_hut", "sheep_farm", "tobacco_plantation", "spice_plantation", "winery",
                         "sugarcane_plantation", "cocoa_plantation"):
                for x, y, util in have.get(name, []):
                    if util >= 8:
                        self.idle_since.pop((x, y), None)
                        continue
                    t0 = self.idle_since.setdefault((x, y), now)
                    if now - t0 > 600 and now - self.built_at.get((x, y), -9999) > 600:
                        orders.append(f"demolish {island} {x} {y}")
                        self.idle_since.pop((x, y), None)
                        self.planted = {t for t in self.planted if t[1:] != (x, y)}
        # purchases: only while the purse is full enough
        rich = fig["money"]
        buys = [("wood", p["wood_buy"], 30), ("tools", p["tools_buy"], p["tools_price"]),
                ("cloth", p["cloth_buy"], 50), ("food", p["food_buy"], 26)]
        if p["buy_luxury"] and rich > 2500:
            lux = [(w, 20, pr) for w, pr in (("alcohol", 70), ("tobacco_goods", 80), ("spices", 90))
                   if self.lux_needed(w, settlers_up)]
            if lux:   # four buy slots: the luxury goods take the places of wood and cloth (rich purses buy cloth)
                buys = [b for b in buys if b[0] in ("tools", "food")] + lux[:2] + [b for b in buys if b[0] == "cloth"]
                for w in ("wood",):
                    if self.trade_state.get(w) != (0, 0):
                        self.trade_state[w] = (0, 0)
                        orders.append(f"trade {island} {city} {w} none")
        if p["rise"] and self.lux:
            active = [b[0] for b in buys if b[1] > 0 or (rich >= p["rich_at"] and b[0] in ("wood", "tools", "cloth", "food"))]
            if p["trade_sync"]:   # an order placed in richer days stands until it is withdrawn
                active += [w for w, st in self.trade_state.items() if st[0] > 0 and w not in self.lux and w not in active]
            spare = [v for v in ("tools", "wood", "food") if v in active
                     and stock.get(v, 0) >= (8 if v in self.lux_victims else 15)
                     and (v != "food" or c["food_pct"] >= 97)]
            n_out = max(0, len(active) + len(self.lux) - 4)
            victims = set(spare[:n_out])
            lux_now = self.lux[:len(self.lux) - (n_out - len(victims))] if rich > 1500 else []
            if not lux_now:
                victims = set()
            self.lux_victims = victims
            for v in sorted(victims):
                if self.trade_state.get(v) != (0, 0):
                    self.trade_state[v] = (0, 0)
                    orders.append(f"trade {island} {city} {v} none")
            for w in self.lux:
                want_state = (6, 120) if w in lux_now else (0, 0)
                if self.trade_state.get(w, (0, 0)) != want_state:
                    self.trade_state[w] = want_state
                    orders.append(f"trade {island} {city} {w} buy 6 {self.bid(w, 120)}" if w in lux_now
                                  else f"trade {island} {city} {w} none")
            buys = [b for b in buys if b[0] not in victims]
        if p["cloth_hold"]:   # the cloth order stands at this level whatever the purse holds
            buys = [b for b in buys if b[0] != "cloth"]
            if self.trade_state.get("cloth") != (p["cloth_hold"], 50):
                self.trade_state["cloth"] = (p["cloth_hold"], 50)
                orders.append(f"trade {island} {city} cloth buy {p['cloth_hold']} 50")
        for ware, level_key, price_key in (("tools", "tools_hold", "tools_hold_price"), ("wood", "wood_hold", None),
                                           ("food", "food_hold", None)):
            if p[level_key]:   # this order stands at its level whatever the purse holds (like cloth_hold)
                buys = [b for b in buys if b[0] != ware]
                state = (p[level_key], p[price_key] if price_key else BASE_PRICE[ware])
                if self.trade_state.get(ware) != state:
                    self.trade_state[ware] = state
                    orders.append(f"trade {island} {city} {ware} buy {state[0]} {state[1]}")
        for ware, tons, price in buys:
            level = tons // 3 if rich < p["min_money"] + 1500 else tons
            if ware == "tools" and self.tools_asked:
                level = max(tons, 20)   # a key building waits for tools and the houses get none: the full order
            if rich >= p["rich_at"]:   # a full purse: ask the free trader for everything the city eats and builds with
                if ware in ("wood", "tools", "cloth", "food"):
                    level, price = {"wood": 60, "tools": 60, "cloth": 40, "food": 30}[ware], max(price, {"wood": 30, "tools": p["rich_tools"], "cloth": 80, "food": 40}[ware])
                    tons = level
            price = self.bid(ware, price)
            if tons > 0 and self.trade_state.get(ware) != (level, price):
                self.trade_state[ware] = (level, price)
                orders.append(f"trade {island} {city} {ware} buy {level} {price}" if level > 0
                              else f"trade {island} {city} {ware} none")
        # houses with what wood is left
        wood_for_houses = self.budget["wood"] - (0 if market_pending else 0)
        cloth_ok = not p["cloth_gate"] or c["supplied"].get("settlers", {}).get("cloth", 100) >= 90 or stock.get("cloth", 0) >= 3
        if (c["food_pct"] >= 95 or stock.get("food", 0) >= 5) and cloth_ok:
            n_houses = max(0, min(int(p["houses_per_round"]), int(wood_for_houses // 3)))
            if self.saving and p["house_keep"]:
                keep = sum(COST[n][2] for n in self.saving if n in COST) + (COST["quarry"][2] if "stonemason" in self.saving else 0)
                n_houses = max(0, min(n_houses, int((wood_for_houses - keep) // 3)))
            elif self.saving:
                n_houses = 0
            if p["pioneer_cap"] and people.get("pioneers", 0) >= p["pioneer_cap"]:
                n_houses = 0
            if p["cloth_floor"] and people.get("settlers", 0) >= 60:
                full = min(p["cloth_hold"] or 40, c["room"].get("cloth", 999))
                if stock.get("cloth", 0) < p["cloth_floor"] / 100 * full:
                    n_houses = 0
            if p["max_houses"]:   # a small town supplied well rises higher than a wide one
                n_houses = max(0, min(n_houses, int(p["max_houses"]) - houses_n))
            for h in house_sites[:n_houses]:
                orders.append(f"build house {island} {h[0]} {h[1]}")
            self.house_wait = "houses are being built" if n_houses and house_sites else \
                "no place for a house" if not house_sites else \
                "no houses while saving for " + "+".join(sorted(self.saving)) if self.saving and not n_houses else \
                "no wood for houses" if wood_for_houses < 3 else "no houses (cap or cloth)"
        else:
            self.house_wait = "no houses while food or cloth is short"
        if self.verbose and now - self.last_report >= 300:
            self.last_report = now
            m_ = re.search(r"taxes (-?\d+), running costs (-?\d+).*?sales (-?\d+), purchases (-?\d+)", c["state"])
            self.say(f"  == {now // 60}min money {fig['money']} tax/run/sales/purch {m_.groups() if m_ else ''} people {people} food {c['food_pct']}% supplied {c['supplied']} "
                     f"balance {fig['balance']} stock { {k: round(v) for k, v in stock.items()} } "
                     f"trend { {k: v for k, v in trend.items() if v} } "
                     f"{self.dbg} {self.dbg2} have { {k: (len(v), sum(x[2] for x in v) // len(v)) for k, v in have.items()} }")
        if self.verbose and 400 < now < 1000:
            self.say(f"   orders {orders} budget {self.budget}")
        if orders:
            answers = g.batch(orders)
            for order, answer in answers.items():
                if order.startswith("build marketplace") and self.pending_market:
                    if answer.startswith("error") and "short:" not in answer:
                        self.bad_market.add((self.pending_market[0] // 4, self.pending_market[1] // 4))
                    elif not answer.startswith("error"):
                        self.last_market = now
                if "no free place" in answer:
                    self.hut_by_market = self.hut_by_market or order.startswith("build weaving_hut")
                if p["trade_sync"] and order.startswith("trade ") and answer.startswith("error"):
                    self.trade_state.pop(order.split()[3], None)   # not placed: ask again next round
                for pub, _, _ in PUBLIC:   # no place for a public building: next time houses make room
                    if order.startswith(f"build {pub} ") and " auto " in order and answer.startswith("error") \
                            and "short:" not in answer:
                        self.pub_blocked.add(pub)
                if order.startswith("build quarry"):
                    self.quarry = "" if answer.startswith("error") else "built"
                    if answer.startswith("error") and "short:" not in answer:
                        self.bad_quarry.add(self.quarry_pos)
                        self.quarry_pos = None
            if self.verbose:
                done = sum(1 for v in answers.values() if not v.startswith("error"))
                self.say(f"{now // 60:3d}:{now % 60:02d} res {fig['residents']:3d} money {fig['money']:5d} "
                         f"houses {houses_n:2d} wood {stock.get('wood', 0):4.0f} tools {stock.get('tools', 0):3.0f} "
                         f"bricks {stock.get('bricks', 0):3.0f} | {done}/{len(orders)} orders")
                for o, v in answers.items():
                    if v.startswith("error") and ("short:" not in v or "marketplace" in o) and "no place you can pay" not in v:
                        self.say(f"      {o} -> {v.strip().splitlines()[0][:110]}")
        # when each step was first reached, for the result (no rule reads it)
        stamp = f"{now // 3600}:{now // 60 % 60:02d}"
        steps = {"settlers": people.get("settlers", 0) > 0, "100 settlers": settlers_up >= 100,
                 "bricks": stock.get("bricks", 0) >= 5, "tavern": bool(have.get("tavern")),
                 "school": bool(have.get("school")), "treaty": bool(self.shops), "shop trip": self.trip_at > 0,
                 "citizens content": bool(have.get("tavern")) and "next class citizens: would be at satisfaction 128" in c["cities"],
                 "citizens": people.get("citizens", 0) > 0, "150 citizens": people.get("citizens", 0) >= 150,
                 "church": bool(have.get("church")), "bathhouse": bool(have.get("bathhouse")),
                 "merchants": people.get("merchants", 0) > 0, "college": bool(have.get("college")),
                 "theatre": bool(have.get("theatre")), "aristocrats": people.get("aristocrats", 0) > 0,
                 "ship lost": c["ship_lost"], "bakery": bool(have.get("bakery")),
                 "world known": self.tour_done, "tailor": bool(have.get("tailor")), "gold mine": self.gold_mine,
                 "jewellery": stock.get("jewellery", 0) >= 1,
                 "bread line": len(have.get("grain_farm", [])) >= 4 and len(have.get("grain_mill", [])) >= 2
                 and bool(have.get("bakery"))}
        for step, reached in steps.items():
            if reached:
                self.marks.setdefault(step, stamp)
        # what holds the next class back, for the timeline (no rule reads it)
        nxt = re.search(r"^next class (\w+): would be at satisfaction (\d+) of 128.*?now:(.*)$", c["cities"], re.M)
        lacks = "; ".join(re.findall(r"(\d+ lack [a-z_,]+) for the next class", c["houses_head"]))
        self.why = (f"{nxt[1]} would be at {nxt[2]}/128 ({nxt[3].strip()}), " if nxt else "") + \
            f"food {c['food_pct']}%, houses {'/'.join(str(n) for n in c['houses_by'])}, {lacks or 'no house lacks a building'}, " \
            f"wood {stock.get('wood', 0):.0f} tools {stock.get('tools', 0):.0f} bricks {stock.get('bricks', 0):.0f}, " \
            f"stonemasons {len(have.get('stonemason', []))} (tries {self.stone_tries}), shops {len(self.shops)}" \
            + (f", tool chain {len(have.get('ore_mine', []))}/{len(have.get('ore_smelter', []))}/"
               f"{len(have.get('toolmaker', []))}" + (" (no ore)" if self.no_ore else "") if p["own_tools"] else "")
        # what the town makes itself (full speed times how busy each producer is) against what it uses
        self.flow = {w: [0.0, round(need.get(w, 0.0), 2)] for w in ("food", "cloth", "wool", "wood", "bricks", "alcohol",
                                                                    "tobacco_goods", "spices", "cocoa")}
        for name, places in have.items():
            if name in MAKES and MAKES[name][0] in self.flow:
                self.flow[MAKES[name][0]][0] += sum(MAKES[name][1] * util / 100 for _, _, util in places)
        for name, places in (self.col["have"] if self.col else {}).items():
            if name in MAKES and MAKES[name][0] in self.flow:
                self.flow[MAKES[name][0]][0] += sum(MAKES[name][1] * util / 100 for _, _, util in places)
        self.flow = {w: [round(a_, 2), b_] for w, (a_, b_) in self.flow.items() if a_ or b_}
        # what stands in town: how many of each building, how busy on average, and the standing buy orders
        self.stands = {name: [len(v), sum(x[2] for x in v) // len(v)] for name, v in have.items()}
        self.buying = {w: list(st) for w, st in self.trade_state.items() if st[0] > 0}
        # the ledger: what the step up to the next class waited for since the last round (no rule reads it)
        if self.ledger_at is not None and now > self.ledger_at:
            order = ("pioneers", "settlers", "citizens", "merchants", "aristocrats")
            stage = nxt[1] if nxt else "top"
            below = c["houses_by"][order.index(stage) - 1] if stage in order[1:] else 0
            lack_pubs = [(int(n_), names_) for n_, names_ in re.findall(r"(\d+) lack ([a-z_,]+) for the next class",
                                                                        c["houses_head"])]
            if stage in order[1:]:   # only the houses that would rise to `stage`, by what each of them lacks
                groups: dict[str, int] = {}
                for h_ in c["houses"]:
                    if h_["cls"] == order[order.index(stage) - 1] and h_["lacks"] - {""}:
                        key_ = ",".join(sorted(h_["lacks"] - {""}))
                        groups[key_] = groups.get(key_, 0) + 1
                lack_pubs = [(n_, names_) for names_, n_ in groups.items()]
            short = [w for w, pc in re.findall(r"([a-z_]+) (\d+)%", nxt[3]) if int(pc) < 95] if nxt else []
            cost = next((k["cost_to_reach_this_class"] for k in DATA["classes"] if k["name"] == stage), {})
            if residents == 0:
                what = "no residents"
            elif c["food_pct"] < 100:
                what = "food"
            elif any(n_ * 2 >= max(1, below) for n_, _ in lack_pubs):
                names_ = max(lack_pubs)[1].split(",")
                pub = next((q for q, _, _ in PUBLIC if q in names_), names_[0])
                what = f"{pub}: {self.pub_wait.get(pub, 'not built')}"
                if "not unlocked" in what:
                    what += ", " + self.house_wait
            elif nxt and int(nxt[2]) < 128:
                what = "goods: " + "+".join(sorted(short) or ["?"])
            elif stock.get("tools", 0) < cost.get("tools_t", 0) or stock.get("bricks", 0) < cost.get("bricks_t", 0) \
                    or stock.get("wood", 0) < cost.get("wood_t", 0):
                what = "materials: " + "+".join(k for k, t in (("tools", "tools_t"), ("wood", "wood_t"), ("bricks", "bricks_t"))
                                                if stock.get(k, 0) < cost.get(t, 0))
            else:
                what = "nothing (houses fill and rise)"
            key = f"{stage} | {what}"
            self.ledger[key] = self.ledger.get(key, 0) + now - self.ledger_at
        self.ledger_at = now
        if self.watch:   # one line on the screen for whoever watches: where the town stands, what it waits for
            line = (f"{stamp} Uhr: " + ", ".join(f"{n} {k}" for k, n in (("Pioniere", people.get("pioneers", 0)),
                    ("Siedler", people.get("settlers", 0)), ("Buerger", people.get("citizens", 0)),
                    ("Kaufleute", people.get("merchants", 0)), ("Aristokraten", people.get("aristocrats", 0))) if n)
                    + f". Kasse {fig['money']}, Bilanz {fig['balance']:+d}.")
            if nxt:
                names = {"settlers": "Siedler", "citizens": "Buerger", "merchants": "Kaufleute",
                         "aristocrats": "Aristokraten"}
                goods = {"cloth": "Stoff", "alcohol": "Alkohol", "tobacco_goods": "Tabakwaren", "spices": "Gewuerze",
                         "cocoa": "Kakao", "clothes": "Kleidung", "jewellery": "Schmuck"}
                short = [goods.get(w, w) for w, pc in re.findall(r"([a-z_]+) (\d+)%", nxt[3]) if int(pc) < 95]
                lacking = re.findall(r"\d+ lack ([a-z_,]+)", lacks)
                line += f" Naechste Klasse {names.get(nxt[1], nxt[1])}: {nxt[2]}/128 zufrieden"
                line += (", es fehlt " + ", ".join(short)) if short else ""
                line += (f"; Haeusern fehlt {lacking[0]}" if lacking else "") + "."
            if line[9:] != self.said[9:]:
                self.said = line
                g.ctl("say " + line.replace(";", ",")[:380])
        self.sample(c["state"], c["cities"])

    def sample(self, state: str, cities: str) -> None:
        """One timeline entry every 30 game minutes."""
        if self.now < self.next_sample:
            return
        self.next_sample += 1800
        fig = figures(state)
        gold_ = re.search(r"taxes (-?\d+), running costs (-?\d+).*?sales (-?\d+), purchases (-?\d+)", state)
        self.timeline.append({"time": f"{self.now // 3600}:{self.now // 60 % 60:02d}", **self.classes(), **{
            k: fig[k] for k in ("money", "balance")}, "why": self.why, "flow": self.flow, "stands": self.stands, "buying": self.buying, "chain": self.chain_wait,
            "colony": self.col_wait, "bread": self.bread_wait, "jewel": self.gold_wait,
            "tools": self.tools_wait, "lock": [self.lock_why, self.lock_total // 60], "places": self.house_kept,
            # gold a minute as the game counts it: taxes, running costs, sales, purchases
            "gold": [int(x) for x in gold_.groups()] if gold_ else []})

    def classes(self) -> dict:
        """People per class summed over the player's cities."""
        total = [0, 0, 0, 0, 0]
        for m in re.finditer(r"^island (\d+) city (\d+) \".*?\" owner 0 \(you\)", self.g.ctl("cities"), re.M):
            text = self.g.ctl(f"cities {m[1]} {m[2]}")
            for k, name in enumerate(("pioneers", "settlers", "citizens", "merchants", "aristocrats")):
                mm = re.search(rf"^{name}: (\d+) inhabitants", text, re.M)
                total[k] += int(mm[1]) if mm else 0
        return dict(zip(("pioneers", "settlers", "citizens", "merchants", "aristocrats"), total))

    def run(self) -> None:
        if not self.choose_home():
            self.note = "opening failed"
            return
        first = []
        island, city = self.island, self.city
        for ware, tons, price in (("wood", self.p["wood_buy"], 30), ("tools", self.p["tools_buy"], self.p["tools_price"]),
                                  ("cloth", self.p["cloth_buy"], 50), ("food", self.p["food_buy"], 26)):
            if tons > 0:
                first.append(f"trade {island} {city} {ware} buy {tons} {self.bid(ware, price)}")
        kx, ky = self.kontor
        first.append(f"build marketplace {island} auto {kx} {ky}")
        first.append(f"tax {island} {city} pioneers 192")
        self.g.batch(first)
        self.market_pos = [self.kontor]
        while self.now < self.end:
            self.round()
            self.advance(min(self.p["interval"] if self.now < 7200 else self.p["interval_late"],
                             self.end - self.now))


def score_of(c: dict, money: int) -> float:
    s = 0.01 * c["pioneers"] + 0.03 * c["settlers"] + 0.1 * c["citizens"] + 0.3 * c["merchants"] + c["aristocrats"]
    return s * (0.25 if money < 0 else 1.0)


KEEP = False   # debugging: leave the game running after the run (main --keep prints its port)


def play(params: dict, seed: int = 42, hours: float = 8.0, verbose: bool = False, home: int | None = None,
         watch: int = 0, size: str = "1600x900") -> dict:
    """One game of `hours` game hours; the class counts, money, balance, score, note and timeline. With `watch`
    the game runs in a window at that speed (8: an hour of the game in seven and a half minutes)."""
    g = Game(0, seed, window=True, size=size) if watch else Game(0, seed)
    ag = Agent(g, params, seed, hours, verbose, home)
    if watch:
        ag.watch = watch
        g.ctl(f"speed {watch}")
    try:
        try:
            ag.run()
        except Stalled as e:
            ag.note = f"stalled: {e}"
        except Bankrupt as e:
            ag.note = f"bankrupt {e}"
        except Exception as e:  # an empty or odd answer of the port must not lose the game's result
            import traceback
            where = traceback.extract_tb(e.__traceback__)[-1]
            ag.note = f"error: {type(e).__name__}: {e} ({where.name}, line {where.lineno})"
        state = g.ctl("state")
        fig = figures(state)
        c = ag.classes()
        res = {**c, "money": fig["money"], "balance": fig["balance"], "score": score_of(c, fig["money"]),
               "note": ag.note, "marks": ag.marks, "ledger": ag.ledger, "timeline": ag.timeline, "log": ag.log}
        return res
    finally:
        if watch and g.proc.poll() is None:
            g.ctl("say Der Agent ist fertig. Das Spiel bleibt offen (pausiert), zum Umsehen.")
            print("the watched game stays open, paused, on port", g.port)
        elif KEEP:
            print("game kept on port", g.port)
            with (Path(__file__).resolve().parent / "run" / "ctl_pids.txt").open("a") as f:
                f.write(f"{g.port} {g.proc.pid}" + chr(10))
        else:
            g.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--params", default="")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--home", type=int, default=None, help="debugging: found the first city on this island")
    ap.add_argument("--keep", action="store_true", help="debugging: leave the game running, print its port")
    ap.add_argument("--watch", type=int, nargs="?", const=8, default=0, metavar="SPEED",
                    help="play in a window at this game speed (default 8) and say on screen what the town waits for")
    ap.add_argument("--size", default="1600x900", help="the window of a watched game")
    args = ap.parse_args()
    params = defaults()
    if args.params:
        params.update(json.loads(Path(args.params).read_text(encoding="utf-8")))
    global KEEP
    KEEP = args.keep
    t = time.time()
    r = play(params, args.seed, args.hours, verbose=not args.quiet, home=args.home, watch=args.watch, size=args.size)
    for row in r.pop("timeline"):
        print(row)
    r.pop("log", None)
    r["real_seconds"] = round(time.time() - t)
    print(json.dumps(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
