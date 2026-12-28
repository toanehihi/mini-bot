import logging

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ConfigDict

from assistant import ask

logger = logging.getLogger(__name__)
app = FastAPI(title="MiniBot API", version="0.1.0")


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=4000)


class AskResponse(BaseModel):
    answer: str
    sources: list[str] = Field(max_length=3)


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(payload: AskRequest):

    try:
        return ask(payload.question)
    except (TimeoutError, httpx.TimeoutException):
        logger.warning("Assistant request timed out")
        raise HTTPException(status_code=504, detail="Assistant request timed out. Try again.") from None
    except ValueError:
        logger.error("Assistant configuration or request processing is unavailable")
        raise HTTPException(status_code=503, detail="Assistant is unavailable.") from None
    except Exception as exc:

        logger.error("Assistant request failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Unable to get an assistant response.") from None
