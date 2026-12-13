import {defineConfig} from 'vitest/config';
import {fileURLToPath} from 'node:url';
export default defineConfig({resolve:{alias:{'@':fileURLToPath(new URL('./src',import.meta.url))}},test:{environment:'jsdom',include:['src/**/*.test.tsx'],coverage:{provider:'v8',include:['src/services/**','src/features/**','src/components/protected.tsx'],exclude:['**/*.test.tsx'],reporter:['text','json-summary','html'],reportsDirectory:process.env.COVERAGE_DIR||'coverage'}}});
