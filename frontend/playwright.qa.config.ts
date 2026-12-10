import { defineConfig, devices } from "@playwright/test";

// QA exploratório "como usuário" (workflow manual .github/workflows/qa-usuario.yml): navegador → Next → API real.
// Dois viewports (desktop 1366x768 e mobile 390x844); o projeto "preparo" semeia plano e contas antes de tudo.
const porta = Number(process.env.SINAIS_E2E_PORTA ?? 3100);

export default defineConfig({
  testDir: "./e2e/qa-usuario",
  globalSetup: "./e2e/qa-usuario/global-setup.ts",
  globalTeardown: "./e2e/qa-usuario/global-teardown.ts",
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: 0, // contas e TOTP têm estado: repetir um teste mudaria o resultado
  timeout: 420_000,
  expect: { timeout: 7_000 },
  reporter: [["list"]],
  use: {
    baseURL: `http://localhost:${porta}`,
    locale: "pt-BR",
    timezoneId: "America/Sao_Paulo",
    actionTimeout: 7_000,
    navigationTimeout: 30_000,
    trace: "off",
  },
  projects: [
    { name: "preparo", testMatch: /preparo\.setup\.ts/, use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 768 } } },
    {
      name: "desktop",
      testMatch: /\.spec\.ts$/,
      dependencies: ["preparo"],
      use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 768 } },
    },
    {
      name: "mobile",
      testMatch: /\.spec\.ts$/,
      dependencies: ["preparo"],
      use: { ...devices["Pixel 7"], viewport: { width: 390, height: 844 } },
    },
  ],
  webServer: {
    command: `npm run start -- -p ${porta}`,
    url: `http://localhost:${porta}/login`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
