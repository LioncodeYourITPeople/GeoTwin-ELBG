# EDC / MVD overlay

GeoTwin keeps **REST + ODRL grants** as the governance source of truth. Optional
**Eclipse Dataspace Connector** management endpoints federate assets and record
contract agreements for WP4 (T4.6 / T4.9).

## Local development (overlay on one host)

1. Start core stack: `make infra.up` (or existing compose workflow).
2. Start EDC management stubs (two participants):

   ```bash
   make edc.up
   ```

3. Configure `.env` for the API container (or host `uvicorn`):

   | Variable | Example (Nestos-side dev) |
   |----------|---------------------------|
   | `EDC_ENABLED` | `true` |
   | `EDC_PARTICIPANT_ID` | `nestos` |
   | `EDC_MANAGEMENT_URL` | `http://localhost:19181` |
   | `EDC_PROTOCOL_URL` | `http://localhost:19181` (stub) |
   | `EDC_PEER_PARTICIPANT_ID` | `sandanski` |
   | `EDC_PEER_PROTOCOL_URL` | `http://localhost:29181` |
   | `EDC_TRANSFER_JWT_SECRET` | long random string |
   | `EDC_REQUIRED` | `false` |
   | `API_PUBLIC_URL` | `http://localhost:8000` |

4. Bootstrap catalog assets + contract definitions:

   ```bash
   make edc.bootstrap
   ```

5. Cross-border demo: complete REST share workflow, then optionally:

   ```bash
   make edc.negotiate-dev
   ```

## Production pilots (one connector per VM)

| VM | `EDC_PARTICIPANT_ID` | Management URL |
|----|----------------------|----------------|
| Nestos | `nestos` | pilot-local connector management |
| Sandanski | `sandanski` | pilot-local connector management |

Set `EDC_PEER_*` to the **other** pilot's DSP/protocol base URL. Set
`EDC_REQUIRED=true` so grant approval fails if the bridge cannot sync.

## Eclipse Minimum Viable Dataspace (MVD)

For grant-aligned DSP federation, deploy connectors from MVD instead of the
local stubs:

- Repository: https://github.com/eclipse-edc/MinimumViableDataspace
- **Pinned release for GeoTwin docs:** `0.10.0` (update intentionally when upgrading `sharing/edc/client.py`).

Suggested workflow:

```bash
git clone --depth 1 --branch 0.10.0 https://github.com/eclipse-edc/MinimumViableDataspace.git /tmp/mvd
# Follow MVD README for credentials and participant DIDs.
# Point EDC_MANAGEMENT_URL / EDC_PROTOCOL_URL at the MVD controlplane for your pilot.
# Attach connectors to the GeoTwin Docker network so HttpData baseUrl can reach http://api:8000.
```

HttpData template (bootstrap):

```text
{API_PUBLIC_URL}/api/sharing/datasets/{dataset_id}/distribution/{distribution_id}
```

Pass the grant-scoped transfer JWT via `Authorization: Bearer` (minted on REST approve).

## Makefile targets

| Target | Purpose |
|--------|---------|
| `edc.up` | Start local management stubs |
| `edc.down` | Stop stubs |
| `edc.logs` | Tail stub logs |
| `edc.bootstrap` | Sync municipal assets + contract definitions |
| `edc.negotiate-dev` | Dev helper for consumer-side negotiation smoke |

## Verification

1. `GET /api/platform/status` — `dataspace.mode` is `edc` when enabled and management is reachable.
2. Approve a cross-pilot share request — grant rows include `edc_agreement_id` when sync succeeds.
3. `GET` protected distribution with transfer JWT — same payload as user JWT path.