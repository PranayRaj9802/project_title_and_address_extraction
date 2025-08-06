from fastapi import FastAPI
from utils.logger import setup_logger  # local logger
from api.routes import router

logger = setup_logger(__name__)

app = FastAPI(title="Project Title and Address Detection Service")
app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8082)