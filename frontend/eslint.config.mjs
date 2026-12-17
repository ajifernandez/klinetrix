import { defineConfig, globalIgnores } from 'eslint/config'
import nextVitals from 'eslint-config-next/core-web-vitals'
import nextTs from 'eslint-config-next/typescript'

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    rules: {
      '@typescript-eslint/no-explicit-any': 'off',
      'react-hooks/set-state-in-effect': 'off',
    },
  },
  globalIgnores([
    '.next/**',
    '.next*/**',
    'out/**',
    'build/**',
    'next-env.d.ts',
    'cypress/**',
    'cypress.config.ts',
    'cypress.mock.config.ts',
    'cypress.dossier.config.ts',
    'cypress/videos/**',
    'cypress/screenshots/**',
  ]),
])

export default eslintConfig