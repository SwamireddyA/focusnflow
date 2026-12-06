import { readFileSync } from 'node:fs';
import { initializeTestEnvironment, assertSucceeds, assertFails } from '@firebase/rules-unit-testing';
import { ref, uploadBytes, getBytes, deleteObject } from 'firebase/storage';

let env;
const alice = { email: 'alice@school.edu', email_verified: true };
const bob = { email: 'bob@school.edu', email_verified: true };
const store = (uid, token) => env.authenticatedContext(uid, token).storage();
const data = new Uint8Array([1, 2, 3]);

before(async () => {
  env = await initializeTestEnvironment({
    projectId: 'demo-focusnflow',
    storage: { rules: readFileSync('storage.rules', 'utf8') },
    firestore: { rules: readFileSync('firestore.rules', 'utf8') },
  });
});
after(async () => env.cleanup());
beforeEach(async () => { await env.clearStorage(); await env.clearFirestore(); });

describe('private study images', () => {
  it('allows the owner to upload, download and delete an image', async () => {
    const image = ref(store('alice', alice), 'study_images/alice/study.png');
    await assertSucceeds(uploadBytes(image, data, { contentType: 'image/png' }));
    await assertSucceeds(getBytes(image));
    await assertSucceeds(deleteObject(image));
  });
  it('denies other users and invalid media types', async () => {
    const image = ref(store('alice', alice), 'study_images/alice/study.jpg');
    await assertSucceeds(uploadBytes(image, data, { contentType: 'image/jpeg' }));
    await assertFails(getBytes(ref(store('bob', bob), 'study_images/alice/study.jpg')));
    await assertFails(uploadBytes(ref(store('bob', bob), 'study_images/alice/other.png'), data, { contentType: 'image/png' }));
    await assertFails(uploadBytes(ref(store('alice', alice), 'study_images/alice/invalid.txt'), data, { contentType: 'text/plain' }));
    await assertFails(uploadBytes(ref(store('alice', { ...alice, email_verified: false }), 'study_images/alice/unverified.png'), data, { contentType: 'image/png' }));
  });
  it('blocks a closing account from uploading or reading its existing file', async () => {
    const image = ref(store('alice', alice), 'study_images/alice/study.png');
    await assertSucceeds(uploadBytes(image, data, { contentType: 'image/png' }));
    await env.withSecurityRulesDisabled(async (ctx) => {
      const { doc, setDoc } = await import('firebase/firestore');
      await setDoc(doc(ctx.firestore(), 'accountDeletions/alice'), { state: 'pending' });
    });
    await assertFails(getBytes(image));
    await assertFails(uploadBytes(ref(store('alice', alice), 'study_images/alice/next.png'), data, { contentType: 'image/png' }));
  });
});
