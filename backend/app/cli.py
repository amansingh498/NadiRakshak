import argparse
import sys
from datetime import datetime
from typing import cast

from app.db import SessionLocal
from app.models.database import Incident, IncidentStatus, User, UserRole
from app.services.auth import hash_password, validate_password_policy
from app.services.lifecycle import check_sla_breach


def bootstrap_admin(email: str, full_name: str, password: str) -> int:
    """Create an admin user via CLI if one does not already exist."""
    try:
        validate_password_policy(password)
    except ValueError as exc:
        print(f"Password policy error: {exc}", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == email.strip().lower()).first()
        if existing is not None:
            print(f"User with email {email} already exists.", file=sys.stderr)
            return 1

        admin = User(
            email=email.strip().lower(),
            full_name=full_name.strip(),
            hashed_password=hash_password(password),
            role=UserRole.ADMIN.value,
            is_active=True,
            is_approved=True,
            is_demo=False,
        )
        db.add(admin)
        db.commit()
        print(f"Created admin user: {admin.email} (id={admin.id})")
        return 0
    finally:
        db.close()


def check_sla_breaches_job() -> int:
    """Idempotent SLA-breach checker that updates sla_breached on active incidents."""
    db = SessionLocal()
    try:
        active_incidents = (
            db.query(Incident).filter(Incident.status != IncidentStatus.RESOLVED.value).all()
        )
        breached_count = 0
        for inc in active_incidents:
            sla = check_sla_breach(
                str(inc.status),
                cast(datetime, inc.updated_at or inc.reported_at),
                pollution_type=str(inc.pollution_type),
                severity=str(inc.severity),
            )
            is_breached = bool(sla["is_breached"])
            setattr(inc, "sla_breached", is_breached)
            if is_breached:
                breached_count += 1
        db.commit()
        print(
            f"SLA check complete: {breached_count} breached out of {len(active_incidents)} active incidents."
        )
        return 0
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="NadiRakshak administrative CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    admin_parser = subparsers.add_parser("bootstrap-admin", help="Create initial admin user")
    admin_parser.add_argument("--email", required=True)
    admin_parser.add_argument("--name", required=True)
    admin_parser.add_argument("--password", required=True)

    subparsers.add_parser("check-sla", help="Idempotent SLA breach check across active incidents")

    args = parser.parse_args()
    if args.command == "bootstrap-admin":
        return bootstrap_admin(args.email, args.name, args.password)
    if args.command == "check-sla":
        return check_sla_breaches_job()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
