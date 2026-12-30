"""
Creates an invite code for one new account. Run from the backend folder:

    python invite.py                  a code for the database in .env
    python invite.py --days 30        a code that lasts 30 days instead of 7
    python invite.py --ask-database   a code for another database, such as the live one.
                                      Asks for its address, which stays hidden as you paste it.
"""
import argparse
from getpass import getpass

from sqlmodel import Session

from auth import create_invite
from database import engine, make_engine


def main():
    parser = argparse.ArgumentParser(description="Create an invite code for one new account.")
    parser.add_argument("--days", type=int, default=7, choices=range(1, 91), metavar="1-90")
    parser.add_argument("--ask-database", action="store_true", help="use a database other than the one in .env")
    args = parser.parse_args()

    db = make_engine(getpass("Database address (hidden): ").strip()) if args.ask_database else engine
    with Session(db) as session:
        code = create_invite(session, args.days)
    print(f"Invite code: {code}")
    print(f"It works once, for {args.days} days. It can't be shown again, so copy it now.")


if __name__ == "__main__":
    main()
