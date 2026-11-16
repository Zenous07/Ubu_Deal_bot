from typing import Optional, Union
from pathlib import Path
from app.database import get_config_value, check_duplicate_deal

def is_duplicate_deal(
    affiliate_url: str,
    db_path: Optional[Union[str, Path]] = None,
    test_db: Optional[Union[str, Path]] = None,
) -> bool:
    """
    Check if a deal with the same affiliate URL was posted within the configured duplicate window.
    Window is read from config (default: 24 hours). Setting window to 0 disables checking.
    """
    if not affiliate_url:
        return False

    raw_window = get_config_value("duplicate_window_hours", db_path=db_path, test_db=test_db, default="24")
    try:
        window_hours = int(raw_window)
    except (ValueError, TypeError):
        window_hours = 24

    if window_hours <= 0:
        return False

    return check_duplicate_deal(affiliate_url=affiliate_url, hours=window_hours, db_path=db_path, test_db=test_db)
