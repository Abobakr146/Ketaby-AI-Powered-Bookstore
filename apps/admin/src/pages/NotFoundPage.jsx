import { Link } from 'react-router-dom';
import { Card, PageHeader } from '../components/ui.jsx';

export default function NotFoundPage() {
  return (
    <div>
      <PageHeader eyebrow="404" title="Page not found" />
      <Card className="max-w-xl">
        <p className="text-sm text-ink-soft">
          That admin page does not exist or may have moved.
        </p>
        <Link to="/" className="mt-4 inline-flex text-sm font-medium text-forest hover:underline">
          Back to dashboard
        </Link>
      </Card>
    </div>
  );
}
