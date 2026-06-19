#!/usr/bin/env python3
"""Create GeoTwin realm roles and groups in Keycloak."""

from auth.keycloak_admin import main

if __name__ == "__main__":
    raise SystemExit(main())
