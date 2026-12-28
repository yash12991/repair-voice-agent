INSERT INTO customers(name,phone) SELECT 'Mock Customer ' || n, 'mock-' || n FROM generate_series(1,14) n;
INSERT INTO technicians(name) VALUES ('Technician A'), ('Technician B'), ('Technician C');
INSERT INTO visits(customer_id,visit_date) SELECT n, CURRENT_DATE + 1 FROM generate_series(1,10) n;
INSERT INTO assignments(visit_id,technician_id,visit_date,slot) SELECT n, ((n-1)%3)+1, CURRENT_DATE+1, (ARRAY['09:00','11:00','14:00','16:00'])[((n-1)/3)+1] FROM generate_series(1,10) n;
INSERT INTO waiting_list(customer_id) SELECT n FROM generate_series(11,14) n;
