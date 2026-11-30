import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { defineConfig } from 'cypress'

const frontendRoot = __dirname
const projectRoot = path.resolve(frontendRoot, '..')
const composeFile = path.join(projectRoot, 'compose.yaml')
const baseUrl = (process.env.CYPRESS_BASE_URL || 'http://localhost:8080').replace(/\/$/, '')
const runId = Date.now().toString(36)
const e2ePrefix = `qa_e2e_${runId}_`
const e2ePassword = `E2e!${runId}Pass`
const rolePassword = `E2e!Role-${runId}`

const superadminEmail = `${e2ePrefix}superadmin@example.com`
const superadminPassword = rolePassword

function runBackendScript(scriptName: string, args: string[] = []): string {
  const scriptPath = path.join(frontendRoot, 'cypress', 'support', scriptName)
  const script = readFileSync(scriptPath, 'utf8')
  return execFileSync('docker', [
    'compose', '--project-directory', projectRoot, '-f', composeFile,
    'exec', '-T', 'backend', 'python', '-', ...args,
  ], {
    cwd: projectRoot,
    input: script,
    encoding: 'utf8',
    timeout: 60_000,
    stdio: ['pipe', 'pipe', 'pipe'],
  })
}

let accountReady = false
let accountSetupError: string | null = null
let cleanupComplete = false

function cleanupE2E(): string {
  if (cleanupComplete) return 'already-clean'
  if (!accountReady) {
    cleanupComplete = true
    return 'no-e2e-account-created'
  }
  const output = runBackendScript('cleanup_e2e.py', [e2ePrefix])
  cleanupComplete = true
  return output.trim() || 'clean'
}

function isPrivateOrLoopback(hostname: string): boolean {
  if (['localhost', '127.0.0.1', '::1'].includes(hostname)) return true
  const octets = hostname.split('.').map(Number)
  if (octets.length !== 4 || octets.some((part) => !Number.isInteger(part) || part < 0 || part > 255)) return false
  return octets[0] === 10
    || (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31)
    || (octets[0] === 192 && octets[1] === 168)
}

export default defineConfig({
  projectId: 's9vh9k',
  video: false,
  screenshotOnRunFailure: false,
  defaultCommandTimeout: 10_000,
  requestTimeout: 15_000,
  pageLoadTimeout: 30_000,
  e2e: {
    baseUrl,
    specPattern: 'cypress/e2e/**/*.cy.ts',
    supportFile: 'cypress/support/e2e.ts',
    setupNodeEvents(on, config) {
      const target = new URL(baseUrl)
      if (!isPrivateOrLoopback(target.hostname)) {
        throw new Error('Cypress E2E only targets localhost or a private LAN host; refusing to touch a public deployment.')
      }
      if (!existsSync(composeFile)) throw new Error(`Compose file not found: ${composeFile}`)

      config.env = {
        ...config.env,
        apiBaseUrl: `${baseUrl}/api/v1`,
        e2ePrefix,
        e2eEmail: `${e2ePrefix}owner@example.com`,
        e2ePassword,
        e2eRolePassword: rolePassword,
        workstationId: `qa-e2e-workstation-${runId}`,
        superadminEmail,
        superadminPassword,
      }

      on('task', {
        async ensureE2EOwner() {
          if (accountReady) return true
          if (accountSetupError) throw new Error(accountSetupError)
          const response = await fetch(`${baseUrl}/api/v1/public/signup`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'X-Workstation-ID': `qa-e2e-device-${runId}-owner`,
            },
            body: JSON.stringify({
              clinic_name: `${e2ePrefix} Clínica E2E`,
              owner_name: 'QA Automation',
              email: `${e2ePrefix}owner@example.com`,
              password: e2ePassword,
              demo_data: true,
            }),
          })
          const payload = await response.json().catch(() => ({})) as { detail?: unknown }
          const detail = typeof payload.detail === 'string' ? payload.detail : JSON.stringify(payload.detail || payload)
          const duplicateAccount = response.status === 400 && /already registered|already exists|ya existe/i.test(detail)
          if (response.status !== 201 && !duplicateAccount) {
            accountSetupError = `Could not prepare isolated E2E tenant (HTTP ${response.status}): ${detail}`
            throw new Error(accountSetupError)
          }
          accountReady = true
          return true
        },
        markE2EOwnerCreated() {
          accountReady = true
          return true
        },
        provisionE2ERoles() {
          runBackendScript('provision_e2e_roles.py', [e2ePrefix, rolePassword])
          return true
        },
        cleanupE2E,
      })

      ;(on as unknown as (event: string, handler: () => void) => void)('after:run', () => cleanupE2E())
      return config
    },
  },
})