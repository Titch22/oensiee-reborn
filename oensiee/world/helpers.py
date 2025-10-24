from .fixtures.buildings import base_buildings


# Yes it's probably overkill
# Who knows
def map_building_type_to_fixture(building_type):
    return {
        "max_level": base_buildings[building_type]["max_level"],
        "min_level": base_buildings[building_type]["min_level"],
        "wood": base_buildings[building_type]["wood"],
        "clay": base_buildings[building_type]["clay"],
        "iron": base_buildings[building_type]["iron"],
        "pop": base_buildings[building_type]["pop"],
        "wood_factor": base_buildings[building_type]["wood_factor"],
        "clay_factor": base_buildings[building_type]["clay_factor"],
        "iron_factor": base_buildings[building_type]["iron_factor"],
        "pop_factor": base_buildings[building_type]["pop_factor"],
        "base_build_time": base_buildings[building_type]["base_build_time"],
        "build_time_factor": base_buildings[building_type]["build_time_factor"],
        "requirements": base_buildings[building_type]["requirements"],
        "building_specific": base_buildings[building_type]["building_specific"],
    }
