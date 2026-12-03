import uvicorn

from app.config import settings

uvicorn.run("app.main:app", host="127.0.0.1", port=settings.app_port)
