import json
import uuid
from datetime import datetime,timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import redis

app = FastAPI(title="Campus Fan Fest API", version="1.0.0")

redis_client = redis.Redis(host="redis", port=6379, decode_responses=True)

#class for reservation ids. Haven't worked too much with classes, so this may be rough
class ReservationInput(BaseModel):
    event_id: str
    attendee_id: str

@app.post("/reservations", status_code=202)
async def create_reservation(payload: ReservationInput):
    #generates a request that helps track logs correlation
    request_id = str(uuid.uuid4())
    client_timestamp = datetime.now(timezone.utc).isoformat()

    message={
        "request_id": request_id,
        "event_id": payload.event_id,
        "attendee_id": payload.attendee_id,
        "client_timestamp": client_timestamp

    }

    try:
        #pushes message info to the redis_client
        redis_client.lpush("reservation_queue", json.dumps(message))
    except Exception as e:
        #should raise an exception if the reservation request can t be queued
        raise HTTPException(
            status_code=500,
            detail=f"Failed to queue reservation request: {str(e)}"
        )
    #returns the required request ID info to the user
    return {
        "request_id": request_id,
        "status": "pending",
        "message": "Reservation request accepted and queued for processing."
    }
