import { useMemo, useState } from 'react';
import { ArrowUpRight, Sparkles } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatDateLong, readingDNA } from '../lib/books.js';
import * as api from '../services/api.js';
import BookCard from '../components/BookCard.jsx';
import Stars from '../components/Stars.jsx';

const INPUT_CLASS =
  'w-full px-4 py-3 rounded-[10px] bg-white border-[1.5px] border-[#0F1C2E]/30 focus:border-[#1D4ED8] text-[14px] outline-none';

function friendlyError(error) {
  if (error instanceof TypeError) return 'Could not reach the Ketaby API.';
  return error?.message || 'Something went wrong. Please try again.';
}

export default function ShelfPage() {
  const {
    booksById,
    navigateTo,
    user,
    signOut,
    showToast,
    readingByBookId,
    myReviews,
    refreshUser,
  } = useStore();
  const [shelfTab, setShelfTab] = useState('My books');
  const [shelfSubTab, setShelfSubTab] = useState('read');

  const preferences = user?.preferences || {};
  const goalTarget = Number(preferences.goalTarget) > 0 ? Number(preferences.goalTarget) : 20;

  const entries = useMemo(() => Object.values(readingByBookId), [readingByBookId]);
  const readBooks = entries.filter((e) => e.status === 'read');
  const readingBooks = entries.filter((e) => e.status === 'currently_reading');
  const wantBooks = entries.filter((e) => e.status === 'want_to_read');
  const trackedBooks = entries
    .map((e) => booksById[e.bookId])
    .filter(Boolean);
  const dna = useMemo(() => readingDNA(trackedBooks), [trackedBooks]);

  const [prefForm, setPrefForm] = useState({
    language: preferences.language || 'English',
    format: preferences.format || 'Paperback',
    pace: preferences.pace || 'Unhurried',
    goalTarget: String(goalTarget),
  });
  const [profileForm, setProfileForm] = useState({
    firstName: user?.firstName || '',
    lastName: user?.lastName || '',
    email: user?.email || '',
  });
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  if (!user) {
    return (
      <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-14">
        <div className="bg-white rounded-[24px] border border-[#DCE3EC] p-12 text-center space-y-4 max-w-[560px] mx-auto">
          <h1 className="text-[26px] font-extrabold">Sign in to see your shelf</h1>
          <p className="text-[14.5px] text-[#475569]">
            Your reading lists, ratings, and notes live here once you&apos;re signed in.
          </p>
          <button
            type="button"
            onClick={() => navigateTo('signin')}
            className="px-6 py-3 rounded-full bg-[#1D4ED8] text-white text-[14px] font-semibold border-[1.5px] border-[#0F1C2E] cursor-pointer"
          >
            Sign in
          </button>
        </div>
      </section>
    );
  }

  const subTabs = [
    { id: 'read', label: `Read (${readBooks.length})` },
    { id: 'currently_reading', label: `Currently reading (${readingBooks.length})` },
    { id: 'want_to_read', label: `Want to read (${wantBooks.length})` },
  ];
  const activeEntries =
    shelfSubTab === 'read'
      ? readBooks
      : shelfSubTab === 'currently_reading'
        ? readingBooks
        : wantBooks;
  const latestReview = myReviews[0];
  const firstName = user.firstName || user.username;
  const memberSince = user.dateJoined
    ? new Date(user.dateJoined).toLocaleDateString('en-US', { month: 'long', year: 'numeric' })
    : '';

  const savePreferences = async (e) => {
    e.preventDefault();
    setFormError('');
    setSaving(true);
    try {
      await api.updatePreferences({
        ...preferences,
        language: prefForm.language,
        format: prefForm.format,
        pace: prefForm.pace,
        goalTarget: Math.max(1, Number(prefForm.goalTarget) || 20),
      });
      await refreshUser();
      showToast('Preferences saved');
    } catch (err) {
      setFormError(friendlyError(err));
    } finally {
      setSaving(false);
    }
  };

  const saveProfile = async (e) => {
    e.preventDefault();
    setFormError('');
    setSaving(true);
    try {
      await api.updateProfile(profileForm);
      await refreshUser();
      showToast('Profile updated');
    } catch (err) {
      setFormError(friendlyError(err));
    } finally {
      setSaving(false);
    }
  };

  const sublineFor = (entry) => {
    if (entry.finishedDate) return `Finished ${formatDateLong(entry.finishedDate)}`;
    if (entry.rating) return `Your rating: ${entry.rating}/5`;
    return '';
  };

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-10 md:py-14 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <div className="text-[11px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8] mb-1.5">
            YOUR OWN LITTLE LITERARY WORLD
          </div>
          <h1 className="text-[38px] sm:text-[44px] font-extrabold tracking-[-0.03em]">
            Hello, {firstName}.
          </h1>
          <p className="text-[14px] text-[#475569] mt-1">
            A curious mind. A growing shelf.
            {memberSince && ` Member since ${memberSince}.`}
          </p>
        </div>
        <div className="flex items-center gap-3 self-start sm:self-auto">
          <button
            type="button"
            onClick={async () => {
              await signOut();
              showToast('Signed out');
              navigateTo('home');
            }}
            className="px-4 py-2 rounded-full border border-[#0F1C2E] bg-white text-[13px] font-semibold hover:bg-[#E6ECF3] cursor-pointer"
          >
            Sign out
          </button>
          <button
            type="button"
            onClick={() => setShelfTab('Account settings')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-[#0F1C2E] bg-white text-[13px] font-semibold hover:bg-[#E6ECF3] cursor-pointer"
          >
            <span>Edit profile</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { val: String(readBooks.length), label: 'books read' },
          { val: String(myReviews.length), label: 'books rated' },
          { val: String(wantBooks.length), label: 'saved for later' },
          { val: `${readBooks.length} / ${goalTarget}`, label: 'yearly reading goal' },
        ].map((stat, idx) => (
          <div key={idx} className="bg-[#E3ECF9] rounded-[16px] p-5 sm:p-6 border border-[#0F1C2E]/10">
            <div className="text-[28px] sm:text-[32px] font-extrabold tracking-tight">{stat.val}</div>
            <div className="text-[13px] text-[#475569] mt-1">{stat.label}</div>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-2 border-b border-[#DCE3EC] pb-3">
        {['My books', 'Ratings & reviews', 'Reading preferences', 'Account settings'].map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => {
              setShelfTab(tab);
              setFormError('');
            }}
            className={`px-4 py-2 rounded-full text-[13px] font-semibold transition-colors cursor-pointer ${
              shelfTab === tab ? 'bg-[#1D4ED8] text-white' : 'text-[#475569] hover:bg-[#E6ECF3]'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {shelfTab === 'Reading preferences' ? (
        <form onSubmit={savePreferences} className="bg-white rounded-[20px] border border-[#DCE3EC] p-6 sm:p-8 space-y-5 max-w-[640px]">
          <h2 className="text-[20px] font-extrabold">Reading preferences</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] font-semibold mb-1.5">Language</label>
              <select value={prefForm.language} onChange={(e) => setPrefForm({ ...prefForm, language: e.target.value })} className={INPUT_CLASS}>
                <option>English</option>
                <option>Arabic</option>
                <option>French</option>
              </select>
            </div>
            <div>
              <label className="block text-[12px] font-semibold mb-1.5">Format</label>
              <select value={prefForm.format} onChange={(e) => setPrefForm({ ...prefForm, format: e.target.value })} className={INPUT_CLASS}>
                <option>Paperback</option>
                <option>Hardcover</option>
                <option>Ebook</option>
                <option>Audio book</option>
              </select>
            </div>
            <div>
              <label className="block text-[12px] font-semibold mb-1.5">Pace</label>
              <select value={prefForm.pace} onChange={(e) => setPrefForm({ ...prefForm, pace: e.target.value })} className={INPUT_CLASS}>
                <option>Unhurried</option>
                <option>Moderate</option>
                <option>Fast</option>
              </select>
            </div>
            <div>
              <label className="block text-[12px] font-semibold mb-1.5">Yearly reading goal (books)</label>
              <input type="number" min="1" value={prefForm.goalTarget} onChange={(e) => setPrefForm({ ...prefForm, goalTarget: e.target.value })} className={INPUT_CLASS} />
            </div>
          </div>
          {formError && <p className="text-[13px] text-red-600">{formError}</p>}
          <button type="submit" disabled={saving} className="px-6 py-3 rounded-full bg-[#1D4ED8] text-white text-[14px] font-semibold border-[1.5px] border-[#0F1C2E] cursor-pointer disabled:opacity-60">
            {saving ? 'Saving…' : 'Save preferences'}
          </button>
        </form>
      ) : shelfTab === 'Account settings' ? (
        <form onSubmit={saveProfile} className="bg-white rounded-[20px] border border-[#DCE3EC] p-6 sm:p-8 space-y-5 max-w-[640px]">
          <h2 className="text-[20px] font-extrabold">Account settings</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] font-semibold mb-1.5">First name</label>
              <input value={profileForm.firstName} onChange={(e) => setProfileForm({ ...profileForm, firstName: e.target.value })} className={INPUT_CLASS} />
            </div>
            <div>
              <label className="block text-[12px] font-semibold mb-1.5">Last name</label>
              <input value={profileForm.lastName} onChange={(e) => setProfileForm({ ...profileForm, lastName: e.target.value })} className={INPUT_CLASS} />
            </div>
          </div>
          <div>
            <label className="block text-[12px] font-semibold mb-1.5">Email address</label>
            <input type="email" required value={profileForm.email} onChange={(e) => setProfileForm({ ...profileForm, email: e.target.value })} className={INPUT_CLASS} />
          </div>
          <p className="text-[12.5px] text-[#64748B]">Username: {user.username}{memberSince && ` · Member since ${memberSince}`}</p>
          {formError && <p className="text-[13px] text-red-600">{formError}</p>}
          <button type="submit" disabled={saving} className="px-6 py-3 rounded-full bg-[#1D4ED8] text-white text-[14px] font-semibold border-[1.5px] border-[#0F1C2E] cursor-pointer disabled:opacity-60">
            {saving ? 'Saving…' : 'Save changes'}
          </button>
        </form>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          <div className="lg:col-span-4 space-y-5">
            <div className="bg-white rounded-[20px] border border-[#DCE3EC] p-6 space-y-5">
              <h3 className="text-[16px] font-extrabold">Your reading DNA</h3>
              <div>
                <div className="text-[10px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8] mb-2">FAVORITE GENRES</div>
                <div className="flex flex-wrap gap-1.5">
                  {dna.genres.length > 0 ? dna.genres.map((g) => (
                    <span key={g} className="px-3 py-1 rounded-full bg-[#F3F5F8] text-[12px] font-medium">{g}</span>
                  )) : <span className="text-[12.5px] text-[#64748B]">Track a book below to build your DNA.</span>}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8] mb-2">THE MOODS YOU LOVE</div>
                <div className="flex flex-wrap gap-1.5">
                  {dna.moods.length > 0 ? dna.moods.map((m) => (
                    <span key={m} className="px-3 py-1 rounded-full bg-[#E3ECF9] text-[#1D4ED8] text-[12px] font-medium">{m}</span>
                  )) : <span className="text-[12.5px] text-[#64748B]">—</span>}
                </div>
              </div>
              <div>
                <div className="text-[10px] font-bold tracking-[0.08em] uppercase text-[#1D4ED8] mb-2">YOUR PREFERENCES</div>
                <div className="space-y-1.5 text-[13px]">
                  <div className="flex justify-between"><span className="text-[#64748B]">Language</span><span className="font-semibold">{preferences.language || 'Not set'}</span></div>
                  <div className="flex justify-between"><span className="text-[#64748B]">Format</span><span className="font-semibold">{preferences.format || 'Not set'}</span></div>
                  <div className="flex justify-between"><span className="text-[#64748B]">Pace</span><span className="font-semibold">{preferences.pace || 'Not set'}</span></div>
                </div>
              </div>
              <button type="button" onClick={() => setShelfTab('Reading preferences')} className="inline-flex items-center gap-1 text-[13px] font-semibold text-[#1D4ED8] hover:underline cursor-pointer">
                <span>Update preferences</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="bg-[#F5C451] rounded-[20px] border border-[#0F1C2E]/15 p-6 space-y-2">
              <div className="flex items-center gap-1.5 font-extrabold text-[15px]">
                <Sparkles className="w-4 h-4" />
                <span>Better with every book</span>
              </div>
              <p className="text-[13px] text-[#0F1C2E]/85 leading-[1.5]">
                Your ratings help your AI concierge find stories that feel like you.
              </p>
            </div>
          </div>

          <div className="lg:col-span-8 space-y-8">
            {shelfTab === 'Ratings & reviews' ? (
              myReviews.length === 0 ? (
                <div className="bg-white rounded-[20px] border border-[#DCE3EC] p-8 text-[14px] text-[#475569]">
                  No reviews yet. Open a book and share your first reading note.
{' '}
                  <button type="button" onClick={() => navigateTo('discover')} className="text-[#1D4ED8] font-semibold hover:underline cursor-pointer">Browse books</button>
                </div>
              ) : (
                <div className="space-y-4">
                  {myReviews.map((review) => (
                    <div key={review.id} className="bg-white rounded-[18px] border border-[#DCE3EC] p-6 space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <button type="button" onClick={() => review.bookId && navigateTo('book', review.bookId)} className="font-bold text-[15px] text-[#1D4ED8] hover:underline cursor-pointer">
                          {review.bookTitle || 'Your review'}
                        </button>
                        <span className="text-[12px] text-[#64748B]">{formatDateLong(review.createdAt)}</span>
                      </div>
                      <Stars rating={review.rating} />
                      {review.title && <div className="text-[13px] font-semibold">{review.title}</div>}
                      <p className="text-[14px] text-[#334155]">{review.quote}</p>
                    </div>
                  ))}
                </div>
              )
            ) : (
              <>
                <div>
                  <h2 className="text-[22px] font-extrabold mb-3">The books that stayed with you.</h2>
                  <div className="flex items-center gap-5 text-[13px] font-semibold border-b border-[#DCE3EC] pb-2.5 mb-6">
                    {subTabs.map((st) => (
                      <button
                        key={st.id}
                        type="button"
                        onClick={() => setShelfSubTab(st.id)}
                        className={`cursor-pointer pb-1 ${shelfSubTab === st.id ? 'text-[#1D4ED8] border-b-2 border-[#1D4ED8]' : 'text-[#64748B]'}`}
                      >
                        {st.label}
                      </button>
                    ))}
                  </div>

                  {activeEntries.length === 0 ? (
                    <p className="text-[14px] text-[#64748B]">
                      Nothing here yet — open a book and use “Want to read”, “Currently reading” or “Read” to track it.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
                      {activeEntries.map((entry) => {
                        const book = booksById[entry.bookId];
                        if (!book) return null;
                        return <BookCard key={entry.id || book.id} book={book} subline={sublineFor(entry)} />;
                      })}
                    </div>
                  )}
                </div>

                <div className="bg-white rounded-[20px] border border-[#DCE3EC] p-6 space-y-3">
                  <div className="text-[15px] font-extrabold">Your latest reading note</div>
                  {latestReview ? (
                    <>
                      <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
                        <button type="button" onClick={() => latestReview.bookId && navigateTo('book', latestReview.bookId)} className="font-bold text-[#1D4ED8] hover:underline cursor-pointer">
                          {latestReview.bookTitle}
                        </button>
                        <Stars rating={latestReview.rating} sizeClass="w-3.5 h-3.5" />
                        <span className="text-[#64748B]">{formatDateLong(latestReview.createdAt)}</span>
                      </div>
                      <p className="text-[14px] italic text-[#334155]">&ldquo;{latestReview.quote}&rdquo;</p>
                      <div className="flex items-center gap-5 pt-1 text-[12.5px] font-semibold text-[#1D4ED8]">
                        <button type="button" onClick={() => latestReview.bookId && navigateTo('book', latestReview.bookId)} className="hover:underline cursor-pointer">
                          View book ↗
                        </button>
                        <button type="button" onClick={() => setShelfTab('Ratings & reviews')} className="hover:underline cursor-pointer">
                          View all my reviews ↗
                        </button>
                      </div>
                    </>
                  ) : (
                    <p className="text-[14px] text-[#64748B]">No reading notes yet — your latest review will appear here.</p>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
