import json
import os
import time
import psycopg2
import redis

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "fanfest")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")


#this creates connection to postgres database
def get_db_connection():
    return psycopg2.connect(
        host=POSTGRES_HOST,
        user=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        database=POSTGRES_DB
    )

def process_queue():
    print("Starting processor...")
    r = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)
    while True:   
            try:
                #should pull message out of the redis queue
                result = r.brpop("reservation_queue")

                queue_name, raw_message = result
                
                
                try:
                     message = json.loads(raw_message)
                except json.JSONDecodeError as json_err:
                     print(f"Error encountered loading message: {json_err}")
                     continue
               
                request_id = message.get("request_id")
                event_id = message.get("event_id")
                attendee_id = message.get("attendee_id")

                print(f"Processing request for {request_id} for event {event_id} for attendee {attendee_id}")
                conn = get_db_connection()
                cur = conn.cursor()

                try:
                    #Checks the capacity of the event 
                    cur.execute(
                         "SELECT capacity, (SELECT COUNT(*) FROM reservations WHERE event_id = %s AND reservation_status = 'confirmed') FROM events WHERE event_id = %s FOR UPDATE",
                         (event_id, event_id)
                    )
                    event_data=cur.fetchone()

                    if not event_data:
                         print(f"rejected {request_id} for event {event_id} as event does not exist")
                         conn.rollback #included this because database will break and become out of date again
                         continue
                    capacity,current_count = event_data

                    #pulls status of events to make sure the attendee is not already attending event
                    cur.execute(
                         "SELECT reservation_status FROM reservations WHERE event_id = %s AND attendee_id = %s",
                         (event_id, attendee_id)
                    )
                    existing = cur.fetchone()

                    if existing and existing[0] == 'confirmed':
                         print(f"Duplicate request {request_id}: Attendee {attendee_id} already booked {event_id}.")
                         conn.rollback()
                         continue

                    #Enforces the actual capacity limit
                    if current_count >= capacity:
                         print(f"Capcity for {event_id} has been reached, no more reservations can be requested at this time {current_count} / {capacity}")
                         conn.commit()
                         continue

                    cur.execute(
                         "INSERT INTO reservations (event_id, attendee_id, reservation_status) VALUES(%s, %s, 'confirmed')",
                         (event_id, attendee_id)
                    )
                    conn.commit()
                    print(f"Successful reservation confirmed for {event_id} create by {attendee_id}. Request ID: {request_id}")

                except Exception as db_err:
                     #In case of error in database process, rollback the data, otherwise similar issue will occur when not rollingback rejected request
                     conn.rollback()
                     print(f"Database error when processing request: {request_id}: {db_err}")
                finally:
                     cur.close()
                     conn.close()
            except Exception as e:
                 print(f"Error reading from Redis queue: {e}")
                 time.sleep(2)
                    

#should apparently help when creating the containers in the compose file, creates a brief pause
if __name__ == "__main__":
    time.sleep(3)
    process_queue()