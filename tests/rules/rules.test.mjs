// Security rules tests (Firestore emulator).
// Run: npm install && npx firebase emulators:exec --only firestore "npx mocha tests/rules"
import { readFileSync } from 'node:fs';
import {
  initializeTestEnvironment, assertSucceeds, assertFails,
} from '@firebase/rules-unit-testing';
import {
  doc, getDoc, setDoc, updateDoc, deleteDoc, Timestamp, serverTimestamp, writeBatch,
} from 'firebase/firestore';

let env;
const PROJECT = 'demo-focusnflow';
const alice = { email: 'alice@student.gsu.edu', email_verified: true };
const bob = { email: 'bob@student.gsu.edu', email_verified: true };
const gmail = { email: 'eve@gmail.com', email_verified: true };
const unverified = { email: 'carl@student.gsu.edu', email_verified: false };

const profile = (email, extra = {}) => ({
  displayName: 'Test', email, enrolledCourseIds: ['CSC6360'],
  availability: [], contactPrefs: { showEmail: false }, ...extra,
});
const task = (extra = {}) => ({
  title: 'HW 5', courseId: 'CSC6360', dueAt: Timestamp.fromMillis(Date.now() + 86400000),
  estHours: 3, difficulty: 3, prerequisiteIds: [], status: 'open', ...extra,
});
const db = (uid, token) => env.authenticatedContext(uid, token).firestore();

before(async () => {
  env = await initializeTestEnvironment({
    projectId: PROJECT,
    firestore: { rules: readFileSync('firestore.rules', 'utf8') },
  });
});
after(async () => env.cleanup());
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async (ctx) => {
    const a = ctx.firestore();
    await setDoc(doc(a, 'users/alice'), profile(alice.email));
    await setDoc(doc(a, 'users/bob'), profile(bob.email, { enrolledCourseIds: [] }));
    await setDoc(doc(a, 'courses/CSC6360'), { code: 'CSC 6360' });
    await setDoc(doc(a, 'courses/CSC6360/groups/g1'),
      { name: 'Flutter crew', ownerId: 'alice', memberIds: ['alice'], maxSize: 4 });
    await setDoc(doc(a, 'courses/CSC6360/groups/g1/timer/state'), { status: 'idle' });
  });
});

describe('F1 auth + profile', () => {
  it('blocks a closing account from recreating private data or sending a group message', async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await setDoc(doc(ctx.firestore(), 'accountDeletions/alice'), { state: 'pending' });
    });
    await assertFails(setDoc(doc(db('alice', alice), 'users/alice/tasks/new'), task()));
    await assertFails(setDoc(doc(db('alice', alice), 'courses/CSC6360/groups/g1/messages/new'), {
      senderId: 'alice', text: 'hello', sentAt: serverTimestamp(), deleted: false,
    }));
    await assertFails(getDoc(doc(db('alice', alice), 'users/alice')));
  });
  it('does not expose a legacy public email to other campus users', async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await setDoc(doc(ctx.firestore(), 'publicProfiles/alice'), { displayName: 'Alice', email: alice.email });
    });
    await assertFails(getDoc(doc(db('bob', bob), 'publicProfiles/alice')));
    await assertSucceeds(getDoc(doc(db('alice', alice), 'publicProfiles/alice')));
    await assertFails(setDoc(doc(db('alice', alice), 'publicProfiles/alice'), {displayName: 'Alice', email: alice.email}));
    await assertSucceeds(setDoc(doc(db('alice', alice), 'publicProfiles/alice'), {displayName: 'Alice'}));
    await assertSucceeds(getDoc(doc(db('bob', bob), 'publicProfiles/alice')));
  });
  it('T1: gmail account cannot create a profile', async () => {
    await assertFails(setDoc(doc(db('eve', gmail), 'users/eve'), profile(gmail.email)));
  });
  it('unverified .edu email cannot read anything private', async () => {
    await assertFails(getDoc(doc(db('carl', unverified), 'users/carl')));
  });
  it('owner can create and read own profile', async () => {
    await env.clearFirestore();
    const d = db('alice', alice);
    await assertSucceeds(setDoc(doc(d, 'users/alice'), profile(alice.email)));
    await assertSucceeds(getDoc(doc(d, 'users/alice')));
  });
  it('T2: user A cannot read user B profile', async () => {
    await assertFails(getDoc(doc(db('alice', alice), 'users/bob')));
  });
  it('profile with unknown field or spoofed email is rejected', async () => {
    const d = db('alice', alice);
    await assertFails(setDoc(doc(d, 'users/alice'), profile(alice.email, { isAdmin: true })));
    await assertFails(setDoc(doc(d, 'users/alice'), profile('other@gsu.edu')));
  });
});

describe('tasks (planner input)', () => {
  it('records one completed-task duration atomically and rejects invalid reports', async () => {
    const d = db('alice', alice);
    await assertSucceeds(setDoc(doc(d, 'users/alice/tasks/t1'), task()));
    const session = {taskId: 't1', startedAt: Timestamp.fromMillis(Date.now() - 60000), minutes: 30, completed: true};
    await assertFails(setDoc(doc(d, 'users/alice/sessions/t1'), session));
    const batch = writeBatch(d);
    batch.update(doc(d, 'users/alice/tasks/t1'), {status: 'done'});
    batch.set(doc(d, 'users/alice/sessions/t1'), session);
    await assertSucceeds(batch.commit());
    await assertFails(setDoc(doc(d, 'users/alice/sessions/t1'), session));
    await assertFails(setDoc(doc(d, 'users/alice/sessions/other'), {...session, taskId: 'other'}));
  });
  it('valid task accepted; past due date, bad difficulty, huge estimate rejected', async () => {
    const d = db('alice', alice);
    await assertSucceeds(setDoc(doc(d, 'users/alice/tasks/t1'), task()));
    await assertFails(setDoc(doc(d, 'users/alice/tasks/t2'), task({ dueAt: Timestamp.fromMillis(Date.now() - 1000) })));
    await assertFails(setDoc(doc(d, 'users/alice/tasks/t3'), task({ difficulty: 9 })));
    await assertFails(setDoc(doc(d, 'users/alice/tasks/t4'), task({ estHours: 100 })));
  });
  it('missing estimate (null) is allowed - planner uses the difficulty default', async () => {
    await assertSucceeds(setDoc(doc(db('alice', alice), 'users/alice/tasks/t5'), task({ estHours: null })));
  });
  it('cannot write tasks into another user', async () => {
    await assertFails(setDoc(doc(db('bob', bob), 'users/alice/tasks/x'), task()));
  });
});

describe('trust boundaries: function-only documents', () => {
  it('former members cannot read a session even if their old acceptance remains', async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await setDoc(doc(ctx.firestore(), 'courses/CSC6360/groups/g1/studySessions/s1'), {
        acceptedBy: ['bob'], status: 'accepted',
      });
    });
    await assertFails(getDoc(doc(db('bob', bob), 'courses/CSC6360/groups/g1/studySessions/s1')));
    await assertSucceeds(getDoc(doc(db('alice', alice), 'courses/CSC6360/groups/g1/studySessions/s1')));
  });
  it('client cannot forge a plan (AI output)', async () => {
    await assertFails(setDoc(doc(db('alice', alice), 'users/alice/plans/2026-11-30'), { mode: 'optimizer' }));
  });
  it('T10: member cannot write timer state directly', async () => {
    await assertFails(setDoc(doc(db('alice', alice), 'courses/CSC6360/groups/g1/timer/state'), { status: 'running' }));
  });
  it('member can read timer state; non-member cannot', async () => {
    await assertSucceeds(getDoc(doc(db('alice', alice), 'courses/CSC6360/groups/g1/timer/state')));
    await assertFails(getDoc(doc(db('bob', bob), 'courses/CSC6360/groups/g1/timer/state')));
  });
  it('owner cannot add members directly (membership is server-side)', async () => {
    await assertFails(updateDoc(doc(db('alice', alice), 'courses/CSC6360/groups/g1'), { memberIds: ['alice', 'bob'] }));
  });
  it('owner cannot delete only the group document and orphan its contents', async () => {
    await assertFails(deleteDoc(doc(db('alice', alice), 'courses/CSC6360/groups/g1')));
  });
  it('does not permit recreating a group ID after server deletion', async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await setDoc(doc(ctx.firestore(), 'courses/CSC6360/deletedGroups/reused'), { deletedAt: serverTimestamp() });
    });
    await assertFails(setDoc(doc(db('alice', alice), 'courses/CSC6360/groups/reused'), {
      name: 'Again', ownerId: 'alice', memberIds: ['alice'], maxSize: 4,
    }));
  });
  it('blocks messages while server-side group deletion is underway', async () => {
    await env.withSecurityRulesDisabled(async (ctx) => {
      await updateDoc(doc(ctx.firestore(), 'courses/CSC6360/groups/g1'), {deleting: true});
    });
    await assertFails(setDoc(doc(db('alice', alice), 'courses/CSC6360/groups/g1/messages/m1'), {
      senderId: 'alice', text: 'hello', sentAt: serverTimestamp(), deleted: false,
    }));
  });
});

describe('group messages', () => {
  it('member can post; non-member cannot read or post', async () => {
    const msg = (uid) => ({ senderId: uid, text: 'hi', sentAt: serverTimestamp(), deleted: false });
    await assertSucceeds(setDoc(doc(db('alice', alice), 'courses/CSC6360/groups/g1/messages/m1'), msg('alice')));
    await assertFails(setDoc(doc(db('bob', bob), 'courses/CSC6360/groups/g1/messages/m2'), msg('bob')));
    await assertFails(getDoc(doc(db('bob', bob), 'courses/CSC6360/groups/g1/messages/m1')));
  });
});
