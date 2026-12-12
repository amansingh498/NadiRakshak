import React, { useState } from 'react';
import { Lock, ShieldAlert, UserPlus } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { GoogleSignInButton } from './GoogleSignInButton';

interface AuthPageProps {
  onSuccess: () => void;
  onSwitchMode: () => void;
}

export const LoginPage: React.FC<AuthPageProps> = ({ onSuccess, onSwitchMode }) => {
  const { login, loginWithGoogle } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleGoogleCredential = async (credential: string) => {
    setError(null);
    setSubmitting(true);
    try {
      const result = await loginWithGoogle(credential);
      if (result.pendingApproval) {
        setError('Contributor account is pending administrator approval before sign-in.');
      } else {
        onSuccess();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Google sign-in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ maxWidth: '420px', margin: '48px auto', padding: '24px' }}>
      <div
        style={{
          background: '#0f172a',
          border: '1px solid #1e293b',
          borderRadius: '8px',
          padding: '24px',
          color: '#f8fafc',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
          <Lock size={18} />
          <h2 style={{ margin: 0, fontSize: '1.2rem' }}>Sign In to NadiRakshak</h2>
        </div>

        {error && (
          <div
            role="alert"
            style={{
              background: '#450a0a',
              border: '1px solid #b91c1c',
              color: '#fecaca',
              padding: '10px 12px',
              borderRadius: '6px',
              marginBottom: '14px',
              fontSize: '0.85rem',
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '0.85rem' }}>
            <span>Email</span>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={{
                padding: '8px 10px',
                borderRadius: '6px',
                border: '1px solid #334155',
                background: '#020617',
                color: '#f8fafc',
              }}
            />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '0.85rem' }}>
            <span>Password</span>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              style={{
                padding: '8px 10px',
                borderRadius: '6px',
                border: '1px solid #334155',
                background: '#020617',
                color: '#f8fafc',
              }}
            />
          </label>

          <button
            type="submit"
            disabled={submitting}
            style={{
              marginTop: '6px',
              padding: '10px',
              borderRadius: '6px',
              border: 'none',
              background: '#0284c7',
              color: '#ffffff',
              fontWeight: 600,
              cursor: submitting ? 'wait' : 'pointer',
            }}
          >
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <GoogleSignInButton
          mode="signin"
          onCredential={handleGoogleCredential}
          onError={(msg) => setError(msg)}
        />

        <div style={{ marginTop: '16px', fontSize: '0.82rem', color: '#94a3b8' }}>
          Need an account?{' '}
          <button
            type="button"
            onClick={onSwitchMode}
            style={{
              background: 'none',
              border: 'none',
              color: '#38bdf8',
              cursor: 'pointer',
              padding: 0,
              textDecoration: 'underline',
            }}
          >
            Register
          </button>
        </div>
      </div>
    </div>
  );
};

export const RegisterPage: React.FC<AuthPageProps> = ({ onSuccess, onSwitchMode }) => {
  const { register, loginWithGoogle } = useAuth();
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [organization, setOrganization] = useState('');
  const [accountType, setAccountType] = useState<'citizen' | 'data_contributor'>('citizen');
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleGoogleRegister = async (credential: string) => {
    setError(null);
    setSuccessMsg(null);
    setSubmitting(true);
    try {
      const result = await loginWithGoogle(credential, {
        account_type: accountType,
        organization: organization || undefined,
      });
      if (result.pendingApproval) {
        setSuccessMsg(
          'Contributor account created with Google and awaiting administrator approval before sign-in.'
        );
      } else {
        onSuccess();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Google sign-up failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);
    setSubmitting(true);
    try {
      const created = await register({
        email,
        full_name: fullName,
        password,
        organization: organization || undefined,
        account_type: accountType,
      });
      if (!created.is_approved) {
        setSuccessMsg(
          'Contributor account created and awaiting administrator approval before sign-in.'
        );
      } else {
        setSuccessMsg('Registration complete. You may now sign in.');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ maxWidth: '440px', margin: '48px auto', padding: '24px' }}>
      <div
        style={{
          background: '#0f172a',
          border: '1px solid #1e293b',
          borderRadius: '8px',
          padding: '24px',
          color: '#f8fafc',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
          <UserPlus size={18} />
          <h2 style={{ margin: 0, fontSize: '1.2rem' }}>Create Account</h2>
        </div>

        {error && (
          <div
            role="alert"
            style={{
              background: '#450a0a',
              border: '1px solid #b91c1c',
              color: '#fecaca',
              padding: '10px 12px',
              borderRadius: '6px',
              marginBottom: '14px',
              fontSize: '0.85rem',
            }}
          >
            {error}
          </div>
        )}

        {successMsg && (
          <div
            role="status"
            style={{
              background: '#064e3b',
              border: '1px solid #059669',
              color: '#d1fae5',
              padding: '10px 12px',
              borderRadius: '6px',
              marginBottom: '14px',
              fontSize: '0.85rem',
            }}
          >
            {successMsg}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '0.85rem' }}>
            <span>Full Name</span>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              style={{
                padding: '8px 10px',
                borderRadius: '6px',
                border: '1px solid #334155',
                background: '#020617',
                color: '#f8fafc',
              }}
            />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '0.85rem' }}>
            <span>Email</span>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={{
                padding: '8px 10px',
                borderRadius: '6px',
                border: '1px solid #334155',
                background: '#020617',
                color: '#f8fafc',
              }}
            />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '0.85rem' }}>
            <span>Password (min 10 chars, upper, lower, digit)</span>
            <input
              type="password"
              required
              minLength={10}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              style={{
                padding: '8px 10px',
                borderRadius: '6px',
                border: '1px solid #334155',
                background: '#020617',
                color: '#f8fafc',
              }}
            />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '0.85rem' }}>
            <span>Account Type</span>
            <select
              value={accountType}
              onChange={(e) => setAccountType(e.target.value as 'citizen' | 'data_contributor')}
              style={{
                padding: '8px 10px',
                borderRadius: '6px',
                border: '1px solid #334155',
                background: '#020617',
                color: '#f8fafc',
              }}
            >
              <option value="citizen">Citizen Reporter</option>
              <option value="data_contributor">NGO / Testing Lab (requires approval)</option>
            </select>
          </label>

          {accountType === 'data_contributor' && (
            <label style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '0.85rem' }}>
              <span>Organization / Lab Name</span>
              <input
                type="text"
                value={organization}
                onChange={(e) => setOrganization(e.target.value)}
                style={{
                  padding: '8px 10px',
                  borderRadius: '6px',
                  border: '1px solid #334155',
                  background: '#020617',
                  color: '#f8fafc',
                }}
              />
            </label>
          )}

          <button
            type="submit"
            disabled={submitting}
            style={{
              marginTop: '6px',
              padding: '10px',
              borderRadius: '6px',
              border: 'none',
              background: '#0284c7',
              color: '#ffffff',
              fontWeight: 600,
              cursor: submitting ? 'wait' : 'pointer',
            }}
          >
            {submitting ? 'Creating account...' : 'Register'}
          </button>
        </form>

        <GoogleSignInButton
          mode="register"
          onCredential={handleGoogleRegister}
          onError={(msg) => setError(msg)}
        />

        <div style={{ marginTop: '16px', fontSize: '0.82rem', color: '#94a3b8' }}>
          Already registered?{' '}
          <button
            type="button"
            onClick={onSwitchMode}
            style={{
              background: 'none',
              border: 'none',
              color: '#38bdf8',
              cursor: 'pointer',
              padding: 0,
              textDecoration: 'underline',
            }}
          >
            Sign In
          </button>
        </div>
      </div>
    </div>
  );
};

export const AccessDeniedPage: React.FC<{
  statusCode: 401 | 403;
  onGoLogin?: () => void;
  onGoHome: () => void;
}> = ({ statusCode, onGoLogin, onGoHome }) => {
  return (
    <div style={{ maxWidth: '480px', margin: '48px auto', padding: '24px' }}>
      <div
        style={{
          background: '#0f172a',
          border: '1px solid #334155',
          borderRadius: '8px',
          padding: '24px',
          color: '#f8fafc',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
          <ShieldAlert size={20} color="#f59e0b" />
          <h2 style={{ margin: 0, fontSize: '1.15rem' }}>
            {statusCode === 401 ? '401 — Authentication Required' : '403 — Access Denied'}
          </h2>
        </div>
        <p style={{ color: '#94a3b8', fontSize: '0.9rem', lineHeight: 1.5 }}>
          {statusCode === 401
            ? 'Please sign in to access this page.'
            : 'Your current account role does not have permission to view this section.'}
        </p>
        <div style={{ display: 'flex', gap: '10px', marginTop: '16px' }}>
          {statusCode === 401 && onGoLogin && (
            <button
              type="button"
              onClick={onGoLogin}
              style={{
                padding: '8px 14px',
                borderRadius: '6px',
                border: 'none',
                background: '#0284c7',
                color: '#ffffff',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Sign In
            </button>
          )}
          <button
            type="button"
            onClick={onGoHome}
            style={{
              padding: '8px 14px',
              borderRadius: '6px',
              border: '1px solid #334155',
              background: 'transparent',
              color: '#e2e8f0',
              cursor: 'pointer',
            }}
          >
            Return to Map
          </button>
        </div>
      </div>
    </div>
  );
};
