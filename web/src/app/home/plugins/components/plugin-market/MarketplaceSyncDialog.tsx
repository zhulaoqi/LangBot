import { useEffect, useMemo, useRef, useState } from 'react';
import { CloudDownload, Loader2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { backendClient } from '@/app/infra/http';
import { extractI18nObject } from '@/i18n/I18nProvider';
import { I18nObject } from '@/app/infra/entities/common';

type MissingExtension = {
  type: 'plugin' | 'mcp' | 'skill';
  author: string;
  name: string;
  label?: Partial<I18nObject>;
  description?: Partial<I18nObject>;
  latest_version?: string;
  install_count?: number;
};

function displayLabel(item: MissingExtension): I18nObject {
  const label = item.label || {};
  const fallback = label.zh_Hans || label.en_US || item.name;
  return { en_US: label.en_US || fallback, zh_Hans: label.zh_Hans || fallback };
}

type SyncJob = {
  status: 'running' | 'done' | 'failed';
  total: number;
  done: number;
  synced: unknown[];
  failed: Array<{ author: string; name: string; error: string }>;
  error?: string;
};

const MAX_SELECTION = 50;

function extensionKey(item: MissingExtension): string {
  return `${item.type}/${item.author}/${item.name}`;
}

export default function MarketplaceSyncDialog({
  onSynced,
}: {
  onSynced: () => void;
}) {
  const { t } = useTranslation();
  const onSyncedRef = useRef(onSynced);
  onSyncedRef.current = onSynced;
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [missing, setMissing] = useState<MissingExtension[]>([]);
  const [cloudTotal, setCloudTotal] = useState(0);
  const [ownedTotal, setOwnedTotal] = useState(0);
  const [storageReady, setStorageReady] = useState(true);
  const [storageMessage, setStorageMessage] = useState('');
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const [job, setJob] = useState<SyncJob | null>(null);
  const [jobId, setJobId] = useState('');

  const typeName = (type: string) => {
    if (type === 'mcp') return t('market.typeMCP');
    if (type === 'skill') return t('market.typeSkill');
    return t('market.typePlugin');
  };

  const loadPreview = async () => {
    setLoading(true);
    setError('');
    setJob(null);
    setJobId('');
    try {
      const preview = await backendClient.previewMarketplaceSync();
      setMissing(preview.missing || []);
      setCloudTotal(preview.cloud_total || 0);
      setOwnedTotal(preview.owned_total || 0);
      setStorageReady(preview.storage_ready);
      setStorageMessage(preview.storage_message || '');
      setSelected([]);
    } catch (err) {
      const message = (err as { msg?: string })?.msg || t('market.loadFailed');
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    void loadPreview();
    // Opening the dialog is the only trigger. Refresh is explicit.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  useEffect(() => {
    if (!jobId || !open) return;
    let stopped = false;
    const timer = window.setInterval(async () => {
      try {
        const next = await backendClient.getMarketplaceSync(jobId);
        if (stopped) return;
        setJob(next);
        if (next.status !== 'running') {
          window.clearInterval(timer);
          if (next.status === 'done') {
            const finished = new Set(
              (next.synced as Array<{ type?: string; author?: string; name?: string }>).map(
                (item) => `${item.type}/${item.author}/${item.name}`,
              ),
            );
            setMissing((current) =>
              current.filter((item) => !finished.has(extensionKey(item))),
            );
            setSelected([]);
            onSyncedRef.current();
          }
        }
      } catch (err) {
        if (stopped) return;
        setError((err as { msg?: string })?.msg || t('market.loadFailed'));
        window.clearInterval(timer);
      }
    }, 1500);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, [jobId, open, t]);

  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return missing;
    return missing.filter((item) => {
      const label = extractI18nObject(displayLabel(item));
      return `${item.author} ${item.name} ${label} ${item.type}`
        .toLowerCase()
        .includes(needle);
    });
  }, [missing, query]);

  const toggle = (key: string) => {
    setSelected((current) => {
      if (current.includes(key)) return current.filter((item) => item !== key);
      if (current.length >= MAX_SELECTION) return current;
      return [...current, key];
    });
  };

  const toggleShown = () => {
    const keys = shown.map(extensionKey);
    const allShown = keys.every((key) => selected.includes(key));
    if (allShown) {
      setSelected((current) => current.filter((key) => !keys.includes(key)));
      return;
    }
    setSelected((current) => {
      const next = [...current];
      for (const key of keys) {
        if (next.includes(key) || next.length >= MAX_SELECTION) continue;
        next.push(key);
      }
      return next;
    });
  };

  const startDownload = async () => {
    const items = missing.filter((item) => selected.includes(extensionKey(item)));
    if (!items.length) return;
    setError('');
    try {
      const started = await backendClient.startMarketplaceSync(
        items.map((item) => ({
          type: item.type,
          author: item.author,
          name: item.name,
        })),
      );
      setJobId(started.id);
      setJob({
        status: 'running',
        total: started.total,
        done: 0,
        synced: [],
        failed: [],
      });
    } catch (err) {
      setError((err as { msg?: string })?.msg || t('market.installFailed'));
    }
  };

  return (
    <>
      <Button
        type="button"
        variant="outline"
        className="px-3 sm:px-4"
        onClick={() => setOpen(true)}
      >
        <CloudDownload className="size-4" />
        <span className="whitespace-nowrap">{t('market.sync.button')}</span>
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="flex max-h-[min(720px,85vh)] w-[calc(100vw-2rem)] flex-col sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{t('market.sync.title')}</DialogTitle>
          </DialogHeader>
          {loading ? (
            <div className="flex items-center gap-2 py-8 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" />
              {t('market.sync.loading')}
            </div>
          ) : (
            <div className="flex min-h-0 flex-1 flex-col gap-3">
              <p className="text-sm text-muted-foreground">
                {t('market.sync.summary', {
                  cloud: cloudTotal,
                  owned: ownedTotal,
                  missing: missing.length,
                })}
              </p>
              {!storageReady && (
                <p className="text-sm text-destructive">
                  {storageMessage || t('market.sync.storage')}
                </p>
              )}
              {error && <p className="text-sm text-destructive">{error}</p>}
              {job && (
                <p className="text-sm">
                  {job.status === 'running'
                    ? t('market.sync.downloading', {
                        done: job.done,
                        total: job.total,
                      })
                    : t('market.sync.done', { synced: job.synced.length })}
                  {job.failed.length > 0
                    ? ` · ${t('market.sync.failed', { count: job.failed.length })}`
                    : ''}
                  {job.error ? ` · ${job.error}` : ''}
                </p>
              )}
              <Input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={t('market.sync.search')}
              />
              <div className="flex items-center justify-between text-sm">
                <button type="button" className="text-primary" onClick={toggleShown}>
                  {t('market.sync.selectAll')}
                </button>
                <span className="text-muted-foreground">
                  {t('market.sync.selected', { count: selected.length })}
                  {selected.length >= MAX_SELECTION
                    ? ` · ${t('market.sync.limit')}`
                    : ''}
                </span>
              </div>
              <div className="min-h-0 flex-1 overflow-y-auto rounded-md border">
                {shown.length === 0 ? (
                  <p className="p-4 text-sm text-muted-foreground">
                    {t('market.sync.empty')}
                  </p>
                ) : (
                  shown.map((item) => {
                    const key = extensionKey(item);
                    return (
                      <label
                        key={key}
                        className="flex cursor-pointer items-start gap-3 border-b px-3 py-2 last:border-b-0"
                      >
                        <Checkbox
                          checked={selected.includes(key)}
                          onCheckedChange={() => toggle(key)}
                          disabled={
                            !selected.includes(key) &&
                            selected.length >= MAX_SELECTION
                          }
                        />
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-medium">
                            {extractI18nObject(displayLabel(item))}
                            <span className="ml-2 font-normal text-muted-foreground">
                              {typeName(item.type)}
                              {item.latest_version ? ` · ${item.latest_version}` : ''}
                            </span>
                          </span>
                          <span className="block truncate text-xs text-muted-foreground">
                            {item.author}/{item.name}
                          </span>
                        </span>
                      </label>
                    );
                  })
                )}
              </div>
            </div>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              {t('market.sync.close')}
            </Button>
            <Button
              type="button"
              disabled={!storageReady || selected.length === 0 || job?.status === 'running'}
              onClick={() => void startDownload()}
            >
              {t('market.sync.download')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
