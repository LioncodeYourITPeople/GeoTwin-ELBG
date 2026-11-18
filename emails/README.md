# emails

GeoTwin-specific wiring for the portable [`vendor/messaging/`](../../vendor/messaging/) package.

| Module | Role |
|--------|------|
| `keycloak.py` | `KeycloakRecipientResolver` + audience builder |
| `notifications.py` | `UserNotification` → `EmailDeliveryRequest`, `schedule_notification_emails()` |
| `wiring.py` | Registers resolver, composer, and Procrastinate defer hook |

Import as `emails` (not top-level `email`, which would shadow Python’s stdlib `email` package on `PYTHONPATH`).

Other products can fork this tree or replace it while reusing `vendor/messaging/` unchanged.