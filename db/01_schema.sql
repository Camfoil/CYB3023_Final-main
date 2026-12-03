-- schema for fan fest

-- decided to use varchar for id instead of int, makes it more "memorable" to a degree for me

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
