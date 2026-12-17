import { useCurrentWorkspace } from '@/app/infra/http';
import { useSidebarData } from '@/app/home/components/home-sidebar/SidebarDataContext';

export interface WorkspaceQuotaItem {
  count: number;
  max: number;
  reached: boolean;
  loading: boolean;
  disabled: boolean;
}

export interface WorkspaceQuotaStatus {
  bots: WorkspaceQuotaItem;
  pipelines: WorkspaceQuotaItem;
  workflows: WorkspaceQuotaItem;
  knowledgeBases: WorkspaceQuotaItem;
  extensions: WorkspaceQuotaItem;
  botsReached: boolean;
  pipelinesReached: boolean;
  knowledgeBasesReached: boolean;
  extensionsReached: boolean;
}

function unlimitedQuota(): WorkspaceQuotaItem {
  return { count: 0, max: -1, reached: false, loading: false, disabled: false };
}

function unlimitedStatus(): WorkspaceQuotaStatus {
  const open = unlimitedQuota();
  return {
    bots: open,
    pipelines: open,
    workflows: open,
    knowledgeBases: open,
    extensions: open,
    botsReached: false,
    pipelinesReached: false,
    knowledgeBasesReached: false,
    extensionsReached: false,
  };
}

function quotaItem(
  count: number,
  max: number | undefined,
  loaded: boolean,
): WorkspaceQuotaItem {
  const normalizedMax = typeof max === 'number' ? max : -1;
  // A negative cap is unlimited. Do not block creation while counts are
  // still loading, and do not treat -1 as a full quota.
  const unlimited = normalizedMax < 0;
  const reached = loaded && !unlimited && count >= normalizedMax;
  return {
    count,
    max: normalizedMax,
    reached,
    loading: !loaded && !unlimited,
    disabled: unlimited ? false : !loaded || reached,
  };
}

export function useWorkspaceQuotaStatus(): WorkspaceQuotaStatus {
  const {
    bots,
    pipelines,
    knowledgeBases,
    pluginCount,
    mcpServers,
    skills,
    quotaDataLoaded,
  } = useSidebarData();
  const currentWorkspace = useCurrentWorkspace();
  const cloud = currentWorkspace?.workspace.source === 'cloud_projection';
  // Self-hosted workspaces have no resource cap and do not read limitation config.
  if (!cloud) return unlimitedStatus();
  const limitation = currentWorkspace.limitation;
  const loaded = quotaDataLoaded && limitation != null;

  const botQuota = quotaItem(bots.length, limitation?.max_bots, loaded);
  // Cloud plans sell one processor quota shared by pipelines and workflows.
  const pipelineQuota = quotaItem(
    pipelines.length,
    limitation?.max_pipelines,
    loaded,
  );
  const workflowQuota = pipelineQuota;
  const knowledgeBaseQuota = quotaItem(
    knowledgeBases.length,
    limitation?.max_knowledge_bases,
    loaded,
  );
  const extensionQuota = quotaItem(
    pluginCount + mcpServers.length + skills.length,
    limitation?.max_extensions,
    loaded,
  );

  return {
    bots: botQuota,
    pipelines: pipelineQuota,
    workflows: workflowQuota,
    knowledgeBases: knowledgeBaseQuota,
    extensions: extensionQuota,
    botsReached: botQuota.disabled,
    pipelinesReached: pipelineQuota.disabled,
    knowledgeBasesReached: knowledgeBaseQuota.disabled,
    extensionsReached: extensionQuota.disabled,
  };
}
