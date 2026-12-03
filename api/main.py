import json
import uuid
from datetime import datetime,timezone
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
import redis
import os


REDIS_HOST = os.getenv("REDIS_HOST", "redis")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "fanfest")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

#Wanted to try FastAPI as the endpoint, also provides interesting web interface
app = FastAPI(title="Campus Fan Fest API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")
redis_client = redis.Redis(host="redis", port=6379, decode_responses=True)

#class for reservation ids. Haven't worked too much with classes, so this may be rough
class ReservationInput(BaseModel):
    event_id: str
    attendee_id: str

def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        database=POSTGRES_DB
    )

@app.get("/events")
def get_events():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT event_id, capacity FROM events;")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [{"event_id": row[0], "capacity": row[1]} for row in rows]

#used to help with the semi-live tracker in the index.html file
@app.get("/events/status")
def get_events_status():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT e.event_id, e.capacity,
            (SELECT COUNT(*) FROM reservations r WHERE r.event_id = e.event_id AND r.reservation_status = 'confirmed') as confirmed_count
        FROM events e;
    """)
    rows  = cur.fetchall()
    cur.close()
    conn.close()

    return [
        {
            "event_id": row[0],
            "capacity": row[1],
            "confirmed_count": row[2],
            "available_seats": row[1] - row[2],
        }
        for row in rows

    ]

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
