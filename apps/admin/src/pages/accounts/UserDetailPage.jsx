import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { useToast } from '../../context/ToastContext.jsx';
import { api } from '../../lib/api.js';
import { fieldErrorList, useResource } from '../../lib/hooks.js';
import {
  Button,
  Card,
  ErrorBanner,
  Field,
  LoadingBlock,
  PageHeader,
  inputClass,
} from '../../components/ui.jsx';
import { formatDateTime } from '../../lib/format.js';

export default function UserDetailPage() {
  const { id } = useParams();
  const toast = useToast();
  const { data, loading, error, reload, setData } = useResource(
    () => api.get(`/users/${id}/`),
    [id]
  );
  const [form, setForm] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!data?.user) return;
    setForm({
      email: data.user.email || '',
      firstName: data.user.firstName || '',
      lastName: data.user.lastName || '',
      isActive: Boolean(data.user.isActive),
      isStaff: Boolean(data.user.isStaff),
      isSuperuser: Boolean(data.user.isSuperuser),
      groupIds: (data.user.groups || []).map((group) => group.id),
    });
    setFieldErrors({});
    setFormError('');
  }, [data]);

  if (loading && !data) {
    return (
      <div>
        <PageHeader eyebrow="Community · Superuser" title="User" />
        <LoadingBlock label="Loading user…" />
      </div>
    );
  }
  if (error && !data) {
    return (
      <div>
        <PageHeader eyebrow="Community · Superuser" title="User" />
        <ErrorBanner error={error} onRetry={reload} />
      </div>
    );
  }
  if (!data || !form) return null;

  const { user, groups } = data;

  const setField = (name, value) => setForm((prev) => ({ ...prev, [name]: value }));
  const errorFor = (name) => fieldErrorList(fieldErrors, name);

  const toggleGroup = (groupId) => {
    setForm((prev) => ({
      ...prev,
      groupIds: prev.groupIds.includes(groupId)
        ? prev.groupIds.filter((value) => value !== groupId)
        : [...prev.groupIds, groupId],
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setFieldErrors({});
    setFormError('');
    try {
      const result = await api.patch(`/users/${user.id}/`, {
        email: form.email,
        firstName: form.firstName,
        lastName: form.lastName,
        isActive: form.isActive,
        isStaff: form.isStaff,
        isSuperuser: form.isSuperuser,
        groupIds: form.groupIds,
      });
      setData((prev) => (prev ? { ...prev, user: result.user } : prev));
      toast.success(`User ${result.user.username} saved.`);
    } catch (err) {
      if (err.fields) {
        setFieldErrors(err.fields);
        setFormError('Please correct the highlighted fields.');
      } else {
        setFormError(err.message || 'Could not save the user.');
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader
        eyebrow="Community · Superuser"
        title={user.username}
        description={`Joined ${formatDateTime(user.dateJoined)} · Account ID ${user.id}`}
        actions={
          <Link
            to="/users"
            className="inline-flex items-center gap-1.5 rounded-[4px] border border-ink/20 bg-surface px-3.5 py-2 text-sm font-medium text-ink hover:border-forest hover:text-forest"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            All users
          </Link>
        }
      />

      <form onSubmit={handleSubmit} className="grid gap-4 lg:grid-cols-2">
        {formError && (
          <div className="lg:col-span-2">
            <ErrorBanner error={formError} />
          </div>
        )}

        <Card>
          <h2 className="mb-4 border-b border-line pb-2 text-lg">Profile</h2>
          <div className="space-y-4">
            <Field label="Username" hint="Usernames are read-only in this rebuild.">
              <input type="text" value={user.username} disabled className={inputClass} />
            </Field>
            <Field label="Email" error={errorFor('email')}>
              <input
                type="email"
                value={form.email}
                onChange={(event) => setField('email', event.target.value)}
                className={inputClass}
              />
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="First name" error={errorFor('firstName')}>
                <input
                  type="text"
                  value={form.firstName}
                  onChange={(event) => setField('firstName', event.target.value)}
                  className={inputClass}
                />
              </Field>
              <Field label="Last name" error={errorFor('lastName')}>
                <input
                  type="text"
                  value={form.lastName}
                  onChange={(event) => setField('lastName', event.target.value)}
                  className={inputClass}
                />
              </Field>
            </div>
          </div>
        </Card>

        <Card>
          <h2 className="mb-1 border-b border-line pb-2 text-lg">Access</h2>
          <p className="mb-4 mt-2 text-xs text-ink-mute">
            You cannot remove your own admin access or the last active superuser.
          </p>
          <div className="space-y-5">
            <div className="space-y-2.5">
              <Field group label="Account state" error={errorFor('isActive')}>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={form.isActive}
                    onChange={(event) => setField('isActive', event.target.checked)}
                  />
                  Active account (can sign in)
                </label>
              </Field>
              <Field group label="Admin flags" error={errorFor('isStaff') || errorFor('isSuperuser')}>
                <div className="space-y-2">
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={form.isStaff}
                      onChange={(event) => setField('isStaff', event.target.checked)}
                    />
                    Staff (can access Ketaby Admin)
                  </label>
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={form.isSuperuser}
                      onChange={(event) => setField('isSuperuser', event.target.checked)}
                    />
                    Superuser (all permissions, revenue, and account PII)
                  </label>
                </div>
              </Field>
            </div>

            <Field group label="Staff groups" error={errorFor('groupIds')}>
              {groups.length === 0 ? (
                <p className="text-sm text-ink-mute">
                  No groups yet — run bootstrap_admin_groups.
                </p>
              ) : (
                <div className="space-y-2 rounded-[4px] border border-line bg-paper/50 p-3">
                  {groups.map((group) => (
                    <label key={group.id} className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={form.groupIds.includes(group.id)}
                        onChange={() => toggleGroup(group.id)}
                      />
                      {group.name}
                    </label>
                  ))}
                </div>
              )}
            </Field>
          </div>
        </Card>

        <div className="flex flex-wrap items-center gap-2 lg:col-span-2">
          <Button type="submit" disabled={saving}>
            {saving ? 'Saving…' : 'Save changes'}
          </Button>
          <Link
            to="/users"
            className="inline-flex items-center rounded-[4px] px-3.5 py-2 text-sm font-medium text-ink-soft hover:bg-paper-deep hover:text-ink"
          >
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
