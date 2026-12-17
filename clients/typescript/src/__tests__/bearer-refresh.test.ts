import { createServer } from 'node:http';
import { once } from 'node:events';
import type { AddressInfo } from 'node:net';
import { expect, it } from 'vitest';
import { AgentServerClient } from '../client/openhands-client';

it('refreshes same-host Node requests and honors an explicit anonymous request', async () => {
  const received: Array<[string | undefined, string | undefined]> = [];
  const server = createServer((request, response) => {
    received.push([request.url, request.headers.authorization]);
    response.setHeader('Content-Type', 'application/json');
    response.end('{"version":"fixture"}');
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  const host = 'http://127.0.0.1:' + (server.address() as AddressInfo).port;
  let calls = 0;
  const client = new AgentServerClient({ host, bearerProvider: async () => 'fixture-' + ++calls });
  try {
    await client.server.getServerInfo();
    await client.get('/server_info');
    await client.request({ method: 'GET', path: '/server_info', authMode: 'none' });
    expect(received).toEqual([
      ['/server_info', 'Bearer fixture-1'],
      ['/server_info', 'Bearer fixture-2'],
      ['/server_info', undefined],
    ]);
    expect(calls).toBe(2);
  } finally {
    await new Promise<void>((resolve) => server.close(() => resolve()));
  }
});
