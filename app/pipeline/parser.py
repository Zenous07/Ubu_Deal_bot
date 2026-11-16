import re
from typing import Optional, Tuple, Dict, Any
from bs4 import BeautifulSoup

# Regex patterns for price matching
PRICE_PATTERN = re.compile(r'(?:₹|Rs\.?|INR)\s*([0-9]+(?:,[0-9]+)*)', re.IGNORECASE)
MRP_PATTERN = re.compile(
    r'(?:MRP|M\.R\.P|was|Was|Original Price|MRP\s*:?)\s*(?:₹|Rs\.?|INR)?\s*([0-9]+(?:,[0-9]+)*)',
    re.IGNORECASE,
)
STRIKETHROUGH_PATTERN = re.compile(
    r'~~(?:₹|Rs\.?|INR)?\s*([0-9]+(?:,[0-9]+)*)~~',
    re.IGNORECASE,
)

def _format_rupee(amount_str: str) -> str:
    """Format string digits as standard ₹ amount with Indian thousands commas."""
    digits = amount_str.replace(",", "").strip()
    if not digits.isdigit():
        return f"₹{amount_str}"
    val = int(digits)
    formatted_num = f"{val:,}"
    return f"₹{formatted_num}"

def extract_product_name(text: str) -> Optional[str]:
    """
    Extract product name from message text according to PRD Stage 6:
    First non-empty line that is not a URL and does not begin with ₹ or Rs.
    """
    if not text:
        return None

    lines = text.strip().splitlines()
    for line in lines:
        cleaned = line.strip()
        if not cleaned:
            continue
        # Skip pure URLs
        if re.match(r'^https?://', cleaned, re.IGNORECASE):
            continue
        # Skip price-leading lines
        if re.match(r'^(?:₹|Rs\.?|INR|MRP|was)\b', cleaned, re.IGNORECASE):
            continue
        # Skip emoji-only or short social call-to-actions if not the product
        if cleaned.startswith("🛒") and "buy" in cleaned.lower():
            continue
        # Clean markdown wrappers like bold/italic if entire line is wrapped
        cleaned = re.sub(r'^\*+|\*+$|^_+|_+$', '', cleaned).strip()
        if cleaned:
            return cleaned

    return None

def extract_prices(text: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Extract (discounted_price, original_mrp) from message text.
    - Discounted price: first ₹ amount.
    - Original MRP: amount after MRP/was/M.R.P, in ~~strikethrough~~, or the second ₹ amount.
    """
    if not text:
        return None, None

    # 1. Look for explicit MRP / strikethrough price
    explicit_mrp = None
    strike_match = STRIKETHROUGH_PATTERN.search(text)
    if strike_match:
        explicit_mrp = _format_rupee(strike_match.group(1))
    else:
        mrp_match = MRP_PATTERN.search(text)
        if mrp_match:
            explicit_mrp = _format_rupee(mrp_match.group(1))

    # 2. Look for all rupee amounts
    all_prices = []
    for match in PRICE_PATTERN.finditer(text):
        raw_val = match.group(1)
        formatted = _format_rupee(raw_val)
        all_prices.append(formatted)

    discounted_price = None
    original_price = explicit_mrp

    if all_prices:
        discounted_price = all_prices[0]
        # If no explicit MRP yet and there's a second price, use it as MRP
        if not original_price and len(all_prices) > 1:
            if all_prices[1] != discounted_price:
                original_price = all_prices[1]

    return discounted_price, original_price

def parse_product_details(text: str) -> Dict[str, Optional[str]]:
    """Parse product name, price, and original price from message text."""
    prod_name = extract_product_name(text)
    price, original_price = extract_prices(text)
    return {
        "product_name": prod_name,
        "price": price,
        "original_price": original_price,
    }

def parse_html_fallback(html_content: str) -> Dict[str, Optional[str]]:
    """Fallback parser using BeautifulSoup4 if message text lacks details."""
    result = {"product_name": None, "price": None, "original_price": None}
    if not html_content:
        return result

    soup = BeautifulSoup(html_content, "html.parser")
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        result["product_name"] = og_title["content"].strip()
    elif soup.title and soup.title.string:
        result["product_name"] = soup.title.string.strip()

    return result
