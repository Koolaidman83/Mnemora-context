
# Mnemora Gateway V4

Local authenticated HTTP interface on port 8795.

Remote access uses an SSH tunnel to the coordinator.

## Endpoints

- GET /health
- GET /status
- POST /contribute
- POST /search
- POST /agent/register
- POST /task/acquire
- POST /task/finish

All endpoints except health require a bearer token.

Remote contributions always enter pending review.

Human approval and task submission remain local CLI operations.

Search requires an explicit domain and returns only approved
public claims.

Task execution is performed by the worker, not the gateway.
Results are stored as unverified task output.

The shared token is for trusted fleet members only.
Per-agent authentication and authorization remain future work.
