from utils.formatters import format_currency
import logging
from typing import Dict, Optional
from .models import CalculationResult, CostLine, MaterialRule, OperationRule
from .parser import split_processing_text, tokenize, find_material, find_operations, extract_quantity


class PricingEngine:
    def __init__(
        self,
        materials: Optional[Dict[str, MaterialRule]] = None,
        operations: Optional[Dict[str, OperationRule]] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.materials = {k.upper(): v for k, v in (materials or {}).items()}
        self.operations = {k.upper(): v for k, v in (operations or {}).items()}
        self.logger = logger or logging.getLogger("pricing_engine")

    def calculate(self, raw_text: str) -> CalculationResult:
        raw_text = raw_text or ""
        processed, ignored = split_processing_text(raw_text)
        tokens = tokenize(processed)

        self.logger.info("Raw input: %s", raw_text)
        self.logger.info("Processing section: %s", processed)
        if ignored:
            self.logger.info("Ignored text after !: %s", ignored)

        quantity_expression, quantity = extract_quantity(processed)
        self.logger.info("Quantity expression: %s", quantity_expression)
        self.logger.info("Resolved quantity: %s", quantity)

        material_match = find_material(tokens, self.materials)
        warnings = []
        lines = []
        material_name = None
        pricing_mode = "SINGLE"

        if not material_match:
            warnings.append("No configured material keyword was found.")
            self.logger.warning("No material detected.")
        else:
            material_index, material_name, material_rule = material_match

            normalized_tokens = [t.strip(".,;:()[]{}").upper() for t in tokens]
            pricing_mode = "F&B" if any(t in {"FB", "F&B", "F/B"} for t in normalized_tokens) else "SINGLE"

            rate = material_rule.fb_price if pricing_mode == "F&B" else material_rule.single_price
            cost = quantity * rate
            note = f"{quantity:g} × {format_currency(rate)} = {format_currency(cost)}"

            lines.append(CostLine(
                kind="material",
                keyword=material_name,
                rate=rate,
                multiplier=quantity,
                cost=cost,
                pricing_note=note,
            ))

            self.logger.info(
                "Material: %s | Mode: %s | Rate: %s | Cost: %s",
                material_name, pricing_mode, rate, cost
            )

            for keyword, rule, count, index in find_operations(tokens, self.operations, material_index):
                rate = (
                    rule.below_threshold_price
                    if quantity < rule.threshold_quantity
                    else rule.normal_price
                )

                tier = (
                    f"below threshold (< {rule.threshold_quantity:g})"
                    if quantity < rule.threshold_quantity
                    else f"normal (>= {rule.threshold_quantity:g})"
                )

                # Shape cutting is charged per sheet. Its multiplier is the
                # resolved job quantity (e.g. 50 sheets x Rs.20), not the
                # optional explicit operation count used by other operations.
                if keyword.upper() == "SHAPE CUT":
                    multiplier = quantity
                else:
                    multiplier = count if rule.count_enabled else 1.0
                cost = multiplier * rate

                if rule.count_enabled and count != 1:
                    note = f"{count:g} × {format_currency(rate)} = {format_currency(cost)}; tier: {tier}"
                else:
                    note = f"{format_currency(rate)}; tier: {tier}"

                lines.append(CostLine(
                    kind="operation",
                    keyword=keyword,
                    rate=rate,
                    multiplier=multiplier,
                    cost=cost,
                    pricing_note=note,
                ))

                self.logger.info(
                    "Operation: %s | Count: %s | Rate: %s | Tier: %s | Cost: %s",
                    keyword, multiplier, rate, tier, cost
                )

        total = sum(x.cost for x in lines)

        self.logger.info("Final total: %s", total)

        return CalculationResult(
            raw_text=raw_text,
            processed_text=processed,
            ignored_text=ignored,
            quantity_expression=quantity_expression,
            quantity=quantity,
            material=material_name,
            pricing_mode=pricing_mode,
            lines=lines,
            warnings=warnings,
            total=total,
        )
