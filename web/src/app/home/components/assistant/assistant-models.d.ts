export type AssistantModelCandidate = {
  uuid?: string;
  name?: string;
  abilities?: string[];
  provider?: { requester?: string };
};

export function usableAssistantModels<T extends AssistantModelCandidate>(
  models: T[],
): T[];

export function preferredAssistantModel<T extends AssistantModelCandidate>(
  models: T[],
): T | undefined;
