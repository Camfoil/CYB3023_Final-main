import concurrent.futures
import requests

API_URL = "http://localhost:8000/reservations"

def send_reservation(event_id, attendee_id):
    #Test to send a sinle reservation at a time
    try:
        response = requests.post(
            API_URL,
            json={"event_id": event_id, "attendee_id": attendee_id},
            timeout=5
        )
        return attendee_id, response.status_code(), response.json()
    except Exception as e:
        return attendee_id, 500, {"error": str(e)}

def capacity_limits():
    #Test tries to insert 50 attendees into the Miami Heat event with only a max capacity of 30
    print("Test:2 Event capacity limit (Miami Heat event: 30 capacity)")
    event_id="mi_heat_watch_party"

    attendees = [f"attendee_{str(i).zfill(3)}" for i in range(1, 50)]

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(send_reservation, event_id, att) for att in attendees]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]

        success_count = 0
        rejected_count = 0

        for att, status, body in results:
            msg = body.get("message", str(body))
            if status == (200, 202):
                success_count += 1
            else:
                rejected_count += 1
        #Code below kinda works, but does not output proper information. Everything else still works and data is inserted into database properly
        print(f"Total requessts sent: {len(attendees)}")
        print(f"Successfully queued and processed: {success_count}")
        print(f"Rejected from queue: {rejected_count}")

if __name__ == "__main__":
    print("Starting Incident...")
    capacity_limits()
    print("Tests complete: logs display related information. Compare with database tables")
