import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { toast } from 'sonner';

import { backendClient, setActiveWorkspaceUuid } from '@/app/infra/http';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';

export default function CreateWorkspaceForm({
  onCreated,
}: {
  onCreated?: (workspaceUuid: string) => void | Promise<void>;
}) {
  const { t } = useTranslation();
  const [name, setName] = useState('');
  const [pending, setPending] = useState(false);
  const trimmed = name.trim();

  async function submit() {
    if (!trimmed || pending) return;
    setPending(true);
    try {
      const created = await backendClient.createLocalWorkspace(trimmed);
      if (onCreated) {
        await onCreated(created.workspace.uuid);
        return;
      }
      setActiveWorkspaceUuid(created.workspace.uuid);
      window.location.replace('/home');
    } catch {
      toast.error(t('workspace.createWorkspaceFailed'));
      setPending(false);
    }
  }

  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <p className="text-sm text-muted-foreground">
        {t('workspace.createWorkspaceDescription')}
      </p>
      <Input
        value={name}
        maxLength={80}
        placeholder={t('workspace.workspaceNamePlaceholder')}
        aria-label={t('workspace.createWorkspace')}
        onChange={(event) => setName(event.target.value)}
      />
      <Button type="submit" className="w-full" disabled={pending || !trimmed}>
        {t('workspace.createWorkspace')}
      </Button>
    </form>
  );
}
