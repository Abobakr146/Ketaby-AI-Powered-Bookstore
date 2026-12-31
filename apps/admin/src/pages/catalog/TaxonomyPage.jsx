import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { api, buildQuery } from '../../lib/api.js';
import { useResource } from '../../lib/hooks.js';
import DataTable from '../../components/DataTable.jsx';
import { ConfirmDialog, Modal } from '../../components/Modal.jsx';
import {
  Button,
  Card,
  ErrorBanner,
  Field,
  PageHeader,
  Pagination,
  inputClass,
  selectClass,
  textareaClass,
} from '../../components/ui.jsx';
import { slugify } from '../../lib/format.js';

export default function TaxonomyPage({ config }) {
  const { can } = useAuth();
  const toast = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const q = searchParams.get('q') || '';
  const page = Math.max(1, Number(searchParams.get('page') || 1));
  const [searchInput, setSearchInput] = useState(q);

  const updateParams = useCallback(
    (patch) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        Object.entries(patch).forEach(([key, value]) => {
          if (value === undefined || value === null || value === '') next.delete(key);
          else next.set(key, String(value));
        });
        return next;
      });
    },
    [setSearchParams]
  );

  useEffect(() => {
    setSearchInput(q);
  }, [q]);

  useEffect(() => {
    if (searchInput === q) return undefined;
    const timer = window.setTimeout(() => {
      updateParams({ q: searchInput || undefined, page: undefined });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput, q, updateParams]);

  const apiQuery = buildQuery({
    search: q || undefined,
    page,
    page_size: 25,
  });
  const list = useResource(
    () => api.get(`${config.endpoint}${apiQuery}`),
    [config.endpoint, apiQuery]
  );

  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [parentOptions, setParentOptions] = useState([]);
  const [slugTouched, setSlugTouched] = useState(false);

  useEffect(() => {
    if (!editing || !config.parentResource) return undefined;
    let cancelled = false;
    api
      .get(`${config.parentResource}?page_size=100`)
      .then((data) => {
        if (!cancelled) setParentOptions(data.results || []);
      })
      .catch(() => {
        if (!cancelled) setParentOptions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [editing, config.parentResource]);

  const openCreate = () => {
    setEditing({ mode: 'create' });
    setForm({ ...config.emptyForm });
    setFieldErrors({});
    setFormError('');
    setSlugTouched(false);
  };

  const openEdit = (row) => {
    setEditing({ mode: 'edit', id: row.id });
    setForm(config.toForm(row));
    setFieldErrors({});
    setFormError('');
    setSlugTouched(true);
  };

  const closeModal = () => {
    if (saving) return;
    setEditing(null);
    setForm(null);
    setFieldErrors({});
    setFormError('');
  };

  const handleChange = (name, value) => {
    setForm((prev) => {
      if (!prev) return prev;
      const next = { ...prev, [name]: value };
      if (config.autoSlug && name === 'name' && editing?.mode === 'create' && !slugTouched) {
        next.slug = slugify(value);
      }
      return next;
    });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!editing || !form) return;
    setSaving(true);
    setFieldErrors({});
    setFormError('');
    try {
      const payload = config.buildPayload(form);
      if (editing.mode === 'create') {
        await api.post(config.endpoint, payload);
      } else {
        await api.patch(`${config.endpoint}${editing.id}/`, payload);
      }
      toast.success(`${config.singular} ${editing.mode === 'create' ? 'created' : 'saved'}.`);
      setEditing(null);
      setForm(null);
      list.reload();
    } catch (err) {
      if (err.fields) {
        setFieldErrors(err.fields);
        setFormError('Please correct the highlighted fields.');
      } else {
        setFormError(err.message || 'Could not save.');
      }
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.del(`${config.endpoint}${deleteTarget.id}/`);
      toast.success(`${config.singular} deleted.`);
      setDeleteTarget(null);
      list.reload();
    } catch (err) {
      toast.error(err.message || 'Could not delete.');
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  const columns = [...config.columns];
  if (can(config.cap, 'change') || can(config.cap, 'delete')) {
    columns.push({
      key: 'actions',
      label: 'Actions',
      render: (row) => (
        <div className="flex items-center gap-3">
          {can(config.cap, 'change') && (
            <button
              type="button"
              onClick={() => openEdit(row)}
              className="text-xs font-medium text-forest hover:underline"
            >
              Edit
            </button>
          )}
          {can(config.cap, 'delete') && (
            <button
              type="button"
              onClick={() => setDeleteTarget(row)}
              className="text-xs font-medium text-oxblood hover:underline"
            >
              Delete
            </button>
          )}
        </div>
      ),
    });
  }

  const rows = list.data?.results || [];
  const errorFor = (name) => {
    const value = fieldErrors[name];
    if (!value) return undefined;
    return Array.isArray(value) ? value.join(' ') : String(value);
  };

  return (
    <div>
      <PageHeader
        eyebrow={config.eyebrow || 'Catalog'}
        title={config.title}
        description={config.description}
        actions={
          can(config.cap, 'add') ? (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              New {config.singular}
            </Button>
          ) : null
        }
      />

      <Card className="mb-4 p-4">
        <div className="relative">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-mute"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder={config.searchPlaceholder}
            aria-label={`Search ${config.title.toLowerCase()}`}
            className={`${inputClass} pl-9`}
          />
        </div>
      </Card>

      <Card className="overflow-hidden p-0">
        <DataTable
          columns={columns}
          rows={rows}
          loading={list.loading}
          error={list.error}
          onRetry={list.reload}
          emptyMessage={config.emptyMessage}
        />
        {list.data && (
          <Pagination
            page={list.data.page}
            totalPages={list.data.totalPages}
            count={list.data.count}
            pageSize={list.data.pageSize}
            onChange={(nextPage) =>
              updateParams({ page: nextPage > 1 ? nextPage : undefined })
            }
          />
        )}
      </Card>

      <Modal
        open={Boolean(editing)}
        title={`${editing?.mode === 'edit' ? 'Edit' : 'New'} ${config.singular}`}
        onClose={closeModal}
        footer={
          <>
            <Button variant="secondary" onClick={closeModal} disabled={saving}>
              Cancel
            </Button>
            <Button type="submit" form="taxonomy-form" disabled={saving}>
              {saving ? 'Saving…' : 'Save'}
            </Button>
          </>
        }
      >
        {form && (
          <form id="taxonomy-form" onSubmit={handleSubmit} className="space-y-4">
            {formError && <ErrorBanner error={formError} />}
            {config.fields.map((field) => {
              const value = form[field.name] ?? '';
              if (field.type === 'select') {
                const options =
                  field.name === 'parentId'
                    ? parentOptions
                        .filter((option) => option.id !== editing?.id)
                        .map((option) => ({ value: String(option.id), label: option.name }))
                    : field.options || [];
                return (
                  <Field key={field.name} label={field.label} error={errorFor(field.name)} hint={field.hint}>
                    <select
                      value={value}
                      onChange={(event) => handleChange(field.name, event.target.value)}
                      className={selectClass}
                      required={field.required}
                    >
                      <option value="">{field.placeholder || 'None'}</option>
                      {options.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </Field>
                );
              }
              if (field.type === 'textarea') {
                return (
                  <Field key={field.name} label={field.label} error={errorFor(field.name)} hint={field.hint}>
                    <textarea
                      rows={4}
                      value={value}
                      onChange={(event) => handleChange(field.name, event.target.value)}
                      className={textareaClass}
                      required={field.required}
                    />
                  </Field>
                );
              }
              return (
                <Field key={field.name} label={field.label} error={errorFor(field.name)} hint={field.hint}>
                  <input
                    type={field.type || 'text'}
                    value={value}
                    onChange={(event) => {
                      if (field.name === 'slug') setSlugTouched(true);
                      handleChange(field.name, event.target.value);
                    }}
                    className={inputClass}
                    required={field.required}
                  />
                </Field>
              );
            })}
          </form>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={`Delete ${config.singular}?`}
        description={config.deleteDescription}
        confirmLabel={`Delete ${config.singular}`}
        danger
        busy={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleDelete}
      >
        {deleteTarget && (
          <p className="text-sm text-ink">
            <span className="font-medium">{deleteTarget.name}</span>
          </p>
        )}
      </ConfirmDialog>
    </div>
  );
}
