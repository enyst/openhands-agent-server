import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const dist = name => pathToFileURL(resolve('clients/typescript/dist', name));
const { ConversationClient } = await import(dist('clients.js'));
const { Agent, ConversationManager, RemoteConversation, RemoteWorkspace } = await import(dist('index.js'));
const [id] = process.argv.slice(2);
const host = process.env.AGENT_SERVER_URL;
const apiKey = process.env.SESSION_API_KEY;
const options = { host, apiKey };
const client = new ConversationClient(options);
const manager = new ConversationManager(options);
const agent = new Agent({ llm: {model: 'openai/qa-reasoning'} });
const workspace = new RemoteWorkspace({ ...options, workingDir: process.cwd() });
const remote = new RemoteConversation(agent, workspace, { conversationId: id });
const read = async () => {
  const response = await fetch(`${host}/api/conversations/${id}`, {
    headers: { 'X-Session-API-Key': apiKey },
  });
  assert.equal(response.status, 200);
  return (await response.json()).current_effort;
};
assert.equal(await read(), 'medium');
await client.switchReasoningEffort(id, 'high');
assert.equal(await read(), 'high');
await manager.switchReasoningEffort(id, 'low');
assert.equal(await read(), 'low');
await assert.rejects(manager.switchReasoningEffort(id, 'not-a-level'), error => error.status === 400);
assert.equal(await read(), 'low');
await remote.switchReasoningEffort(null);
assert.equal(await read(), null);
client.close();
console.log('QA_NATIVE_EFFORT_CLIENTS_OK');
