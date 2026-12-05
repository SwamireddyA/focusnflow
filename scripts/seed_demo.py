"""Seed sample courses and rooms without replacing existing documents.

Run with application-default credentials for the intended Firebase project:
  gcloud auth application-default login
  GOOGLE_CLOUD_PROJECT=focusnflow-gsu-gr-2026 python scripts/seed_demo.py
"""
from firebase_admin import firestore, initialize_app

initialize_app()
db = firestore.client()
for course in ("CSC6360", "CSC6520", "CSC6850", "MATH6010"):
    ref = db.collection("courses").document(course)
    if not ref.get().exists:
        ref.create({"code": course})
for room_id, name, building, capacity, amenities in (
    ("library", "Library North 3F", "University Library", 10, ["Quiet", "Outlets", "Whiteboard"]),
    ("aderhold", "Aderhold 201", "Aderhold Learning Center", 10, ["Outlets"]),
    ("student", "Student Center B", "Student Center", 12, ["Outlets", "Whiteboard"]),
):
    ref = db.collection("rooms").document(room_id)
    if not ref.get().exists:
        ref.create({"name": name, "building": building, "capacity": capacity,
                    "amenities": amenities, "occupancy": 0, "lastReportAt": None})
print("Seed complete. Sample rooms are illustrative, not verified campus availability.")
