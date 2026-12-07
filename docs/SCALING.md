# Scaling

## Built today

- Stateless FastAPI workers and JWT authentication
- PostgreSQL row locking for cost-centre budget changes
- Pagination for list endpoints
- Filter-before-vector retrieval
- HNSW/GIN database indexes
- In-process AI rate limiting per worker

## Planned

- Redis for shared rate limits and distributed caching
- Background workers for reminders and document ingestion
- Read replicas for reporting and audit views
- External embedding/LLM monitoring and provider fallback
- Connection and worker autoscaling behind a load balancer
