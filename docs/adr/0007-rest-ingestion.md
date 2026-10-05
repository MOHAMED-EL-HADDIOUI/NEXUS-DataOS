# ADR-0007: REST ingestion reuses the CSV registry path

Context: REST sources needed ingestion without a parallel persistence universe.
Decision: `connectors/rest.py` fetches (paginated, bounded, retry-safe) and
validates; API registers into the same uploads registry as CSV (catalog +
validation + audit + provenance identical). SSRF: block metadata/link-local/
multicast/schemes-with-creds; allow loopback/RFC1918 by documented design.
Consequences: one registry to maintain; ingestion threats share CSV mitigations.
