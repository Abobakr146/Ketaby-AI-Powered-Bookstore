import { useState } from 'react';
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight, LockKeyhole } from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';
import { Button, Field, inputClass } from '../components/ui.jsx';

function safeNext(raw) {
  if (!raw || !raw.startsWith('/') || raw.startsWith('//')) return '/';
  if (raw.startsWith('/login')) return '/';
  return raw;
}

export default function LoginPage() {
  const { status, login } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const next = safeNext(searchParams.get('next'));
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (status === 'staff') {
    return <Navigate to={next} replace />;
  }
  if (status === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-paper text-sm text-ink-soft">
        Checking your session…
      </div>
    );
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(identifier, password);
      navigate(next, { replace: true });
    } catch (err) {
      setError(err.message || 'Sign in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-paper px-4 py-12">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-md border border-line bg-surface shadow-soft md:grid-cols-[1.05fr_1fr]">
        <div className="hidden flex-col justify-between bg-forest p-10 text-paper md:flex">
          <div>
            <div className="font-serif text-2xl font-semibold">Ketaby</div>
            <div className="mt-1 text-[11px] uppercase tracking-[0.18em] text-brass">
              Administration
            </div>
          </div>
          <div>
            <h1 className="font-serif text-3xl font-semibold leading-tight">
              Operations, catalog, and reader care.
            </h1>
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-paper/80">
              Sign in with your staff account to manage inventory, fulfill
              orders, and moderate reviews.
            </p>
          </div>
          <div className="text-xs text-paper/60">Authorized staff only.</div>
        </div>

        <div className="p-8 sm:p-10">
          <div className="eyebrow mb-2 text-forest">Staff sign in</div>
          <h2 className="text-2xl font-semibold">Welcome back</h2>
          <p className="mt-1 text-sm text-ink-soft">
            Use your Ketaby staff username or email.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <Field label="Email or username">
              <input
                type="text"
                required
                autoComplete="username"
                value={identifier}
                onChange={(event) => setIdentifier(event.target.value)}
                className={inputClass}
                placeholder="you@example.com"
              />
            </Field>
            <Field label="Password">
              <input
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className={inputClass}
                placeholder="Your password"
              />
            </Field>

            {error && (
              <p
                role="alert"
                className="rounded-[4px] border border-[#C98B7B]/50 bg-[#F6E3DC] px-3.5 py-2.5 text-sm text-[#7B3E34]"
              >
                {error}
              </p>
            )}

            <Button type="submit" disabled={submitting} className="w-full">
              <LockKeyhole className="h-4 w-4" aria-hidden="true" />
              {submitting ? 'Signing in…' : 'Sign in'}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </form>

          <p className="mt-5 text-xs text-ink-mute">
            Shoppers sign in on the storefront instead. Staff accounts are
            managed by a superuser.
          </p>
        </div>
      </div>
    </div>
  );
}
