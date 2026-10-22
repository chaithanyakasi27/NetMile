def to_str_id(doc: dict) -> dict:
    doc = {**doc}
    oid = doc.get("_id")
    if oid is not None:
        doc["_id"] = str(oid)
    return doc


DFW_ALIASES = {"fort worth", "dallas", "dfw", "arlington"}

DEFAULT_MARKET = {"score": 65, "loadsPerDay": 40, "avgRatePerMile": 2.1, "description": "Average market conditions"}
