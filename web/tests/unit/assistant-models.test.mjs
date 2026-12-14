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

test('a signed-in workspace can use its own chat models without another login', () => {
  const usable = usableAssistantModels(
    [localModel, spaceModel, { uuid: ' ' }],
    {
      accountType: 'local',
      modelsServiceDisabled: false,
    },
  );
  assert.deepEqual(
    usable.map((model) => model.uuid),
    ['local'],
  );
  assert.equal(preferredAssistantModel(usable)?.uuid, 'local');
});

test('tool-capable workspace models are preferred and space models stay gated', () => {
  const local = usableAssistantModels([localModel, toolModel], {
    accountType: 'local',
  });
  assert.equal(preferredAssistantModel(local)?.uuid, 'tool');

  const signedInToSpace = usableAssistantModels([spaceModel], {
    accountType: 'space',
    modelsServiceDisabled: false,
  });
  assert.equal(signedInToSpace.length, 1);

  const serviceOff = usableAssistantModels([spaceModel], {
    accountType: 'space',
    modelsServiceDisabled: true,
  });
  assert.equal(serviceOff.length, 0);
});
