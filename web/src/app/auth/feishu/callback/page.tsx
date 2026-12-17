import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { toast } from 'sonner';
import {
  beginAuthenticatedSession,
  bootstrapWorkspaceSession,
} from '@/app/infra/http';
import { LoadingSpinner } from '@/components/ui/loading-spinner';

export default function FeishuCallbackPage() {
  const navigate = useNavigate();
  const { t } = useTranslation();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get('token');
    if (!token) {
      setFailed(true);
      return;
    }
    beginAuthenticatedSession(token);
    bootstrapWorkspaceSession()
      .then((result) => {
        if (result.status === 'selection-required') {
          navigate('/workspaces/select?returnTo=%2Fhome', { replace: true });
          return;
        }
        if (result.status === 'unavailable') {
          navigate('/workspaces/select?returnTo=%2Fhome', { replace: true });
          return;
        }
        navigate('/home', { replace: true });
      })
      .catch(() => {
        toast.error(t('common.feishuLoginFailed'));
        navigate('/login?feishu_error=1', { replace: true });
      });
  }, [navigate, t]);

  if (failed) {
    navigate('/login?feishu_error=1', { replace: true });
  }

  return (
    <div className="min-h-screen flex items-center justify-center">
      <LoadingSpinner />
    </div>
  );
}
