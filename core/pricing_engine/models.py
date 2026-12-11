from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class MaterialRule:
    keyword: str
    single_price: float
    fb_price: float
    enabled: bool = True
    quantity_lookback_tokens: Optional[int] = None
    aliases: list[str] = field(default_factory=list)


@dataclass
class OperationRule:
    keyword: str
    below_threshold_price: float
    normal_price: float
    threshold_quantity: float = 10
    count_enabled: bool = True
    enabled: bool = True
    quantity_lookback_tokens: Optional[int] = None
    aliases: list[str] = field(default_factory=list)



@dataclass
class CostLine:
    kind: str
    keyword: str
    rate: float
    multiplier: float
    cost: float
    pricing_note: str = ""


@dataclass
class CalculationResult:
    raw_text: str
    processed_text: str
    ignored_text: str
    quantity_expression: str
    quantity: float
    material: Optional[str]
    pricing_mode: str
    lines: List[CostLine] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    total: float = 0.0

    @property
    def material_cost(self) -> float:
        return sum(x.cost for x in self.lines if x.kind == "material")

    @property
    def operation_cost(self) -> float:
        return sum(x.cost for x in self.lines if x.kind == "operation")

    def as_dict(self):
        return {
            "raw_text": self.raw_text,
            "processed_text": self.processed_text,
            "ignored_text": self.ignored_text,
            "quantity_expression": self.quantity_expression,
            "quantity": self.quantity,
            "material": self.material,
            "pricing_mode": self.pricing_mode,
            "material_cost": self.material_cost,
            "operation_cost": self.operation_cost,
            "lines": [
                {
                    "kind": x.kind,
                    "keyword": x.keyword,
                    "rate": x.rate,
                    "multiplier": x.multiplier,
                    "cost": x.cost,
                    "pricing_note": x.pricing_note,
                }
                for x in self.lines
            ],
            "warnings": self.warnings,
            "total": self.total,
        }
