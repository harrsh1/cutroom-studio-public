# Implementation ledger

Single-owner studio, with separate workspaces per authorized professional account. PostgreSQL is authoritative; the broker only delivers wake-ups. Each worker executes one stage under a database lock. The immutable combination of render digest and caption binds QA and approvals. Provider failures are visible and never interpreted as approval.

Build checklist: schema and migrations → authentication and account confirmation → stage harness → reference analysis → research and creative → asset production → timeline and render → QA and correction → approvals and publication → scheduler → observations and experiments → deployment tests. See `REPORT.md` for verification results.
