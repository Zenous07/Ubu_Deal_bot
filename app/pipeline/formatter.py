import re
from typing import Dict, Iterable, Optional

def format_deal_message(
    affiliate_url: str,
    product_name: Optional[str] = None,
    price: Optional[str] = None,
    original_price: Optional[str] = None,
) -> str:
    """
    Construct output message according to PRD Section 7:
    {product_name}
    {price}  ~~{original_price}~~
    🛒 Buy now → {affiliate_url}
    """
    lines = []

    # Product Name
    title = product_name.strip() if product_name and product_name.strip() else "Special Deal"
    lines.append(title)

    # Price Line
    if price and original_price:
        lines.append(f"{price}  ~~{original_price}~~")
    elif price:
        lines.append(f"{price}")
    elif original_price:
        lines.append(f"~~{original_price}~~")

    # Link line
    lines.append(f"🛒 Buy now → {affiliate_url.strip()}")

    return "\n".join(lines)


def format_multi_deal_message(
    raw_text: str,
    url_replacements: Dict[str, str],
    unsupported_urls: Optional[Iterable[str]] = None,
) -> str:
    """
    Format a multi-link / multi-section deal message by replacing all supported URLs
    with their affiliate-tagged equivalents in-place, preserving section headers and
    variant labels (e.g., Men :, Women :), and stripping unsupported URLs.
    """
    unsupported_set = set(unsupported_urls or [])
    all_known_urls = sorted(
        set(url_replacements.keys()) | unsupported_set,
        key=len,
        reverse=True,
    )
    url_pattern = (
        re.compile("|".join(re.escape(u) for u in all_known_urls))
        if all_known_urls
        else None
    )

    output_lines = []
    for raw_line in raw_text.splitlines():
        stripped_line = raw_line.strip()
        if not stripped_line:
            output_lines.append("")
            continue

        # Check if this line is a standalone supported URL
        if stripped_line in url_replacements:
            output_lines.append(f"🛒 Buy now → {url_replacements[stripped_line]}")
            continue

        # Check if this line is a standalone unsupported URL
        if stripped_line in unsupported_set:
            continue

        if url_pattern:
            had_unsupported = any(u in raw_line for u in unsupported_set)
            replaced_line = url_pattern.sub(
                lambda m: url_replacements.get(m.group(0), ""),
                raw_line,
            )
            # Clean up trailing/excess whitespace on the line
            cleaned_line = re.sub(r'\s{2,}', ' ', replaced_line).strip()
            if had_unsupported:
                # If removing an unsupported URL left only a label or punctuation, drop the line
                has_supported = any(tagged in cleaned_line for tagged in url_replacements.values())
                if not has_supported and (
                    not cleaned_line
                    or re.fullmatch(r'[\w\s]{0,25}[:\-–—|•]?', cleaned_line)
                ):
                    continue
            output_lines.append(cleaned_line)
        else:
            output_lines.append(stripped_line)

    result = "\n".join(output_lines).strip()
    # Collapse 3+ consecutive newlines to a single blank line
    result = re.sub(r'\n{3,}', '\n\n', result)
    return result


TELEGRAM_CAPTION_MAX_LENGTH = 1024
_URL_RE = re.compile(r"https?://\S+")


def _tg_len(text: str) -> int:
    """Return length in UTF-16 code units, matching Telegram's caption limit."""
    return len(text.encode("utf-16-le")) // 2


def _truncate_to_tg_len(text: str, max_tg_len: int, suffix: str = "...") -> str:
    """Truncate text so its UTF-16 length is at most max_tg_len."""
    if _tg_len(text) <= max_tg_len:
        return text
    if max_tg_len <= 0:
        return ""
    suffix_len = _tg_len(suffix)
    use_suffix = max_tg_len > suffix_len
    target = max_tg_len - suffix_len if use_suffix else max_tg_len

    out = []
    cur = 0
    for ch in text:
        ch_len = _tg_len(ch)
        if cur + ch_len > target:
            break
        out.append(ch)
        cur += ch_len

    truncated = "".join(out)
    return (truncated.rstrip() + suffix) if use_suffix else truncated


def trim_caption(text: str, max_length: int = TELEGRAM_CAPTION_MAX_LENGTH) -> str:
    """
    Trim a Telegram media caption to fit within max_length (default 1024),
    keeping URLs/links as first priority.
    """
    if not text or _tg_len(text) <= max_length:
        return text

    lines = text.splitlines()
    url_indices = [i for i, line in enumerate(lines) if _URL_RE.search(line)]

    if not url_indices:
        return _truncate_to_tg_len(text, max_length)

    url_lines = [lines[i] for i in url_indices]
    url_block = "\n".join(url_lines)

    # If the URL lines alone exceed max_length, compact them to their URLs
    if _tg_len(url_block) > max_length:
        compacted = [" ".join(_URL_RE.findall(line)) for line in url_lines]
        kept = []
        used = 0
        for item in compacted:
            sep = 1 if kept else 0
            item_len = _tg_len(item)
            if used + sep + item_len <= max_length:
                kept.append(item)
                used += sep + item_len
            elif not kept:
                kept.append(_truncate_to_tg_len(item, max_length))
                break
            else:
                break
        return "\n".join(kept)

    remaining = max_length - _tg_len(url_block)
    url_index_set = set(url_indices)
    output_lines = []

    for i, line in enumerate(lines):
        if i in url_index_set:
            output_lines.append(line)
            continue

        if remaining <= 0:
            continue

        if not line:
            if remaining >= 1 and output_lines and output_lines[-1] != "":
                output_lines.append("")
                remaining -= 1
            continue

        cost = _tg_len(line) + 1  # +1 for the newline separating this line
        if cost <= remaining:
            output_lines.append(line)
            remaining -= cost
        else:
            if remaining > 4:
                output_lines.append(_truncate_to_tg_len(line, remaining - 1))
            remaining = 0

    result = "\n".join(output_lines).strip()
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result
