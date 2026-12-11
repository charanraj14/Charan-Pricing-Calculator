"""Application-facing adapter around the standalone pricing engine."""
from pathlib import Path
import logging
from .pricing_engine.config import load_config, save_config
from .pricing_engine.engine import PricingEngine
from .pricing_engine.models import MaterialRule, OperationRule

LOGGER = logging.getLogger("pricing")

class PricingService:
    def __init__(self, config_path="config/pricing_config.json"):
        self.config_path = str(config_path)
        self.reload()

    def reload(self):
        self.materials, self.operations = load_config(self.config_path)
        self.engine = PricingEngine(self.materials, self.operations)
        LOGGER.info("Pricing configuration loaded: %d materials, %d operations", len(self.materials), len(self.operations))

    def calculate(self, text):
        # Anything after ! is processing metadata and must never affect
        # pricing. Keep this rule at the service boundary so every caller
        # (import, edit, preview, etc.) behaves consistently.
        pricing_text = str(text or "").split("!", 1)[0].strip()
        return self.engine.calculate(pricing_text)

    def save(self):
        save_config(self.config_path, self.materials, self.operations)
        self.reload()

    # def add_material(self, keyword, single_price, fb_price, enabled=True):
    #     key = keyword.strip().upper()
    #     if not key:
    #         raise ValueError("Material keyword cannot be empty")
    #     self.materials[key] = MaterialRule(key, float(single_price), float(fb_price), bool(enabled))
    #     self.save()

    def _validate_material_aliases(self, key, aliases):
        """
        Validate aliases for a material.

        Rules:
        - Alias must not be empty.
        - Alias cannot be the canonical keyword of another material.
        - Alias cannot belong to another material.
        - Duplicate aliases are removed.
        - Comparison is case-insensitive.
        """

        key = key.strip().upper()

        cleaned = []
        seen = set()

        for alias in aliases or []:
            alias = str(alias).strip().upper()

            if not alias:
                continue

            if alias == key:
                raise ValueError(
                    f"Alias '{alias}' cannot be the same as its material keyword."
                )

            if alias in seen:
                continue

            seen.add(alias)
            cleaned.append(alias)

        # Check against other materials
        for material_key, material in self.materials.items():

            material_key = material_key.upper()

            # Don't compare the material with itself
            if material_key == key:
                continue

            # Alias cannot be another material's keyword
            if material_key in seen:
                raise ValueError(
                    f"Alias '{material_key}' is already used as "
                    f"the keyword of material '{material_key}'."
                )

            # Alias cannot already belong to another material
            existing_aliases = {
                str(a).strip().upper()
                for a in material.aliases
            }

            conflict = seen.intersection(existing_aliases)

            if conflict:
                conflict_alias = sorted(conflict)[0]

                raise ValueError(
                    f"Alias '{conflict_alias}' is already used by "
                    f"material '{material_key}'."
                )

        return cleaned


    def add_material(self,keyword,single_price,fb_price,enabled=True,aliases=None,):
        key = keyword.strip().upper()
        if not key:
            raise ValueError("Material keyword cannot be empty")
        # aliases = [
        #     str(alias).strip().upper()
        #     for alias in (aliases or [])
        #     if str(alias).strip()
        # ]
        aliases = self._validate_material_aliases(key, aliases)
        self.materials[key] = MaterialRule(
            keyword=key,
            single_price=float(single_price),
            fb_price=float(fb_price),
            enabled=bool(enabled),
            aliases=aliases,
        )
        self.save()    


    def update_material(self,old_key,keyword,single_price,fb_price,enabled=True,aliases=None,):
        old = old_key.strip().upper()
        key = keyword.strip().upper()

        if not key:
            raise ValueError("Material keyword cannot be empty")

        if old not in self.materials:
            raise ValueError(
                f"Material '{old}' does not exist."
            )

        if old != key and key in self.materials:
            raise ValueError(
                f"Material '{key}' already exists."
            )

        aliases = self._validate_material_aliases(
            key,
            aliases
        )

        if old != key:
            self.materials.pop(old)

        self.materials[key] = MaterialRule(
            keyword=key,
            single_price=float(single_price),
            fb_price=float(fb_price),
            enabled=bool(enabled),
            aliases=aliases,
        )

        self.save()


    # def update_material(self, old_key, keyword, single_price, fb_price, enabled=True):
    #     old = old_key.strip().upper()
    #     key = keyword.strip().upper()
    #     if not key:
    #         raise ValueError("Material keyword cannot be empty")
    #     if old != key:
    #         self.materials.pop(old, None)
    #     self.materials[key] = MaterialRule(key, float(single_price), float(fb_price), bool(enabled))
    #     self.save()

    # def update_material(self,old_key,keyword,single_price,fb_price,enabled=True,aliases=None,):
    #     old = old_key.strip().upper()
    #     key = keyword.strip().upper()
    #     if not key:
    #         raise ValueError("Material keyword cannot be empty")
    #     if old != key:
    #         self.materials.pop(old, None)
    #     aliases = [
    #         str(alias).strip().upper()
    #         for alias in (aliases or [])
    #         if str(alias).strip()
    #     ]
    #     self.materials[key] = MaterialRule(
    #         keyword=key,
    #         single_price=float(single_price),
    #         fb_price=float(fb_price),
    #         enabled=bool(enabled),
    #         aliases=aliases,
    #     )

    #     self.save()


    def delete_material(self, keyword):
        self.materials.pop(keyword.strip().upper(), None)
        self.save()

    # def add_operation(self, keyword, below_price, normal_price, threshold, count_enabled=True, enabled=True):
    #     key = keyword.strip().upper()
    #     if not key:
    #         raise ValueError("Operation keyword cannot be empty")
    #     self.operations[key] = OperationRule(key, float(below_price), float(normal_price), float(threshold), bool(count_enabled), bool(enabled))
    #     self.save()

    def add_operation(
        self,
        keyword,
        below_price,
        normal_price,
        threshold,
        count_enabled=True,
        enabled=True,
        aliases=None
    ):
        key = keyword.strip().upper()

        if not key:
            raise ValueError("Operation keyword cannot be empty")

        aliases = [
            str(alias).strip().upper()
            for alias in (aliases or [])
            if str(alias).strip()
        ]

        self.operations[key] = OperationRule(
            keyword=key,
            below_threshold_price=float(below_price),
            normal_price=float(normal_price),
            threshold_quantity=float(threshold),
            count_enabled=bool(count_enabled),
            enabled=bool(enabled),
            aliases=aliases,
        )

        self.save()


    # def update_operation(self, old_key, keyword, below_price, normal_price, threshold, count_enabled=True, enabled=True):
    #     old = old_key.strip().upper()
    #     key = keyword.strip().upper()
    #     if not key:
    #         raise ValueError("Operation keyword cannot be empty")
    #     if old != key:
    #         self.operations.pop(old, None)
    #     self.operations[key] = OperationRule(key, float(below_price), float(normal_price), float(threshold), bool(count_enabled), bool(enabled))
    #     self.save()

    def update_operation(
        self,
        old_key,
        keyword,
        below_price,
        normal_price,
        threshold,
        count_enabled=True,
        enabled=True,
        aliases=None
    ):
        old = old_key.strip().upper()
        key = keyword.strip().upper()

        if not key:
            raise ValueError("Operation keyword cannot be empty")

        if old not in self.operations:
            raise ValueError(
                f"Operation '{old}' does not exist."
            )

        if old != key and key in self.operations:
            raise ValueError(
                f"Operation '{key}' already exists."
            )

        aliases = [
            str(alias).strip().upper()
            for alias in (aliases or [])
            if str(alias).strip()
        ]

        if old != key:
            self.operations.pop(old)

        self.operations[key] = OperationRule(
            keyword=key,
            below_threshold_price=float(below_price),
            normal_price=float(normal_price),
            threshold_quantity=float(threshold),
            count_enabled=bool(count_enabled),
            enabled=bool(enabled),
            aliases=aliases,
        )

        self.save()



    def delete_operation(self, keyword):
        self.operations.pop(keyword.strip().upper(), None)
        self.save()
