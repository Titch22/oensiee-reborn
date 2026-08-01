"""Re-exports every name that used to live in the single village/models.py, split into:

- constants.py: module-level constants (queue size caps, name/label lookups, etc.)
- queues.py: the Construction/Recruitment/UnitUnlock queue + queue-item models
- buildings.py: BaseBuilding and every concrete building model
- village.py: Village itself, plus Troop/TroopMovement(Unit)/StationedTroop/CombatReport

Keeps `from oensiee.village.models import X` (or `from .models import X`) working
unchanged everywhere else in the codebase — this package is a drop-in replacement for
the old models.py, not a new import surface.
"""

from .buildings import BUILDING_CLASSES
from .buildings import Barracks
from .buildings import BaseBuilding
from .buildings import BaseBuildingManager
from .buildings import BaseProductionBuilding
from .buildings import BaseRecruitmentBuilding
from .buildings import ClayPit
from .buildings import Farm
from .buildings import Headquarters
from .buildings import IronMine
from .buildings import Smithy
from .buildings import Stable
from .buildings import TimberCamp
from .buildings import Wall
from .buildings import Warehouse
from .constants import BUILDING_NAMES
from .constants import BUILDING_POWER_WEIGHT_DEFAULT
from .constants import BUILDING_POWER_WEIGHTS
from .constants import MAX_CONSTRUCTION_QUEUE_SIZE
from .constants import MAX_RECRUITMENT_QUEUE_SIZE
from .constants import MAX_UNLOCK_QUEUE_SIZE
from .constants import RECRUITABLE_UNITS
from .constants import RESEARCH_BUILDING_TYPES
from .constants import RESOURCE_FIELD_BY_BUILDING_TYPE
from .constants import TICKS_PER_HOUR
from .constants import UNIT_IMAGES
from .constants import UNIT_NAMES
from .queues import ConstructionQueue
from .queues import ConstructionQueueItem
from .queues import RecruitmentQueue
from .queues import RecruitmentQueueItem
from .queues import UnitUnlockQueue
from .queues import UnitUnlockQueueItem
from .village import UNIT_PARAMETERS
from .village import CombatReport
from .village import StationedTroop
from .village import Troop
from .village import TroopMovement
from .village import TroopMovementUnit
from .village import Village
from .village import VillageManager

__all__ = [
    "BUILDING_CLASSES",
    "BUILDING_NAMES",
    "BUILDING_POWER_WEIGHT_DEFAULT",
    "BUILDING_POWER_WEIGHTS",
    "Barracks",
    "BaseBuilding",
    "BaseBuildingManager",
    "BaseProductionBuilding",
    "BaseRecruitmentBuilding",
    "ClayPit",
    "CombatReport",
    "ConstructionQueue",
    "ConstructionQueueItem",
    "Farm",
    "Headquarters",
    "IronMine",
    "MAX_CONSTRUCTION_QUEUE_SIZE",
    "MAX_RECRUITMENT_QUEUE_SIZE",
    "MAX_UNLOCK_QUEUE_SIZE",
    "RECRUITABLE_UNITS",
    "RESEARCH_BUILDING_TYPES",
    "RESOURCE_FIELD_BY_BUILDING_TYPE",
    "RecruitmentQueue",
    "RecruitmentQueueItem",
    "Smithy",
    "Stable",
    "StationedTroop",
    "TICKS_PER_HOUR",
    "TimberCamp",
    "Troop",
    "TroopMovement",
    "TroopMovementUnit",
    "UNIT_IMAGES",
    "UNIT_NAMES",
    "UNIT_PARAMETERS",
    "UnitUnlockQueue",
    "UnitUnlockQueueItem",
    "Village",
    "VillageManager",
    "Wall",
    "Warehouse",
]
