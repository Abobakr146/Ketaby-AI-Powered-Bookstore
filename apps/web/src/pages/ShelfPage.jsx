import { useEffect, useMemo, useState } from 'react';
import { ArrowUpRight, BookOpen } from 'lucide-react';
import { useStore } from '../context/StoreContext.jsx';
import { formatDateLong, readingDNA } from '../lib/books.js';
import * as api from '../services/api.js';
import BookCard from '../components/BookCard.jsx';
import Stars from '../components/Stars.jsx';

const INPUT_CLASS =
  'w-full px-4 py-3 rounded-[4px] bg-[#FCFAF5] border border-[#26231D]/20 focus:border-[#2F4A3C] text-[14px] outline-none transition-colors';

const LABEL_CLASS = 'block text-[11px] font-semibold uppercase tracking-[0.06em] text-[#5A5347] mb-1.5';

function friendlyError(error) {
  if (error instanceof TypeError) return 'Could not reach the Ketaby API.';
  return error?.message || 'Something went wrong. Please try again.';
}

function pickPreference(preferences, keys) {
  for (const key of keys) {
    if (preferences[key] !== undefined && preferences[key] !== null && preferences[key] !== '') {
      return preferences[key];
    }
  }
  return '';
}

function preferenceListText(value, separator) {
  if (Array.isArray(value)) return value.join(separator);
  if (typeof value === 'string') {
    try {
      const parsed = JSON.parse(value);
      if (Array.isArray(parsed)) return parsed.join(separator);
    } catch {
      // Plain form text is stored as-is.
    }
    return value;
  }
  return '';
}

function parsePreferenceList(text, { perLine = false } = {}) {
  const parts = String(text || '').split(perLine ? /\r?\n/ : /[\n,]/);
  const seen = new Set();
  const values = [];
  for (const part of parts) {
    const value = part.trim();
    const key = value.toLowerCase();
    if (value && !seen.has(key)) {
      seen.add(key);
      values.push(value);
    }
  }
  return values;
}

const TOPIC_PREFERENCE_KEYS = [
  'preferredTopics',
  'preferred_topics',
  'favoriteTopics',
  'favorite_topics',
];
const AUTHOR_PREFERENCE_KEYS = ['favoriteAuthors', 'favorite_authors'];
const GOAL_PREFERENCE_KEYS = ['goals', 'readingGoals', 'reading_goals'];

export default function ShelfPage() {
  const {
    booksById,
    navigateTo,
    openReader,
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
    format: preferences.format || 'Ebook',
    pace: preferences.pace || 'Unhurried',
    goalTarget: String(goalTarget),
    preferredTopics: preferenceListText(
      pickPreference(preferences, TOPIC_PREFERENCE_KEYS),
      ', '
    ),
    favoriteAuthors: preferenceListText(
      pickPreference(preferences, AUTHOR_PREFERENCE_KEYS),
      ', '
    ),
    goals: preferenceListText(pickPreference(preferences, GOAL_PREFERENCE_KEYS), '\n'),
  });
  const [profileForm, setProfileForm] = useState({
    firstName: user?.firstName || '',
    lastName: user?.lastName || '',
    email: user?.email || '',
  });
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [continueEntries, setContinueEntries] = useState([]);

  useEffect(() => {
    if (!user) {
      setContinueEntries([]);
      return undefined;
    }
    let cancelled = false;
    api
      .fetchContinueReading(8)
      .then((entries) => {
        if (!cancelled) setContinueEntries(entries);
      })
      .catch(() => {
        if (!cancelled) setContinueEntries([]);
      });
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (!user) {
    return (
      <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-16">
        <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-12 text-center space-y-4 max-w-[560px] mx-auto">
          <h1 className="font-serif text-[30px] font-semibold">Sign in to see your shelf</h1>
          <p className="reading-text text-[17px] text-[#5A5347]">
            Your reading lists, ratings, and notes live here once you&apos;re signed in.
          </p>
          <button
            type="button"
            onClick={() => navigateTo('signin')}
            className="px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer"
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
        preferredTopics: parsePreferenceList(prefForm.preferredTopics),
        favoriteAuthors: parsePreferenceList(prefForm.favoriteAuthors),
        goals: parsePreferenceList(prefForm.goals, { perLine: true }),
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

  const ghostButton =
    'px-4 py-2 rounded-[3px] border border-[#26231D]/20 bg-[#FCFAF5] text-[12px] font-semibold uppercase tracking-[0.06em] hover:border-[#2F4A3C] hover:text-[#2F4A3C] transition-colors cursor-pointer';

  const primaryButton =
    'px-6 py-3 rounded-[3px] bg-[#2F4A3C] text-[#F5F0E6] text-[12.5px] font-semibold uppercase tracking-[0.08em] hover:bg-[#243A2E] transition-colors cursor-pointer disabled:opacity-60';

  return (
    <section className="max-w-[1220px] mx-auto px-5 sm:px-8 py-12 md:py-16 space-y-9">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-5">
        <div>
          <div className="eyebrow text-[#2F4A3C] mb-3">Your own little literary world</div>
          <h1 className="font-serif text-[40px] sm:text-[48px] font-semibold tracking-[-0.02em]">
            Hello, {firstName}.
          </h1>
          <p className="reading-text text-[16.5px] text-[#5A5347] mt-2">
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
            className={ghostButton}
          >
            Sign out
          </button>
          <button
            type="button"
            onClick={() => setShelfTab('Account settings')}
            className={`${ghostButton} inline-flex items-center gap-1.5`}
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
          <div key={idx} className="bg-[#EDE5D6] rounded-[4px] p-5 sm:p-6 border border-[#DBD1BF]">
            <div className="font-serif text-[32px] sm:text-[36px] font-semibold tracking-tight text-[#26231D]">
              {stat.val}
            </div>
            <div className="eyebrow text-[10px] text-[#8A8072] mt-2">{stat.label}</div>
          </div>
        ))}
      </div>

      {continueEntries.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-end justify-between gap-4">
            <div>
              <div className="eyebrow text-[10px] text-[#2F4A3C] mb-1">Your digital library</div>
              <h2 className="font-serif text-[24px] font-semibold">Continue reading</h2>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
            {continueEntries.map((entry) => {
              const percent = Math.max(
                1,
                Math.round(Number(entry.progress?.progressBps || 0) / 100)
              );
              const author = (entry.book.author || []).map((a) => a.name).join(', ');
              return (
                <button
                  key={entry.book.id}
                  type="button"
                  onClick={() => openReader(entry.book.id)}
                  className="flex items-center gap-4 rounded-[5px] border border-[#DBD1BF] bg-[#FCFAF5] p-3.5 text-left transition-colors hover:border-[#2F4A3C] hover:bg-[#F7F2E7] cursor-pointer"
                >
                  {entry.book.coverUrl ? (
                    <img
                      src={entry.book.coverUrl}
                      alt=""
                      loading="lazy"
                      className="h-[76px] w-[52px] shrink-0 rounded-[2px] border border-[#DBD1BF] object-cover"
                    />
                  ) : (
                    <div className="flex h-[76px] w-[52px] shrink-0 items-center justify-center rounded-[2px] border border-[#DBD1BF] bg-[#EDE5D6] text-[#8A8072]">
                      <BookOpen className="h-4 w-4" />
                    </div>
                  )}
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="line-clamp-2 font-serif text-[17px] font-semibold leading-snug text-[#26231D]">
                      {entry.book.title}
                    </div>
                    {author && (
                      <div className="truncate text-[12px] text-[#8A8072]">{author}</div>
                    )}
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#E5DCCB]">
                      <div
                        className="h-full rounded-full bg-[#2F4A3C]"
                        style={{ width: `${percent}%` }}
                      />
                    </div>
                    <div className="flex items-center justify-between text-[11px] font-medium text-[#5A5347]">
                      <span>
                        Page {entry.progress?.page || 1} · {percent}%
                      </span>
                      <span className="font-semibold uppercase tracking-[0.05em] text-[#2F4A3C]">
                        Continue →
                      </span>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-7 border-b border-[#DBD1BF]">
        {['My books', 'Ratings & reviews', 'Reading preferences', 'Account settings'].map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => {
              setShelfTab(tab);
              setFormError('');
            }}
            className={`px-1 py-3 text-[13px] font-semibold transition-colors cursor-pointer border-b-2 -mb-px ${
              shelfTab === tab
                ? 'border-[#2F4A3C] text-[#2F4A3C]'
                : 'border-transparent text-[#8A8072] hover:text-[#26231D]'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {shelfTab === 'Reading preferences' ? (
        <form onSubmit={savePreferences} className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-7 sm:p-9 space-y-6 max-w-[660px]">
          <h2 className="font-serif text-[24px] font-semibold">Reading preferences</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div>
              <label className={LABEL_CLASS}>Language</label>
              <select value={prefForm.language} onChange={(e) => setPrefForm({ ...prefForm, language: e.target.value })} className={INPUT_CLASS}>
                <option>English</option>
                <option>Arabic</option>
                <option>French</option>
              </select>
            </div>
            <div>
              <label className={LABEL_CLASS}>Format</label>
              <select value={prefForm.format} onChange={(e) => setPrefForm({ ...prefForm, format: e.target.value })} className={INPUT_CLASS}>
                <option>Ebook</option>
                <option>Paperback</option>
                <option>Hardcover</option>
                <option>Audio book</option>
              </select>
            </div>
            <div>
              <label className={LABEL_CLASS}>Pace</label>
              <select value={prefForm.pace} onChange={(e) => setPrefForm({ ...prefForm, pace: e.target.value })} className={INPUT_CLASS}>
                <option>Unhurried</option>
                <option>Moderate</option>
                <option>Fast</option>
              </select>
            </div>
            <div>
              <label className={LABEL_CLASS}>Yearly reading goal (books)</label>
              <input type="number" min="1" value={prefForm.goalTarget} onChange={(e) => setPrefForm({ ...prefForm, goalTarget: e.target.value })} className={INPUT_CLASS} />
            </div>
          </div>
          <div className="pt-2 border-t border-[#DBD1BF] space-y-5">
            <div>
              <div className="eyebrow text-[10px] text-[#2F4A3C] mb-1">Personalize your recommendations</div>
              <p className="text-[12.5px] text-[#8A8072]">
                These details power your “Recommended for you” shelf and your personal book previews.
              </p>
            </div>
            <div>
              <label className={LABEL_CLASS}>Favorite subjects &amp; topics</label>
              <input
                value={prefForm.preferredTopics}
                onChange={(e) => setPrefForm({ ...prefForm, preferredTopics: e.target.value })}
                placeholder="e.g. Artificial intelligence, Additive manufacturing, Thermal issues"
                className={INPUT_CLASS}
              />
              <p className="text-[12px] text-[#8A8072] mt-1.5">Separate topics with commas.</p>
            </div>
            <div>
              <label className={LABEL_CLASS}>Favorite authors</label>
              <input
                value={prefForm.favoriteAuthors}
                onChange={(e) => setPrefForm({ ...prefForm, favoriteAuthors: e.target.value })}
                placeholder="e.g. Daniel Holder, Jannik Lind"
                className={INPUT_CLASS}
              />
              <p className="text-[12px] text-[#8A8072] mt-1.5">Separate authors with commas.</p>
            </div>
            <div>
              <label className={LABEL_CLASS}>Reading goals</label>
              <textarea
                rows={3}
                value={prefForm.goals}
                onChange={(e) => setPrefForm({ ...prefForm, goals: e.target.value })}
                placeholder={'One goal per line — e.g. Apply additive manufacturing to product design\nUnderstand AI in production planning'}
                className={`${INPUT_CLASS} resize-y`}
              />
              <p className="text-[12px] text-[#8A8072] mt-1.5">One goal per line.</p>
            </div>
          </div>
          {formError && <p className="text-[13px] text-[#9B3B30]">{formError}</p>}
          <button type="submit" disabled={saving} className={primaryButton}>
            {saving ? 'Saving…' : 'Save preferences'}
          </button>
        </form>
      ) : shelfTab === 'Account settings' ? (
        <form onSubmit={saveProfile} className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-7 sm:p-9 space-y-6 max-w-[660px]">
          <h2 className="font-serif text-[24px] font-semibold">Account settings</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div>
              <label className={LABEL_CLASS}>First name</label>
              <input value={profileForm.firstName} onChange={(e) => setProfileForm({ ...profileForm, firstName: e.target.value })} className={INPUT_CLASS} />
            </div>
            <div>
              <label className={LABEL_CLASS}>Last name</label>
              <input value={profileForm.lastName} onChange={(e) => setProfileForm({ ...profileForm, lastName: e.target.value })} className={INPUT_CLASS} />
            </div>
          </div>
          <div>
            <label className={LABEL_CLASS}>Email address</label>
            <input type="email" required value={profileForm.email} onChange={(e) => setProfileForm({ ...profileForm, email: e.target.value })} className={INPUT_CLASS} />
          </div>
          <p className="text-[12.5px] text-[#8A8072]">Username: {user.username}{memberSince && ` · Member since ${memberSince}`}</p>
          {formError && <p className="text-[13px] text-[#9B3B30]">{formError}</p>}
          <button type="submit" disabled={saving} className={primaryButton}>
            {saving ? 'Saving…' : 'Save changes'}
          </button>
        </form>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-9">
          <div className="lg:col-span-4 space-y-5">
            <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-7 space-y-6">
              <h3 className="font-serif text-[20px] font-semibold">Your reading interests</h3>
              <div>
                <div className="eyebrow text-[10px] text-[#2F4A3C] mb-2.5">Favorite genres</div>
                <div className="flex flex-wrap gap-1.5">
                  {dna.genres.length > 0 ? dna.genres.map((g) => (
                    <span key={g} className="px-3 py-1 rounded-[3px] bg-[#EDE5D6] border border-[#DBD1BF] text-[12px] font-medium">{g}</span>
                  )) : <span className="reading-text text-[15px] text-[#8A8072]">Track a book below to see your reading interests.</span>}
                </div>
              </div>
              <div>
                <div className="eyebrow text-[10px] text-[#2F4A3C] mb-2.5">The subjects you love</div>
                <div className="flex flex-wrap gap-1.5">
                  {dna.shelves.length > 0 ? dna.shelves.map((s) => (
                    <span key={s} className="px-3 py-1 rounded-[3px] bg-[#D5DED2] text-[#2F4A3C] text-[12px] font-medium">{s}</span>
                  )) : <span className="reading-text text-[15px] text-[#8A8072]">—</span>}
                </div>
              </div>
              <div className="pt-5 border-t border-[#DBD1BF]">
                <div className="eyebrow text-[10px] text-[#2F4A3C] mb-2.5">Your preferences</div>
                <div className="space-y-2 text-[13px]">
                  <div className="flex justify-between"><span className="text-[#8A8072]">Language</span><span className="font-medium">{preferences.language || 'Not set'}</span></div>
                  <div className="flex justify-between"><span className="text-[#8A8072]">Format</span><span className="font-medium">{preferences.format || 'Not set'}</span></div>
                  <div className="flex justify-between"><span className="text-[#8A8072]">Pace</span><span className="font-medium">{preferences.pace || 'Not set'}</span></div>
                  {preferenceListText(pickPreference(preferences, TOPIC_PREFERENCE_KEYS), ', ') && (
                    <div className="flex justify-between gap-3">
                      <span className="text-[#8A8072] shrink-0">Topics</span>
                      <span className="font-medium text-right">{preferenceListText(pickPreference(preferences, TOPIC_PREFERENCE_KEYS), ', ')}</span>
                    </div>
                  )}
                  {preferenceListText(pickPreference(preferences, AUTHOR_PREFERENCE_KEYS), ', ') && (
                    <div className="flex justify-between gap-3">
                      <span className="text-[#8A8072] shrink-0">Authors</span>
                      <span className="font-medium text-right">{preferenceListText(pickPreference(preferences, AUTHOR_PREFERENCE_KEYS), ', ')}</span>
                    </div>
                  )}
                  {preferenceListText(pickPreference(preferences, GOAL_PREFERENCE_KEYS), '; ') && (
                    <div className="flex justify-between gap-3">
                      <span className="text-[#8A8072] shrink-0">Goals</span>
                      <span className="font-medium text-right">{preferenceListText(pickPreference(preferences, GOAL_PREFERENCE_KEYS), '; ')}</span>
                    </div>
                  )}
                </div>
              </div>
              <button type="button" onClick={() => setShelfTab('Reading preferences')} className="inline-flex items-center gap-1 text-[12px] font-semibold uppercase tracking-[0.06em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[5px] hover:decoration-[#2F4A3C] cursor-pointer">
                <span>Update preferences</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            </div>

          </div>

          <div className="lg:col-span-8 space-y-8">
            {shelfTab === 'Ratings & reviews' ? (
              myReviews.length === 0 ? (
                <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-8 reading-text text-[16px] text-[#5A5347]">
                  No reviews yet. Open a book and share your first reading note.
{' '}
                  <button type="button" onClick={() => navigateTo('discover')} className="text-[#2F4A3C] font-semibold hover:underline cursor-pointer">Browse books</button>
                </div>
              ) : (
                <div className="space-y-4">
                  {myReviews.map((review) => (
                    <div key={review.id} className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-6 space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <button type="button" onClick={() => review.bookId && navigateTo('book', review.bookId)} className="font-serif font-semibold text-[18px] text-[#2F4A3C] hover:underline cursor-pointer">
                          {review.bookTitle || 'Your review'}
                        </button>
                        <span className="text-[12px] text-[#8A8072]">{formatDateLong(review.createdAt)}</span>
                      </div>
                      <div className="flex flex-wrap items-center gap-3">
                        <Stars rating={review.rating} />
                        {review.badge && (
                          <span className="text-[10px] font-semibold uppercase tracking-[0.08em] text-[#2F4A3C] bg-[#D5DED2] px-2 py-1 rounded-[3px]">
                            {review.badge}
                          </span>
                        )}
                        {review.status && review.status !== 'PUBLISHED' && (
                          <span className="text-[10px] font-semibold uppercase tracking-[0.08em] text-[#8A6D1F] bg-[#F3E9D2] px-2 py-1 rounded-[3px]">
                            {review.status === 'PENDING'
                              ? 'In moderation'
                              : review.status === 'REJECTED'
                                ? 'Needs revision'
                                : 'Not published'}
                          </span>
                        )}
                      </div>
                      {review.title && <div className="text-[13px] font-semibold">{review.title}</div>}
                      <p className="reading-text text-[16px] text-[#3D372E] leading-[1.65]">{review.quote}</p>
                      <button
                        type="button"
                        onClick={() => review.bookId && navigateTo('book', review.bookId)}
                        className="text-[11.5px] font-semibold uppercase tracking-[0.06em] text-[#2F4A3C] hover:underline cursor-pointer"
                      >
                        Edit or delete on book page ↗
                      </button>
                    </div>
                  ))}
                </div>
              )
            ) : (
              <>
                <div>
                  <h2 className="font-serif text-[27px] font-semibold mb-4">The books that stayed with you.</h2>
                  <div className="flex flex-wrap items-center gap-6 text-[13px] font-semibold border-b border-[#DBD1BF] pb-3 mb-7">
                    {subTabs.map((st) => (
                      <button
                        key={st.id}
                        type="button"
                        onClick={() => setShelfSubTab(st.id)}
                        className={`cursor-pointer pb-1 border-b-2 -mb-[13px] ${
                          shelfSubTab === st.id
                            ? 'text-[#2F4A3C] border-[#2F4A3C]'
                            : 'text-[#8A8072] border-transparent hover:text-[#26231D]'
                        }`}
                      >
                        {st.label}
                      </button>
                    ))}
                  </div>

                  {shelfSubTab === 'read' && activeEntries.length > 0 && (() => {
                    const reviewedIds = new Set(myReviews.map((r) => String(r.bookId)));
                    const unreviewed = activeEntries.find(
                      (e) => booksById[e.bookId] && !reviewedIds.has(String(e.bookId))
                    );
                    if (!unreviewed) return null;
                    const book = booksById[unreviewed.bookId];
                    return (
                      <div className="flex flex-wrap items-center justify-between gap-3 bg-[#D5DED2] border border-[#2F4A3C]/15 rounded-[4px] px-5 py-3.5 mb-6">
                        <span className="text-[13px] text-[#3D372E]">
                          You finished <strong className="font-semibold">{book.title}</strong> — share a note with other readers?
                        </span>
                        <button
                          type="button"
                          onClick={() => navigateTo('book', book.id)}
                          className="text-[11.5px] font-semibold uppercase tracking-[0.07em] text-[#2F4A3C] underline decoration-[#2F4A3C]/30 underline-offset-[4px] hover:decoration-[#2F4A3C] cursor-pointer"
                        >
                          Write a review ↗
                        </button>
                      </div>
                    );
                  })()}

                  {activeEntries.length === 0 ? (
                    <p className="reading-text text-[16px] text-[#8A8072]">
                      Nothing here yet — open a book and use “Want to read”, “Currently reading” or “Read” to track it.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
                      {activeEntries.map((entry) => {
                        const book = booksById[entry.bookId];
                        if (!book) return null;
                        return <BookCard key={entry.id || book.id} book={book} subline={sublineFor(entry)} />;
                      })}
                    </div>
                  )}
                </div>

                <div className="bg-[#FCFAF5] rounded-[6px] border border-[#DBD1BF] p-7 space-y-3.5">
                  <div className="font-serif text-[19px] font-semibold">Your latest reading note</div>
                  {latestReview ? (
                    <>
                      <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
                        <button type="button" onClick={() => latestReview.bookId && navigateTo('book', latestReview.bookId)} className="font-semibold text-[#2F4A3C] hover:underline cursor-pointer">
                          {latestReview.bookTitle}
                        </button>
                        <Stars rating={latestReview.rating} sizeClass="w-3.5 h-3.5" />
                        <span className="text-[#8A8072]">{formatDateLong(latestReview.createdAt)}</span>
                      </div>
                      <p className="reading-text text-[17px] italic leading-[1.65] text-[#3D372E]">&ldquo;{latestReview.quote}&rdquo;</p>
                      <div className="flex items-center gap-5 pt-1 text-[12px] font-semibold uppercase tracking-[0.06em] text-[#2F4A3C]">
                        <button type="button" onClick={() => latestReview.bookId && navigateTo('book', latestReview.bookId)} className="hover:underline cursor-pointer">
                          View book ↗
                        </button>
                        <button type="button" onClick={() => setShelfTab('Ratings & reviews')} className="hover:underline cursor-pointer">
                          View all my reviews ↗
                        </button>
                      </div>
                    </>
                  ) : (
                    <p className="reading-text text-[16px] text-[#8A8072]">No reading notes yet — your latest review will appear here.</p>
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
