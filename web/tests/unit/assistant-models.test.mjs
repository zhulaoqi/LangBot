import assert from 'node:assert/strict';
import test from 'node:test';

const { preferredAssistantModel, usableAssistantModels } = await import(
  '../../src/app/home/components/assistant/assistant-models.mjs'
);

const localModel = {
  uuid: 'local',
  name: 'Workspace model',
  abilities: [],
  provider: { requester: 'openai-chat-completions' },
};
const toolModel = {
  uuid: 'tool',
  name: 'Tool model',
  abilities: ['func_call'],
  provider: { requester: 'openai-chat-completions' },
};
const spaceModel = {
  uuid: 'space',
  name: 'LangBot model',
  abilities: ['func_call'],
  provider: { requester: 'space-chat-completions' },
};

test('a signed-in workspace uses its own chat models and skips official models', () => {
  const usable = usableAssistantModels([
    localModel,
    spaceModel,
    { uuid: ' ' },
  ]);
  assert.deepEqual(
    usable.map((model) => model.uuid),
    ['local'],
  );
  assert.equal(preferredAssistantModel(usable)?.uuid, 'local');
});

test('tool-capable workspace models are preferred', () => {
  const local = usableAssistantModels([localModel, toolModel]);
  assert.equal(preferredAssistantModel(local)?.uuid, 'tool');
  assert.equal(usableAssistantModels([spaceModel]).length, 0);
});
