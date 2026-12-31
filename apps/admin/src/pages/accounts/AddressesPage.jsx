import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import { useToast } from '../../context/ToastContext.jsx';
import { api, buildQuery } from '../../lib/api.js';
import { fieldErrorList, useResource } from '../../lib/hooks.js';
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
} from '../../components/ui.jsx';

const EMPTY_FORM = {
  userId: '',
  label: '',
  street: '',
  city: '',
  state: '',
  postalCode: '',
  country: 'US',
  isDefault: false,
};

function addressToForm(address) {
  return {
    userId: address.user?.id || '',
    label: address.label || '',
    street: address.street || '',
    city: address.city || '',
    state: address.state || '',
    postalCode: address.postalCode || '',
    country: address.country || '',
    isDefault: Boolean(address.isDefault),
  };
}

export default function AddressesPage() {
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

  const apiQuery = buildQuery({ search: q || undefined, page, page_size: 25 });
  const list = useResource(() => api.get(`/addresses/${apiQuery}`), [apiQuery]);

  const [modal, setModal] = useState(null); // { mode, id?, address? }
  const [form, setForm] = useState(EMPTY_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [userOptions, setUserOptions] = useState([]);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (!modal) return undefined;
    let cancelled = false;
    api
      .get('/users/?page_size=100')
      .then((data) => {
        if (!cancelled) setUserOptions(data.results || []);
      })
      .catch(() => {
        if (!cancelled) setUserOptions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [modal]);

  const userSelectOptions = useMemo(() => {
    const options = [...userOptions];
    if (modal?.address?.user && !options.some((user) => user.id === modal.address.user.id)) {
      options.unshift(modal.address.user);
    }
    return options;
  }, [userOptions, modal]);

  const openCreate = () => {
    setModal({ mode: 'create' });
    setForm({ ...EMPTY_FORM });
    setFieldErrors({});
    setFormError('');
  };

  const openEdit = (address) => {
    setModal({ mode: 'edit', id: address.id, address });
    setForm(addressToForm(address));
    setFieldErrors({});
    setFormError('');
  };

  const closeModal = () => {
    if (saving) return;
    setModal(null);
    setFieldErrors({});
    setFormError('');
  };

  const setField = (name, value) => setForm((prev) => ({ ...prev, [name]: value }));
  const errorFor = (name) => fieldErrorList(fieldErrors, name);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!modal) return;
    setSaving(true);
    setFieldErrors({});
    setFormError('');
    try {
      const payload = {
        userId: form.userId,
        label: form.label,
        street: form.street,
        city: form.city,
        state: form.state,
        postalCode: form.postalCode,
        country: form.country,
        isDefault: form.isDefault,
      };
      if (modal.mode === 'create') {
        await api.post('/addresses/', payload);
      } else {
        await api.patch(`/addresses/${modal.id}/`, payload);
      }
      toast.success(`Address ${modal.mode === 'create' ? 'created' : 'saved'}.`);
      setModal(null);
      list.reload();
    } catch (err) {
      if (err.fields) {
        setFieldErrors(err.fields);
        setFormError('Please correct the highlighted fields.');
      } else {
        setFormError(err.message || 'Could not save the address.');
      }
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.del(`/addresses/${deleteTarget.id}/`);
      toast.success('Address deleted.');
      setDeleteTarget(null);
      list.reload();
    } catch (err) {
      toast.error(err.message || 'Could not delete the address.');
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  const columns = [
    {
      key: 'user',
      label: 'User',
      render: (address) => (
        <div>
          <div className="font-medium">{address.user.username}</div>
          <div className="break-all text-xs text-ink-mute">{address.user.email}</div>
        </div>
      ),
    },
    {
      key: 'label',
      label: 'Label',
      render: (address) => address.label || <span className="text-ink-mute">—</span>,
    },
    {
      key: 'address',
      label: 'Address',
      render: (address) => (
        <div className="max-w-[260px]">
          <div>{address.street}</div>
          <div className="text-xs text-ink-soft">
            {[address.city, address.state, address.postalCode].filter(Boolean).join(', ')}
          </div>
        </div>
      ),
    },
    {
      key: 'country',
      label: 'Country',
      render: (address) => (
        <span title={address.countryName}>{address.country}</span>
      ),
    },
    {
      key: 'default',
      label: 'Default',
      render: (address) =>
        address.isDefault ? (
          <span className="inline-flex rounded bg-[#E3EEE6] px-2 py-0.5 text-[11px] font-semibold text-[#1F4630]">
            Default
          </span>
        ) : (
          <span className="text-ink-mute">—</span>
        ),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (address) => (
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => openEdit(address)}
            className="text-xs font-medium text-forest hover:underline"
          >
            Edit
          </button>
          <button
            type="button"
            onClick={() => setDeleteTarget(address)}
            className="text-xs font-medium text-oxblood hover:underline"
          >
            Delete
          </button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        eyebrow="Community · Superuser"
        title="Addresses"
        description="Saved delivery addresses. This data is restricted to superusers."
        actions={
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            New address
          </Button>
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
            placeholder="Search street, city, label, username, or email…"
            aria-label="Search addresses"
            className={`${inputClass} pl-9`}
          />
        </div>
      </Card>

      <Card className="overflow-hidden p-0">
        <DataTable
          columns={columns}
          rows={list.data?.results || []}
          loading={list.loading}
          error={list.error}
          onRetry={list.reload}
          emptyMessage="No addresses found."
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
        open={Boolean(modal)}
        title={`${modal?.mode === 'edit' ? 'Edit' : 'New'} address`}
        onClose={closeModal}
        footer={
          <>
            <Button variant="secondary" onClick={closeModal} disabled={saving}>
              Cancel
            </Button>
            <Button type="submit" form="address-form" disabled={saving}>
              {saving ? 'Saving…' : 'Save'}
            </Button>
          </>
        }
      >
        <form id="address-form" onSubmit={handleSubmit} className="space-y-4">
          {formError && <ErrorBanner error={formError} />}
          <Field label="User" error={errorFor('userId')}>
            <select
              value={form.userId}
              onChange={(event) => setField('userId', event.target.value)}
              className={selectClass}
              required
            >
              <option value="">Select a user…</option>
              {userSelectOptions.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.username} — {user.email}
                </option>
              ))}
            </select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Label" error={errorFor('label')}>
              <input
                type="text"
                value={form.label}
                onChange={(event) => setField('label', event.target.value)}
                placeholder="Home, Work…"
                className={inputClass}
              />
            </Field>
            <Field label="Country" error={errorFor('country')} hint="2-letter code, e.g. US">
              <input
                type="text"
                value={form.country}
                onChange={(event) => setField('country', event.target.value)}
                maxLength={2}
                className={`${inputClass} uppercase`}
                required
              />
            </Field>
          </div>
          <Field label="Street" error={errorFor('street')}>
            <input
              type="text"
              value={form.street}
              onChange={(event) => setField('street', event.target.value)}
              className={inputClass}
              required
            />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="City" error={errorFor('city')}>
              <input
                type="text"
                value={form.city}
                onChange={(event) => setField('city', event.target.value)}
                className={inputClass}
                required
              />
            </Field>
            <Field label="State / region" error={errorFor('state')}>
              <input
                type="text"
                value={form.state}
                onChange={(event) => setField('state', event.target.value)}
                className={inputClass}
              />
            </Field>
          </div>
          <Field label="Postal code" error={errorFor('postalCode')}>
            <input
              type="text"
              value={form.postalCode}
              onChange={(event) => setField('postalCode', event.target.value)}
              className={inputClass}
              required
            />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.isDefault}
              onChange={(event) => setField('isDefault', event.target.checked)}
            />
            Default address for this user
          </label>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete this address?"
        description="This permanently removes the saved address."
        confirmLabel="Delete address"
        danger
        busy={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
