"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { apiFetch, exchangeFirebaseToken, storeAuth } from '../lib/api';
import {
  formatFirebaseAuthError,
  isFirebaseConfigured,
  registerWithEmail,
  resetPasswordWithEmail,
  signInWithEmail,
  signInWithGoogle,
} from '../lib/firebase';
import { syncUserProfileToFirestore } from '../lib/firestore';

const GoogleLogo = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
    <path
      fill="#4285F4"
      d="M23.52 12.27c0-.85-.08-1.68-.22-2.48H12v4.69h6.46a5.52 5.52 0 0 1-2.4 3.62v3h3.88c2.27-2.09 3.58-5.17 3.58-8.83Z"
    />
    <path
      fill="#34A853"
      d="M12 24c3.24 0 5.95-1.07 7.94-2.9l-3.88-3c-1.08.72-2.45 1.15-4.06 1.15-3.13 0-5.78-2.11-6.73-4.96H1.26v3.11A12 12 0 0 0 12 24Z"
    />
    <path
      fill="#FBBC05"
      d="M5.27 14.29a7.18 7.18 0 0 1 0-4.58V6.6H1.26a12 12 0 0 0 0 10.8l4.01-3.11Z"
    />
    <path
      fill="#EA4335"
      d="M12 4.75c1.76 0 3.34.61 4.58 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.26 6.6l4.01 3.11C6.22 6.86 8.87 4.75 12 4.75Z"
    />
  </svg>
);

const EyeIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
    <circle cx="12" cy="12" r="3" />
  </svg>
);

const EyeSlashIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24" />
    <line x1="1" y1="1" x2="23" y2="23" />
  </svg>
);

export default function AuthCard({ initialMode = 'login' }) {
  const router = useRouter();
  const [mode, setMode] = useState(initialMode === 'signup' ? 'signup' : 'login');

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [topics, setTopics] = useState('');
  const [role, setRole] = useState('Learner');

  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [resetLoading, setResetLoading] = useState(false);
  const [message, setMessage] = useState(null);

  const isSignup = mode === 'signup';
  const busy = loading || googleLoading || resetLoading;

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setMessage(null);
    setShowPassword(false);
  };

  const completeBackendAuth = async (idToken, extra = {}, successText, firebaseUser = null) => {
    const backendSession = await exchangeFirebaseToken(idToken, extra);
    storeAuth(backendSession);
    // Sync profile metadata directly into Cloud Firestore (non-blocking).
    syncUserProfileToFirestore({
      uid: firebaseUser?.uid,
      email: firebaseUser?.email || backendSession.email,
      fullName: extra.full_name || firebaseUser?.displayName || backendSession.full_name,
      role: backendSession.role,
      photoUrl: firebaseUser?.photoURL || backendSession.photo_url || null,
      authProvider: backendSession.auth_provider || 'firebase',
      preferredTopics: extra.preferred_topics || '',
      learningGoals: extra.learning_goals || '',
      experienceLevel: extra.experience_level || 'Intermediate',
    }).catch(() => {});
    setMessage({
      type: 'success',
      text: successText || (backendSession.is_new_user ? 'Account created! Redirecting to your dashboard...' : 'Signed in! Redirecting to your dashboard...'),
    });
    setTimeout(() => {
      router.push('/dashboard');
    }, 650);
  };

  const handleGoogleSignIn = async () => {
    setGoogleLoading(true);
    setMessage(null);
    try {
      const { user, idToken } = await signInWithGoogle();
      await completeBackendAuth(
        idToken,
        {
          full_name: user.displayName || undefined,
          role: isSignup ? role : undefined,
          preferred_topics: isSignup && topics.trim() ? topics.trim() : undefined,
        },
        undefined,
        user
      );
    } catch (err) {
      setMessage({ type: 'error', text: formatFirebaseAuthError(err) });
    } finally {
      setGoogleLoading(false);
    }
  };

  const handleEmailSubmit = async (e) => {
    e.preventDefault();
    setMessage(null);

    if (isSignup) {
      if (fullName.trim().length < 2) {
        setMessage({ type: 'error', text: 'Please enter your full name (at least 2 characters).' });
        return;
      }
      if (password.length < 8) {
        setMessage({ type: 'error', text: 'Password must be at least 8 characters long.' });
        return;
      }
      if (password !== confirmPassword) {
        setMessage({ type: 'error', text: 'Passwords do not match.' });
        return;
      }
    }

    setLoading(true);
    try {
      if (isFirebaseConfigured) {
        if (isSignup) {
          const { user, idToken } = await registerWithEmail(email, password, fullName);
          await completeBackendAuth(
            idToken,
            {
              full_name: fullName.trim(),
              role,
              experience_level: 'Intermediate',
              preferred_topics: topics.trim() || 'Technology, Ethics, Policy',
            },
            'Account created with Firebase! Redirecting...',
            user
          );
        } else {
          const { user, idToken } = await signInWithEmail(email, password);
          await completeBackendAuth(idToken, {}, undefined, user);
        }
      } else {
        // Seamless local JWT auth when Firebase env keys are not yet configured.
        const endpoint = isSignup ? '/auth/register' : '/auth/login';
        const body = isSignup
          ? {
              email: email.trim().toLowerCase(),
              password,
              full_name: fullName.trim(),
              role,
              experience_level: 'Intermediate',
              preferred_topics: topics.trim() || 'Technology, Ethics, Policy',
            }
          : {
              email: email.trim().toLowerCase(),
              password,
            };
        const backendSession = await apiFetch(endpoint, {
          method: 'POST',
          body: JSON.stringify(body),
        });
        storeAuth(backendSession);
        setMessage({
          type: 'success',
          text: isSignup ? 'Account created! Redirecting to your dashboard...' : 'Signed in! Redirecting to your dashboard...',
        });
        setTimeout(() => {
          router.push('/dashboard');
        }, 500);
      }
    } catch (err) {
      setMessage({ type: 'error', text: formatFirebaseAuthError(err) });
    } finally {
      setLoading(false);
    }
  };

  const handlePasswordReset = async () => {
    if (!isFirebaseConfigured) {
      setMessage({ type: 'error', text: 'Password reset emails require Firebase Auth keys in frontend/.env.local.' });
      return;
    }
    if (!email.trim()) {
      setMessage({ type: 'error', text: 'Enter your email address above first to receive a password reset link.' });
      return;
    }
    setResetLoading(true);
    setMessage(null);
    try {
      await resetPasswordWithEmail(email);
      setMessage({ type: 'success', text: `Password reset link sent to ${email.trim()}. Check your inbox.` });
    } catch (err) {
      setMessage({ type: 'error', text: formatFirebaseAuthError(err) });
    } finally {
      setResetLoading(false);
    }
  };

  return (
    <div className="auth-stage">
      {/* Ambient Liquid Glow Orbs */}
      <div className="auth-orb auth-orb-1" />
      <div className="auth-orb auth-orb-2" />

      <div className="glass-card auth-card">
        {/* Brand Header */}
        <div className="auth-header">
          <Link href="/" className="auth-logo-wrap">
            <img src="/logo.png" alt="LOGOS.AI" className="auth-logo-img" />
          </Link>
          <div className="badge-red-pill" style={{ marginBottom: '0.65rem' }}>
            <span className="badge-dot" /> FIREBASE SECURE AUTH
          </div>
          <h1 className="font-display auth-title">
            {isSignup ? (
              <>Create your <span className="text-gradient">account</span></>
            ) : (
              <>Welcome to <span className="text-gradient">LOGOS.AI</span></>
            )}
          </h1>
          <p className="auth-subtitle">
            {isSignup
              ? 'Sign up with Google or Email to launch your debate cockpit.'
              : 'Sign in with Google or Email. New here? Switch to Create Account.'}
          </p>
        </div>

        {/* Sliding iOS Liquid Glass Mode Switcher */}
        <div className="auth-mode-switch" role="tablist" aria-label="Authentication mode">
          <span
            className="auth-mode-thumb"
            style={{ transform: isSignup ? 'translateX(100%)' : 'translateX(0%)' }}
          />
          <button
            type="button"
            role="tab"
            aria-selected={!isSignup}
            className={`auth-mode-btn ${!isSignup ? 'active' : ''}`}
            onClick={() => switchMode('login')}
            disabled={busy}
          >
            Sign In
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={isSignup}
            className={`auth-mode-btn ${isSignup ? 'active' : ''}`}
            onClick={() => switchMode('signup')}
            disabled={busy}
          >
            Create Account
          </button>
        </div>

        {/* Missing Firebase Config Hint */}
        {!isFirebaseConfigured && (
          <div className="auth-alert auth-alert-warn" role="status">
            <strong>Local JWT Auth active:</strong> Email sign-in &amp; registration work directly against your local backend. To enable <strong>Google Sign-In</strong>, add your Firebase keys in <code>frontend/.env.local</code> and <code>FIREBASE_PROJECT_ID</code> in <code>backend/.env</code>.
          </div>
        )}

        {/* Feedback Alert */}
        {message && (
          <div
            role="alert"
            className={`auth-alert ${message.type === 'error' ? 'auth-alert-error' : 'auth-alert-success'}`}
          >
            {message.text}
          </div>
        )}

        {/* Google Sign-In / Sign-Up Pill Button */}
        <button
          type="button"
          onClick={handleGoogleSignIn}
          disabled={busy || !isFirebaseConfigured}
          title={!isFirebaseConfigured ? 'Configure Firebase keys in frontend/.env.local to enable Google Sign-In' : undefined}
          className="auth-google-btn"
        >
          <GoogleLogo />
          <span>{googleLoading ? 'Connecting to Google…' : isSignup ? 'Sign up with Google' : 'Continue with Google'}</span>
        </button>

        {/* Divider */}
        <div className="auth-divider">
          <span>or continue with email</span>
        </div>

        {/* Email Form */}
        <form onSubmit={handleEmailSubmit} className="auth-form">
          {isSignup && (
            <div className="auth-field">
              <label htmlFor="auth-name">Full Name</label>
              <input
                id="auth-name"
                type="text"
                required
                autoComplete="name"
                placeholder="e.g. Alex Rivera"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>
          )}

          <div className="auth-field">
            <label htmlFor="auth-email">Email Address</label>
            <input
              id="auth-email"
              type="email"
              required
              autoComplete="email"
              placeholder="name@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="auth-field">
            <div className="auth-label-row">
              <label htmlFor="auth-password">Password</label>
              {!isSignup && (
                <button
                  type="button"
                  onClick={handlePasswordReset}
                  disabled={busy}
                  className="auth-link-btn"
                >
                  {resetLoading ? 'Sending…' : 'Forgot password?'}
                </button>
              )}
            </div>
            <div className="auth-password-wrap">
              <input
                id="auth-password"
                type={showPassword ? 'text' : 'password'}
                required
                minLength={isSignup ? 8 : 1}
                autoComplete={isSignup ? 'new-password' : 'current-password'}
                placeholder={isSignup ? 'At least 8 characters' : '••••••••'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{ paddingRight: '2.75rem' }}
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="auth-eye-btn"
              >
                {showPassword ? <EyeSlashIcon /> : <EyeIcon />}
              </button>
            </div>
          </div>

          {isSignup && (
            <>
              <div className="auth-field">
                <label htmlFor="auth-confirm">Confirm Password</label>
                <input
                  id="auth-confirm"
                  type={showPassword ? 'text' : 'password'}
                  required
                  minLength={8}
                  autoComplete="new-password"
                  placeholder="Re-enter password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                />
              </div>

              <div className="auth-two-col">
                <div className="auth-field">
                  <label htmlFor="auth-role">Role</label>
                  <select
                    id="auth-role"
                    value={role}
                    onChange={(e) => setRole(e.target.value)}
                  >
                    <option value="Learner">Learner</option>
                    <option value="Debate Coach">Debate Coach</option>
                    <option value="Educator">Educator</option>
                    <option value="Administrator">Administrator</option>
                  </select>
                </div>

                <div className="auth-field">
                  <label htmlFor="auth-topics">Topics (optional)</label>
                  <input
                    id="auth-topics"
                    type="text"
                    placeholder="AI, Ethics, Policy"
                    value={topics}
                    onChange={(e) => setTopics(e.target.value)}
                  />
                </div>
              </div>
            </>
          )}

          <button
            type="submit"
            disabled={busy}
            className="btn btn-red auth-submit-btn"
          >
            {loading
              ? isSignup
                ? 'Creating Account…'
                : 'Signing In…'
              : isSignup
                ? 'Create Account with Email'
                : 'Sign In with Email'}
          </button>
        </form>

        <div className="auth-footer-switch">
          {isSignup ? (
            <>
              Already have an account?{' '}
              <button type="button" className="auth-link-btn strong" onClick={() => switchMode('login')}>
                Sign In
              </button>
            </>
          ) : (
            <>
              New to LOGOS.AI?{' '}
              <button type="button" className="auth-link-btn strong" onClick={() => switchMode('signup')}>
                Create an account
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
