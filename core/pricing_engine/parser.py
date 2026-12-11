import re
from typing import Dict, List, Tuple, Optional
from .models import MaterialRule, OperationRule
from .quantity import find_quantity_prefix


def split_processing_text(raw: str) -> Tuple[str, str]:
    before, sep, after = raw.partition("!")
    return before.strip(), after.strip() if sep else ""


def tokenize(text: str) -> List[str]:
    return re.findall(r"\S+", text)


# def normalize_token(token: str) -> str:
#     return re.sub(r"[^A-Za-z0-9_+.-]", "", token).upper()

def normalize_token(token: str) -> str:
    return re.sub(r"[^A-Za-z0-9_+.-]", "", token).upper()

def normalize_material(text: str) -> List[str]:
    return [
        normalize_token(part)
        for part in text.split()
        if normalize_token(part)
    ]


# def find_material(tokens: List[str], materials: Dict[str, MaterialRule]):
#     normalized = [normalize_token(t) for t in tokens]
#     # Longest keyword first so CARD350 is not mistaken for CARD.
#     candidates = sorted(
#         ((k, v) for k, v in materials.items() if v.enabled),
#         key=lambda item: len(item[0]),
#         reverse=True,
#     )
#     for i, token in enumerate(normalized):
#         for keyword, rule in candidates:
#             if token == keyword:
#                 return i, keyword, rule
#     return None

def find_material(tokens: List[str], materials: Dict[str, MaterialRule]):
    normalized = [normalize_token(t) for t in tokens]

    # ---------------------------------------------------------
    # 1. Build canonical keywords + aliases
    # ---------------------------------------------------------

    candidates = []

    for keyword, rule in materials.items():
        if not rule.enabled:
            continue

        # Canonical keyword
        candidates.append(
            (normalize_token(keyword), keyword, rule)
        )

        # Aliases
        for alias in rule.aliases:
            alias_normalized = normalize_token(alias)

            if alias_normalized:
                candidates.append(
                    (alias_normalized, keyword, rule)
                )

    # Longest match first
    # This preserves behavior such as:
    # CARD350 should not be mistaken for CARD.
    candidates.sort(
        key=lambda item: len(item[0]),
        reverse=True,
    )

    # ---------------------------------------------------------
    # 2. Find material
    # ---------------------------------------------------------

    for i, token in enumerate(normalized):

        for match_word, canonical_keyword, rule in candidates:

            if token == match_word:

                # Return:
                # i                 -> token position
                # canonical_keyword -> actual material
                # rule              -> pricing rule
                return i, canonical_keyword, rule

    return None


def find_material(tokens: List[str], materials: Dict[str, MaterialRule]):
    normalized_tokens = [normalize_token(t) for t in tokens]

    candidates = []

    for keyword, rule in materials.items():
        if not rule.enabled:
            continue

        # Canonical material
        keyword_tokens = normalize_material(keyword)

        if keyword_tokens:
            candidates.append(
                (keyword_tokens, keyword, rule)
            )

        # Aliases
        for alias in rule.aliases:
            alias_tokens = normalize_material(alias)

            if alias_tokens:
                candidates.append(
                    (alias_tokens, keyword, rule)
                )

    # Most specific material first
    candidates.sort(
        key=lambda item: (
            len(item[0]),
            sum(len(x) for x in item[0])
        ),
        reverse=True
    )

    # Match consecutive tokens
    for i in range(len(normalized_tokens)):

        for match_tokens, canonical_keyword, rule in candidates:

            match_len = len(match_tokens)

            if i + match_len > len(normalized_tokens):
                continue

            if normalized_tokens[i:i + match_len] == match_tokens:
                return i, canonical_keyword, rule

    return None


# def find_operations(tokens: List[str], operations: Dict[str, OperationRule], material_index: int):
#     normalized = [normalize_token(t) for t in tokens]
#     candidates = sorted(
#         ((k, v) for k, v in operations.items() if v.enabled),
#         key=lambda item: len(item[0]),
#         reverse=True,
#     )

#     found = []
#     i = material_index + 1
#     while i < len(tokens):
#         matched = None
#         for keyword, rule in candidates:
#             if normalized[i] == keyword:
#                 matched = (keyword, rule)
#                 break

#         if matched:
#             keyword, rule = matched
#             count = 1.0

#             # A number immediately before an operation is an explicit operation count.
#             # Do not use the global job quantity here.
#             if rule.count_enabled and i > material_index:
#                 previous = normalized[i - 1]
#                 if re.fullmatch(r"\d+(?:\.\d+)?", previous):
#                     count = float(previous)

#             found.append((keyword, rule, count, i))
#         i += 1

#     return found

def find_operations(
    tokens: List[str],
    operations: Dict[str, OperationRule],
    material_index: int
):
    normalized_tokens = [normalize_token(t) for t in tokens]

    candidates = []

    # ---------------------------------------------------------
    # Build canonical operation keywords + aliases
    # ---------------------------------------------------------

    for keyword, rule in operations.items():

        if not rule.enabled:
            continue

        # Canonical operation
        keyword_tokens = normalize_material(keyword)

        if keyword_tokens:
            candidates.append(
                (keyword_tokens, keyword, rule)
            )

        # Operation aliases
        for alias in rule.aliases:

            alias_tokens = normalize_material(alias)

            if alias_tokens:
                candidates.append(
                    (alias_tokens, keyword, rule)
                )

    # ---------------------------------------------------------
    # Most specific operation first
    # ---------------------------------------------------------

    candidates.sort(
        key=lambda item: (
            len(item[0]),
            sum(len(x) for x in item[0])
        ),
        reverse=True
    )

    found = []

    i = material_index + 1

    while i < len(normalized_tokens):

        matched = None

        for match_tokens, canonical_keyword, rule in candidates:

            match_len = len(match_tokens)

            if i + match_len > len(normalized_tokens):
                continue

            if normalized_tokens[i:i + match_len] == match_tokens:

                matched = (
                    canonical_keyword,
                    rule,
                    match_len
                )

                break

        if matched:

            keyword, rule, match_len = matched

            count = 1.0

            # -------------------------------------------------
            # Explicit operation count
            # -------------------------------------------------

            if rule.count_enabled and i > material_index:

                previous = normalized_tokens[i - 1]

                if re.fullmatch(
                    r"\d+(?:\.\d+)?",
                    previous
                ):
                    count = float(previous)

            found.append(
                (
                    keyword,
                    rule,
                    count,
                    i
                )
            )

            # Move past the complete operation
            i += match_len

        else:
            i += 1

    return found


def extract_quantity(raw_processing_text: str):
    result = find_quantity_prefix(raw_processing_text)
    if result:
        return result

    # Fallback: find the first standalone numeric token.
    m = re.search(r"(?<!\w)(\d+(?:\.\d+)?)(?!\w)", raw_processing_text)
    if m:
        value = float(m.group(1))
        return m.group(1), value

    return "", 0.0
