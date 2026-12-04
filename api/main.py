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

class CancellationInput(BaseModel):
    reservation_id: str
    attendee_id: str

class VenueChangeInput(BaseModel):
    new_venue: str


@app.post("/cancellations", status_code=202)
async def request_cancellation(payload: CancellationInput):
    request_id = str(uuid.uuid4())
    client_timestamp = datetime.now(timezone.utc).isoformat()

    message = {
        "request_id": request_id,
        "reservation_id": payload.reservation_id,
        "attendee_id": payload.attendee_id,
        "client_timestamp": client_timestamp

    }

    try:
        redis_client.lpush("cancellation_queue", json.dumps(message))
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to queue cancelalation request: {str(e)}"
        )
    return {
        "request_id": request_id,
        "status": "pending cancellation",
        "message": "Cancellation request accepted and queued for processing"
    }

def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        database=POSTGRES_DB
    )


@app.put("/events/{event_id}/venue", status_code=202)
async def update_event_venue(event_id: str, payload: VenueChangeInput):
    conn = get_db_connection()
    cur = conn.cursor()

    try:
        cur.execute("BEGIN;")

        #Pulls current venue fr a specified event
        cur.execute("SELECT venue FROM events WHERE event_id = %s FOR UPDATE;", (event_id,))
        event_row = cur.fetchone()
        if not event_row:
            raise HTTPException(status_code=404, detail="Event not Found")

        previous_venue = event_row[0]
        new_venue = payload.new_venue

        #Should pull the venue version number.
        cur.execute("SELECT COALESCE(MAX(version), 0) + 1 FROM venue_changes WHERE event_id = %s;", (event_id,))

        version = cur.fetchone() 
        change_id = f"{event_id}-v{version}-{str(uuid.uuid4())[:8]}"

        cur.execute("""
            INSERT INTO venue_changes (change_id, event_id, previous_venue, new_venue, version)
            VALUES (%s, %s, %s, %s, %s);

        """, (change_id, event_id, previous_venue, new_venue, version))
       
        #Updates the venue
        cur.execute("UPDATE events SET venue = %s WHERE event_id = %s;", (new_venue, event_id))

        #Identifies only the confirmed attendees

        cur.execute("""
            SELECT attendee_id FROM reservations
            WHERE event_id = %s AND reservation_status = 'confirmed';
        """, (event_id,))
        confirmed_attendees = cur.fetchall()

        for attendee in confirmed_attendees:
            attendee_id = attendee[0]

            task = {
                "change_id": change_id,
                "event_id": event_id,
                "attendee_id": attendee_id,
                "new_venue": new_venue,
                "version": version
            }
            redis_client.lpush("notification_queue", json.dumps(task))

        conn.commit()
        return {
            "change_id": change_id,
            "event_id": event_id,
            "new_venue": new_venue,
            "version": version,
            "recipients_queued": len(confirmed_attendees)
        }
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        cur.close()
        conn.close()





@app.get("/reservations/active")
def get_active_reservations():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT reservation_id, event_id, attendee_id, reservation_status
        FROM reservations
        WHERE reservation_status = 'confirmed';
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()

    return [
        {
            "reservation_id": row[0],
            "event_id": row[1],
            "attendee_id": row[2],
            "status": row[3]

        }
        for row in rows
    ]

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
