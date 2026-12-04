-- schema for fan fest

-- decided to use varchar for id instead of int, makes it more clear than just "event=1"

CREATE TABLE events (
    event_id VARCHAR(50) PRIMARY KEY NOT NULL,
    event_name VARCHAR(255) NOT NULL,
    capacity int NOT NULL,
    location VARCHAR(255) NOT NULL
);

CREATE TABLE attendees (
    attendee_id VARCHAR(50) PRIMARY KEY NOT NULL,
    attendee_full VARCHAR(255) NOT NULL

);

CREATE TABLE reservations (
    reservation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY NOT NULL, --made auto incrementing so I don't have to manually add reservation ID
    event_id VARCHAR(50) REFERENCES events(event_id),
    attendee_id VARCHAR(50) REFERENCES attendees(attendee_id),
    reservation_status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT unqiue_attendee_per_event UNIQUE (event_id, attendee_id)
);


CREATE TABLE IF NOT EXISTS venue_changes (
    change_id VARCHAR(50) PRIMARY KEY,
    event_id VARCHAR(50) NOT NULL REFERENCES events(event_id),
    previous_venue VARCHAR(255),
    new_venue VARCHAR(255) NOT NULL,
    version INT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP

);

CREATE TABLE IF NOT EXISTS delivery_logs (
    delivery_id SERIAL PRIMARY KEY,
    change_id VARCHAR(50) REFERENCES venue_changes(change_id),
    attendee_id VARCHAR(50) NOT NULL REFERENCES attendees(attendee_id),
    status VARCHAR(20) DEFAULT 'pending',
    delivered_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT unique_change_attendee UNIQUE (change_id, attendee_id)

);