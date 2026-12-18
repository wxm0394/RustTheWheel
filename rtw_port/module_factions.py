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

default_kingdom_relations = [("outlaws",-0.05),("peasant_rebels", -0.1),("deserters", -0.05),("mountain_bandits", -0.02),("forest_bandits", -0.02)]
factions = [
  ("no_faction","No Faction",0, 0.9, [], []),
  ("commoners","Commoners",0, 0.1,[("player_faction",0.1)], []),
  ("outlaws","Outlaws", 33280, 0.5,[("commoners",-0.6),("player_faction",-0.15)], [], 0x888888),
# Factions before this point are hardwired into the game end their order should not be changed.

  ("neutral","Neutral",0, 0.1,[("player_faction",0.0)], [],0xFFFFFF),
  ("innocents","Innocents", 1, 0.5,[("outlaws",-0.05)], [], 0xAAAAAA),
  ("merchants","Merchants", 1, 0.5,[("outlaws",-0.5)], [], 0xAAAAAA),
  ("dark_knights","{!}Dark Knights", 0, 0.5,[("innocents",-0.9),("player_faction",-0.4)], [], 0xAAAAAA),
  ("culture_3",  "{!}culture_3", 0, 0.9, [], [], 0xAAAAAA),
  ("culture_6",  "{!}culture_6", 0, 0.9, [], [], 0xAAAAAA),
  ("player_faction","Player Faction",0, 0.9, [], [], 0xAAAAAA),
  ("player_supporters_faction","Player's Supporters",0, 0.9, [("player_faction",1.00),("outlaws",-0.05),("peasant_rebels", -0.1),("deserters", -0.05),("mountain_bandits", -0.05),("forest_bandits", -0.05)], [], 11184810),
  ("kingdom_3",  "The_Red", 0, 0.9, [("outlaws",-0.05),("peasant_rebels", -0.1),("deserters", -0.02),("mountain_bandits", -0.05),("forest_bandits", -0.05)], [], 4294901760),
  ("kingdom_6",  "The_White",  0, 0.9, [("outlaws",-0.05),("peasant_rebels", -0.1),("deserters", -0.02),("mountain_bandits", -0.05),("forest_bandits", -0.05)], [], 4294967295),
  ("kingdoms_end","{!}kingdoms_end", 0, 0,[], [], 0xAAAAAA),
  ("robber_knights",  "{!}robber_knights", 0, 0.1, [], [], 0xAAAAAA),
  ("khergits","{!}Khergits", 0, 0.5,[("player_faction",0.0)], [], 0xAAAAAA),
  ("black_khergits","{!}Black Khergits", 0, 0.5,[("player_faction",-0.3),("kingdom_3",-0.02),("kingdom_6",-0.02)], [], 0xAAAAAA),
  ("manhunters","Manhunters", 0, 0.5,[("outlaws",-0.6),("player_faction",0.1)], [], 0xAAAAAA),
  ("deserters","Deserters", 0, 0.5,[("manhunters",-0.6),("merchants",-0.5),("player_faction",-0.1)], [], 0x888888),
  ("mountain_bandits","Mountain Bandits", 0, 0.5,[("commoners",-0.2),("merchants",-0.5),("manhunters",-0.6),("player_faction",-0.15)], [], 0x888888),
  ("forest_bandits","Forest Bandits", 0, 0.5,[("commoners",-0.2),("merchants",-0.5),("manhunters",-0.6),("player_faction",-0.15)], [], 0x888888),
  ("undeads","{!}Undeads", 33280, 0.5,[("commoners",-0.7),("player_faction",-0.5)], [], 0xAAAAAA),
  ("slavers","{!}Slavers", 0, 0.1, [], [], 0xAAAAAA),
  ("peasant_rebels","{!}Peasant Rebels", 0, 1.0,[("noble_refugees",-1.0),("player_faction",-0.4)], [], 0xAAAAAA),
  ("noble_refugees","{!}Noble Refugees", 0, 0.5,[], [], 0xAAAAAA),
]
