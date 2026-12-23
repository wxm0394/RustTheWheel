# -*- coding: utf-8 -*-
# Auto-decompiled from RustTheWheel 1.011 TXT for Warband 1.174 Module System

from header_factions import *

factions = [
  ('no_faction', 'No Faction', 0, 0.900000, [], [], 11184810),
  ('commoners', 'Commoners', 0, 0.100000, [('outlaws', -0.6), ('player_faction', 0.1), ('mountain_bandits', -0.2), ('forest_bandits', -0.2), ('undeads', -0.7)], [], 11184810),
  ('outlaws', 'Outlaws', 33280, 0.500000, [('commoners', -0.6), ('innocents', -0.05), ('merchants', -0.5), ('player_faction', -0.15), ('player_supporters_faction', -0.05), ('kingdom_3', -0.05), ('kingdom_6', -0.05), ('manhunters', -0.6)], [], 8947848),
  ('neutral', 'Neutral', 0, 0.100000, [], [], 16777215),
  ('innocents', 'Innocents', 1, 0.500000, [('outlaws', -0.05), ('dark_knights', -0.9)], [], 11184810),
  ('merchants', 'Merchants', 1, 0.500000, [('outlaws', -0.5), ('deserters', -0.5), ('mountain_bandits', -0.5), ('forest_bandits', -0.5)], [], 11184810),
  ('dark_knights', 'Dark Knights', 0, 0.500000, [('innocents', -0.9), ('player_faction', -0.4)], [], 11184810),
  ('culture_3', 'culture 3', 0, 0.900000, [], [], 11184810),
  ('culture_6', 'culture 6', 0, 0.900000, [], [], 11184810),
  ('player_faction', 'Player Faction', 0, 0.900000, [('commoners', 0.1), ('outlaws', -0.15), ('dark_knights', -0.4), ('player_supporters_faction', 1.0), ('black_khergits', -0.3), ('manhunters', 0.1), ('deserters', -0.1), ('mountain_bandits', -0.15), ('forest_bandits', -0.15), ('undeads', -0.5), ('peasant_rebels', -0.4)], [], 11184810),
  ('player_supporters_faction', 'Player Faction', 0, 0.900000, [('outlaws', -0.05), ('player_faction', 1.0), ('deserters', -0.02), ('mountain_bandits', -0.05), ('forest_bandits', -0.05), ('peasant_rebels', -0.1)], [], 11184810),
  ('kingdom_3', 'The Red', 0, 0.900000, [('outlaws', -0.05), ('black_khergits', -0.02), ('deserters', -0.02), ('mountain_bandits', -0.05), ('forest_bandits', -0.05), ('peasant_rebels', -0.1)], [], 4294901760),
  ('kingdom_6', 'The White', 0, 0.900000, [('outlaws', -0.05), ('black_khergits', -0.02), ('deserters', -0.02), ('mountain_bandits', -0.05), ('forest_bandits', -0.05), ('peasant_rebels', -0.1)], [], 4294967295),
  ('kingdoms_end', 'kingdoms end', 0, 0.000000, [], [], 11184810),
  ('robber_knights', 'robber knights', 0, 0.100000, [], [], 11184810),
  ('khergits', 'Khergits', 0, 0.500000, [], [], 11184810),
  ('black_khergits', 'Black Khergits', 0, 0.500000, [('player_faction', -0.3), ('kingdom_3', -0.02), ('kingdom_6', -0.02)], [], 11184810),
  ('manhunters', 'Manhunters', 0, 0.500000, [('outlaws', -0.6), ('player_faction', 0.1), ('deserters', -0.6), ('mountain_bandits', -0.6), ('forest_bandits', -0.6)], [], 11184810),
  ('deserters', 'Deserters', 0, 0.500000, [('merchants', -0.5), ('player_faction', -0.1), ('player_supporters_faction', -0.02), ('kingdom_3', -0.02), ('kingdom_6', -0.02), ('manhunters', -0.6)], [], 8947848),
  ('mountain_bandits', 'Mountain Bandits', 0, 0.500000, [('commoners', -0.2), ('merchants', -0.5), ('player_faction', -0.15), ('player_supporters_faction', -0.05), ('kingdom_3', -0.05), ('kingdom_6', -0.05), ('manhunters', -0.6)], [], 8947848),
  ('forest_bandits', 'Forest Bandits', 0, 0.500000, [('commoners', -0.2), ('merchants', -0.5), ('player_faction', -0.15), ('player_supporters_faction', -0.05), ('kingdom_3', -0.05), ('kingdom_6', -0.05), ('manhunters', -0.6)], [], 8947848),
  ('undeads', 'Undeads', 33280, 0.500000, [('commoners', -0.7), ('player_faction', -0.5)], [], 11184810),
  ('slavers', 'Slavers', 0, 0.100000, [], [], 11184810),
  ('peasant_rebels', 'Peasant Rebels', 0, 1.000000, [('player_faction', -0.4), ('player_supporters_faction', -0.1), ('kingdom_3', -0.1), ('kingdom_6', -0.1), ('noble_refugees', -1.0)], [], 11184810),
  ('noble_refugees', 'Noble Refugees', 0, 0.500000, [('peasant_rebels', -1.0)], [], 11184810),
]
