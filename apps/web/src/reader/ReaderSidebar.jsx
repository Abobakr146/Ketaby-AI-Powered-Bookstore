import { useEffect, useRef, useState } from 'react';
import {
  Bookmark,
  BookmarkPlus,
  List,
  Loader2,
  Search,
  Trash2,
  X,
} from 'lucide-react';

function OutlineItems({ items, depth = 0, onGoToPage }) {
  return (
    <ul className="reader-outline-list" data-depth={depth}>
      {items.map((item, index) => (
        <li key={`${item.title}-${item.page ?? 'x'}-${index}`}>
          {item.page ? (
            <button
              type="button"
              className="reader-outline-link"
              style={{ paddingLeft: `${12 + depth * 14}px` }}
              onClick={() => onGoToPage(item.page, 'smooth')}
            >
              {item.title || `Page ${item.page}`}
              <span className="reader-outline-page">{item.page}</span>
            </button>
          ) : (
            <div
              className="reader-outline-label"
              style={{ paddingLeft: `${12 + depth * 14}px` }}
            >
              {item.title}
            </div>
          )}
          {item.items?.length > 0 && (
            <OutlineItems items={item.items} depth={depth + 1} onGoToPage={onGoToPage} />
          )}
        </li>
      ))}
    </ul>
  );
}

function SearchPanel({ doc, numPages, onGoToPage }) {
  const [query, setQuery] = useState('');
  const [searchedTerm, setSearchedTerm] = useState('');
  const [results, setResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState('');
  const [progress, setProgress] = useState('');
  const runIdRef = useRef(0);

  useEffect(
    () => () => {
      runIdRef.current += 1;
    },
    []
  );

  const runSearch = async (event) => {
    event.preventDefault();
    const term = query.trim();
    if (!term || !doc) return;
    const runId = runIdRef.current + 1;
    runIdRef.current = runId;
    setSearching(true);
    setError('');
    setResults([]);
    setSearchedTerm(term);
    setProgress('Searching…');
    const lowerTerm = term.toLocaleLowerCase();
    const found = [];
    try {
      for (let pageNumber = 1; pageNumber <= numPages; pageNumber += 1) {
        if (runIdRef.current !== runId) return;
        const page = await doc.getPage(pageNumber);
        const textContent = await page.getTextContent();
        const text = textContent.items
          .map((item) => item.str || '')
          .join(' ')
          .replace(/\s+/g, ' ')
          .trim();
        const index = text.toLocaleLowerCase().indexOf(lowerTerm);
        if (index !== -1) {
          const start = Math.max(0, index - 40);
          const end = Math.min(text.length, index + term.length + 80);
          found.push({
            page: pageNumber,
            snippet: `${start > 0 ? '…' : ''}${text.slice(start, end)}${end < text.length ? '…' : ''}`,
          });
          setResults([...found]);
          setProgress(`Found ${found.length} page${found.length === 1 ? '' : 's'} so far…`);
        }
        if (pageNumber % 6 === 0) {
          await new Promise((resolve) => setTimeout(resolve, 0));
        }
      }
      if (runIdRef.current === runId) {
        setProgress(
          found.length
            ? `${found.length} page${found.length === 1 ? '' : 's'} match “${term}”`
            : `No pages match “${term}”`
        );
      }
    } catch (searchError) {
      if (runIdRef.current === runId) {
        setError(searchError?.message || 'Search could not be completed.');
      }
    } finally {
      if (runIdRef.current === runId) setSearching(false);
    }
  };

  return (
    <div className="reader-panel-body">
      <form onSubmit={runSearch} className="reader-search-form">
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search the text of this book"
          aria-label="Search in book"
          className="reader-search-input"
        />
        <button
          type="submit"
          className="reader-search-submit"
          disabled={searching || !query.trim() || !doc}
        >
          {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
          <span>{searching ? 'Searching' : 'Search'}</span>
        </button>
      </form>
      {error && <p className="reader-panel-error">{error}</p>}
      {progress && !error && (
        <p className="reader-panel-hint" aria-live="polite">
          {progress}
        </p>
      )}
      {results.length > 0 && (
        <ul className="reader-search-results">
          {results.map((result) => (
            <li key={result.page}>
              <button
                type="button"
                className="reader-search-result"
                onClick={() => onGoToPage(result.page, 'smooth')}
              >
                <span className="reader-search-page">Page {result.page}</span>
                <span className="reader-search-snippet">{result.snippet}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {!searching && searchedTerm && results.length === 0 && !error && (
        <p className="reader-panel-hint">No matching pages found.</p>
      )}
      {!searchedTerm && (
        <p className="reader-panel-hint">
          Find words or phrases in the loaded book text. Select a result to jump to that page.
        </p>
      )}
    </div>
  );
}

function PanelHeader({ icon, title, onClose }) {
  return (
    <div className="reader-panel-header">
      <div className="reader-panel-title">
        {icon}
        <span>{title}</span>
      </div>
      <button type="button" className="reader-tool-btn" aria-label="Close panel" onClick={onClose}>
        <X className="h-5 w-5" />
      </button>
    </div>
  );
}

export default function ReaderSidebar({
  panel,
  doc,
  numPages,
  currentPage,
  outline,
  outlineLoading,
  bookmarks,
  addingBookmark,
  onClose,
  onGoToPage,
  onAddBookmark,
  onDeleteBookmark,
}) {
  if (!panel) return null;
  const titles = { outline: 'Contents', bookmarks: 'Bookmarks', search: 'Search' };
  const icons = {
    outline: <List className="h-4 w-4" />,
    bookmarks: <Bookmark className="h-4 w-4" />,
    search: <Search className="h-4 w-4" />,
  };
  return (
    <>
      <div className="reader-sidebar-backdrop" onClick={onClose} aria-hidden="true" />
      <aside className="reader-sidebar" aria-label={titles[panel]}>
        <PanelHeader icon={icons[panel]} title={titles[panel]} onClose={onClose} />
        {panel === 'outline' && (
          <div className="reader-panel-body">
            {outlineLoading ? (
              <p className="reader-panel-hint">
                <Loader2 className="mr-2 inline h-4 w-4 animate-spin" />
                Loading contents…
              </p>
            ) : outline && outline.length > 0 ? (
              <OutlineItems items={outline} onGoToPage={onGoToPage} />
            ) : (
              <p className="reader-panel-hint">
                This PDF does not include a table of contents.
              </p>
            )}
          </div>
        )}
        {panel === 'bookmarks' && (
          <div className="reader-panel-body">
            <button
              type="button"
              className="reader-add-bookmark"
              onClick={onAddBookmark}
              disabled={addingBookmark}
            >
              {addingBookmark ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <BookmarkPlus className="h-4 w-4" />
              )}
              <span>Bookmark page {currentPage}</span>
            </button>
            {bookmarks.length === 0 ? (
              <p className="reader-panel-hint">
                No bookmarks yet. Add one to mark a page you want to revisit.
              </p>
            ) : (
              <ul className="reader-bookmark-list">
                {bookmarks.map((bookmark) => (
                  <li key={bookmark.id} className="reader-bookmark-item">
                    <button
                      type="button"
                      className="reader-bookmark-link"
                      onClick={() => onGoToPage(bookmark.page, 'smooth')}
                    >
                      <span className="reader-bookmark-label">
                        {bookmark.label || `Page ${bookmark.page}`}
                      </span>
                      <span className="reader-bookmark-meta">Page {bookmark.page}</span>
                    </button>
                    <button
                      type="button"
                      className="reader-tool-btn reader-bookmark-delete"
                      aria-label={`Delete bookmark for page ${bookmark.page}`}
                      onClick={() => onDeleteBookmark(bookmark.id)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        {panel === 'search' && (
          <SearchPanel doc={doc} numPages={numPages} onGoToPage={onGoToPage} />
        )}
      </aside>
    </>
  );
}
