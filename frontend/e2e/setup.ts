import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createServer } from 'vite';
import type { FullConfig } from '@playwright/test';

export default async function setup(config: FullConfig) {
  const origin = new URL(config.projects[0].use.baseURL!);
  const python = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python';
  const api = spawn(python, ['-m', 'scripts.e2e_server'], {
    cwd: '../backend',
    env: { ...process.env, FRONTEND_ORIGIN: origin.origin, E2E_API_PORT: '18037' },
    stdio: ['pipe', 'inherit', 'inherit'],
  });
  const exited = once(api, 'exit');
  let vite: Awaited<ReturnType<typeof createServer>> | undefined;
  const close = async () => {
    api.stdin.end();
    await vite?.close();
    await exited;
  };
  try {
    process.env.VITE_API_TARGET = 'http://127.0.0.1:18037';
    for (let i = 0; i < 300; i++) {
      if (api.exitCode !== null) throw new Error('Test API failed to start');
      const response = await fetch(process.env.VITE_API_TARGET + '/api/v1/ready').catch(() => null);
      if (response?.ok) break;
      if (i === 299) throw new Error('Test API timeout');
      await new Promise(resolve => setTimeout(resolve, 200));
    }
    vite = await createServer({
      server: {
        port: Number(origin.port),
        strictPort: true,
        watch: { ignored: ['**/e2e/**', '**/test-results/**', '**/playwright-report/**'] },
      },
    });
    await vite.listen();
    return close;
  } catch (error) {
    await close();
    throw error;
  }
}
