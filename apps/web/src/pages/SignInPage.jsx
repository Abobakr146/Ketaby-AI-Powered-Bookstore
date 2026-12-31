import { useEffect, useState } from 'react';
import { ArrowUpRight } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import BookCover from '../components/BookCover.jsx';
import { GOOGLE_LOGIN_URL, fetchGoogleStatus } from '../services/api.js';

const INPUT_CLASS =
  'w-full px-4 py-3 rounded-[4px] bg-[#FCFAF5] border border-[#26231D]/20 focus:border-[#2F4A3C] text-[14px] outline-none transition-colors';

function friendlyError(error) {
  if (error instanceof TypeError) {
    return 'Could not reach the Ketaby API. Start the backend (apps/api on port 8000) or check VITE_API_URL.';
  }
  return error?.message || 'Something went wrong. Please try again.';
}

export default function SignInPage() {
  const {
    books,
    navigateTo,
    signIn,
    register,
    showToast,
    consumeReaderReturn,
    openReader,
  } = useStore();
  const [signInMode, setSignInMode] = useState('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [googleConfigured, setGoogleConfigured] = useState(false);

  const sideBooks = [books[0], books[2]].filter(Boolean);

  // Ask the API whether Google sign-in can work, so the button gives a useful
  // answer instead of navigating away and coming back with an error.
  useEffect(() => {
    let cancelled = false;
    fetchGoogleStatus()
      .then((configured) => {
        if (!cancelled) setGoogleConfigured(configured);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const startGoogleSignIn = () => {
    if (googleConfigured) {
      window.location.assign(GOOGLE_LOGIN_URL);
      return;
    }
    showToast('Google sign-in is not configured yet — please use email.');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const signedInUser =
        signInMode === 'signin'
          ? await signIn(email, password)
          : await register({ email, password, firstName: '', lastName: '' });
      showToast(
        `Welcome${signInMode === 'signin' ? ' back' : ''}, ${
          signedInUser.firstName || signedInUser.username
        }`
      );
      // If the reader gate sent the visitor here, reopen the book; otherwise
      // keep the existing post-sign-in destination (the shelf).
      const returnBookId = consumeReaderReturn();
      navigateTo('shelf');
      if (returnBookId) openReader(returnBookId);
    } catch (err) {
      setError(friendlyError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-14 md:py-20">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-center">
        <div className="lg:col-span-5 space-y-7">
          <div>
            <div className="eyebrow text-[#2F4A3C] mb-3">Your next chapter starts here</div>
            <h1 className="font-serif text-[40px] sm:text-[48px] font-semibold tracking-[-0.02em] leading-[1.05]">
              {signInMode === 'signin' ? 'Good to have you back.' : 'Create your library.'}
            </h1>
            <p className="reading-text text-[17px] text-[#5A5347] mt-4 leading-[1.65]">
              Every ebook you buy lives in your library — with your reading place, notes,
              and next great read all right where you left them.
            </p>
          </div>

          <button
            type="button"
            onClick={startGoogleSignIn}
            className="w-full py-3 rounded-[3px] bg-[#FCFAF5] border border-[#26231D]/20 text-[13px] font-medium hover:border-[#2F4A3C] transition-colors cursor-pointer"
          >
            Continue with Google
          </button>

          <div className="flex items-center gap-3 text-[11.5px] text-[#8A8072]">
            <div className="flex-1 h-px bg-[#DBD1BF]" />
            <span>or sign in with your email</span>
            <div className="flex-1 h-px bg-[#DBD1BF]" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-[0.06em] text-[#5A5347] mb-1.5">
                Email address
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className={INPUT_CLASS}
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-[0.06em] text-[#5A5347] mb-1.5">
                Password
              </label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className={INPUT_CLASS}
              />
            </div>

            <div className="flex items-center justify-between text-[13px]">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="accent-[#2F4A3C]"
                />
                <span>Remember me</span>
              </label>
              <button
                type="button"
                onClick={() =>
                  showToast('Password reset is not wired up yet — please contact support.')
                }
                className="text-[#2F4A3C] font-medium hover:underline cursor-pointer"
              >
                Forgot password?
              </button>
            </div>

            {error && (
              <p className="text-[13px] text-[#9B3B30] bg-[#F6E3DC] border border-[#C98B7B]/50 rounded-[4px] px-4 py-3">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3.5 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] inline-flex items-center justify-center gap-2 hover:bg-[#243A2E] transition-colors cursor-pointer disabled:opacity-60"
            >
              <span>
                {submitting
                  ? 'Please wait…'
                  : signInMode === 'signin'
                    ? 'Sign in'
                    : 'Create account'}
              </span>
              <ArrowUpRight className="w-4 h-4" />
            </button>
          </form>

          <p className="text-[13px] text-center text-[#5A5347]">
            {signInMode === 'signin' ? 'New to Ketaby?' : 'Already have a shelf?'}{' '}
            <button
              type="button"
              onClick={() => {
                setError('');
                setSignInMode((m) => (m === 'signin' ? 'signup' : 'signin'));
              }}
              className="text-[#2F4A3C] font-semibold hover:underline cursor-pointer"
            >
              {signInMode === 'signin' ? 'Create an account' : 'Sign in'}
            </button>
          </p>
        </div>

        <div className="lg:col-span-7">
          <div className="bg-[#D5DED2] rounded-[6px] border border-[#2F4A3C]/10 p-8 sm:p-12 flex flex-col justify-between min-h-[540px] relative overflow-hidden">
            <div className="absolute inset-4 rounded-[3px] border border-[#2F4A3C]/10 pointer-events-none" />
            <div className="relative">
              <div className="eyebrow text-[#2F4A3C]/70 mb-3">A library for your research life</div>
              <h2 className="font-serif text-[34px] sm:text-[40px] font-semibold tracking-[-0.02em] leading-[1.08] text-[#26231D] max-w-[340px]">
                Keep your references in one place.
              </h2>
              <p className="reading-text text-[16px] text-[#3D372E] mt-2.5">
                Open access. Sorted by subject.
              </p>
            </div>

            {sideBooks.length > 0 && (
              <div className="relative flex items-center justify-center my-8">
                {sideBooks[0] && (
                  <div className="-rotate-[8deg] -mr-5 z-10">
                    <BookCover
                      titleLines={sideBooks[0].coverTitle}
                      author={sideBooks[0].author}
                      bgColor={sideBooks[0].coverBg}
                      coverUrl={sideBooks[0].coverUrl}
                      size="hero"
                    />
                  </div>
                )}
                {sideBooks[1] && (
                  <div className="rotate-[6deg] z-20 translate-y-2">
                    <BookCover
                      titleLines={sideBooks[1].coverTitle}
                      author={sideBooks[1].author}
                      bgColor={sideBooks[1].coverBg}
                      coverUrl={sideBooks[1].coverUrl}
                      size="hero"
                    />
                  </div>
                )}
              </div>
            )}

            <div className="relative space-y-2">
              <div className="eyebrow text-[#2F4A3C]/70">Good books. Better connections.</div>
              <p className="reading-text text-[16px] text-[#3D372E]">
                Save your favorites. Find your people. Let a good book surprise you.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
