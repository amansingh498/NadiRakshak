import React, { useEffect, useRef, useState } from 'react';

interface GoogleAccountsId {
  initialize: (config: {
    client_id: string;
    callback: (response: { credential?: string }) => void;
    auto_select?: boolean;
  }) => void;
  renderButton: (
    parent: HTMLElement,
    options: {
      theme?: 'outline' | 'filled_blue' | 'filled_black';
      size?: 'large' | 'medium' | 'small';
      text?: 'signin_with' | 'signup_with' | 'continue_with' | 'signin';
      width?: number;
      shape?: 'rectangular' | 'pill' | 'circle' | 'square';
    }
  ) => void;
}

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: GoogleAccountsId;
      };
    };
  }
}

interface GoogleSignInButtonProps {
  mode: 'signin' | 'register';
  onCredential: (credential: string) => void | Promise<void>;
  onError: (message: string) => void;
}

const GSI_SCRIPT_ID = 'google-identity-services-script';
const GSI_SCRIPT_SRC = 'https://accounts.google.com/gsi/client';

export const GoogleSignInButton: React.FC<GoogleSignInButtonProps> = ({
  mode,
  onCredential,
  onError,
}) => {
  const buttonContainerRef = useRef<HTMLDivElement | null>(null);
  const callbackRef = useRef(onCredential);
  const errorRef = useRef(onError);

  useEffect(() => {
    callbackRef.current = onCredential;
    errorRef.current = onError;
  }, [onCredential, onError]);

  const envClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID?.trim() || '';
  const [providerState, setProviderState] = useState<{ checked: boolean; clientId: string }>({
    checked: Boolean(envClientId),
    clientId: envClientId,
  });

  useEffect(() => {
    if (envClientId) return;

    let cancelled = false;
    fetch('/api/auth/providers')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (cancelled) return;
        const resolvedId =
          data && typeof data.google_client_id === 'string' ? data.google_client_id.trim() : '';
        setProviderState({ checked: true, clientId: resolvedId });
      })
      .catch(() => {
        if (!cancelled) {
          setProviderState({ checked: true, clientId: '' });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [envClientId]);

  const { checked: checkedBackend, clientId } = providerState;

  useEffect(() => {
    if (!checkedBackend || !clientId || !buttonContainerRef.current) return;

    let cancelled = false;
    const renderGoogleButton = () => {
      if (cancelled || !buttonContainerRef.current) return;
      const gsi = window.google?.accounts?.id;
      if (!gsi) return;

      buttonContainerRef.current.innerHTML = '';
      gsi.initialize({
        client_id: clientId,
        callback: (response) => {
          if (response.credential) {
            void callbackRef.current(response.credential);
          } else {
            errorRef.current('Google sign-in did not return an ID token.');
          }
        },
      });
      gsi.renderButton(buttonContainerRef.current, {
        theme: 'outline',
        size: 'large',
        width: 360,
        text: mode === 'register' ? 'signup_with' : 'continue_with',
        shape: 'rectangular',
      });
    };

    if (window.google?.accounts?.id) {
      renderGoogleButton();
      return () => {
        cancelled = true;
      };
    }

    let script = document.getElementById(GSI_SCRIPT_ID) as HTMLScriptElement | null;
    if (!script) {
      script = document.createElement('script');
      script.id = GSI_SCRIPT_ID;
      script.src = GSI_SCRIPT_SRC;
      script.async = true;
      script.defer = true;
      document.head.appendChild(script);
    }

    const handleLoad = () => renderGoogleButton();
    const handleErr = () => {
      if (!cancelled) {
        errorRef.current('Unable to load Google Sign-In script.');
      }
    };
    script.addEventListener('load', handleLoad);
    script.addEventListener('error', handleErr);

    return () => {
      cancelled = true;
      script?.removeEventListener('load', handleLoad);
      script?.removeEventListener('error', handleErr);
    };
  }, [checkedBackend, clientId, mode]);

  if (!checkedBackend) {
    return null;
  }

  if (!clientId) {
    return (
      <div
        style={{
          marginTop: '12px',
          padding: '10px 12px',
          borderRadius: '6px',
          border: '1px dashed #334155',
          color: '#94a3b8',
          fontSize: '0.8rem',
          textAlign: 'center',
        }}
      >
        Google Sign-In ready once <code>GOOGLE_CLIENT_ID</code> is configured.
      </div>
    );
  }

  return (
    <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          color: '#64748b',
          fontSize: '0.78rem',
        }}
      >
        <div style={{ flex: 1, height: '1px', background: '#1e293b' }} />
        <span>or</span>
        <div style={{ flex: 1, height: '1px', background: '#1e293b' }} />
      </div>
      <div
        ref={buttonContainerRef}
        data-testid="google-signin-button"
        style={{ display: 'flex', justifyContent: 'center', minHeight: '40px' }}
      />
    </div>
  );
};
