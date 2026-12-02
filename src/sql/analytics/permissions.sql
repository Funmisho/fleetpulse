GRANT USAGE ON SCHEMA analytics TO fleet_dashboard;

GRANT SELECT ON ALL TABLES IN SCHEMA analytics
TO fleet_dashboard;

ALTER DEFAULT PRIVILEGES FOR ROLE fleet_writer
IN SCHEMA analytics
GRANT SELECT ON TABLES TO fleet_dashboard;