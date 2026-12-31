import { Link, Navigate, Outlet, useLocation } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';
import { Button, Card, FullPageMessage, PageHeader } from './ui.jsx';

export function RequireAuth() {
  const { status, logout } = useAuth();
  const location = useLocation();

  if (status === 'loading') {
    return (
      <FullPageMessage title="Opening operations…">
        Verifying your staff session.
      </FullPageMessage>
    );
  }

  if (status === 'not_staff') {
    return (
      <FullPageMessage title="Staff access required">
        <p>
          This account is signed in but does not have staff access to Ketaby
          Admin.
        </p>
        <div className="mt-5 flex flex-wrap justify-center gap-2">
          <Button variant="secondary" onClick={() => logout()}>
            Sign out
          </Button>
          <Link
            to="/login"
            className="inline-flex items-center rounded-[4px] bg-forest px-3.5 py-2 text-sm font-medium text-paper hover:bg-forest-deep"
          >
            Use another account
          </Link>
        </div>
      </FullPageMessage>
    );
  }

  if (status !== 'staff') {
    const next = encodeURIComponent(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?next=${next}`} replace />;
  }

  return <Outlet />;
}

export function RequireCapability({ section, action = 'view', children }) {
  const { can } = useAuth();
  if (!can(section, action)) return <ForbiddenPage />;
  return children || <Outlet />;
}

export function ForbiddenPage() {
  return (
    <div>
      <PageHeader eyebrow="Permissions" title="Access denied" />
      <Card className="max-w-xl">
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-5 w-5 text-oxblood" aria-hidden="true" />
          <div>
            <p className="text-sm text-ink">
              Your account does not have permission to view or change this
              section.
            </p>
            <p className="mt-1 text-sm text-ink-soft">
              Ask a superuser to review your staff group membership if you need
              access.
            </p>
            <Link
              to="/"
              className="mt-4 inline-flex text-sm font-medium text-forest hover:underline"
            >
              Back to dashboard
            </Link>
          </div>
        </div>
      </Card>
    </div>
  );
}
