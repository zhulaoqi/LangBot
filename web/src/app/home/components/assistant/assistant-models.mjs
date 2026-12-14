/** Same requester as LANGBOT_MODELS_PROVIDER_REQUESTER in the models dialog. */
const SPACE_MODELS_REQUESTER = 'space-chat-completions';

/**
 * @typedef {{
 *   uuid?: string,
 *   name?: string,
 *   abilities?: string[],
 *   provider?: { requester?: string },
 * }} AssistantModelCandidate
 */

/**
 * Workspace chat models a signed-in member can hand to the assistant.
 * @template {AssistantModelCandidate} T
 * @param {T[]} models
 * @param {{ accountType?: string, modelsServiceDisabled?: boolean }} options
 * @returns {T[]}
 */
export function usableAssistantModels(models, options) {
  const spaceReady =
    options.accountType === 'space' && !options.modelsServiceDisabled;
  return models.filter((model) => {
    if (!model.uuid?.trim()) return false;
    const spaceModel = model.provider?.requester === SPACE_MODELS_REQUESTER;
    return !spaceModel || spaceReady;
  });
}

/**
 * Prefer a model already marked for tools, then any other workspace chat model.
 * @template {AssistantModelCandidate} T
 * @param {T[]} models
 * @returns {T | undefined}
 */
export function preferredAssistantModel(models) {
  return (
    models.find((model) => model.abilities?.includes('func_call')) ?? models[0]
  );
}
