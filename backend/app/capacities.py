"""Extract labeled capacities and unambiguous device RAM/storage pairs."""

import re

CAPACITY = re.compile(r"\b(\d+(?:\.\d+)?)\s*(gb|tb)(?=\b|ram\b|ssd\b|hdd\b|(?:lp)?ddr\d)", re.I)
LABEL = r"(ram|memory|storage|rom|ssd|hdd)"


def extract_capacities(text: str, handset: bool, *, laptop: bool = False, shopper: bool = False) -> tuple[dict, str, list[str]]:
    values = {"ram_gb": [], "storage_gb": [], "storage_type": []}
    consumed = []
    labels_used = set()
    warnings = []
    if handset or laptop:
        for match in re.finditer(
            r"\b(\d+)\s*(?:gb)?\s*[/+]\s*(\d+)\s*(gb|tb)?\b", text
        ):
            ram = int(match[1])
            storage = int(match[2]) * (1024 if match[3] == "tb" else 1)
            gpu_context = laptop and re.search(
                r"\b(?:rtx|gtx|radeon|geforce|graphics|gpu|vram)\b[^|,;]*$",
                text[max(0, match.start() - 60):match.start()], re.I,
            )
            if (1 <= ram <= (256 if laptop else 64)
                    and (128 if laptop else 32) <= storage <= 65536
                    and (not laptop or storage > ram) and not gpu_context):
                values["ram_gb"].append(ram)
                values["storage_gb"].append(storage)
                consumed.append(match.span())
    unlabeled = []
    labeled = []
    for match in CAPACITY.finditer(text):
        if any(start <= match.start() < end for start, end in consumed):
            continue
        before = re.search(r"\b" + LABEL + r"\s*[:=-]?\s*$", text[: match.start()])
        after = re.match(
            r"\s*(?:(?:(?:lp)?ddr\d[x]?|unified|m\.2|gen\s*[345]|pcie|nvme)\s*)*" + LABEL + r"\b", text[match.end() :]
        )
        kind = None
        start, end = match.span()
        if before and before.start() not in labels_used:
            kind = before[1]
            labels_used.add(before.start())
            start = before.start()
        elif after:
            kind = after[1]
            label_span = (match.end() + after.start(), match.end() + after.end())
            # Whitespace differs between prefix and suffix matches; reserve the
            # actual label start so it cannot be reused for the next capacity.
            actual_start = text.index(kind, label_span[0], label_span[1])
            labels_used.add(actual_start)
            end = label_span[1]
        elif system_memory := re.match(r"\s*(?:lp)?ddr[345](?:x)?\b", text[match.end():], re.I):
            # DDR/LPDDR identifies system memory unless the same phrase names
            # a GPU. GDDR is deliberately excluded; graphics capacity is VRAM.
            gpu_context = re.search(
                r"\b(?:rtx|gtx|radeon|geforce|graphics|gpu|vram)\b[^|,;]*$",
                text[max(0, match.start() - 60):match.start()], re.I,
            )
            if not gpu_context:
                kind = "ram"
                end = match.end() + system_memory.end()
        amount = int(float(match[1]) * (1024 if match[2] == "tb" else 1))
        if kind:
            field = "ram_gb" if kind in ("ram", "memory") else "storage_gb"
            values[field].append(amount)
            if kind in ("ssd", "hdd"):
                values["storage_type"].append(kind.upper())
            consumed.append((start, end))
            labeled.append((amount, (start, end), field))
        else:
            unlabeled.append((amount, match.span()))
    # Laptop shopper shorthand: "16GB 512GB" or "16GB 1TB". Require
    # exactly two adjacent amounts, RAM first and larger storage second.
    # A lone capacity, competing choices, or VRAM is not enough evidence.
    if laptop and len(unlabeled) == 2:
        (ram, ram_span), (storage, storage_span) = unlabeled
        between = text[ram_span[1]:storage_span[0]]
        gpu_context = re.search(
            r"\b(?:rtx|gtx|radeon|geforce|graphics|gpu|vram)\b[^|,;]*$",
            text[max(0, ram_span[0] - 60):ram_span[0]], re.I,
        ) or re.match(r"\s*(?:gddr\d\w*|vram|graphics|gpu)\b", text[storage_span[1]:], re.I)
        if (1 <= ram <= 256 and 128 <= storage <= 65536 and storage > ram
                and re.fullmatch(r"[\s,|/+]+", between) and not gpu_context):
            values["ram_gb"].append(ram)
            values["storage_gb"].append(storage)
            consumed.extend((ram_span, storage_span))
            # Separators in a recognized pair are not model-title terms.
            consumed.append((ram_span[1], storage_span[0]))
    # Mixed shorthand also has enough evidence: "16GB RAM 512GB" and
    # "16GB 1TB SSD". Require the same adjacent RAM-then-storage ordering.
    if laptop and len(unlabeled) == len(labeled) == 1:
        amount, span = unlabeled[0]
        known, known_span, field = labeled[0]
        if field == "storage_gb":
            ram, storage, ram_span, storage_span = amount, known, span, known_span
        else:
            ram, storage, ram_span, storage_span = known, amount, known_span, span
        if (1 <= ram <= 256 and 128 <= storage <= 65536 and storage > ram
                and ram_span[1] <= storage_span[0]
                and re.fullmatch(r"[\s,|/+]+", text[ram_span[1]:storage_span[0]])
                and not re.search(r"\b(?:rtx|gtx|radeon|geforce|graphics|gpu|vram)\b[^|,;]*$",
                                  text[max(0, ram_span[0] - 60):ram_span[0]], re.I)
                and not re.match(r"\s*(?:gddr\d\w*|vram|graphics|gpu)\b", text[storage_span[1]:], re.I)):
            values["ram_gb"].append(ram)
            values["storage_gb"].append(storage)
            consumed.append((ram_span[0], storage_span[1]))
    # Explicit storage abbreviations on laptop titles (e.g. "16GB 512SSD").
    # Infer the preceding RAM only for an adjacent conventional memory/storage
    # pair; never infer RAM from a lone amount or a graphics-memory phrase.
    compact_storage = []
    for match in re.finditer(r"\b(\d+)\s*(ssd|hdd)\b", text, re.I):
        if not 32 <= int(match[1]) <= 65536:
            continue
        values["storage_gb"].append(int(match[1]))
        values["storage_type"].append(match[2].upper())
        consumed.append(match.span())
        compact_storage.append(match)
    if not handset:
        for amount, span in unlabeled:
            if not 1 <= amount <= 256:
                continue
            for storage in compact_storage:
                between = text[span[1]:storage.start()]
                before = text[max(0, span[0] - 60):span[0]]
                gpu_context = re.search(
                    r"\b(?:rtx|gtx|radeon|geforce|graphics|gpu|vram)\b[^|,;]*$",
                    before, re.I,
                )
                if span[1] <= storage.start() and re.fullmatch(r"[\s,|/]*", between) and not gpu_context:
                    values["ram_gb"].append(amount)
                    consumed.append(span)
                    break
    if handset and unlabeled:
        values["storage_gb"].extend(amount for amount, _ in unlabeled)
        consumed.extend(span for _, span in unlabeled)
    # Query shorthand is not evidence for a retailer listing's specifications.
    if shopper and laptop and len(unlabeled) == 1 and not labeled and not consumed:
        amount, span = unlabeled[0]
        before, after = text[:span[0]], text[span[1]:]
        graphics = re.search(r"\b(?:gddr\d\w*|vram|graphics|gpu)\b", text, re.I)
        adjacent_gpu = re.match(r"\s*(?:rtx|gtx|radeon|geforce)\b", after, re.I)
        gpu_before = re.search(r"\b(?:rtx|gtx|radeon|geforce)\b", before, re.I)
        pair_fragment = re.search(r"\d\s*[/+]\s*$", before)
        if not graphics and not adjacent_gpu and not pair_fragment:
            field = None
            if amount in (4, 8, 12, 16, 24, 32, 48, 64, 96) and (not gpu_before or amount >= 16):
                field = "ram_gb"
            elif amount in (128, 256, 512, 1024, 2048, 4096, 8192):
                field = "storage_gb"
            if field:
                values[field].append(amount)
                consumed.append(span)
                warnings.append(f"Interpreted unlabeled {text[span[0]:span[1]]} as {'RAM' if field == 'ram_gb' else 'storage'}; add a label to clarify.")
    result = {}
    for field, options in values.items():
        distinct = set(options)
        result[field] = options[0] if len(distinct) == 1 else None
        if len(distinct) > 1:
            warnings.append(f"Conflicting {field} values; no value was assumed.")
    remainder = list(text)
    for start, end in consumed:
        remainder[start:end] = " " * (end - start)
    return result, "".join(remainder), warnings
