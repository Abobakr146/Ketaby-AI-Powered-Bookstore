import { useState } from 'react';
import { ArrowUpRight } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import BookCover from '../components/BookCover.jsx';

const INPUT_CLASS =
  'w-full px-4 py-3 rounded-[10px] bg-white border-[1.5px] border-[#0F1C2E]/30 focus:border-[#1D4ED8] text-[14px] outline-none';

function friendlyError(error) {
  if (error instanceof TypeError) {
    return 'Could not reach the Ketaby API. Start the backend (apps/api on port 8000) or check VITE_API_URL.';
  }
  return error?.message || 'Something went wrong. Please try again.';
}

export default function SignInPage() {
  const { books, navigateTo, signIn, register, showToast } = useStore();
  const [signInMode, setSignInMode] = useState('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const sideBooks = [books[0], books[2]].filter(Boolean);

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
      navigateTo('shelf');
    } catch (err) {
      setError(friendlyError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
        <div className="lg:col-span-5 space-y-6">
          <div>
            <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8] mb-2">
              YOUR NEXT CHAPTER STARTS HERE
            </div>
            <h1 className="text-[38px] sm:text-[44px] font-extrabold tracking-[-0.03em] leading-[1.05]">
              {signInMode === 'signin' ? 'Good to have you back.' : 'Create your shelf.'}
            </h1>
            <p className="text-[15px] text-[#475569] mt-3 leading-[1.6]">
              Your shelves, your notes, your next great read. All right where you left them.
            </p>
          </div>

          <button
            type="button"
            onClick={() => showToast('Google sign-in is not configured yet — please use email.')}
            className="w-full py-3 rounded-full bg-white border-[1.5px] border-[#0F1C2E] text-[14px] font-semibold hover:bg-[#E6ECF3] transition-colors cursor-pointer"
          >
            Continue with Google
          </button>

          <div className="flex items-center gap-3 text-[12px] text-[#64748B]">
            <div className="flex-1 h-[1px] bg-[#DCE3EC]" />
            <span>or sign in with your email</span>
            <div className="flex-1 h-[1px] bg-[#DCE3EC]" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-[12px] font-semibold mb-1.5">Email address</label>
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
              <label className="block text-[12px] font-semibold mb-1.5">Password</label>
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
                  className="accent-[#1D4ED8]"
                />
                <span>Remember me</span>
              </label>
              <button
                type="button"
                onClick={() =>
                  showToast('Password reset is not wired up yet — please contact support.')
                }
                className="text-[#1D4ED8] font-medium hover:underline cursor-pointer"
              >
                Forgot password?
              </button>
            </div>

            {error && (
              <p className="text-[13px] text-red-600 bg-red-50 border border-red-200 rounded-[10px] px-4 py-3">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3.5 rounded-full bg-[#1D4ED8] text-white text-[14px] font-semibold border-[1.5px] border-[#0F1C2E] inline-flex items-center justify-center gap-2 hover:-translate-y-0.5 transition-transform cursor-pointer disabled:opacity-60"
              style={{ boxShadow: '3px 4px 0px #0F1C2E' }}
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

          <p className="text-[13px] text-center text-[#475569]">
            {signInMode === 'signin' ? 'New to Ketaby?' : 'Already have a shelf?'}{' '}
            <button
              type="button"
              onClick={() => {
                setError('');
                setSignInMode((m) => (m === 'signin' ? 'signup' : 'signin'));
              }}
              className="text-[#1D4ED8] font-semibold hover:underline cursor-pointer"
            >
              {signInMode === 'signin' ? 'Create an account' : 'Sign in'}
            </button>
          </p>
        </div>

        <div className="lg:col-span-7">
          <div className="bg-[#C9D9EE] rounded-[28px] p-8 sm:p-12 flex flex-col justify-between min-h-[540px] relative overflow-hidden">
            <div>
              <h2 className="text-[32px] sm:text-[38px] font-extrabold tracking-[-0.025em] leading-[1.08] text-[#0F1C2E] max-w-[340px]">
                A shelf that feels like you.
              </h2>
              <p className="text-[14px] text-[#1E293B] mt-2">
                Thoughtfully human. Intelligently matched.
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

            <div className="space-y-3">
              <div className="text-[10px] font-bold tracking-[0.08em] uppercase">
                GOOD BOOKS. BETTER CONNECTIONS.
              </div>
              <p className="text-[13.5px] text-[#1E293B]">
                Save your favorites. Find your people. Let a good book surprise you.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
