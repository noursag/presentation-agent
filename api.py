import os
import io
import base64
import contextlib
import traceback

from fastapi import FastAPI, Header, HTTPException, Depends
from pydantic import BaseModel
import uvicorn

from agent import run_agent

app = FastAPI(title="Presentation Agent API")

OUTPUT_PATH = "output/presentation.pptx"
API_KEY = os.environ.get("AGENT_API_KEY")


def verify_api_key(x_api_key: str = Header(None)):
    if not API_KEY:
        # No key configured on the server side — fail loudly rather than
        # silently allowing unauthenticated access.
        raise HTTPException(status_code=500, detail="Server has no AGENT_API_KEY configured.")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


class GenerateRequest(BaseModel):
    topic: str
    num_slides: int = 6


class GenerateResponse(BaseModel):
    success: bool
    filename: str | None = None
    file_base64: str | None = None
    log: str
    error: str | None = None


@app.get("/health")
def health():
    """Simple endpoint for the n8n node to confirm the service is reachable
    before attempting a real generation call."""
    return {"status": "ok"}


@app.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest, _: None = Depends(verify_api_key)):
    log_buffer = io.StringIO()

    try:
        with contextlib.redirect_stdout(log_buffer):
            run_agent(req.topic, req.num_slides)

        if not os.path.exists(OUTPUT_PATH):
            return GenerateResponse(
                success=False,
                log=log_buffer.getvalue(),
                error=f"Agent finished but no file was found at {OUTPUT_PATH}",
            )

        with open(OUTPUT_PATH, "rb") as f:
            file_bytes = f.read()

        return GenerateResponse(
            success=True,
            filename="presentation.pptx",
            file_base64=base64.b64encode(file_bytes).decode("utf-8"),
            log=log_buffer.getvalue(),
        )

    except Exception:
        return GenerateResponse(
            success=False,
            log=log_buffer.getvalue(),
            error=traceback.format_exc(),
        )


if __name__ == "__main__":
    # 0.0.0.0 (not 127.0.0.1) so this is reachable from inside Docker
    # containers via host.docker.internal, not just from this machine.
    uvicorn.run(app, host="0.0.0.0", port=8500)