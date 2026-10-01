"""Explicit existing music-themed enemies; no new enemy IDs or stat shards.

The exact retired Castle waves are absent. Trio membership is reconstructed
from banner models, named Big Fan variants and the surviving Info elements.
Native appear/dead_appear links use R21 type-4 death conditions. The older
Dagon donor's type-3 conditions are retained only as historical evidence.
"""
TRIO = (
    # enemy, name, element, donor stage, donor AI, donor mode, private group, safe mode
    (2010192, 'Berserk Wolf the Big Fan', 4, 408402101, 201000118, 48, 9900007, 1),
    (2020092, 'Goblin the Great Idol Fan', 2, 414902201, 202000120, 65, 9900008, 1),
    # Model 20400 mode1 has risk flag7; mode4 offers the ordinary combat set.
    (2040115, 'Minotaurus the Big Fan', 3, 407702101, 204000123, 59, 9900009, 4),
)
WAVE_STAGES = {485603601, 485604401}
MUSIC_STAGES = {485602701, *WAVE_STAGES}
CHAIN_DONOR = 404800901
