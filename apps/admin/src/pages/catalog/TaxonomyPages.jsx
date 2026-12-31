import TaxonomyPage from './TaxonomyPage.jsx';
import { formatDate } from '../../lib/format.js';

const AUTHORS_CONFIG = {
  resource: 'authors',
  cap: 'authors',
  endpoint: '/authors/',
  title: 'Authors',
  singular: 'author',
  eyebrow: 'Catalog',
  description: 'People credited on catalogue titles.',
  searchPlaceholder: 'Search authors by name or email…',
  emptyMessage: 'No authors found.',
  deleteDescription:
    'Deleting an author removes them from every book they are credited on.',
  columns: [
    {
      key: 'name',
      label: 'Name',
      render: (row) => <span className="font-medium">{row.name}</span>,
    },
    { key: 'email', label: 'Email', render: (row) => row.email || '—' },
    {
      key: 'createdAt',
      label: 'Added',
      render: (row) => (
        <span className="whitespace-nowrap text-xs text-ink-soft">{formatDate(row.createdAt)}</span>
      ),
    },
  ],
  fields: [
    { name: 'name', label: 'Name', type: 'text', required: true },
    { name: 'email', label: 'Email', type: 'email' },
    { name: 'photoUrl', label: 'Photo URL', type: 'text', hint: 'Optional headshot URL.' },
    { name: 'about', label: 'About', type: 'textarea' },
  ],
  emptyForm: { name: '', email: '', photoUrl: '', about: '' },
  toForm: (row) => ({
    name: row.name || '',
    email: row.email || '',
    photoUrl: row.photoUrl || '',
    about: row.about || '',
  }),
  buildPayload: (form) => ({
    name: form.name,
    email: form.email,
    photoUrl: form.photoUrl,
    about: form.about,
  }),
};

const CATEGORIES_CONFIG = {
  resource: 'categories',
  cap: 'categories',
  endpoint: '/categories/',
  parentResource: '/categories/',
  autoSlug: true,
  title: 'Categories',
  singular: 'category',
  eyebrow: 'Catalog',
  description: 'Subjects and shelves used to browse and filter the catalogue.',
  searchPlaceholder: 'Search categories by name or slug…',
  emptyMessage: 'No categories found.',
  deleteDescription:
    'Books stay in the catalogue and simply lose this category. Child categories become top-level.',
  columns: [
    {
      key: 'name',
      label: 'Name',
      render: (row) => <span className="font-medium">{row.name}</span>,
    },
    {
      key: 'slug',
      label: 'Slug',
      render: (row) => <code className="text-xs text-ink-soft">{row.slug}</code>,
    },
    {
      key: 'parent',
      label: 'Parent',
      render: (row) => row.parent?.name || <span className="text-ink-mute">—</span>,
    },
    {
      key: 'bookCount',
      label: 'Books',
      render: (row) => row.bookCount ?? '—',
    },
  ],
  fields: [
    { name: 'name', label: 'Name', type: 'text', required: true },
    {
      name: 'slug',
      label: 'Slug',
      type: 'text',
      required: true,
      hint: 'Generated from the name while creating; edit to override.',
    },
    {
      name: 'parentId',
      label: 'Parent category',
      type: 'select',
      placeholder: 'No parent',
    },
  ],
  emptyForm: { name: '', slug: '', parentId: '' },
  toForm: (row) => ({
    name: row.name || '',
    slug: row.slug || '',
    parentId: row.parent?.id ? String(row.parent.id) : '',
  }),
  buildPayload: (form) => ({
    name: form.name,
    slug: form.slug,
    parentId: form.parentId ? Number(form.parentId) : null,
  }),
};

const PUBLISHERS_CONFIG = {
  resource: 'publishers',
  cap: 'publishers',
  endpoint: '/publishers/',
  title: 'Publishers',
  singular: 'publisher',
  eyebrow: 'Catalog',
  description: 'Publishing houses and imprints attached to books.',
  searchPlaceholder: 'Search publishers by name or website…',
  emptyMessage: 'No publishers found.',
  deleteDescription:
    'Books stay in the catalogue and simply lose their publisher association.',
  columns: [
    {
      key: 'name',
      label: 'Name',
      render: (row) => <span className="font-medium">{row.name}</span>,
    },
    {
      key: 'websiteUrl',
      label: 'Website',
      render: (row) =>
        row.websiteUrl ? (
          <a
            href={row.websiteUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-forest hover:underline"
          >
            {row.websiteUrl}
          </a>
        ) : (
          '—'
        ),
    },
    {
      key: 'createdAt',
      label: 'Added',
      render: (row) => (
        <span className="whitespace-nowrap text-xs text-ink-soft">{formatDate(row.createdAt)}</span>
      ),
    },
  ],
  fields: [
    { name: 'name', label: 'Name', type: 'text', required: true },
    { name: 'websiteUrl', label: 'Website URL', type: 'text' },
    { name: 'photoUrl', label: 'Photo URL', type: 'text' },
    { name: 'about', label: 'About', type: 'textarea' },
  ],
  emptyForm: { name: '', websiteUrl: '', photoUrl: '', about: '' },
  toForm: (row) => ({
    name: row.name || '',
    websiteUrl: row.websiteUrl || '',
    photoUrl: row.photoUrl || '',
    about: row.about || '',
  }),
  buildPayload: (form) => ({
    name: form.name,
    websiteUrl: form.websiteUrl,
    photoUrl: form.photoUrl,
    about: form.about,
  }),
};

export function AuthorsPage() {
  return <TaxonomyPage config={AUTHORS_CONFIG} />;
}

export function CategoriesPage() {
  return <TaxonomyPage config={CATEGORIES_CONFIG} />;
}

export function PublishersPage() {
  return <TaxonomyPage config={PUBLISHERS_CONFIG} />;
}
