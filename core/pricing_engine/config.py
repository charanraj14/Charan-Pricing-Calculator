import json
from pathlib import Path
from typing import Dict, Any
from .models import MaterialRule, OperationRule


def load_config(path="pricing_config.json"):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))

    materials = {
        k.upper(): MaterialRule(
            keyword=k.upper(),
            single_price=float(v["single_price"]),
            fb_price=float(v["fb_price"]),
            enabled=v.get("enabled", True),
            quantity_lookback_tokens=v.get("quantity_lookback_tokens"),
            # aliases=v.get("aliases", [])
            aliases=[
                str(alias).strip().upper()
                for alias in v.get("aliases", [])
                if str(alias).strip()
            ]
        )
        for k, v in data.get("materials", {}).items()
    }


    operations = {
        k.upper(): OperationRule(
            keyword=k.upper(),
            below_threshold_price=float(v["below_threshold_price"]),
            normal_price=float(v["normal_price"]),
            threshold_quantity=float(v.get("threshold_quantity", 10)),
            count_enabled=v.get("count_enabled", True),
            enabled=v.get("enabled", True),
            quantity_lookback_tokens=v.get("quantity_lookback_tokens"),
            aliases=[
                str(alias).strip().upper()
                for alias in v.get("aliases", [])
                if str(alias).strip()
            ],
        )
        for k, v in data.get("operations", {}).items()
    }

    return materials, operations


def save_config(path, materials: Dict[str, MaterialRule], operations: Dict[str, OperationRule]):
    data: Dict[str, Any] = {"materials": {}, "operations": {}}

    for k, v in materials.items():
        data["materials"][k] = {
            "single_price": v.single_price,
            "fb_price": v.fb_price,
            "enabled": v.enabled,
            "quantity_lookback_tokens": v.quantity_lookback_tokens,
            "aliases": v.aliases,
        }

    for k, v in operations.items():
        data["operations"][k] = {
            "below_threshold_price": v.below_threshold_price,
            "normal_price": v.normal_price,
            "threshold_quantity": v.threshold_quantity,
            "count_enabled": v.count_enabled,
            "enabled": v.enabled,
            "quantity_lookback_tokens": v.quantity_lookback_tokens,
            "aliases": v.aliases,
        }

    Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
