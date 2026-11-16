from pathlib import Path
from typing import Optional, Union
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.config import config
from app.web.routes import router

def create_app(db_path: Optional[Union[str, Path]] = None) -> FastAPI:
    """Create and configure the FastAPI web dashboard application."""
    app = FastAPI(
        title="DealBot Local Dashboard",
        description="Local web dashboard for DealBot",
        version="1.5.0",
    )

    # Store db_path on app state for dynamic route access
    app.state.db_path = Path(db_path) if db_path else config.db_path

    # Mount static assets
    static_dir = Path(__file__).parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # Include routes
    app.include_router(router)

    return app

# Default app instance for uvicorn
app = create_app()
