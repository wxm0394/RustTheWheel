from header_factions import *

####################################################################################################################
#  Each faction record contains the following fields:
#  1) Faction id: used for referencing factions in other files.
#     The prefix fac_ is automatically added before each faction id.
#  2) Faction name.
#  3) Faction flags. See header_factions.py for a list of available flags
#  4) Faction coherence. Relation between members of this faction.
#  5) Relations. This is a list of relation records.
#     Each relation record is a tuple that contains the following fields:
#    5.1) Faction. Which other faction this relation is referring to
#    5.2) Value: Relation value between the two factions.
#        Values range between -1 and 1.
#  6) Ranks
#  7) Faction color (default is gray)
####################################################################################################################

# Auto-generated from RTW factions.txt by parse_factions.py
factions = [
  ("no_faction", "No_Faction", 0, 0.900000, [("no_faction", 0.900000)], [], 11184810),
  ("commoners", "Commoners", 0, 0.100000, [("commoners", 0.100000), ("outlaws", -0.600000), ("player_faction", 0.100000), ("mountain_bandits", -0.200000), ("forest_bandits", -0.200000), ("undeads", -0.700000)], [], 11184810),
  ("outlaws", "Outlaws", 33280, 0.500000, [("commoners", -0.600000), ("outlaws", 0.500000), ("innocents", -0.050000), ("merchants", -0.500000), ("player_faction", -0.150000), ("player_supporters_faction", -0.050000), ("kingdom_3", -0.050000), ("kingdom_6", -0.050000), ("manhunters", -0.600000)], [], 8947848),
  ("neutral", "Neutral", 0, 0.100000, [("neutral", 0.100000)], [], 16777215),
  ("innocents", "Innocents", 1, 0.500000, [("outlaws", -0.050000), ("innocents", 0.500000), ("dark_knights", -0.900000)], [], 11184810),
  ("merchants", "Merchants", 1, 0.500000, [("outlaws", -0.500000), ("merchants", 0.500000), ("deserters", -0.500000), ("mountain_bandits", -0.500000), ("forest_bandits", -0.500000)], [], 11184810),
  ("dark_knights", "Dark_Knights", 0, 0.500000, [("innocents", -0.900000), ("dark_knights", 0.500000), ("player_faction", -0.400000)], [], 11184810),
  ("culture_3", "culture_3", 0, 0.900000, [("culture_3", 0.900000)], [], 11184810),
  ("culture_6", "culture_6", 0, 0.900000, [("culture_6", 0.900000)], [], 11184810),
  ("player_faction", "Player_Faction", 0, 0.900000, [("commoners", 0.100000), ("outlaws", -0.150000), ("dark_knights", -0.400000), ("player_faction", 0.900000), ("player_supporters_faction", 1.000000), ("black_khergits", -0.300000), ("manhunters", 0.100000), ("deserters", -0.100000), ("mountain_bandits", -0.150000), ("forest_bandits", -0.150000), ("undeads", -0.500000), ("peasant_rebels", -0.400000)], [], 11184810),
  ("player_supporters_faction", "Player_Faction", 0, 0.900000, [("outlaws", -0.050000), ("player_faction", 1.000000), ("player_supporters_faction", 0.900000), ("deserters", -0.020000), ("mountain_bandits", -0.050000), ("forest_bandits", -0.050000), ("peasant_rebels", -0.100000)], [], 11184810),
  ("kingdom_3", "The_Red", 0, 0.900000, [("outlaws", -0.050000), ("kingdom_3", 0.900000), ("black_khergits", -0.020000), ("deserters", -0.020000), ("mountain_bandits", -0.050000), ("forest_bandits", -0.050000), ("peasant_rebels", -0.100000)], [], 4294901760),
  ("kingdom_6", "The_White", 0, 0.900000, [("outlaws", -0.050000), ("kingdom_6", 0.900000), ("black_khergits", -0.020000), ("deserters", -0.020000), ("mountain_bandits", -0.050000), ("forest_bandits", -0.050000), ("peasant_rebels", -0.100000)], [], 4294967295),
  ("kingdoms_end", "kingdoms_end", 0, 0.000000, [], [], 11184810),
  ("robber_knights", "robber_knights", 0, 0.100000, [("robber_knights", 0.100000)], [], 11184810),
  ("khergits", "Khergits", 0, 0.500000, [("khergits", 0.500000)], [], 11184810),
  ("black_khergits", "Black_Khergits", 0, 0.500000, [("player_faction", -0.300000), ("kingdom_3", -0.020000), ("kingdom_6", -0.020000), ("black_khergits", 0.500000)], [], 11184810),
  ("manhunters", "Manhunters", 0, 0.500000, [("outlaws", -0.600000), ("player_faction", 0.100000), ("manhunters", 0.500000), ("deserters", -0.600000), ("mountain_bandits", -0.600000), ("forest_bandits", -0.600000)], [], 11184810),
  ("deserters", "Deserters", 0, 0.500000, [("merchants", -0.500000), ("player_faction", -0.100000), ("player_supporters_faction", -0.020000), ("kingdom_3", -0.020000), ("kingdom_6", -0.020000), ("manhunters", -0.600000), ("deserters", 0.500000)], [], 8947848),
  ("mountain_bandits", "Mountain_Bandits", 0, 0.500000, [("commoners", -0.200000), ("merchants", -0.500000), ("player_faction", -0.150000), ("player_supporters_faction", -0.050000), ("kingdom_3", -0.050000), ("kingdom_6", -0.050000), ("manhunters", -0.600000), ("mountain_bandits", 0.500000)], [], 8947848),
  ("forest_bandits", "Forest_Bandits", 0, 0.500000, [("commoners", -0.200000), ("merchants", -0.500000), ("player_faction", -0.150000), ("player_supporters_faction", -0.050000), ("kingdom_3", -0.050000), ("kingdom_6", -0.050000), ("manhunters", -0.600000), ("forest_bandits", 0.500000)], [], 8947848),
  ("undeads", "Undeads", 33280, 0.500000, [("commoners", -0.700000), ("player_faction", -0.500000), ("undeads", 0.500000)], [], 11184810),
  ("slavers", "Slavers", 0, 0.100000, [("slavers", 0.100000)], [], 11184810),
  ("peasant_rebels", "Peasant_Rebels", 0, 1.000000, [("player_faction", -0.400000), ("player_supporters_faction", -0.100000), ("kingdom_3", -0.100000), ("kingdom_6", -0.100000), ("peasant_rebels", 1.000000), ("noble_refugees", -1.000000)], [], 11184810),
  ("noble_refugees", "Noble_Refugees", 0, 0.500000, [("peasant_rebels", -1.000000), ("noble_refugees", 0.500000)], [], 11184810),
]