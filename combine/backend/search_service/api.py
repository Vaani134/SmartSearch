from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import time

class SearchRequest(BaseModel):
    query: str
    limit: Optional[int] = 50

class SearchServiceAPI:
    def __init__(self, engine_orchestrator: Any):
        self.app = FastAPI(title="Hybrid Product Search Service")
        self.orchestrator = engine_orchestrator
        
        # Add CORS
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        self.setup_routes()

    def setup_routes(self):
        @self.app.get("/health")
        async def health():
            return {
                "status": "ok", 
                "engine_ready": self.orchestrator.is_ready(),
                "records_indexed": self.orchestrator.get_record_count()
            }

        @self.app.post("/search")
        async def search(request: SearchRequest):
            if not self.orchestrator.is_ready():
                raise HTTPException(status_code=503, detail="Search engine is initializing")
            
            start_time = time.time()
            results = self.orchestrator.search(request.query, limit=request.limit)
            execution_time = (time.time() - start_time) * 1000 # to ms
            
            return {
                "query": request.query,
                "execution_time_ms": round(execution_time, 2),
                **results # results dictionary contains high_priority, medium_priority, low_priority
            }

        @self.app.post("/reindex")
        async def reindex():
            try:
                self.orchestrator.reindex()
                return {"status": "success", "message": "Search engine reindexed successfully"}
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))

    def get_app(self):
        return self.app
