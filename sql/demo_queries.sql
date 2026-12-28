SELECT t.name, a.visit_date, a.slot, c.name AS customer, v.status
FROM assignments a JOIN technicians t ON t.id=a.technician_id
JOIN visits v ON v.id=a.visit_id JOIN customers c ON c.id=v.customer_id
WHERE a.visit_date=CURRENT_DATE+1 AND a.active ORDER BY t.name,a.slot;
-- Mongo shell: db.agent_runs.find({"decision.type":"human_handoff"})
