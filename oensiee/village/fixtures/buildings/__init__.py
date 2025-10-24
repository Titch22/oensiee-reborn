from .academy import academy
from .barracks import barracks
from .church import church
from .clay_pit import clay_pit
from .farm import farm
from .first_church import first_church
from .headquarters import headquarters
from .hiding_place import hiding_place
from .iron_mine import iron_mine
from .market import market
from .rally_point import rally_point
from .smithy import smithy
from .stable import stable
from .statue import statue
from .timber_camp import timber_camp
from .wall import wall
from .warehouse import warehouse
from .watchtower import watchtower
from .workshop import workshop

base_buildings = {
    "headquarters": headquarters,
    "barracks": barracks,
    "stable": stable,
    "workshop": workshop,
    "church": church,
    "first_church": first_church,
    "watchtower": watchtower,
    "academy": academy,
    "smithy": smithy,
    "rally_point": rally_point,
    "statue": statue,
    "market": market,
    "timber_camp": timber_camp,
    "clay_pit": clay_pit,
    "iron_mine": iron_mine,
    "farm": farm,
    "warehouse": warehouse,
    "hiding_place": hiding_place,
    "wall": wall,
}
