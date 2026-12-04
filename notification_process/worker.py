import json
import os
import time
import psycopg2
import redis
from datetime import datetime, timezone

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "fanfest")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

redis_client = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)

def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        database=POSTGRES_DB
    )

def process_notifications():
    print("Starting independent notification worker...", flush=True)
    while True:
        try:
            item = redis_client.brpop("notification_queue")
            if not item:
                continue

            #pull info from the json message
            task = json.loads(item[1])
            change_id = task["change_id"]
            attendee_id = task["attendee_id"]
            event_id = task["event_id"]
            new_venue = task["new_venue"]

            conn = get_db_connection()
            cur = conn.cursor()

            try:
                cur.execute("BEGIN;")

                # Check if delivery already exists
                cur.execute("""
                    SELECT status FROM delivery_logs 
                    WHERE change_id = %s AND attendee_id = %s;
                """, (change_id, attendee_id))
                existing = cur.fetchone()

                if existing and existing[0] == 'delivered':
                    print(f"Skipping duplicate notification for {attendee_id} regarding change {change_id}", flush=True)
                    cur.execute("COMMIT;")
                    continue

                # Insert/update delviery log
                cur.execute("""
                    INSERT INTO delivery_logs (change_id, attendee_id, status, delivered_at)
                    VALUES (%s, %s, 'delivered', %s)
                    ON CONFLICT (change_id, attendee_id) 
                    DO UPDATE SET status = 'delivered', delivered_at = EXCLUDED.delivered_at;
                """, (change_id, attendee_id, datetime.now(timezone.utc)))

                conn.commit()
                print(f"[SIMULATED EMAIL] Sent venue update for '{event_id}' to {attendee_id}: New Venue -> {new_venue}", flush=True)

            except Exception as db_err:
                conn.rollback()
                print(f"Database error processing notification for {attendee_id}: {db_err}", flush=True)
            finally:
                cur.close()
                conn.close()

        except Exception as e:
            print(f"Error reading notification queue: {e}", flush=True)
            time.sleep(2)

if __name__ == "__main__":
    time.sleep(3)
    process_notifications()