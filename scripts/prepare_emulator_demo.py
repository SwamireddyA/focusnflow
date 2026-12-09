"""Create disposable, verified campus-style users and illustrative data.

This script refuses to run unless Auth and Firestore point at the isolated
demo-focusnflow emulators. It writes random passwords only to a private file
outside the repository; never attach that file to a submission.
"""
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4

from firebase_admin import auth, initialize_app
from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore


PROJECT = "demo-focusnflow"
if (os.environ.get("GCLOUD_PROJECT") != PROJECT
        or not os.environ.get("FIREBASE_AUTH_EMULATOR_HOST")
        or not os.environ.get("FIRESTORE_EMULATOR_HOST")):
    raise SystemExit("Refusing to seed: isolated demo Auth and Firestore emulators required.")

initialize_app(options={"projectId": PROJECT})
db = firestore.Client(project=PROJECT, credentials=AnonymousCredentials())
path = Path(os.environ.get("FNF_DEMO_ACCOUNTS_FILE", "/tmp/focusnflow-demo-accounts.json"))
if path.exists():
    raise SystemExit("Refusing to overwrite an existing credentials file.")
for course in ("CSC6360", "CSC6520"):
    db.collection("courses").document(course).set({"code": course})
for room_id, name, building, capacity, amenities in (
    ("demo-library", "Illustrative library room", "Demo data", 2, ["Quiet", "Outlets"]),
    ("demo-center", "Illustrative study lounge", "Demo data", 4, ["Whiteboard"]),
):
    db.collection("rooms").document(room_id).set({
        "name": name, "building": building, "capacity": capacity,
        "amenities": amenities, "occupancy": 0, "lastReportAt": None,
    })

accounts = []
for label in ("presenter-a", "presenter-b"):
    email = f"{label}-{uuid4().hex[:8]}@example.edu"
    password = token_urlsafe(24) + "A1!"
    auth.create_user(email=email, password=password, email_verified=True)
    accounts.append({"label": label, "email": email, "password": password})

fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as file:
    json.dump(accounts, file)
print("Created two verified emulator-only accounts and illustrative courses/rooms.")
print("Temporary account file created with owner-only permissions outside the repository.")
