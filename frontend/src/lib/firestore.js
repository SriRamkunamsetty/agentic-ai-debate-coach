/**
 * Cloud Firestore client data layer for LOGOS.AI.
 *
 * Syncs user profiles, debate sessions, simulation turns, rhetorical drill
 * results, and tournament arena ballots directly to Cloud Firestore under
 * strict per-user ownership paths (`users/{uid}/...`).
 *
 * Every call safely degrades to a no-op if Firestore has not been enabled yet
 * in the Firebase project, so login and core workflows never break.
 */

import {
  addDoc,
  collection,
  doc,
  getDoc,
  getDocs,
  limit,
  orderBy,
  query,
  serverTimestamp,
  setDoc,
  updateDoc,
} from 'firebase/firestore';
import { getFirebaseAuth, getFirebaseDb, isFirebaseConfigured } from './firebase';

function currentUid() {
  if (!isFirebaseConfigured) return null;
  try {
    return getFirebaseAuth().currentUser?.uid || null;
  } catch {
    return null;
  }
}

export async function syncUserProfileToFirestore({
  uid,
  email,
  fullName,
  role = 'Learner',
  photoUrl = null,
  authProvider = 'firebase',
  preferredTopics = '',
  learningGoals = '',
  experienceLevel = 'Intermediate',
} = {}) {
  const resolvedUid = uid || currentUid();
  if (!resolvedUid || !isFirebaseConfigured) return null;
  try {
    const db = getFirebaseDb();
    const ref = doc(db, 'users', resolvedUid);
    const snap = await getDoc(ref);
    if (!snap.exists()) {
      await setDoc(ref, {
        uid: resolvedUid,
        email: (email || '').toLowerCase(),
        fullName: fullName || (email || 'Debater').split('@')[0],
        // Enforce Learner role on client-created profiles to match firestore.rules.
        role: 'Learner',
        photoUrl: photoUrl || null,
        authProvider,
        preferredTopics: preferredTopics || 'Technology, Ethics, Policy',
        learningGoals: learningGoals || 'Reduce filler words, Master counterarguments',
        experienceLevel: experienceLevel || 'Intermediate',
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      });
    } else {
      await updateDoc(ref, {
        fullName: fullName || snap.data().fullName,
        photoUrl: photoUrl || snap.data().photoUrl || null,
        authProvider: authProvider || snap.data().authProvider,
        ...(preferredTopics ? { preferredTopics } : {}),
        ...(learningGoals ? { learningGoals } : {}),
        updatedAt: serverTimestamp(),
      });
    }
    return resolvedUid;
  } catch (err) {
    console.warn('[Firestore] Profile sync skipped:', err?.code || err?.message);
    return null;
  }
}

export async function saveSessionToFirestore(session) {
  const uid = currentUid();
  if (!uid || !session) return null;
  try {
    const db = getFirebaseDb();
    const ref = doc(db, 'users', uid, 'sessions', String(session.id));
    const existing = await getDoc(ref);
    if (!existing.exists()) {
      await setDoc(ref, {
        backendSessionId: session.id,
        title: session.title || 'Untitled Debate',
        topic: session.topic || '',
        format: session.format || 'AI Simulation',
        assignedPosition: session.assigned_position || 'Affirmative',
        status: session.status || 'Active',
        createdAt: serverTimestamp(),
        updatedAt: serverTimestamp(),
      });
    } else {
      await updateDoc(ref, {
        title: session.title || existing.data().title,
        topic: session.topic || existing.data().topic,
        format: session.format || existing.data().format,
        assignedPosition: session.assigned_position || existing.data().assignedPosition,
        status: session.status || existing.data().status,
        updatedAt: serverTimestamp(),
      });
    }
    return ref.id;
  } catch (err) {
    console.warn('[Firestore] Session sync skipped:', err?.code || err?.message);
    return null;
  }
}

export async function saveSimulationTurnToFirestore(sessionId, turn) {
  const uid = currentUid();
  if (!uid || !sessionId || !turn) return null;
  try {
    const db = getFirebaseDb();
    const colRef = collection(db, 'users', uid, 'sessions', String(sessionId), 'turns');
    const docRef = await addDoc(colRef, {
      turnIndex: turn.turn_index ?? 0,
      userArgument: turn.user_argument || '',
      opponentPersona: turn.opponent_persona || 'The Contrarian',
      opponentRebuttal: turn.opponent_rebuttal || '',
      rebuttalStrengthPercent: Number(turn.rebuttal_strength_percent || 0),
      coachingTip: turn.coaching_tip || '',
      analysisMode: turn.analysis_mode || 'heuristic-fallback',
      createdAt: serverTimestamp(),
    });
    return docRef.id;
  } catch (err) {
    console.warn('[Firestore] Turn sync skipped:', err?.code || err?.message);
    return null;
  }
}

export async function saveDrillResultToFirestore(drill) {
  const uid = currentUid();
  if (!uid || !drill) return null;
  try {
    const db = getFirebaseDb();
    const colRef = collection(db, 'users', uid, 'drills');
    const docRef = await addDoc(colRef, {
      type: drill.type || 'drill',
      score: Number(drill.score || 0),
      verdict: drill.verdict || '',
      streak: Number(drill.streak || 0),
      createdAt: serverTimestamp(),
    });
    return docRef.id;
  } catch (err) {
    console.warn('[Firestore] Drill sync skipped:', err?.code || err?.message);
    return null;
  }
}

export async function saveBallotToFirestore(topic, ballot) {
  const uid = currentUid();
  if (!uid || !ballot) return null;
  try {
    const db = getFirebaseDb();
    const colRef = collection(db, 'users', uid, 'ballots');
    const docRef = await addDoc(colRef, {
      topic: topic || 'Debate Resolution',
      winner: ballot.winner || '',
      marginSpeakerPoints: Number(ballot.margin_speaker_points || 0),
      affirmativeOverallPoints: Number(ballot.affirmative_overall_points || 0),
      negativeOverallPoints: Number(ballot.negative_overall_points || 0),
      ballotSummary: ballot.ballot_summary || '',
      analysisMode: ballot.analysis_mode || 'heuristic-fallback',
      createdAt: serverTimestamp(),
    });
    return docRef.id;
  } catch (err) {
    console.warn('[Firestore] Ballot sync skipped:', err?.code || err?.message);
    return null;
  }
}

export async function listUserSessionsFromFirestore(maxItems = 25) {
  const uid = currentUid();
  if (!uid) return [];
  try {
    const db = getFirebaseDb();
    const q = query(
      collection(db, 'users', uid, 'sessions'),
      orderBy('updatedAt', 'desc'),
      limit(maxItems)
    );
    const snap = await getDocs(q);
    return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
  } catch (err) {
    console.warn('[Firestore] Session list skipped:', err?.code || err?.message);
    return [];
  }
}
