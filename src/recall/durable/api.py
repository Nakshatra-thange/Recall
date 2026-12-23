"""Mount behind identity middleware. No unauthenticated development bypass."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from recall.durable.service import Service
from recall.durable.storage import Data


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow_id: str = ""
    argument: str = ""
    version: int | None = None


def router(service: Service) -> APIRouter:
    routes = APIRouter()

    @routes.post("/workflows/{operation}")
    async def operate(operation: str, body: RequestBody, request: Request) -> Data:
        user = getattr(request.state, "user_id", None)
        session = getattr(request.state, "session_id", None)
        if not user or not session:
            raise HTTPException(401)
        try:
            return await service.call(
                user,
                operation,
                body.workflow_id,
                body.argument,
                version=body.version,
                session=session,
            )
        except PermissionError as exc:
            raise HTTPException(403) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    return routes
