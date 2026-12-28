CREATE TABLE customers (id SERIAL PRIMARY KEY, name TEXT NOT NULL, phone TEXT, landmark TEXT, do_not_call BOOLEAN NOT NULL DEFAULT FALSE);
CREATE TABLE technicians (id SERIAL PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE visits (id SERIAL PRIMARY KEY, customer_id INT NOT NULL REFERENCES customers(id), visit_date DATE NOT NULL, status TEXT NOT NULL DEFAULT 'booked');
CREATE TABLE assignments (id SERIAL PRIMARY KEY, visit_id INT NOT NULL REFERENCES visits(id), technician_id INT NOT NULL REFERENCES technicians(id), visit_date DATE NOT NULL, slot TEXT NOT NULL, active BOOLEAN NOT NULL DEFAULT TRUE);
CREATE UNIQUE INDEX one_active_technician_slot ON assignments(technician_id, visit_date, slot) WHERE active;
CREATE UNIQUE INDEX one_active_visit ON assignments(visit_id) WHERE active;
CREATE TABLE waiting_list (id SERIAL PRIMARY KEY, customer_id INT NOT NULL REFERENCES customers(id), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), status TEXT NOT NULL DEFAULT 'waiting');
CREATE TABLE call_responses (id SERIAL PRIMARY KEY, visit_id INT NOT NULL REFERENCES visits(id), raw_input TEXT, outcome TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
