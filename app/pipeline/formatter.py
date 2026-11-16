from typing import Optional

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
