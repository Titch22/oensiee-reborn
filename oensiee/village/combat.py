def resolve_combat(
    attacker_army: dict[str, int],
    defender_army: dict[str, int],
) -> tuple[dict[str, int], dict[str, int]]:
    """Resolve a battle between two armies (unit_type -> count) and return the remaining
    troops for each side, in the same shape.

    Placeholder — real combat math isn't implemented yet, so both armies come out unchanged.
    """
    return dict(attacker_army), dict(defender_army)
