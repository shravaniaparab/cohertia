"""Grant reviewer access to an existing verified account from the deployment shell."""

import argparse

from .database import db_session, init_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("--revoke", action="store_true")
    args = parser.parse_args()
    init_db()
    with db_session() as conn:
        result = conn.execute("UPDATE accounts SET reviewer=? WHERE email=? AND verified_at IS NOT NULL",
                              (not args.revoke,args.email.casefold()))
        if not result.rowcount:
            parser.error("No verified account matches this email")
    print("Reviewer access updated.")


if __name__ == "__main__":
    main()
