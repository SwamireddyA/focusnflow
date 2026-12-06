"""Resumable, server-owned account cleanup. The auth account is removed last.

The permanent accountDeletions marker prevents client writes while cleanup is
running and prevents a stale authenticated client from recreating user data.
"""
from __future__ import annotations

from firebase_admin import auth, firestore, storage
from google.api_core.exceptions import NotFound

STORAGE_BUCKET = "focusnflow-gsu-gr-2026.firebasestorage.app"


def _remove_group_data(db, group_ref, uid):
    """Remove personal contributions and membership while preserving a group."""
    for message in group_ref.collection("messages").where("senderId", "==", uid).stream():
        message.reference.delete()
    for session in group_ref.collection("studySessions").stream():
        data = session.to_dict() or {}
        if data.get("createdBy") == uid:
            session.reference.delete()
        elif uid in (data.get("acceptedBy") or []):
            session.reference.update({"acceptedBy": firestore.ArrayRemove([uid])})
    timer_ref = group_ref.collection("timer").document("state")
    timer = timer_ref.get()
    if timer.exists and timer.to_dict().get("updatedBy") == uid:
        timer_ref.update({"updatedBy": None, "recentRequestIds": []})

    @firestore.transactional
    def remove_member(tx):
        snap = group_ref.get(transaction=tx)
        if not snap.exists:
            return False
        group = snap.to_dict()
        members = list(group.get("memberIds") or [])
        if uid not in members:
            return False
        remaining = [member for member in members if member != uid]
        if remaining:
            changes = {"memberIds": remaining}
            if group.get("ownerId") == uid:
                changes["ownerId"] = remaining[0]
            tx.update(group_ref, changes)
            return False
        tx.update(group_ref, {"deleting": True})
        tx.set(group_ref.parent.parent.collection("deletedGroups").document(group_ref.id),
               {"deletedAt": firestore.SERVER_TIMESTAMP})
        return True

    delete_group = remove_member(db.transaction())
    if delete_group:
        for child_collection in group_ref.collections():
            db.recursive_delete(child_collection)
        group_ref.delete()


def purge_account(db, uid):
    """Safe to rerun after interruption. Failures leave a visible retry marker."""
    user_ref = db.collection("users").document(uid)
    active_ref = user_ref.collection("campus").document("activeRoom")
    for checkin in db.collection_group("checkins").where("uid", "==", uid).stream():
        check_ref = checkin.reference
        room_ref = check_ref.parent.parent
        if room_ref is None or room_ref.parent.id != "rooms":
            continue

        @firestore.transactional
        def check_out(tx):
            check = check_ref.get(transaction=tx)
            room = room_ref.get(transaction=tx)
            if check.exists:
                tx.delete(check_ref)
                if room.exists:
                    tx.update(room_ref, {"occupancy": max(0, int(room.to_dict().get("occupancy", 0)) - 1)})
            tx.delete(active_ref)

        check_out(db.transaction())
    active_ref.delete()  # Also clear a stale pointer without a corresponding check-in.

    for group in db.collection_group("groups").where("memberIds", "array_contains", uid).stream():
        _remove_group_data(db, group.reference, uid)

    # Contributions can outlive a previous membership. Erase those too.
    for message in db.collection_group("messages").where("senderId", "==", uid).stream():
        message.reference.delete()
    for session in db.collection_group("studySessions").where("createdBy", "==", uid).stream():
        session.reference.delete()
    for session in db.collection_group("studySessions").where("acceptedBy", "array_contains", uid).stream():
        session.reference.update({"acceptedBy": firestore.ArrayRemove([uid])})
    for timer in db.collection_group("timer").where("updatedBy", "==", uid).stream():
        timer.reference.update({"updatedBy": None, "recentRequestIds": []})

    # Do not remove the auth identity until every private blob was deleted.
    bucket = storage.bucket(name=STORAGE_BUCKET)
    for prefix in (f"syllabi/{uid}/", f"study_images/{uid}/"):
        try:
            for blob in bucket.list_blobs(prefix=prefix):
                blob.delete()
        except NotFound:
            # A project that has not provisioned Storage cannot contain files.
            pass

    for collection in user_ref.collections():
        db.recursive_delete(collection)
    user_ref.delete()
    db.collection("publicProfiles").document(uid).delete()
    try:
        auth.delete_user(uid)
    except auth.UserNotFoundError:
        pass
