from typing import Literal

Priority = Literal["normal", "high", "urgent"]

def priority_weight(priority: Priority) -> int:
    """Map the public priority enum to its internal solver weight."""
    return {"normal": 1, "high": 2, "urgent": 3}[priority]

def speed_key(category: str, subtype: str | None) -> str:
    """Map contract vehicle category/subtype to cost_config speed key."""
    if category == "four_wheeler":
        return "4W"
    if category == "three_wheeler":
        return "3W"
    if category != "two_wheeler":
        raise ValueError(f"unsupported vehicle category: {category}")
    if subtype in ("scooter", "motorcycle"):
        return "2W"
    if subtype == "cargo_two_wheeler":
        return "cargo2W"
    raise ValueError(f"unsupported two_wheeler subtype: {subtype}")
