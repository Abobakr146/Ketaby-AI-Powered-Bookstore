import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Trash2 } from 'lucide-react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { api } from '../../lib/api.js';
import { fieldErrorList, useResource, useUnsavedChanges } from '../../lib/hooks.js';
import { ConfirmDialog } from '../../components/Modal.jsx';
import {
  Button,
  Card,
  ErrorBanner,
  Field,
  LoadingBlock,
  PageHeader,
  StatusPill,
  inputClass,
  selectClass,
  textareaClass,
} from '../../components/ui.jsx';
import { slugify } from '../../lib/format.js';

function emptyForm() {
  return {
    title: '',
    slug: '',
    isbn: '',
    description: '',
    authorIds: [],
    publisherId: '',
    languageCode: '',
    categoryIds: [],
    edition: '1',
    publicationDate: '',
    coverUrl: '',
    status: 'draft',
    format: 'paperback',
    price: '',
    pageCount: '',
    stock: '0',
    drmProtected: false,
    subscriptionEligible: true,
    metaDataText: '{}',
  };
}

function bookToForm(book) {
  return {
    title: book.title || '',
    slug: book.slug || '',
    isbn: book.isbn || '',
    description: book.description || '',
    authorIds: (book.authors || []).map((author) => author.id),
    publisherId: book.publisher?.id || '',
    languageCode: book.language?.code || '',
    categoryIds: (book.categories || []).map((category) => category.id),
    edition: String(book.edition ?? 1),
    publicationDate: book.publicationDate || '',
    coverUrl: book.coverUrl || '',
    status: book.status || 'draft',
    format: book.format || 'paperback',
    price: book.price ?? '',
    pageCount: book.pageCount ?? '',
    stock: String(book.stock ?? 0),
    drmProtected: Boolean(book.drmProtected),
    subscriptionEligible: book.subscriptionEligible !== false,
    metaDataText: JSON.stringify(book.metaData ?? {}, null, 2),
  };
}

function CheckboxGroup({ label, options, selected, onChange, error, emptyText }) {
  return (
    <Field group label={label} error={error}>
      {options.length === 0 ? (
        <p className="text-sm text-ink-mute">{emptyText}</p>
      ) : (
        <div className="max-h-44 space-y-1 overflow-y-auto rounded-[4px] border border-line bg-paper/50 p-2.5">
          {options.map((option) => (
            <label key={option.id} className="flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={selected.includes(option.id)}
                onChange={(event) => {
                  const next = event.target.checked
                    ? [...selected, option.id]
                    : selected.filter((value) => value !== option.id);
                  onChange(next);
                }}
              />
              <span>{option.name}</span>
            </label>
          ))}
        </div>
      )}
    </Field>
  );
}

export default function BookEditPage() {
  const { id } = useParams();
  const isNew = !id;
  const navigate = useNavigate();
  const { can, capabilities, refreshNavCounts } = useAuth();
  const toast = useToast();

  const detail = useResource(
    () => (isNew ? api.get('/books/options/') : api.get(`/books/${id}/`)),
    [id, isNew]
  );

  const [options, setOptions] = useState(null);
  const [bookMeta, setBookMeta] = useState(null);
  const [form, setForm] = useState(null);
  const [initial, setInitial] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [slugTouched, setSlugTouched] = useState(false);
  const [redirectTo, setRedirectTo] = useState(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const canImport = Boolean(capabilities?.bookImportFields);

  useEffect(() => {
    if (!detail.data) return;
    if (isNew) {
      const next = emptyForm();
      setOptions(detail.data);
      setBookMeta(null);
      setForm(next);
      setInitial(JSON.stringify(next));
    } else {
      const next = bookToForm(detail.data.book);
      setOptions(detail.data.options);
      setBookMeta(detail.data.book);
      setForm(next);
      setInitial(JSON.stringify(next));
    }
    setFieldErrors({});
    setFormError('');
    setSlugTouched(false);
  }, [detail.data, isNew]);

  useEffect(() => {
    if (redirectTo) navigate(redirectTo, { replace: true });
  }, [redirectTo, navigate]);

  const dirty = useMemo(
    () => form !== null && initial !== null && JSON.stringify(form) !== initial,
    [form, initial]
  );
  const blocker = useUnsavedChanges(dirty);

  const setField = (name, value) => {
    setForm((prev) => {
      if (!prev) return prev;
      const next = { ...prev, [name]: value };
      if (name === 'title' && isNew && !slugTouched) {
        next.slug = slugify(value);
      }
      return next;
    });
  };

  if (detail.loading || (!form && !detail.error)) {
    return (
      <div>
        <PageHeader eyebrow="Catalog" title={isNew ? 'New book' : 'Edit book'} />
        <LoadingBlock label="Loading book…" />
      </div>
    );
  }

  if (detail.error) {
    return (
      <div>
        <PageHeader eyebrow="Catalog" title={isNew ? 'New book' : 'Edit book'} />
        <ErrorBanner error={detail.error} onRetry={detail.reload} />
      </div>
    );
  }

  if (!form || !options) return null;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setFieldErrors({});
    setFormError('');

    const payload = {
      title: form.title,
      isbn: form.isbn,
      description: form.description,
      authorIds: form.authorIds,
      publisherId: form.publisherId || null,
      languageCode: form.languageCode || null,
      categoryIds: form.categoryIds,
      edition: form.edition === '' ? 1 : Number(form.edition),
      publicationDate: form.publicationDate || null,
      coverUrl: form.coverUrl,
      status: form.status,
      format: form.format,
      price: form.price === '' ? null : form.price,
      pageCount: form.pageCount === '' ? null : Number(form.pageCount),
      stock: form.stock === '' ? 0 : Number(form.stock),
    };
    if (isNew && form.slug.trim()) payload.slug = form.slug.trim();
    if (canImport) {
      let meta;
      try {
        meta = JSON.parse(form.metaDataText || '{}');
        if (meta === null || typeof meta !== 'object' || Array.isArray(meta)) {
          throw new Error('not an object');
        }
      } catch {
        setFieldErrors({ metaData: ['Enter a valid JSON object.'] });
        setSaving(false);
        return;
      }
      payload.metaData = meta;
      payload.drmProtected = form.drmProtected;
      payload.subscriptionEligible = form.subscriptionEligible;
    }

    try {
      const result = isNew
        ? await api.post('/books/', payload)
        : await api.patch(`/books/${id}/`, payload);
      const next = bookToForm(result.book);
      setForm(next);
      setInitial(JSON.stringify(next));
      setBookMeta(result.book);
      setSlugTouched(true);
      toast.success(isNew ? 'Book created.' : 'Book saved.');
      (result.warnings || []).forEach((warning) => toast.warning(warning));
      refreshNavCounts();
      if (isNew) setRedirectTo(`/books/${result.book.id}`);
    } catch (err) {
      if (err.fields) {
        setFieldErrors(err.fields);
        setFormError('Please correct the highlighted fields.');
      } else {
        setFormError(err.message || 'Could not save the book.');
      }
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await api.del(`/books/${id}/`);
      if (form) setInitial(JSON.stringify(form));
      setDeleteOpen(false);
      toast.success('Book deleted.');
      refreshNavCounts();
      setRedirectTo('/books');
    } catch (err) {
      setDeleteOpen(false);
      toast.error(err.message || 'Could not delete the book.');
    } finally {
      setDeleting(false);
    }
  };

  const errorFor = (name) => fieldErrorList(fieldErrors, name);
  const statusOptions = options.statuses || [];
  const formatOptions = options.formats || [];

  return (
    <div>
      <PageHeader
        eyebrow="Catalog"
        title={isNew ? 'New book' : form.title || 'Edit book'}
        description={
          isNew
            ? 'Add a title to the catalogue. The slug is generated from the title when left blank.'
            : `Editing “${bookMeta?.slug || form.slug}”. Checkout records and storefront links use the read-only slug.`
        }
        actions={
          <div className="flex items-center gap-2">
            {!isNew && bookMeta && <StatusPill status={bookMeta.status} />}
            <Link
              to="/books"
              className="inline-flex items-center gap-1.5 rounded-[4px] border border-ink/20 bg-surface px-3.5 py-2 text-sm font-medium text-ink hover:border-forest hover:text-forest"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              All books
            </Link>
          </div>
        }
      />

      <form onSubmit={handleSubmit} className="space-y-4" noValidate={false}>
        {formError && <ErrorBanner error={formError} />}

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <Card>
              <h2 className="mb-4 border-b border-line pb-2 text-lg">Basics</h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Title" error={errorFor('title')} className="sm:col-span-2">
                  <input
                    type="text"
                    required
                    maxLength={255}
                    value={form.title}
                    onChange={(event) => setField('title', event.target.value)}
                    className={inputClass}
                  />
                </Field>
                <Field
                  label="Slug"
                  error={errorFor('slug')}
                  hint={
                    isNew
                      ? 'Generated from the title if left blank.'
                      : 'Read-only after creation — storefront URLs and B2 asset paths depend on it.'
                  }
                  className="sm:col-span-2"
                >
                  <input
                    type="text"
                    value={form.slug}
                    readOnly={!isNew}
                    disabled={!isNew}
                    onChange={(event) => {
                      setSlugTouched(true);
                      setField('slug', event.target.value);
                    }}
                    className={inputClass}
                  />
                </Field>
                <Field label="ISBN" error={errorFor('isbn')}>
                  <input
                    type="text"
                    maxLength={32}
                    value={form.isbn}
                    onChange={(event) => setField('isbn', event.target.value)}
                    className={inputClass}
                  />
                </Field>
                <Field
                  label="Cover URL"
                  error={errorFor('coverUrl')}
                  hint="Absolute URL or a site-relative path such as /api/b2/<slug>/cover/."
                >
                  <input
                    type="text"
                    value={form.coverUrl}
                    onChange={(event) => setField('coverUrl', event.target.value)}
                    className={inputClass}
                  />
                </Field>
                <Field label="Description" error={errorFor('description')} className="sm:col-span-2">
                  <textarea
                    rows={5}
                    value={form.description}
                    onChange={(event) => setField('description', event.target.value)}
                    className={textareaClass}
                  />
                </Field>
              </div>
            </Card>

            <Card>
              <h2 className="mb-4 border-b border-line pb-2 text-lg">Classification</h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-4">
                  <Field label="Publisher" error={errorFor('publisherId')}>
                    <select
                      value={form.publisherId}
                      onChange={(event) => setField('publisherId', event.target.value)}
                      className={selectClass}
                    >
                      <option value="">No publisher</option>
                      {(options.publishers || []).map((publisher) => (
                        <option key={publisher.id} value={publisher.id}>
                          {publisher.name}
                        </option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Language" error={errorFor('languageCode')}>
                    <select
                      value={form.languageCode}
                      onChange={(event) => setField('languageCode', event.target.value)}
                      className={selectClass}
                    >
                      <option value="">No language</option>
                      {(options.languages || []).map((language) => (
                        <option key={language.code} value={language.code}>
                          {language.name}
                        </option>
                      ))}
                    </select>
                  </Field>
                </div>
                <div className="space-y-4">
                  <CheckboxGroup
                    label="Authors"
                    options={options.authors || []}
                    selected={form.authorIds}
                    onChange={(next) => setField('authorIds', next)}
                    error={errorFor('authorIds')}
                    emptyText="No authors yet."
                  />
                </div>
                <div className="sm:col-span-2">
                  <CheckboxGroup
                    label="Categories"
                    options={options.categories || []}
                    selected={form.categoryIds}
                    onChange={(next) => setField('categoryIds', next)}
                    error={errorFor('categoryIds')}
                    emptyText="No categories yet."
                  />
                </div>
              </div>
            </Card>
          </div>

          <div className="space-y-4">
            <Card>
              <h2 className="mb-4 border-b border-line pb-2 text-lg">Publication</h2>
              <div className="space-y-4">
                <Field label="Status" error={errorFor('status')}>
                  <select
                    value={form.status}
                    onChange={(event) => setField('status', event.target.value)}
                    className={selectClass}
                  >
                    {statusOptions.map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Format" error={errorFor('format')}>
                  <select
                    value={form.format}
                    onChange={(event) => setField('format', event.target.value)}
                    className={selectClass}
                  >
                    {formatOptions.map((item) => (
                      <option key={item.value} value={item.value}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Edition" error={errorFor('edition')}>
                    <input
                      type="number"
                      min="1"
                      step="1"
                      required
                      value={form.edition}
                      onChange={(event) => setField('edition', event.target.value)}
                      className={inputClass}
                    />
                  </Field>
                  <Field label="Publication date" error={errorFor('publicationDate')}>
                    <input
                      type="date"
                      value={form.publicationDate}
                      onChange={(event) => setField('publicationDate', event.target.value)}
                      className={inputClass}
                    />
                  </Field>
                </div>
              </div>
            </Card>

            <Card>
              <h2 className="mb-4 border-b border-line pb-2 text-lg">Pricing & inventory</h2>
              <div className="space-y-4">
                <Field
                  label="Price (USD)"
                  error={errorFor('price')}
                  hint="Leave blank if the price is unknown; publishing without a price warns you."
                >
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={form.price}
                    onChange={(event) => setField('price', event.target.value)}
                    className={inputClass}
                  />
                </Field>
                <Field
                  label="Stock"
                  error={errorFor('stock')}
                  hint="Units available for purchase (0 = out of stock)."
                >
                  <input
                    type="number"
                    min="0"
                    step="1"
                    required
                    value={form.stock}
                    onChange={(event) => setField('stock', event.target.value)}
                    className={inputClass}
                  />
                </Field>
                <Field label="Page count" error={errorFor('pageCount')}>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={form.pageCount}
                    onChange={(event) => setField('pageCount', event.target.value)}
                    className={inputClass}
                  />
                </Field>
              </div>
            </Card>

            {canImport && (
              <Card>
                <h2 className="mb-1 border-b border-line pb-2 text-lg">
                  Import-managed fields
                </h2>
                <p className="mb-4 mt-2 text-xs text-ink-mute">
                  Visible to superusers only; staff edits of these fields are rejected.
                </p>
                <div className="space-y-4">
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={form.drmProtected}
                      onChange={(event) => setField('drmProtected', event.target.checked)}
                    />
                    DRM protected
                  </label>
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={form.subscriptionEligible}
                      onChange={(event) =>
                        setField('subscriptionEligible', event.target.checked)
                      }
                    />
                    Subscription eligible
                  </label>
                  <Field label="Metadata (JSON)" error={errorFor('metaData')}>
                    <textarea
                      rows={6}
                      value={form.metaDataText}
                      onChange={(event) => setField('metaDataText', event.target.value)}
                      className={`${textareaClass} font-mono text-xs`}
                    />
                  </Field>
                </div>
              </Card>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-surface px-4 py-3 shadow-soft">
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" disabled={saving}>
              {saving ? 'Saving…' : isNew ? 'Create book' : 'Save changes'}
            </Button>
            <Link
              to="/books"
              className="inline-flex items-center rounded-[4px] px-3.5 py-2 text-sm font-medium text-ink-soft hover:bg-paper-deep hover:text-ink"
            >
              Cancel
            </Link>
          </div>
          {!isNew && can('books', 'delete') && (
            <Button variant="danger" onClick={() => setDeleteOpen(true)}>
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              Delete book
            </Button>
          )}
        </div>
      </form>

      <ConfirmDialog
        open={deleteOpen}
        title="Delete this book?"
        description="This permanently removes the title and its reviews. Existing order lines keep their snapshot but lose the book link."
        confirmLabel="Delete book"
        danger
        busy={deleting}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={handleDelete}
      />

      <ConfirmDialog
        open={blocker.state === 'blocked'}
        title="Leave without saving?"
        description="You have unsaved changes to this book."
        confirmLabel="Leave page"
        cancelLabel="Stay"
        onCancel={() => blocker.reset?.()}
        onConfirm={() => blocker.proceed?.()}
      />
    </div>
  );
}
