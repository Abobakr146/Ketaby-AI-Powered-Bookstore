import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  List,
  Maximize,
  Minimize,
  Minus,
  Plus,
  Search,
} from 'lucide-react';

function ToolButton({ label, onClick, active = false, disabled = false, children }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      aria-pressed={active || undefined}
      disabled={disabled}
      onClick={onClick}
      className={`reader-tool-btn ${active ? 'is-active' : ''}`}
    >
      {children}
    </button>
  );
}

export default function ReaderToolbar({
  title,
  currentPage,
  numPages,
  scale,
  zoomMode,
  isFullscreen,
  openPanel,
  bookmarkCount,
  onBack,
  onPrev,
  onNext,
  onPageSubmit,
  onZoomIn,
  onZoomOut,
  onFitWidth,
  onFitPage,
  onToggleFullscreen,
  onTogglePanel,
}) {
  const [pageInput, setPageInput] = useState(String(currentPage));

  useEffect(() => {
    setPageInput(String(currentPage));
  }, [currentPage]);

  const submitPage = (event) => {
    event.preventDefault();
    const parsed = Number.parseInt(pageInput, 10);
    if (Number.isFinite(parsed)) onPageSubmit(parsed);
    else setPageInput(String(currentPage));
  };

  return (
    <header className="reader-toolbar">
      <div className="reader-toolbar-group reader-toolbar-left">
        <ToolButton label="Back to book" onClick={onBack}>
          <ArrowLeft className="h-5 w-5" />
        </ToolButton>
        <div className="reader-title" title={title}>
          {title}
        </div>
      </div>

      <div className="reader-toolbar-group reader-pager" aria-label="Page navigation">
        <ToolButton label="Previous page" onClick={onPrev} disabled={currentPage <= 1}>
          <ChevronLeft className="h-5 w-5" />
        </ToolButton>
        <form onSubmit={submitPage} className="reader-page-form">
          <label className="sr-only" htmlFor="reader-page-input">
            Page number
          </label>
          <input
            id="reader-page-input"
            className="reader-page-input"
            inputMode="numeric"
            pattern="[0-9]*"
            value={pageInput}
            onChange={(event) => setPageInput(event.target.value.replace(/[^\d]/g, ''))}
            onBlur={submitPage}
            aria-label="Current page"
          />
          <span className="reader-page-total">/ {numPages}</span>
        </form>
        <ToolButton
          label="Next page"
          onClick={onNext}
          disabled={currentPage >= numPages}
        >
          <ChevronRight className="h-5 w-5" />
        </ToolButton>
      </div>

      <div className="reader-toolbar-group reader-toolbar-right">
        <div className="reader-zoom-group">
          <ToolButton label="Zoom out" onClick={onZoomOut} disabled={scale <= 0.25}>
            <Minus className="h-4 w-4" />
          </ToolButton>
          <span className="reader-zoom-value" aria-live="polite">
            {Math.round(scale * 100)}%
          </span>
          <ToolButton label="Zoom in" onClick={onZoomIn} disabled={scale >= 5}>
            <Plus className="h-4 w-4" />
          </ToolButton>
        </div>

        <div className="reader-fit-group">
          <button
            type="button"
            className={`reader-text-btn ${zoomMode === 'width' ? 'is-active' : ''}`}
            aria-pressed={zoomMode === 'width'}
            onClick={onFitWidth}
            title="Fit page width"
          >
            Width
          </button>
          <button
            type="button"
            className={`reader-text-btn ${zoomMode === 'page' ? 'is-active' : ''}`}
            aria-pressed={zoomMode === 'page'}
            onClick={onFitPage}
            title="Fit whole page"
          >
            Page
          </button>
        </div>

        <div className="reader-panel-group">
          <ToolButton
            label="Contents"
            active={openPanel === 'outline'}
            onClick={() => onTogglePanel('outline')}
          >
            <List className="h-5 w-5" />
          </ToolButton>
          <ToolButton
            label={`Bookmarks${bookmarkCount ? ` (${bookmarkCount})` : ''}`}
            active={openPanel === 'bookmarks'}
            onClick={() => onTogglePanel('bookmarks')}
          >
            <Bookmark className="h-5 w-5" />
          </ToolButton>
          <ToolButton
            label="Search in book"
            active={openPanel === 'search'}
            onClick={() => onTogglePanel('search')}
          >
            <Search className="h-5 w-5" />
          </ToolButton>
        </div>

        <ToolButton
          label={isFullscreen ? 'Exit full screen' : 'Full screen'}
          onClick={onToggleFullscreen}
        >
          {isFullscreen ? <Minimize className="h-5 w-5" /> : <Maximize className="h-5 w-5" />}
        </ToolButton>
      </div>
    </header>
  );
}
