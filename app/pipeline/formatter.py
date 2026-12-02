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
